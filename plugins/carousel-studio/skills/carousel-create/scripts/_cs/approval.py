"""Review fingerprints. The browser uses the same field lists and canonical JSON."""
from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from . import CSError, canon, text


@lru_cache(maxsize=1)
def _inputs():
    path = Path(__file__).resolve().parents[2] / "data" / "approval-inputs.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _value(obj, path):
    if not path:
        return obj
    if isinstance(obj, list):
        return [_value(row, path) for row in obj]
    return _value(obj.get(path[0]), path[1:]) if isinstance(obj, dict) else None


def _pick(obj, group):
    return {key: _value(obj, key.split(".")) for key in _inputs()[group]}


def is_screenshot(asset):
    """The one place that decides which picture is a screenshot (twin of isScreenshot in src/approval/approval.js). A screenshot is a real
    capture, so the no-text check does not apply to it; it needs a complete shot record and is never flagged as AI-made."""
    shot = asset.get("shot") if isinstance(asset, dict) else None
    original = shot.get("original") if isinstance(shot, dict) else None
    source = shot.get("source") if isinstance(shot, dict) else None
    sha = original.get("sha256") if isinstance(original, dict) else None
    return bool(isinstance(shot, dict) and shot.get("v") == 1 and shot.get("kind") == "screenshot" and asset.get("kind") == "image"
                and asset.get("aiGenerated") is False and isinstance(source, dict) and source.get("by") in ("creator", "captured")
                and isinstance(sha, str) and len(sha) == 64 and all(c in "0123456789abcdef" for c in sha))


def brand_key(brand):
    return canon.hash16(_pick(brand, "brand")) if brand else None


def media_digests(spec, directory, *, required=False):
    """The clip lives next to the spec. Offline exports resolve embedded images only."""
    clip = (spec.get("cover", {}).get("motion", {}).get("clip") or {}).get("file")
    result = {}
    if clip:
        root = Path(directory).resolve()
        file = (root / clip).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            if required:
                raise CSError("E_INPUT", "attach the original cover clip before approving the design: " + clip)
            return {}
        with file.open("rb") as handle:
            result["clip:" + clip] = hashlib.file_digest(handle, "sha256").hexdigest()
    if required and any(a.get("ref", "").startswith("asset:") for a in spec.get("assets", [])):
        raise CSError("E_INPUT", "embed the hosted asset bytes or approve the design in its Studio")
    return result


def fingerprint(spec, kind, brand=None, *, brand_hash=None, media=None):
    payload = {"kind": kind, "post": _pick(spec, kind)}
    slides = spec.get("slides", [])
    if kind == "script":
        payload["slides"] = [dict(_pick(s, "scriptSlide"), literals=text.free_text(s)) for s in slides]
    if kind == "design":
        cover = next((s for s in slides if s.get("type") in ("cover", "poster")), (slides or [{}])[0])
        payload.update(slides=[_pick(s, "designSlide") for s in slides], cover=_pick(cover, "coverSlide"),
                       hasFigure=any(s.get("number", {}).get("value") for s in slides),
                       assets=[dict(_pick(a, "asset"), **_pick(a, "assetShot")) if a.get("shot") else _pick(a, "asset")
                               for a in spec.get("assets", [])],
                       brand=brand_key(brand) if brand is not None else brand_hash, media=media or {})
    return canon.hash16(payload)


def stamp(spec, kind, at, via, brand=None, media=None):
    result = {"at": at, "rev": spec["rev"], "via": via,
              "fingerprint": fingerprint(spec, kind, brand, media=media)}
    if kind == "design":
        if brand:
            result["brandFingerprint"] = brand_key(brand)
        if media:
            result["mediaDigests"] = media
    return result


def matches(spec, kind, mark, brand=None, media=None):
    if not mark or not mark.get("at"):
        return False
    if "fingerprint" not in mark:
        return "via" not in mark  # a pre-fingerprint post
    # Bytes this runtime cannot read (a hosted picture, a clip the Studio never saw) keep the digest the approval stored.
    stored = mark.get("mediaDigests") or {}
    seen = {name: (media[name] if media is not None and name in media else digest) for name, digest in stored.items()}
    return mark["fingerprint"] == fingerprint(spec, kind, brand, brand_hash=mark.get("brandFingerprint"), media=seen)


def clear_pending(spec, kind):
    ext = spec.get("ext", {})
    pending = [key for key in ext.get("reviewPending", []) if key != kind]
    if pending:
        ext["reviewPending"] = pending
    else:
        ext.pop("reviewPending", None)


def reconcile(previous, spec, brand=None, media=None):
    """Consume real edits. Revisions and QA alone do not move a human decision."""
    marks = spec.get("approvals", {})
    layout = bool(previous.get("frozen")) or previous.get("checkpoint") in ("ready", "exported")
    for kind in ("angle", "script", "design"):
        mark = marks.get(kind)
        if not mark and not (kind == "design" and layout):
            continue
        changed = (not matches(spec, kind, mark, brand, media) if mark and "fingerprint" in mark
                   else fingerprint(previous, kind) != fingerprint(spec, kind))
        if changed:
            marks.pop(kind, None)
            if mark and mark.get("fingerprint"):
                pending = spec.setdefault("ext", {}).setdefault("reviewPending", [])
                if kind not in pending:
                    pending.append(kind)
            if kind == "design":
                spec.pop("frozen", None)
                spec.get("style", {}).pop("resolvedHash", None)
                if spec.get("checkpoint") in ("ready", "exported"):
                    spec["checkpoint"] = "design"
            if kind == "script" and spec.get("mode") == "guided":
                spec["checkpoint"] = "script"
