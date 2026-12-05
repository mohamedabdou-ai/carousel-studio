"""Version 1 presenter assets. Brand-relative WebPs become ordinary, portable post assets."""
from __future__ import annotations

import base64
import binascii
import hashlib
import json
from pathlib import Path
import re
import sys

POSES = ("arms-crossed", "presenting", "pointing", "thinking", "talking")
FREQUENCIES = ("every-fitting", "cover-closing", "cover-only")
MAX_BYTES = 350_000
ID = re.compile(r"p-[0-9a-f]{24}(?:_[1-9][0-9]?)?")
WEBP_PREFIX = "data:image/webp;base64,"


def content_id(data):
    return "p-" + hashlib.sha256(data).hexdigest()[:24]


def face_fits(face):
    if not isinstance(face, dict) or any(type(face.get(key)) not in (int, float) for key in ("x", "y", "w", "h")):
        return False
    x, y, w, h = (face[k] for k in ("x", "y", "w", "h"))
    return 0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 and 0 < h <= 1 and x + w <= 1 + 1e-12 and y + h <= 1 + 1e-12


def asset_path(brand_file, identifier):
    if not isinstance(identifier, str) or not ID.fullmatch(identifier):
        raise ValueError("invalid presenter asset ID")
    root = Path(brand_file).parent.resolve()
    file = root / "assets" / "presenter" / "v1" / (identifier.split("_")[0] + ".webp")
    if file.resolve() != file:
        raise ValueError("presenter files and directories must stay in the brand's own assets/presenter/v1")
    return file


def bindings(library):
    """Mutable references, in display order. A single file can serve several roles."""
    if "avatarAssetId" in library:
        yield library, "avatarAssetId"
    for name in POSES:
        pose = library.get("poses", {}).get(name, {})
        if "portraitAssetId" in pose:
            yield pose, "portraitAssetId"
        edges = pose.get("cutoutByFadeEdge", {})
        for edge in ("left", "right"):
            if edge in edges:
                yield edges, edge


def webp_size(data):
    """Dimensions of simple lossy, lossless and extended WebP containers."""
    if len(data) <= MAX_BYTES and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        tag = data[12:16]
        if tag == b"VP8X" and len(data) >= 30:
            return (1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little"))
        if tag == b"VP8L" and len(data) >= 25 and data[20] == 0x2f:
            dimensions = int.from_bytes(data[21:25], "little")
            return (1 + (dimensions & 0x3fff), 1 + ((dimensions >> 14) & 0x3fff))
        if tag == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
            return (int.from_bytes(data[26:28], "little") & 0x3fff, int.from_bytes(data[28:30], "little") & 0x3fff)
    raise ValueError("expected a prepared WebP image of at most 350,000 bytes")


def embedded_matches(asset, original):
    ref = asset.get("ref", "")
    if asset.get("kind") != "image" or not ref.startswith(WEBP_PREFIX) or len(ref) > len(WEBP_PREFIX) + 4 * ((MAX_BYTES + 2) // 3):
        return False
    try:
        return content_id(base64.b64decode(ref[len(WEBP_PREFIX):], validate=True)) == original
    except (ValueError, binascii.Error):
        return False


def post_asset_id(identifier, by_id):
    """Prefer an existing copy with matching bytes. Keep an unrelated post image's ID intact."""
    original = identifier.split("_")[0]
    for name, asset in by_id.items():
        if ID.fullmatch(name) and name.split("_")[0] == original and embedded_matches(asset, original):
            return name
    candidate = original
    suffix = 0
    while candidate in by_id:
        suffix += 1
        candidate = f"{original}_{suffix}"
    return candidate


def read_image(identifier, brand_file, archived_assets):
    original = identifier.split("_")[0]
    for asset in archived_assets:
        if asset.get("id", "").split("_")[0] == original and embedded_matches(asset, original):
            return base64.b64decode(asset["ref"][len(WEBP_PREFIX):])
    if brand_file:
        try:
            with asset_path(brand_file, identifier).open("rb") as stream:
                return stream.read(MAX_BYTES + 1)
        except FileNotFoundError:
            pass
    return None


def materialize(spec, brand, brand_file, archived_assets=()):
    """Bind this snapshot to existing post bytes or brand files, without writing either input file."""
    if not (spec and (spec.get("style") or {}).get("presetId", "").split("@")[0] == "presence"):
        return []
    library = ((brand or {}).get("visual") or {}).get("presenter")
    if not library:
        return []
    if library.get("version") != 1:
        raise ValueError("unsupported visual.presenter version")
    for name, pose in library.get("poses", {}).items():
        if "face" in pose and not face_fits(pose["face"]):
            raise ValueError(f"presenter face rectangle for {name} must fit inside its source image")
    assets = spec.get("assets", [])
    by_id = {asset["id"]: asset for asset in assets}
    chosen, warnings = {}, []
    # Poses the creator made with an image tool (pose.generated): their files are AI-generated assets, so the Studio and the posting guide say so.
    made = set()
    for pose in (library.get("poses") or {}).values():
        if isinstance(pose, dict) and pose.get("generated") is True:
            made.update(i.split("_")[0] for i in [pose.get("portraitAssetId"), *(pose.get("cutoutByFadeEdge") or {}).values()] if isinstance(i, str))
    for owner, key in bindings(library):
        identifier = owner[key]
        if not isinstance(identifier, str) or not ID.fullmatch(identifier):
            raise ValueError("invalid presenter asset ID")
        original = identifier.split("_")[0]
        if original in chosen:
            owner[key] = chosen[original]
            continue
        candidate = post_asset_id(identifier, by_id)
        owner[key] = chosen[original] = candidate
        if candidate in by_id:
            continue
        data = read_image(identifier, brand_file, archived_assets)
        if data is None:
            warnings.append(f"presenter asset {original} is unavailable")
            continue
        width, height = webp_size(data)
        if content_id(data) != original:
            raise ValueError(f"presenter asset {original} does not match its content ID")
        if len(assets) >= 60:
            raise ValueError("the presenter library would exceed the limit of 60 post assets")
        asset = {"id": candidate, "kind": "image", "ref": WEBP_PREFIX + base64.b64encode(data).decode("ascii"),
                 "mime": "image/webp", "width": width, "height": height, "bytes": len(data),
                 "aiGenerated": original in made, "mirror": "never"}
        assets.append(asset)
        by_id[candidate] = asset
        spec["assets"] = assets
    return warnings


USAGE = ("usage: presenter_assets.py < request.json\n"
         "Reads one JSON object {spec, brand, brandFile?, archivedAssets?} on stdin and prints {assets, presenter, warnings}: the brand's presenter\n"
         "WebPs become ordinary post assets. render.mjs calls it; it takes no options.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        wanted = sys.argv[1] in ("-h", "--help")
        if wanted:
            sys.stdout.write(USAGE + "\n")
        else:
            sys.stderr.write("cs-error: E_USAGE: unknown option " + sys.argv[1] + "\n" + USAGE + "\n")
        sys.exit(0 if wanted else 64)
    # render.mjs can reuse an existing Studio with a different post, so resolve its actual inputs.
    try:
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            stream.reconfigure(encoding="utf-8")
        doc = json.load(sys.stdin)
        warnings = materialize(doc["spec"], doc["brand"], doc.get("brandFile"), doc.get("archivedAssets", []))
        print(json.dumps({"assets": doc["spec"].get("assets", []), "presenter": doc["brand"]["visual"]["presenter"],
                          "warnings": warnings}, ensure_ascii=False))
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(2)
