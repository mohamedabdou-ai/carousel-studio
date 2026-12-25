"""The last stretch of a post: one kit per revision, the check on the kit's own files, the final alt text, the publish/ handoff, the
pre-publish card and the record after publishing (CONTRACT 8.10). Card issuance is in ``publish_card.py``, the record after publishing ``publish_after.py``.

Nothing here talks to a network or to any publishing tool, and nothing here asks for, stores or passes a secret. Publishing is done by a
tool the creator connected, driven by the assistant in the conversation, on the creator's word each time. This module only prepares the
files and the words, and refuses when something the creator would be relying on is out of date.

A kit is bound to the post by the script fingerprint and the design fingerprint of ``_cs/approval`` and never by ``rev`` (``approve``
and ``claim present`` bump ``rev`` without changing what the kit holds).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import unicodedata
import zipfile
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from . import CSError, approval, canon, paths, route as routes, text

KIT, ARCHIVE, STAGING, PUBLISH = "kit", "kit-archive", ".kit-staging", "publish"
MANIFEST, HANDOFF, ALT_FINAL, PUBLISHED = "kit-manifest.json", "handoff.json", "alt-final.json", "published.json"
MANIFEST_VERSION = HANDOFF_VERSION = 1
ALT_INPUT_EXAMPLE = '{"slides":["description of one slide"],"whole":"description of the whole post"}'
DEFAULT_FORMATS = ("png", "jpeg", "pdf", "zip", "qa")
DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")
NEED_BRAND = "this step also checks the brand's look: pass --brand <brand.json> (or keep the brand in the workspace so it can be found from the post)"


# ------------------------------------------------------------------------------------------------ small helpers

def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path):
    return paths.read_json(path)


@lru_cache(maxsize=1)
def _strings() -> dict:
    return paths.read_json(paths.data_path("publish-card.json"))


@lru_cache(maxsize=1)
def platform() -> dict:
    return paths.read_json(paths.data_path("platform-instagram.json"))


def dialect_of(spec=None, brand=None, explicit=None) -> str:
    """The dialect the creator reads: the one asked for, else the brand's app dialect, else the post's."""
    for candidate in (explicit, ((brand or {}).get("locale") or {}).get("uiDialect"),
                      ((spec or {}).get("locale") or {}).get("uiDialect"), ((spec or {}).get("locale") or {}).get("dialect"),
                      ((brand or {}).get("locale") or {}).get("dialect")):
        if candidate in DIALECTS:
            return candidate
    return "msa-white"


def say(group: str, key: str, dialect: str, **values) -> str:
    node = _strings()
    for part in group.split("."):
        node = node[part]
    template = node[key][dialect]
    return template.format(**values) if values else template


def _digits(spec) -> str:
    return ((spec or {}).get("locale") or {}).get("digits") or "western"


def _num(value, spec) -> str:
    return text.convert_digits(str(value), _digits(spec))


def _mb(nbytes: int, spec, dialect: str) -> str:
    return _num("%.1f" % (nbytes / 1_000_000), spec)


def post_paths(post) -> dict:
    post = Path(post)
    return {"post": post, "kit": post / KIT, "archive": post / ARCHIVE, "staging": post / STAGING, "publish": post / PUBLISH,
            "alt": post / ALT_FINAL, "published": post / PUBLISHED}


def count_chars(value: str) -> int:
    return len(unicodedata.normalize("NFC", value))


def folded(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value or "").split())


# ------------------------------------------------------------------------------------------------ fingerprints

def need_brand(brand):
    """The brand's look is part of what a design approval and a kit are bound to, so no step runs without it."""
    if not brand:
        raise CSError("E_USAGE", NEED_BRAND)
    return brand


def fingerprints(spec: dict, brand, post_dir) -> dict:
    """What a kit is bound to: the script, and the design with the brand's look. The brand is required."""
    media = approval.media_digests(spec, post_dir)
    key = approval.brand_key(need_brand(brand))
    return {"script": approval.fingerprint(spec, "script"),
            "design": approval.fingerprint(spec, "design", None, brand_hash=key, media=media), "brandKey": key}


# ------------------------------------------------------------------------------------------------ file readers

def png_info(data: bytes):
    """``{w, h, colorType, alpha, complete}`` for a PNG, or None when it is not one."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, info, trns, complete = 8, None, False, False
    while pos + 12 <= len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR" and length >= 13:
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
            info = {"w": w, "h": h, "colorType": ctype}
        elif kind == b"tRNS":
            trns = True
        elif kind == b"IEND":
            complete = pos + 12 + length <= len(data)
            break
        pos += 12 + length
    if info is None:
        return None
    info.update(alpha=info["colorType"] in (4, 6) or trns, complete=complete)
    return info


def jpeg_info(data: bytes):
    """``{w, h, complete}`` for a JPEG, or None when it is not one."""
    if data[:2] != b"\xff\xd8":
        return None
    pos, info = 2, None
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if marker == 0xD9:
            break
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF) and pos + 9 <= len(data):
            h, w = struct.unpack(">HH", data[pos + 5:pos + 9])
            info = {"w": w, "h": h}
            break
        if marker == 0xDA:
            break
        pos += 2 + length
    if info is None:
        return None
    info["complete"] = data.rstrip(b"\x00").endswith(b"\xff\xd9")
    return info


# ------------------------------------------------------------------------------------------------ what a kit must hold

def still_cover(spec, brand):
    ext = spec.get("ext") or {}
    choice = ext.get("coverKind") or (ext.get("standing") or {}).get("coverKind") or ((brand or {}).get("ext") or {}).get("coverKind")
    return choice == "still"


def expects_video(spec: dict, video: str = "internal") -> bool:
    """Twin of ``wantsCoverVideo`` in render.mjs: the spec decides, the flag only narrows."""
    motion = (spec.get("cover") or {}).get("motion")
    if video == "none" or spec.get("format") == "single" or not motion:
        return False
    if (spec.get("compat") or {}).get("mp4") == "off":
        return False
    if motion.get("clip"):
        return True
    if motion.get("recipe") == "none":
        return False
    return not (motion.get("source") == "external" and video != "hyperframes")


def _canvas(variant: str):
    node = platform()["canvases"]["ig-3x4" if variant == "3x4" else "ig-4x5"]
    return node["w"], node["h"]


def expected_names(spec: dict, variants, video: bool) -> list[dict]:
    """Every image and video the kit must hold, in posting order: ``{path, kind, variant, w, h, slide}``."""
    single = spec.get("format") == "single"
    count = len(spec.get("slides") or [])
    rows = []
    for variant in variants:
        w, h = _canvas(variant)
        ext = "png" if variant == "3x4" else "jpg"
        if video:
            rows.append({"path": "%s/01-cover.mp4" % variant, "kind": "mp4", "variant": variant, "w": w, "h": h, "slide": 0})
        for i in range(1 if single else count):
            stem = "post" if single else ("01-cover" if i == 0 else "%02d" % (i + 1))
            rows.append({"path": "%s/%s.%s" % (variant, stem, ext), "kind": "png" if ext == "png" else "jpeg", "variant": variant, "w": w, "h": h, "slide": i})
    return rows


# ------------------------------------------------------------------------------------------------ the video gate (existing check_video.mjs)

def run_video_gate(mp4: Path, poster: Path | None, spec_file: Path | None, expect: str, script_dir: Path | None = None, node: str = "node") -> dict:
    """Runs ``check_video.mjs`` (a local program, no network). Returns ``{status, tools, rules, reason}``; status ``error`` when the file
    cannot be read at all (damaged) or a tool is missing, which is never read as a pass."""
    script_dir = Path(script_dir) if script_dir else paths.skill_root() / "scripts"
    tool = script_dir / "check_video.mjs"
    if not tool.is_file():
        return {"status": "error", "reason": "unchecked", "rules": [], "tools": False}
    cmd = [node, str(tool), str(mp4), "--expect", expect, "--format", "json"]
    if poster and poster.is_file():
        cmd += ["--poster", str(poster)]
    if spec_file and spec_file.is_file():
        cmd += ["--spec", str(spec_file)]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=600)
    except (OSError, subprocess.SubprocessError):
        return {"status": "error", "reason": "unchecked", "rules": [], "tools": False}
    try:
        data = json.loads(done.stdout)
    except ValueError:
        data = None
    if not isinstance(data, dict) or "results" not in data:
        missing = "ffprobe" in (done.stderr or "") or done.returncode == 70
        return {"status": "error", "reason": "unchecked" if missing else "damaged", "rules": [], "tools": not missing}
    rules = [{"rule": r["rule"], "sev": r["sev"]} for r in data["results"]]
    tools = not any(r["rule"] == "V1.tools" for r in rules)
    return {"status": data.get("status", "block"), "rules": rules, "tools": tools, "loop": data.get("loop")}


# ------------------------------------------------------------------------------------------------ the check on the kit's own files

def _check(cid: str, state: str, **params) -> dict:
    return {"id": cid, "state": state, "params": params}


def picture_keys(spec, manifest):
    """Bind each description to the exported pictures of its slide. A video never encodes to the same bytes twice, so a moving cover is bound to
    its picture and to the fact that it moves."""
    if not manifest or not manifest.get("variants"):
        return {}
    ids = [slide.get("id") for slide in spec["slides"]]
    groups = {key: {} for key in ids}
    for row in expected_names(spec, manifest["variants"], manifest.get("video")):
        digest = manifest["files"].get(row["path"], {}).get("sha256")
        groups[ids[row["slide"]]][row["variant"] + "/" + row["kind"]] = digest and ("moves" if row["kind"] == "mp4" else digest)
    return {key: group for key, group in groups.items() if group and all(group.values())}


def slide_words(spec):
    """What each slide said when its description was written. An old description is never confirmed on a slide that now says something else."""
    return {slide.get("id"): canon.hash16(approval.slide_script(slide)) for slide in spec["slides"]}


def prior_alt(post_dir, spec):
    try:
        record = load_alt(post_dir)
    except (ValueError, OSError):
        return {}
    if not isinstance(record, dict) or record.get("specId") != spec.get("id"):
        return {}
    rows = record.get("slides")
    if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get("id"), str) for r in rows):
        return {}
    return record


def valid_description(value):
    return isinstance(value, str) and bool(value.strip()) and count_chars(value) <= platform()["platform"]["altText"]["maxCharsApi"]


def review_alt(spec, manifest, record):
    """Only exact image matches carry automatically. A previous description is just a suggestion otherwise."""
    keys = picture_keys(spec, manifest)
    prior = {r["id"]: r.get("alt") for r in record.get("slides", []) if valid_description(r.get("alt"))}
    saved = record.get("pictures") or {}
    kept = {k: prior[k] for k in keys if k in prior and keys[k] == saved.get(k)}
    needed = [s["id"] for s in spec["slides"] if s["id"] not in kept]
    return kept, prior, needed


def alt_state(post_dir, spec: dict, fps: dict) -> str:
    record = prior_alt(post_dir, spec)
    if not record:
        return "missing"
    fresh = (record.get("scriptFingerprint") == fps["script"] and record.get("designFingerprint") == fps["design"]
             and valid_description(record.get("whole"))
             and [r["id"] for r in record["slides"]] == [s.get("id") for s in spec["slides"]]
             and all(valid_description(r.get("alt")) for r in record["slides"]))
    if fresh and "pictures" in record:
        fresh = not review_alt(spec, load_manifest(post_dir), record)[2]
    return "ok" if fresh else "stale"


def alt_check(post_dir, spec, fps) -> dict:
    state = alt_state(post_dir, spec, fps)
    return _check("alt", "ok") if state == "ok" else _check("alt-" + state, "pending")


def run_checks(kit: Path, spec: dict, *, variants, video: bool, formats, written, post_dir, fps, spec_file=None, video_gate=None, video_cache=None) -> tuple[list, dict]:
    """The check on a kit folder. Returns ``(checks, files)``; ``files`` holds the size and hash of every file for the manifest."""
    limits, checks, files = platform()["platform"], [], {}
    caption_limit, tag_limit = limits["caption"]["maxChars"], limits["hashtags"]["max"]
    image_limit = limits["api"]["imageMaxBytes"]
    natural = lambda name: [int(t) if t.isdigit() else t for t in re.split("(" + chr(92) + "d+)", name)]
    on_disk = sorted((p.relative_to(kit).as_posix() for p in kit.rglob("*") if p.is_file() and p.name != MANIFEST), key=natural)
    for rel in on_disk:
        full = kit / rel
        files[rel] = {"bytes": full.stat().st_size, "sha256": sha256_file(full)}
    wanted = expected_names(spec, variants, video)
    present = [w for w in wanted if w["path"] in files]
    # count and order
    sequence = lambda rows, v: [r["path"] for r in rows if r["variant"] == v and r["kind"] != "mp4"]
    for variant in variants:
        want, have = sequence(wanted, variant), [p for p in on_disk if p.startswith(variant + "/") and not p.endswith(".mp4")]
        if len(have) != len(want):
            checks.append(_check("slides-count", "red", want=len(want), have=len(have), variant=variant))
        elif have != want:
            checks.append(_check("slides-order", "red", variant=variant))
    if not spec.get("format") == "single":
        order = _captions_order(kit, spec)
        if order:
            checks.append(_check("slides-order", "red", variant="slide-captions.txt"))
    total = len(spec.get("slides") or [])                         # a cover video replaces the still cover: one posted item per slide
    if total > limits["carousel"]["maxItems"] and spec.get("format") != "single":
        checks.append(_check("too-many", "red", n=total, max=limits["carousel"]["maxItems"]))
    # sizes, formats, alpha, integrity, limits
    for row in present:
        full, rel = kit / row["path"], row["path"]
        if files[rel]["bytes"] == 0:
            checks.append(_check("file-broken", "red", file=rel))
            continue
        if row["kind"] == "mp4":
            continue
        data = full.read_bytes()
        info = png_info(data) if row["kind"] == "png" else jpeg_info(data)
        if info is None or not info["complete"]:
            checks.append(_check("file-broken", "red", file=rel))
            continue
        if (info["w"], info["h"]) != (row["w"], row["h"]):
            checks.append(_check("slide-size", "red", file=rel, w=info["w"], h=info["h"], ew=row["w"], eh=row["h"]))
        if info.get("alpha"):
            checks.append(_check("slide-alpha", "red", file=rel))
        if row["kind"] in ("jpeg", "png") and files[rel]["bytes"] > image_limit:          # the platform's one published image limit applies to both
            checks.append(_check("file-big", "red", file=rel, mb="%.1f" % (files[rel]["bytes"] / 1_000_000)))
    # the cover video, judged by the existing gate
    if video:
        gate = video_gate or run_video_gate
        for variant in variants:
            rel = "%s/01-cover.mp4" % variant
            if rel not in files:
                checks.append(_check("video-missing", "red", variant=variant))
                continue
            if files[rel]["bytes"] == 0 or (kit / rel).read_bytes()[4:8] != b"ftyp":
                checks.append(_check("video-bad", "red", why="damaged", file=rel))
                continue
            cached = (video_cache or {}).get(rel)
            if cached and cached.get("sha256") == files[rel]["sha256"]:
                checks.append(cached)
                continue
            poster = kit / ("%s/01-cover.%s" % (variant, "png" if variant == "3x4" else "jpg"))
            verdict = gate(kit / rel, poster, spec_file, "%dx%d" % _canvas(variant))
            entry = {"id": "video", "file": rel, "sha256": files[rel]["sha256"], "gate": verdict.get("status")}
            if verdict["status"] == "error":
                entry.update(state="red", why=verdict.get("reason", "damaged"), unchecked=verdict.get("reason") == "unchecked")
            elif verdict["status"] == "block":
                blocking = [r["rule"] for r in verdict["rules"] if r["sev"] == "BLOCK"]
                entry.update(state="red", why=blocking[0] if blocking else "other", rules=blocking)
            elif not verdict.get("tools", True):
                entry.update(state="red", why="unchecked", unchecked=True)        # the pixel checks never ran: not a pass
            else:
                entry.update(state="ok", rules=[r["rule"] for r in verdict["rules"]])
            checks.append(entry)
    # caption and hashtags
    caption_file = kit / "caption.txt"
    if "caption.txt" not in files or not caption_file.read_text(encoding="utf-8").strip():
        checks.append(_check("caption-missing", "red"))
    else:
        body = caption_file.read_text(encoding="utf-8")
        chars = count_chars(body.rstrip("\n"))
        tags = re.findall(r"(?<!\S)#(?=\S*[^\W\d])\S+", body)            # a hashtag has a letter in it: «#1» is a number
        if chars > caption_limit:
            checks.append(_check("caption-long", "red", chars=chars, max=caption_limit))
        if len(tags) > tag_limit:
            checks.append(_check("hashtags-many", "red", n=len(tags), max=tag_limit))
        from . import qa
        if folded(body) != folded(qa.assemble_caption(spec)):
            checks.append(_check("caption-differs", "red"))
    # the export's own report, the other files, and files nobody wrote
    report = kit / "qa-report.json"
    if "qa-report.json" not in files:
        checks.append(_check("file-broken", "red", file="qa-report.json"))
    else:
        try:
            if read_json(report).get("status") == "block":
                checks.append(_check("qa-block", "red"))
        except (ValueError, OSError):
            checks.append(_check("file-broken", "red", file="qa-report.json"))
    for fmt, rel in (("pdf", "carousel.pdf"), ("zip", "%s-kit.zip" % spec.get("id"))):
        if fmt in formats:
            full = kit / rel
            ok = full.is_file() and full.stat().st_size > 0 and (full.read_bytes()[:4] == b"%PDF" if fmt == "pdf" else zipfile.is_zipfile(full))
            if not ok:
                checks.append(_check("file-broken", "red", file=rel))
    if written is not None:
        known = set(written) | set(w["path"] for w in wanted) | {"alt-text-post.txt"}
        for rel in on_disk:
            if rel not in known:
                checks.append(_check("foreign-file", "red", file=rel))
    reds = {c["id"] for c in checks if c["state"] == "red"}
    ran = {"slides-count": {"slides": len(spec.get("slides") or [])}, "slides-order": {}, "slide-size": {}, "slide-alpha": {}, "file-broken": {}, "file-big": {"limit": image_limit},
           "caption-long": {"max": caption_limit}, "hashtags-many": {"max": tag_limit}, "caption-differs": {}, "qa-block": {}, "foreign-file": {}}
    for family, params in ran.items():                          # what was checked and passed is listed too, not only what failed
        if family not in reds and not (family == "foreign-file" and written is None):
            checks.append(_check(family, "ok", **params))
    checks.append(alt_check(post_dir, spec, fps))
    return checks, files


def _captions_order(kit: Path, spec: dict):
    """True when the exported per-slide captions are not the spec's, in the spec's order (the files carry no other trace of the order)."""
    pack = (spec.get("captionPack") or {}).get("perSlide") or []
    file = kit / "slide-captions.txt"
    if not pack:
        return False
    if not file.is_file():
        return True
    seen = []
    for line in file.read_text(encoding="utf-8").splitlines():
        m = re.match("^" + chr(92) + "s*([0-9٠-٩]+)" + chr(92) + "s*[:：]" + chr(92) + "s*(.*)$", line)
        if m:
            seen.append((int(text.convert_digits(m.group(1), "western")), folded(m.group(2))))
    if [n for n, _ in seen] != sorted(n for n, _ in seen):
        return True
    return any(n < 1 or n > len(pack) or t != folded(pack[n - 1]) for n, t in seen)


def verdict_of(checks: list) -> str:
    if any(c["state"] == "red" for c in checks):
        return "red"
    return "pending" if any(c["state"] == "pending" for c in checks) else "green"


def file_label(path: str, dialect: str, spec=None) -> str:
    """A file as the creator knows it: «الغلاف» and «السلايد 3», not ``3x4/03.png``. Other files keep their own name."""
    name = path.rsplit("/", 1)[-1]
    stem = name.rsplit(".", 1)[0]
    if name.endswith(".mp4"):
        return say("labels", "fileVideo", dialect)
    if stem == "01-cover":
        return say("labels", "fileCover", dialect)
    if stem.isdigit():
        return say("labels", "fileSlide", dialect, n=_num(int(stem), spec))
    return say("labels", "filePost", dialect) if stem == "post" else path


def explain(check: dict, dialect: str, spec=None) -> str:
    """One check as a plain sentence for the creator (no rule id, no file code)."""
    cid, params = check["id"], dict(check.get("params") or {})
    if check["id"] == "video":
        why = check.get("why", "other")
        if why == "unchecked":
            return say("checks", "video-unchecked", dialect)
        key = why if why in _strings()["videoWhy"] else ("damaged" if why == "damaged" else "other")
        return say("checks", "video-bad", dialect, why=say("videoWhy", key, dialect))
    if cid == "video-bad":
        return say("checks", "video-bad", dialect, why=say("videoWhy", "damaged", dialect))
    if cid in ("slides-count", "too-many"):
        return say("checks", cid, dialect, **{k: _num(v, spec) for k, v in params.items() if k in ("want", "have", "n", "max")})
    if cid == "slide-size":
        return say("checks", cid, dialect, file=file_label(params["file"], dialect, spec), w=_num(params["w"], spec), h=_num(params["h"], spec), ew=_num(params["ew"], spec), eh=_num(params["eh"], spec))
    if cid in ("caption-long", "hashtags-many"):
        return say("checks", cid, dialect, **{k: _num(v, spec) for k, v in params.items()})
    if cid == "file-big":
        return say("checks", cid, dialect, file=file_label(params["file"], dialect, spec), mb=_num(params["mb"], spec))
    if cid in ("file-broken", "slide-alpha", "foreign-file", "changed-file"):
        return say("checks", cid, dialect, file=file_label(params["file"], dialect, spec))
    if cid in _strings()["checks"]:
        return say("checks", cid, dialect)
    return cid


def verdict_line(manifest: dict, dialect: str, spec=None, state=None) -> str:
    """The one short line the creator reads about the kit; the details stay in the manifest."""
    if state == "stale" or manifest.get("status") == "stale":
        return say("verdict", "stale", dialect)
    verdict = manifest.get("verdict")
    if verdict == "green":
        files = manifest.get("summary", {})
        return say("verdict", "green", dialect, n=_num(files.get("files", 0), spec), size="%s %s" % (_mb(files.get("bytes", 0), spec, dialect), say("units", "mb", dialect)),
                   chars=_num(files.get("captionChars", 0), spec))
    if verdict == "pending":
        return say("verdict", "pending", dialect)
    reasons = [explain(c, dialect, spec) for c in manifest.get("checks", []) if c.get("state") == "red"]
    if not reasons:
        reasons = [explain(_check("qa-block", "red"), dialect, spec)]
    why = reasons[0] if len(reasons) == 1 else say("verdict", "redMore", dialect, first=reasons[0], k=_num(len(reasons) - 1, spec))
    return say("verdict", "red", dialect, why=why)


# ------------------------------------------------------------------------------------------------ manifest, archive and the kit lifecycle

def load_manifest(post_dir):
    file = post_paths(post_dir)["kit"] / MANIFEST
    if not file.is_file():
        return None
    try:
        return read_json(file)
    except (ValueError, OSError):
        return None


def save_manifest(kit: Path, manifest: dict) -> None:
    paths.write_json(kit / MANIFEST, manifest)


def _summary(spec, files, checks, kit, video) -> dict:
    caption = (kit / "caption.txt")
    chars = count_chars(caption.read_text(encoding="utf-8").rstrip("\n")) if caption.is_file() else 0
    shipped = [p for p in files if p.startswith("3x4/") and not (video and p.endswith(("01-cover.png",)))]
    return {"files": len(shipped), "bytes": sum(files[p]["bytes"] for p in shipped), "captionChars": chars}


def archive_current(post_dir, spec_rev=None) -> Path | None:
    """Moves the current kit (and its publish/ folder, which shares its life) into ``kit-archive/``. Returns the archive folder."""
    pp = post_paths(post_dir)
    if not pp["kit"].exists():
        return None
    manifest = load_manifest(post_dir) or {}
    fps = manifest.get("fingerprints") or {}
    name = "r%s-d%s-s%s" % (manifest.get("revision", spec_rev or 0), (fps.get("design") or "unknown")[:8], (fps.get("script") or "unknown")[:8])
    target, n = pp["archive"] / name, 1
    while target.exists():
        n += 1
        target = pp["archive"] / ("%s-%d" % (name, n))
    target.mkdir(parents=True)
    if manifest:
        manifest.update(status="archived", archivedAt=now_iso())
        save_manifest(pp["kit"], manifest)
    shutil.move(str(pp["kit"]), str(target / KIT))
    if pp["publish"].exists():
        shutil.move(str(pp["publish"]), str(target / PUBLISH))
    return target


def seal(post_dir, spec: dict, brand, staging, written, *, variants=("3x4", "4x5"), video=False, formats=DEFAULT_FORMATS, spec_file=None,
         video_gate=None, now=None, fps=None) -> dict:
    """Checks the freshly exported folder, writes its manifest, archives the previous kit and puts this one in its place.
    The kit takes its place even when it is red: the older one is in the archive and a red kit is never handed over."""
    pp, staging = post_paths(post_dir), Path(staging)
    fps = fps or fingerprints(spec, brand, post_dir)
    previous = prior_alt(post_dir, spec)
    if previous and "pictures" not in previous:
        # Upgrade an existing final record only with a manifest from the very same revision.
        old = load_manifest(post_dir)
        if old and old.get("fingerprints") == {k: previous.get(k + "Fingerprint") for k in ("script", "design")}:
            previous["pictures"] = picture_keys({"slides": previous["slides"], "format": spec.get("format")}, old)
    checks, files = run_checks(staging, spec, variants=list(variants), video=video, formats=list(formats), written=written, post_dir=post_dir,
                               fps=fps, spec_file=spec_file, video_gate=video_gate)
    legacy = archive_legacy(post_dir)
    manifest = {"manifestVersion": MANIFEST_VERSION, "status": "current", "specId": spec.get("id"), "revision": spec.get("rev"),
                "fingerprints": {"script": fps["script"], "design": fps["design"]}, "brandKey": fps["brandKey"],
                "variants": list(variants), "video": bool(video), "formats": list(formats), "exportedAt": now or now_iso(),
                "verdict": verdict_of(checks), "checks": checks, "summary": _summary(spec, files, checks, staging, video),
                "files": files, "legacyArchived": legacy}
    kept, _, needed = review_alt(spec, manifest, previous)
    carried = bool(previous) and not needed and valid_description(previous.get("whole"))
    if carried:
        previous.update(scriptFingerprint=fps["script"], designFingerprint=fps["design"], words=slide_words(spec),
                        slides=[{"id": s["id"], "alt": kept[s["id"]]} for s in spec["slides"]])
        apply_final_alt(staging, spec, previous)
        refresh_files(staging, manifest, ("alt-text.txt", "alt-text-post.txt", "%s-kit.zip" % spec.get("id")))
    if previous:
        checks[:] = [c for c in checks if not c["id"].startswith("alt")]
        checks.append(_check("alt", "ok") if carried else _check("alt-stale", "pending"))
        manifest.update(verdict=verdict_of(checks), summary=_summary(spec, files, checks, staging, video))
    save_manifest(staging, manifest)
    archive_current(post_dir, spec.get("rev"))
    pp["archive"].mkdir(parents=True, exist_ok=True)
    os.replace(str(staging), str(pp["kit"]))
    if previous and "pictures" in previous:
        paths.write_json(pp["alt"], previous)
    return manifest


def archive_legacy(post_dir) -> list[str]:
    """Folders an older tool left beside the kit (``kit.1``, ``kit.2``, ``kit-old`` …) move into the archive, never deleted."""
    pp, moved = post_paths(post_dir), []
    for folder in sorted(pp["post"].iterdir()):
        if folder.is_dir() and folder.name != ARCHIVE and (re.fullmatch("kit" + chr(92) + ".[0-9]+", folder.name) or folder.name.startswith("kit-")):
            pp["archive"].mkdir(parents=True, exist_ok=True)
            target, n = pp["archive"] / ("legacy-" + folder.name), 1
            while target.exists():
                n += 1
                target = pp["archive"] / ("legacy-%s-%d" % (folder.name, n))
            shutil.move(str(folder), str(target))
            moved.append(folder.name)
    return moved


def alt_lines(record: dict) -> list[str]:
    return [s["alt"] for s in record["slides"]]


def apply_final_alt(kit: Path, spec: dict, record: dict) -> None:
    """The kit's own ``alt-text.txt`` (one description per line, in slide order, nothing to delete before pasting) and ``alt-text-post.txt`` carry the
    final alt text, and the ZIP is rebuilt with the same two entries, so a creator who opens the kit never meets the caption pack's draft."""
    (kit / "alt-text.txt").write_text("\n".join(alt_lines(record)) + "\n", encoding="utf-8", newline="\n")
    (kit / "alt-text-post.txt").write_text(record["whole"] + "\n", encoding="utf-8", newline="\n")
    archive = kit / ("%s-kit.zip" % spec.get("id"))
    if archive.is_file() and zipfile.is_zipfile(archive):
        replaced = {"carousel-kit/alt-text.txt": (kit / "alt-text.txt").read_bytes(), "carousel-kit/alt-text-post.txt": (kit / "alt-text-post.txt").read_bytes()}
        temp = archive.with_suffix(".tmp")
        with zipfile.ZipFile(archive) as old, zipfile.ZipFile(temp, "w") as new:
            for info in old.infolist():
                new.writestr(info, replaced.pop(info.filename, None) or old.read(info.filename))
            for name, body in replaced.items():
                new.writestr(zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), body, compress_type=zipfile.ZIP_DEFLATED)
        os.replace(str(temp), str(archive))


def refresh_files(kit: Path, manifest: dict, names) -> None:
    for rel in names:
        full = kit / rel
        if full.is_file():
            manifest["files"][rel] = {"bytes": full.stat().st_size, "sha256": sha256_file(full)}


def kit_state(post_dir, spec: dict, brand, *, now=None) -> dict:
    """``missing`` | ``stale`` | ``red`` | ``pending`` | ``current``, with the reasons. Marks the manifest stale when the post moved on."""
    pp = post_paths(post_dir)
    manifest = load_manifest(post_dir)
    if manifest is None or manifest.get("status") == "archived":
        return {"state": "missing", "manifest": None, "reasons": []}
    fps = fingerprints(spec, brand, post_dir)
    bound = manifest.get("fingerprints") or {}
    changed = [k for k in ("script", "design") if fps[k] != bound.get(k)]
    if changed or manifest.get("status") == "stale":
        if manifest.get("status") != "stale":
            manifest.update(status="stale", staleAt=now or now_iso(), staleBecause=changed)
            save_manifest(pp["kit"], manifest)
        return {"state": "stale", "manifest": manifest, "reasons": [], "changed": manifest.get("staleBecause", changed)}
    reasons = []
    known = manifest.get("files") or {}
    for rel, info in known.items():
        full = _inside(pp["kit"], rel)
        if full is None or not full.is_file() or full.stat().st_size != info["bytes"] or sha256_file(full) != info["sha256"]:
            reasons.append(_check("changed-file", "red", file=rel))
    on_disk = {p.relative_to(pp["kit"]).as_posix() for p in pp["kit"].rglob("*") if p.is_file() and p.name != MANIFEST}
    reasons += [_check("foreign-file", "red", file=rel) for rel in sorted(on_disk - set(known))]
    checks = [c for c in manifest.get("checks", []) if not c["id"].startswith("alt")] + [alt_check(post_dir, spec, fps)]
    live = checks + reasons
    verdict = verdict_of(live)
    if verdict != manifest.get("verdict") and not reasons:
        manifest.update(verdict=verdict, checks=checks)
        save_manifest(pp["kit"], manifest)
    state = {"red": "red", "pending": "pending", "green": "current"}[verdict]
    return {"state": state, "manifest": {**manifest, "verdict": verdict, "checks": live}, "reasons": [c for c in live if c["state"] != "ok"], "changed": []}


# ------------------------------------------------------------------------------------------------ the final alt text

def alt_brief(post_dir, spec: dict, brand) -> dict:
    """What the role that writes alt text needs: the exported slides in order and the words the post carries (the draft alt included)."""
    pp = post_paths(post_dir)
    manifest = load_manifest(post_dir)
    if not isinstance(manifest, dict) or manifest.get("status") != "current":
        raise CSError("E_CONFLICT", "export the kit first: the alt text is written from the slides as exported")
    locale = spec.get("locale", {})
    if not isinstance(locale, dict):
        raise CSError("E_SCHEMA", "spec.locale must be an object with the post's dialect")
    pack = spec.get("captionPack", {})
    if not isinstance(pack, dict):
        raise CSError("E_SCHEMA", "captionPack must be an object containing the draft alt text")
    drafts = pack.get("alt", [])
    if not isinstance(drafts, list) or any(not isinstance(entry, str) for entry in drafts):
        raise CSError("E_SCHEMA", "captionPack.alt must be a list of descriptions in slide order")
    source_slides = spec.get("slides")
    if not isinstance(source_slides, list):
        raise CSError("E_SCHEMA", "the spec needs a list of slides for the alt brief")
    for i, slide in enumerate(source_slides):
        if not isinstance(slide, dict) or not isinstance(slide.get("id"), str):
            raise CSError("E_SCHEMA", "slide %d must be an object with an id" % (i + 1))
    from . import qa
    slides = []
    record = prior_alt(post_dir, spec)
    kept, prior, needed = review_alt(spec, manifest, record)
    for i, slide in enumerate(source_slides):
        stem = "post" if spec.get("format") == "single" else ("01-cover" if i == 0 else "%02d" % (i + 1))
        image = "3x4/%s.png" % stem
        try:
            words = [s for s in qa.slide_strings(slide, True, True) if s]
        except (TypeError, AttributeError, ValueError) as exc:
            raise CSError("E_SCHEMA", "cannot read the words on slide %d; check its text fields in spec.json" % (i + 1)) from exc
        slides.append({"id": slide.get("id"), "type": slide.get("type"), "image": str(pp["kit"] / image),
                       "finalAlt": kept.get(slide.get("id")), "previousAlt": prior.get(slide.get("id")),
                       "words": words, "draftAlt": drafts[i] if i < len(drafts) else None})
    references = paths.skill_root() / "references"
    rules = "alt-text.md" if (references / "alt-text.md").is_file() else "publish-flow.md"
    return {"specId": spec.get("id"), "dialect": locale.get("dialect"), "coverVideo": bool(manifest.get("video")), "slides": slides,
            "needsAlt": needed, "previousWhole": record.get("whole"), "wholePostDraft": None, "rules": str(references / rules),
            "guidance": "Open each changed image. Use the post language, quote the slide's words in reading order and describe what the visual shows. "
                        "Aim for 300 characters each (hard limit 1000), plus one description of the whole post. After an edit the earlier `whole` stays unless you send a new one."}


def update_alt(post_dir, spec, brand, data, confirm=()):
    """Merge only reviewed slide ids with descriptions verified against the current pictures."""
    if not isinstance(data, dict) or not isinstance(data.get("slides"), dict):
        if confirm:
            raise CSError("E_SCHEMA", "use --confirm with slide ids, not a complete list")
        return record_alt(post_dir, spec, brand, data)
    state = kit_state(post_dir, spec, brand)
    if state["state"] not in ("pending", "current"):
        raise CSError("E_CONFLICT", "export a valid kit before updating descriptions")
    record = prior_alt(post_dir, spec)
    kept, old, needed = review_alt(spec, state["manifest"], record)
    edits = data["slides"]
    ids = [s["id"] for s in spec["slides"]]
    words, said = slide_words(spec), record.get("words")   # a record from 2.0 keeps only the fingerprint of the whole script
    for sid in confirm:
        if sid not in needed or sid not in old or sid in edits:
            raise CSError("E_SCHEMA", "no pending previous description to confirm for " + sid)
        if said.get(sid) != words[sid] if said else record.get("scriptFingerprint") != state["manifest"]["fingerprints"]["script"]:
            raise CSError("E_SCHEMA", "the words on %s changed after its description was written: open the picture and write the new one with --file" % sid)
        kept[sid] = old[sid]
    if not set(edits).issubset(ids):
        raise CSError("E_SCHEMA", "unknown slide id in descriptions")
    kept.update(edits)
    missing = [sid for sid in ids if not kept.get(sid)]
    if missing:
        raise CSError("E_SCHEMA", "descriptions are still needed for %s: write them in the same file, or --confirm the ones whose earlier text still fits" % ", ".join(missing))
    return record_alt(post_dir, spec, brand, {"slides": [kept.get(sid) for sid in ids],
                                              "whole": data.get("whole", record.get("whole"))})


def record_alt(post_dir, spec: dict, brand, data: dict, *, now=None) -> dict:
    """Stores the alt text written from the final render, bound to the script and design fingerprints. Never touches the spec."""
    n = len(spec.get("slides") or [])
    if not isinstance(data, dict):
        raise CSError("E_SCHEMA", "the alt text file must be an object, for example " + ALT_INPUT_EXAMPLE)
    items, whole = data.get("slides"), data.get("whole")
    if not isinstance(items, list) or len(items) != n:
        raise CSError("E_SCHEMA", "alt text needs exactly one entry per slide (%d), in order. Example: %s" % (n, ALT_INPUT_EXAMPLE))
    if not isinstance(whole, str) or not whole.strip() or any(not isinstance(item, str) or not item.strip() for item in items):
        raise CSError("E_SCHEMA", "give each slide and the whole post a nonempty text description. Example: " + ALT_INPUT_EXAMPLE)
    cap = platform()["platform"]["altText"]["maxCharsApi"]
    cleaned = [" ".join(x.split()) for x in items]
    whole = " ".join(whole.split())
    if any(count_chars(x) > cap for x in cleaned + [whole]):
        raise CSError("E_SCHEMA", "an alt text is over the %d character limit" % cap)
    fps = fingerprints(spec, brand, post_dir)
    ids = [s.get("id") for s in spec.get("slides") or []]
    record = {"altVersion": 1, "specId": spec.get("id"), "scriptFingerprint": fps["script"], "designFingerprint": fps["design"],
              "at": now or now_iso(), "slides": [{"id": i, "alt": a} for i, a in zip(ids, cleaned)], "whole": whole, "words": slide_words(spec)}
    manifest = load_manifest(post_dir)
    if manifest and manifest.get("fingerprints") == {"script": fps["script"], "design": fps["design"]}:
        record["pictures"] = picture_keys(spec, manifest)
    paths.write_json(post_paths(post_dir)["alt"], record)
    if manifest and manifest.get("status") == "current" and (manifest.get("fingerprints") or {}) == {"script": fps["script"], "design": fps["design"]}:
        kit = post_paths(post_dir)["kit"]
        apply_final_alt(kit, spec, record)
        refresh_files(kit, manifest, ("alt-text.txt", "alt-text-post.txt", "%s-kit.zip" % spec.get("id")))
        save_manifest(kit, manifest)
    return record


def load_alt(post_dir):
    return read_json(post_paths(post_dir)["alt"])


# ------------------------------------------------------------------------------------------------ the claims and approvals the card depends on

def approval_problems(spec: dict, brand, post_dir) -> list[str]:
    marks, media, out = spec.get("approvals") or {}, approval.media_digests(spec, post_dir), []
    for kind in ("script", "design"):
        mark = marks.get(kind)
        if not mark or not mark.get("at"):
            out.append("approval-%s-missing" % kind)
        elif not approval.matches(spec, kind, mark, brand, media if kind == "design" else None):
            out.append("approval-%s-stale" % kind)
    return out


def blocking_claims(spec: dict, brand) -> list[dict]:
    from . import qa
    return [r for r in qa.run_text_gates(spec, brand, history=[]) if str(r.get("rule", "")).startswith("SRC1.") and r.get("sev") == "BLOCK" and not r.get("overridden")]


# ------------------------------------------------------------------------------------------------ the handoff

def _kind_of(path: str) -> str:
    return "video" if path.endswith(".mp4") else "image"


def _schedule(at, tz, now):
    if not at or not tz:
        raise CSError("E_USAGE", "a scheduled post needs the time and its time zone, for example --at 2026-12-06T20:30:00+02:00 --timezone Africa/Cairo")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_+\-]*(/[A-Za-z0-9_+\-]+){0,2}", tz):
        raise CSError("E_USAGE", "the time zone is a region name such as Africa/Cairo")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?([+-]\d{2}:\d{2}|Z)", at):
        raise CSError("E_USAGE", "the time is written 2026-12-06T20:30:00+02:00 (date, time and the offset from UTC)")
    try:
        moment = datetime.fromisoformat(at.replace("Z", "+00:00"))
    except ValueError:
        raise CSError("E_USAGE", "that date and time do not exist")
    if now and moment <= datetime.fromisoformat(now.replace("Z", "+00:00")):
        raise CSError("E_USAGE", "the scheduled time has already passed")
    return {"mode": "scheduled", "at": at, "timezone": tz}


def build_handoff(post_dir, spec: dict, brand, *, now=None, first_comment=None, schedule_at=None, timezone_name=None, platforms=None) -> dict:
    """The ``publish/`` folder and ``handoff.json``. The kit must be current and green; everything is copied from it and hashed."""
    pp = post_paths(post_dir)
    state = kit_state(post_dir, spec, brand, now=now)
    if state["state"] != "current":
        raise CSError("E_CONFLICT", "the kit is %s: it must be current and sound before the publish files are prepared" % state["state"])
    manifest = state["manifest"]
    previous = None
    if (pp["publish"] / HANDOFF).is_file():
        try:
            previous = read_json(pp["publish"] / HANDOFF)
        except (ValueError, OSError):
            previous = None
    if first_comment and routes.looks_secret(first_comment, words=False):
        raise CSError("E_USAGE", "the first comment looks like a key or a token. The plugin never carries a secret: keep it in the tool's own settings")
    chosen = route_for_handoff(brand)
    browser = (chosen or {}).get("kind") == "browser"
    destinations = platforms or (["instagram"] if browser else (chosen or {}).get("platforms")) or ["instagram"]
    if browser and (len(destinations) != 1 or destinations[0] not in ("instagram", "tiktok")):
        raise CSError("E_USAGE", "a browser card is for one post: name Instagram or TikTok")
    alt = load_alt(post_dir)
    # In photo mode send the checked poster in place of the video, including on the card and in live comparisons.
    video = bool(manifest.get("video")) and not (browser and destinations[0] == "tiktok")
    caption = (pp["kit"] / "caption.txt").read_text(encoding="utf-8").rstrip("\n")
    if pp["publish"].exists():
        shutil.rmtree(pp["publish"])
    pp["publish"].mkdir(parents=True)
    variants = manifest["variants"]
    expected = expected_names(spec, variants, video)
    posted = [e for e in expected if not (video and e["kind"] != "mp4" and e["slide"] == 0)]
    alt_by_slide = [s["alt"] for s in alt["slides"]]
    lists = {}
    for variant in variants:
        rows = []
        for e in [x for x in posted if x["variant"] == variant]:
            src = pp["kit"] / e["path"]
            dst = pp["publish"] / e["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            rows.append({"order": len(rows) + 1, "path": e["path"], "kind": _kind_of(e["path"]),
                         "mime": {"png": "image/png", "jpeg": "image/jpeg", "mp4": "video/mp4"}[e["kind"]], "bytes": dst.stat().st_size,
                         "sha256": sha256_file(dst), "width": e["w"], "height": e["h"], "alt": alt_by_slide[e["slide"]]})
        lists[variant] = rows
    primary = "3x4" if "3x4" in lists else variants[0]
    pack = spec.get("captionPack") or {}
    keyword = ((pack.get("asset") or {}).get("keyword")) if any((s.get("cta") or {}).get("kind") == "keyword-dm" for s in spec.get("slides") or []) else None
    carried = (previous or {}).get("schedule") if previous and (previous.get("kit") or {}).get("designFingerprint") == manifest["fingerprints"]["design"] else None
    schedule = _schedule(schedule_at, timezone_name, now) if schedule_at else (carried or {"mode": "now"})
    comment = first_comment if first_comment is not None else ((previous or {}).get("firstComment") or {}).get("text")
    derived = derived_content(spec, brand, alt, caption, chosen)
    handoff = {
        "handoffVersion": HANDOFF_VERSION,
        "post": {"id": spec.get("id"), "format": spec.get("format") or "carousel", "dialect": (spec.get("locale") or {}).get("dialect"), "revision": spec.get("rev")},
        "kit": {"revision": manifest["revision"], "scriptFingerprint": manifest["fingerprints"]["script"], "designFingerprint": manifest["fingerprints"]["design"],
                "exportedAt": manifest["exportedAt"], "verdict": "green"},
        "platforms": [{"name": p, "kind": "single" if spec.get("format") == "single" else "carousel"} for p in destinations],
        "primaryVariant": primary,
        "files": lists[primary],
        "alternates": {v: rows for v, rows in lists.items() if v != primary},
        "caption": derived["caption"],
        "hashtags": derived["hashtags"],
        "firstComment": {"text": comment} if comment else None,
        "commentKeyword": derived["commentKeyword"],
        "altText": derived["altText"],
        "aiLabel": derived["aiLabel"],
        "schedule": schedule,
        "route": derived["route"],
        "account": derived["account"],
        "claimsSetAside": derived["claimsSetAside"],
        "rules": {"publishOnlyOnTheCreatorsYes": True, "neverSendASecret": True, "neverChooseThePlatformOrAccount": True},
        "builtAt": now or now_iso(),
    }
    (pp["publish"] / "caption.txt").write_text(caption + "\n", encoding="utf-8", newline="\n")
    (pp["publish"] / "alt-text.txt").write_text("\n".join(r["alt"] for r in lists[primary]) + "\n", encoding="utf-8", newline="\n")
    (pp["publish"] / "alt-text-post.txt").write_text(alt["whole"] + "\n", encoding="utf-8", newline="\n")
    handoff["texts"] = {name: sha256_file(pp["publish"] / name) for name in TEXT_FILES}
    paths.write_json(pp["publish"] / HANDOFF, handoff)
    return handoff


TEXT_FILES = ("caption.txt", "alt-text.txt", "alt-text-post.txt")


def route_for_handoff(brand):
    """The saved route, filtered on every read: a value an older tool put there that looks like a secret never reaches the card or the handoff."""
    saved = routes.read(brand, checked=True)
    if not saved:
        return None
    return {k: saved[k] for k in routes.KEYS if k in saved and k != "savedAt"}


def needs_ai_label(spec: dict) -> bool:
    """Instagram asks for its AI label on a picture that could pass for a real photo. A flat drawing (an SVG that Claude wrote, draw.py) cannot.
    Twin of specUsesAi in src/export/text.js."""
    return any(a.get("aiGenerated") is True and a.get("kind") != "svg" for a in spec.get("assets") or [])


def derived_content(spec: dict, brand, alt: dict, caption: str, route) -> dict:
    """Everything the card shows that comes from somewhere else (the post, the brand, the final alt text). The handoff stores it; the card
    compares it with its source again when it is shown."""
    pack = spec.get("captionPack") or {}
    keyword = ((pack.get("asset") or {}).get("keyword")) if any((s.get("cta") or {}).get("kind") == "keyword-dm" for s in spec.get("slides") or []) else None
    handle = ((brand or {}).get("handle") or "").strip().lstrip("@")
    return {"caption": {"text": caption, "chars": count_chars(caption), "firstLine": pack.get("firstLine") or ""},
            "hashtags": list(pack.get("hashtags") or []), "commentKeyword": keyword or None,
            "altText": {"whole": alt["whole"], "perFile": alt_lines(alt)},
            "aiLabel": needs_ai_label(spec), "route": route,
            "account": {"handle": handle} if handle else {},
            "claimsSetAside": [{"where": c.get("where"), "text": c.get("text"), "reason": c.get("reason")} for c in spec.get("claims") or []
                               if isinstance(c, dict) and c.get("review") == "dismissed" and c.get("decidedBy") == "team"]}


def recheck_kit(post_dir, spec: dict, brand, manifest: dict) -> list:
    """The content checks again, on the files as they are now (the decoded video result is reused while the MP4's bytes are the same)."""
    pp = post_paths(post_dir)
    cache = {c["file"]: c for c in manifest.get("checks", []) if c.get("id") == "video"}
    checks, _ = run_checks(pp["kit"], spec, variants=manifest["variants"], video=bool(manifest.get("video")), formats=manifest.get("formats") or [],
                           written=list(manifest.get("files") or {}), post_dir=post_dir, fps=fingerprints(spec, brand, post_dir), video_cache=cache)
    return [c for c in checks if c["state"] == "red"]


def load_handoff(post_dir):
    file = post_paths(post_dir)["publish"] / HANDOFF
    if not file.is_file():
        return None
    try:
        return read_json(file)
    except (ValueError, OSError):
        return None


def _inside(base: Path, rel: str):
    """``base/rel`` when it stays inside ``base``, else None: a path read from a file on disk is never trusted to leave the post's folder."""
    try:
        full = (base / rel).resolve()
        return full if full.is_relative_to(base.resolve()) else None
    except (OSError, ValueError):
        return None


def handoff_problem(post_dir, handoff, manifest) -> tuple[str, dict] | None:
    """None when the publish files are exactly what the current kit holds, else ``(refusal code, params)``."""
    from . import schema
    if handoff is None:
        return "handoff-missing", {}
    if schema.validate_named("handoff", handoff):
        return "handoff-changed", {"file": "handoff.json"}
    if handoff.get("kit", {}).get("scriptFingerprint") != manifest["fingerprints"]["script"] or handoff["kit"].get("designFingerprint") != manifest["fingerprints"]["design"] \
            or handoff["kit"].get("exportedAt") != manifest.get("exportedAt"):
        return "handoff-old", {}
    pp = post_paths(post_dir)
    for rows in [handoff.get("files") or []] + list((handoff.get("alternates") or {}).values()):
        for row in rows:
            full, kit_info = _inside(pp["publish"], row["path"]), (manifest.get("files") or {}).get(row["path"])
            if full is None or not full.is_file() or sha256_file(full) != row["sha256"] or not kit_info or kit_info["sha256"] != row["sha256"]:
                return "handoff-changed", {"file": row["path"]}
    for name, digest in (handoff.get("texts") or {}).items():
        full = _inside(pp["publish"], name)
        if full is None or not full.is_file() or sha256_file(full) != digest:
            return "handoff-changed", {"file": name}
    if set(handoff.get("texts") or {}) != set(TEXT_FILES):
        return "handoff-changed", {"file": "handoff.json"}
    return None


def handoff_differs(post_dir, spec: dict, brand, handoff: dict) -> str | None:
    """The name of the first thing the handoff shows that no longer matches its source (the brand's route and handle, the final alt text, the post's
    caption), or None."""
    try:
        route = route_for_handoff(brand)
    except CSError:
        return "route"
    try:
        alt = load_alt(post_dir)
        caption = (post_paths(post_dir)["kit"] / "caption.txt").read_text(encoding="utf-8").rstrip("\n")
        now = derived_content(spec, brand, alt, caption, route)
    except (CSError, OSError, ValueError, KeyError):
        return "alt text"
    labels = {"route": "route", "account": "account", "altText": "alt text", "caption": "caption", "hashtags": "hashtags", "commentKeyword": "comment keyword",
              "aiLabel": "AI label", "claimsSetAside": "claims"}
    for key, label in labels.items():
        if handoff.get(key) != now[key] and not (key == "account" and handoff.get(key) is None and not now[key]):
            return label
    return None


def route_line(route, dialect):
    if not route:
        return say("labels", "routeManual", dialect)
    if route["kind"] == "manual":
        return say("labels", "routeManual", dialect)
    if route["kind"] == "browser":
        return say("labels", "routeBrowser", dialect, profile=route["profile"])
    if not route.get("tool"):
        return say("labels", "routeToolUnnamed", dialect)           # a 1.2.0 brand: the creator said "tool" and never named it
    if route.get("profile"):
        return say("labels", "routeTool", dialect, tool=route["tool"], profile=route["profile"])
    return say("labels", "routeToolNoProfile", dialect, tool=route["tool"])


# Card checks and formatting are shared by the issuer and the read-only delivery command.
CARD_CAPTION_SHOWN = 900          # characters of the caption the card shows before it says it is cut
CARD_ALT_SHOWN = 200
PLATFORM_NAMES = {"instagram": "Instagram", "facebook": "Facebook", "threads": "Threads", "tiktok": "TikTok", "youtube": "YouTube", "linkedin": "LinkedIn",
                  "x": "X", "pinterest": "Pinterest", "bluesky": "Bluesky"}


_UNREAD = object()


def refusals(post_dir, spec: dict, brand, dialect: str, now=None, *, for_approval=False, handoff=_UNREAD) -> list[dict]:
    """Every reason the card cannot be shown, each as ``{code, message, step}``: the message is for the creator, the step for the assistant."""
    out = []

    def add(code, step, **values):
        out.append({"code": code, "message": say("refusals", code, dialect, **values), "step": step})

    for code in approval_problems(spec, brand, post_dir):
        if for_approval and code in ("approval-script-missing", "approval-script-stale", "approval-design-missing", "approval-design-stale"):
            continue
        kind = code.split("-")[1]
        add(code, "spec_edit.py --spec <post>/spec.json --brand <brand> approve %s (after the creator says so in chat)" % kind)
    blocking = blocking_claims(spec, brand)
    if blocking:
        add("claim-blocking", "spec_edit.py claim list; source the figure, or the creator vouches for it with claim attest --creator --words", n=_num(len(blocking), spec))
    state = kit_state(post_dir, spec, brand, now=now)
    if state["state"] == "missing":
        add("kit-missing", "publish_kit.py export")
    elif state["state"] == "stale":
        add("kit-stale", "publish_kit.py export")
    elif state["state"] == "red":
        why = ("; " if dialect == "en" else "؛ ").join(explain(c, dialect, spec) for c in state["reasons"] if c["state"] == "red")
        add("kit-red", "fix what the manifest lists, then publish_kit.py export", why=why)
    elif state["state"] == "pending":
        add("kit-pending", "publish_kit.py alt-brief, write the alt text from the exported slides, then publish_kit.py alt")
    else:
        again = recheck_kit(post_dir, spec, brand, state["manifest"])          # the content checks again, not only the hashes
        if again:
            add("kit-red", "fix what the manifest lists, then publish_kit.py export", why=("; " if dialect == "en" else "؛ ").join(explain(c, dialect, spec) for c in again))
            return out
        if handoff is _UNREAD:
            handoff = load_handoff(post_dir)
        problem = handoff_problem(post_dir, handoff, state["manifest"])
        if problem:
            code, values = problem
            add(code, "publish_kit.py handoff", **values)
        else:
            what = handoff_differs(post_dir, spec, brand, handoff)
            if what:
                add("handoff-source", "publish_kit.py handoff", what=say("sources", what, dialect))
    return out


def render_card(handoff: dict, dialect: str, spec=None, *, for_approval=False) -> dict:
    """The card, built from the handoff and current claim decisions. One message, compact: the slide list and the per-file alt text are counts, rows with nothing
    to show are left out, the caption is shown in full unless it passes CARD_CAPTION_SHOWN characters, and then the cut is marked and the full
    count given. Nothing on it is an internal code: no revision number, no hash."""
    from . import claims, qa
    L = lambda key, **v: say("labels", key, dialect, **v)
    spec_like = {"locale": {"digits": _digits(spec)}}
    num = lambda v: _num(v, spec_like)
    arabic = dialect != "en"
    files, route = handoff["files"], handoff.get("route")
    video = bool(files) and files[0]["kind"] == "video"
    single = handoff["post"]["format"] == "single"
    unit = say("units", "mb", dialect)
    handle = ((handoff.get("account") or {}).get("handle") or "").strip()
    account = ("@" + handle) if handle else L("accountNone")
    staging = ""
    if route and route["kind"] == "tool" and route.get("staging") is not None:      # shown only when the creator set it
        staging = L("stagingYes" if route["staging"] else "stagingNo")
    names = ("، " if arabic else ", ").join(PLATFORM_NAMES.get(p["name"], p["name"]) for p in handoff.get("platforms") or [{"name": "instagram"}])
    platform_line = "%s%s %s" % (names, "،" if arabic else ",", L("kindSingle") if single else L("kindCarousel"))
    caption = handoff["caption"]
    body, tags = caption["text"], handoff.get("hashtags") or []
    lines_of = body.split("\n")
    if tags and lines_of and lines_of[-1].split() == list(tags):
        body = "\n".join(lines_of[:-1]).rstrip()                   # the hashtags have their own line below
    cut = not for_approval and count_chars(body) > CARD_CAPTION_SHOWN
    if cut:
        body = body[:CARD_CAPTION_SHOWN].rsplit(" ", 1)[0].rstrip() + "\n" + L("captionCut", shown=num(CARD_CAPTION_SHOWN), chars=num(caption["chars"]))
    total = sum(f["bytes"] for f in files)
    lines = [] if for_approval else [L("title"), ""]
    lines += [L("platformAccount", platform=platform_line, account=account),
              L("routeLine", route=route_line(route, dialect), staging=staging)]
    if single and not for_approval:
        lines.append(L("filesLineSingle", w=num(files[0]["width"]), h=num(files[0]["height"]), mb=_mb(total, spec_like, dialect), unit=unit))
    elif not for_approval:
        lines.append(L("filesLine", n=num(len(files)), first=L("firstVideo") if video else L("firstImage"), w=num(files[-1]["width"]), h=num(files[-1]["height"]),
                       mb=_mb(total, spec_like, dialect), unit=unit))
    lines += ["%s:" % L("caption", chars=num(caption["chars"])), body]
    if tags:
        lines.append("%s: %s" % (L("hashtags", n=num(len(tags))), " ".join(tags)))
    if handoff.get("firstComment"):
        lines.append("%s: «%s»" % (L("firstComment"), handoff["firstComment"]["text"]))
    if handoff.get("commentKeyword"):
        lines.append("%s: «%s»" % (L("commentKeyword"), handoff["commentKeyword"]))
    if for_approval:
        lines.append(L("altReady"))
    else:
        whole = handoff["altText"]["whole"]
        shown = whole if count_chars(whole) <= CARD_ALT_SHOWN else whole[:CARD_ALT_SHOWN].rsplit(" ", 1)[0].rstrip("،, ") + "…"
        lines.append("%s: %s" % (L("alt"), L("altValue", chars=num(count_chars(whole)), whole=shown)))
    schedule = handoff.get("schedule") or {"mode": "now"}
    if not for_approval or schedule["mode"] != "now":
        when = L("whenNow") if schedule["mode"] == "now" else L("whenAt", at=schedule["at"], tz=schedule["timezone"])
        lines.append(L("whenLine", when=when))
    aside = handoff.get("claimsSetAside") or []
    tail = []
    if aside:
        items = ("، " if arabic else ", ").join(("«%s»" if arabic else "\"%s\"") % a["text"] for a in aside[:3])
        tail.append(L("quietClaims", items=items))
    # A confirmation can come after the handoff was built. Show the claim from the current post, never the creator's private reply.
    rows = [c for c in (spec or {}).get("claims") or [] if isinstance(c, dict)]
    confirmed = [c for c in rows if qa.creator_attested(c)]
    if confirmed:
        fields = claims.present_texts(spec, lines=True)
        live = [c["text"] for c in confirmed if " ".join(c["text"].split()) in
                qa.live_attestations(rows, c["where"], fields.get(c["where"], ""))]
        if live:
            items = ("، " if arabic else ", ").join(("«%s»" if arabic else "\"%s\"") % t for t in live[:3])
            tail.append(L("creatorClaims", items=items))
    never = (route or {}).get("never") or []
    if never:
        tail.append(L("never", list=("؛ " if arabic else "; ").join(never)))        # his own words, under his own label
    ask = "approve" if for_approval else "ask"
    if not route or route["kind"] == "manual":
        ask += "Manual"
    elif for_approval and route.get("staging"):
        ask = "approveDraft"
    lines += tail + [L(ask)]
    return {"text": "\n".join(lines), "captionChars": caption["chars"], "truncated": cut}


def _card_code(handoff, text, at):
    # Includes both checked fingerprints, the complete posting order, account, route and schedule.
    # Approving bumps the live spec revision, which is deliberately not an input.
    payload = json.dumps([handoff, text, at], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def card_file(post_dir):
    file = post_paths(post_dir)["publish"] / "card.json"
    paths.confine(file, post_dir, "the delivery card")
    return file


def _saved_card(post_dir, handoff):
    try:
        saved = paths.read_json(card_file(post_dir), strict_keys=True)
    except (ValueError, OSError):
        return None
    if (isinstance(saved, dict) and set(saved) == {"code", "text", "at"}
            and all(isinstance(v, str) for v in saved.values())
            and saved["code"] == _card_code(handoff, saved["text"], saved["at"])):
        return saved
    return None


def delivery_text(post_dir, spec, brand, dialect):
    """Check the preview against today's post without creating or replacing an approval code."""
    if not card_file(post_dir).is_file():
        raise ValueError("Run publish_kit.py handoff then publish_kit.py card --for-approval --format json")
    handoff = load_handoff(post_dir)
    saved = _saved_card(post_dir, handoff)
    if (saved and not refusals(post_dir, spec, brand, dialect, for_approval=True, handoff=handoff)
            and handoff["post"]["id"] == spec["id"]
            and saved["text"] == render_card(handoff, dialect, spec, for_approval=True)["text"]):
        return saved["text"]
    raise ValueError("Post or handoff changed. Make a new card with publish_kit.py handoff then publish_kit.py card --for-approval --format json")
