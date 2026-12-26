"""Projection shared by the post-page builder and the local importer. Brand Home never passes here."""
from __future__ import annotations

import base64
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import subprocess

from . import approval, canon, looks

# Post extensions the runtime reads. In particular, ext.standing is an onboarding copy made by script_to_spec.
POST_EXT = ("source", "scriptImport", "claimsPresented", "reviewPending", "assetChecks", "coverSymbol",
            "ctaChoice", "cs", "knownNotes", "teamLog", "week")
PNG_LIMIT = 300_000
WEBP = "data:image/webp;base64,"
HELPER = Path(__file__).resolve().parents[1] / "studio_images.mjs"


def fields(obj, names):
    """Scalar leaves only. A new child of an allowed container must not follow it into a page."""
    return {k: obj[k] for k in names if k in obj and isinstance(obj[k], (str, int, float, bool))}


def strings(obj, keys):
    return {k: [v for v in obj[k] if isinstance(v, str)] for k in keys if isinstance(obj.get(k), list)}


class Pictures(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key == "data-picture" and value:
                self.ids.add(value)


def asset_ids(spec):
    """The roots are the drawing instructions, never the registry or the QA log. Follow screenshot links both ways."""
    ids = set()

    def scan(obj):
        if isinstance(obj, list):
            for child in obj:
                scan(child)
        elif isinstance(obj, dict):
            for key, val in obj.items():
                if (key == "assetId" or key.endswith("AssetId")) and isinstance(val, str):
                    ids.add(val)
                elif isinstance(val, (dict, list)):
                    scan(val)

    for key in ("slides", "cover", "style", "shots", "motion"):
        scan(spec.get(key))
    identity = (spec.get("style") or {}).get("identity") or {}   # its logo and cover photo are asset ids under other names
    ids.update(v for v in ((identity.get("chrome") or {}).get("logo"), (identity.get("cover") or {}).get("photo")) if v)
    for slide in spec.get("slides", []):
        markup = (slide.get("free") or {}).get("html")
        if markup:
            parser = Pictures()
            parser.feed(markup)
            parser.close()
            ids.update(parser.ids)
    shots = {a["id"]: a["shot"] for a in spec.get("assets", []) if a.get("shot")}
    pending = list(ids)
    while pending:
        shot = shots.get(pending.pop(), {})
        links = [shot.get("zoomOf")] + [(c.get("zoom") or {}).get("asset") for c in shot.get("callouts", [])]
        for link in links:
            if link and link not in ids:
                ids.add(link)
                pending.append(link)
    return ids


def helper(task, data):
    try:
        result = subprocess.run(["node", str(HELPER), task], input=json.dumps(data, ensure_ascii=False),
                                capture_output=True, encoding="utf-8", timeout=60, check=True)
    except FileNotFoundError as e:
        raise FileNotFoundError("node is not on this computer") from e
    return json.loads(result.stdout)


def presenter(library, spec, brand):
    """Use the renderer's own eligibility, neighbour, side and fallback logic, including authored free slides."""
    if not library or (spec.get("style") or {}).get("presetId", "").split("@")[0] != "presence":
        return {}
    # Pass only the inputs to selection. Paths, samples and notes are not needed by the helper.
    available = [a["id"] for a in spec.get("assets", []) if a["kind"] == "image"]
    chosen = helper("poses", {"spec": {k: spec[k] for k in ("style", "slides", "cover", "locale", "canvas", "format",
                        "architecture", "contentType", "id") if k in spec}, "library": library, "available": available})
    out = fields(library, ("version", "frequency"))
    if brand.get("handle") and not spec["style"].get("footerAvatarAssetId") and library.get("avatarAssetId") in available:
        out["avatarAssetId"] = library["avatarAssetId"]
    for key in ("arms-crossed", "presenting", "pointing", "thinking", "talking"):
        selected = chosen.get(key, [])
        if not selected:
            continue
        pose = library["poses"][key]
        use = fields(pose, ("generated",))
        if "face" in pose:
            use["face"] = fields(pose["face"], ("x", "y", "w", "h"))
        if pose.get("portraitAssetId") in selected:
            use["portraitAssetId"] = pose["portraitAssetId"]
        edges = pose.get("cutoutByFadeEdge", {})
        if any(v in selected for v in edges.values()):
            # The closed schema requires both edges. An absent edge is a non-resolving id, never the unused photo.
            use["cutoutByFadeEdge"] = {k: edges[k] if edges[k] in selected else "p-" + "0"*24 for k in ("left", "right")}
        out.setdefault("poses", {})[key] = use
    return out


def embed_brand(brand, spec):
    if brand is None:
        return None
    out = fields(brand, ("schemaVersion", "slug", "kind", "rev", "version", "name", "handle", "homeUrl", "approvedAt"))
    out["id"] = "public-brand"
    out["onboarding"] = {"sections": dict.fromkeys(("identity", "audience", "voice", "visual", "strategy", "tools"), "todo")}
    if loc := brand.get("locale"):
        out["locale"] = {**fields(loc, ("dialect", "subVariety", "uiDialect", "register", "digits", "appLanguage", "swipeCue")),
                         **strings(loc, ("countries", "latinTerms"))}
    for section, key in (("identity", "otherNames"), ("voice", "allow")):
        if value := strings(brand.get(section) or {}, (key,)):
            out[section] = value
    visual = brand.get("visual") or {}
    v = {**fields(visual, ("presetId",)), **strings(visual, ("locks",))}
    if palette := visual.get("palette"):
        v["palette"] = fields(palette, ("bg", "surface", "ink", "inkMuted", "accent", "accent2"))
    if fonts := visual.get("fonts"):
        v["fonts"] = {**fields(fonts, ("display", "body", "latin")), **strings(fonts, ("userFonts",))}
    chrome = ((spec.get("style") or {}).get("identity") or {}).get("chrome") or {}
    # An identity can supply its own mark, or intentionally show just the name.
    if (logo := visual.get("logo")) and not (chrome.get("logo") or chrome.get("own") == "name"):
        v["logo"] = fields(logo, ("assetId", "dataUri", "mirror"))
    if art := visual.get("art"):
        a = {**fields(art, ("motifIcon", "numerals")), **strings(art, ("prefer", "avoid", "support"))}
        if "constraints" in art:
            a["constraints"] = fields(art["constraints"], ("figures", "animals", "music", "maps"))
        if "chartAxis" in art:
            a["chartAxis"] = fields(art["chartAxis"], ("categories", "time"))
        v["art"] = a
    if library := presenter(visual.get("presenter"), spec, brand):
        v["presenter"] = library
    if v:
        out["visual"] = v
    look = (brand.get("ext") or {}).get("savedLook")
    if isinstance(look, dict):
        saved = fields(look, ("name", "presetId"))
        if isinstance(look.get("name"), dict):
            saved["name"] = fields(look["name"], ("ar", "en"))
        if isinstance(look.get("overrides"), dict):
            saved["overrides"] = fields(look["overrides"], looks.ALLOWED_PATHS)
        if isinstance(look.get("palette"), dict) and "accent" in look["palette"]:
            saved["palette"] = fields(look["palette"], ("accent",))
        if saved:
            out["ext"] = {"savedLook": saved}
    return out


def repeat_history(brand, spec, windows):
    # brand.schema requires postId and date and forbids keyword. Keep anonymous rows in config, outside that schema.
    history = ((brand or {}).get("hooks") or {}).get("history") or []
    details = ((brand or {}).get("ext") or {}).get("hookHistory") or {}
    keep = max(windows.get("ctaRepeatWindow", 2), windows.get("familyRepeatWindow", 2))
    rows = [r for r in history if r.get("postId") != spec.get("id")]
    result = []
    for row in rows[-keep:] if keep else []:
        item = fields(row, ("family", "cta"))
        detail = details.get(row.get("postId"))
        keyword = (detail.get("keyword") if isinstance(detail, dict) else None) or row.get("keyword")
        if isinstance(keyword, str) and keyword and not any(s in keyword.lower() for s in ("://", "www.", "data:")):
            item["keyword"] = keyword
        result.append(item)
    return result


def image_copies(assets, post, warnings):
    """One offline browser for a batch of cache misses. Only the returned page objects ever see the WebPs."""
    cache = post.resolve() / ".studio-webp-v1"
    todo, converted, originals = {}, {}, {}
    for asset in assets:
        ref = asset.get("ref", "")
        if not ref.startswith("data:image/png;base64,") or len(ref) < PNG_LIMIT * 4 // 3:
            continue
        try:
            raw = base64.b64decode(ref.split(",", 1)[1], validate=True)
        except ValueError:
            continue
        if len(raw) <= PNG_LIMIT:
            continue
        name = hashlib.sha256(raw).hexdigest()
        originals[asset["id"]] = name
        if name in converted or name in todo:
            continue
        file = cache / (name + ".webp")
        try:
            if file.resolve() == file and file.is_file() and file.stat().st_size <= len(raw):
                data = file.read_bytes()
                if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                    converted[name] = data
                    continue
        except OSError:
            pass
        todo[name] = ref
    if todo:
        try:
            result = helper("webp", todo)
        except (OSError, ValueError, subprocess.SubprocessError):
            warnings.append("Could not open the local browser to make lighter pictures. Kept the original PNG files.")
            result = {}
        for name, item in result.items():
            if name not in todo or not item:
                warnings.append("A picture could not be converted safely. Kept its original PNG.")
                continue
            data = base64.b64decode(item)
            if len(data) >= (len(todo[name]) - 22) * 3 // 4:
                continue
            converted[name] = data
            try:
                if cache.resolve() != cache:
                    continue
                cache.mkdir(exist_ok=True)
                import tempfile
                with tempfile.NamedTemporaryFile(dir=cache, delete=False) as f:
                    f.write(data)
                Path(f.name).replace(cache / (name + ".webp"))
            except OSError:
                warnings.append("Could not cache a page picture. It will be prepared again on the next build.")
    hashes = {}
    for asset in assets:
        data = converted.get(originals.get(asset["id"]))
        if data:
            old = approval.image_hash(asset)
            asset.update(ref=WEBP + base64.b64encode(data).decode("ascii"), mime="image/webp", bytes=len(data))
            hashes[asset["id"]] = [approval.image_hash(asset), old]
    return hashes


def design_assets(assets):
    # The same fields, order and nulls as the 2.0 approval. Assets sort first in the canonical design payload.
    return [{**approval._pick(a, "asset"), **(approval._pick(a, "assetShot") if a.get("shot") else {})} for a in assets]


def asset_prefix(assets):
    return canon.fnv1a64('{"assets":' + canon.canonical_json(design_assets(assets))[:-1])


def project_spec(spec, brand, original, post, config, warnings):
    if isinstance(spec.get("ext"), dict):
        spec["ext"] = {k: v for k, v in spec["ext"].items() if k in POST_EXT}
    if isinstance(spec.get("qa"), dict) and spec["qa"].get("results"):
        # A previous CLI report can name another post. The page reruns these checks itself.
        spec["qa"]["results"] = [r for r in spec["qa"]["results"] if r.get("rule") not in ("C4.keyword-repeat", "C7.hook-similar")]
    if not spec.get("assets"):
        return
    from presenter_assets import bindings
    used = asset_ids(spec)
    visual = (brand or {}).get("visual") or {}
    used.update(obj[key] for obj, key in bindings(visual.get("presenter") or {}))
    if (visual.get("logo") or {}).get("assetId"):
        used.add(visual["logo"]["assetId"])
    assets = [dict(a) for a in spec["assets"] if a["id"] in used]
    spec["assets"] = assets
    images = image_copies(assets, post, warnings)
    if images or assets != original:
        positions = {a["id"]: i for i, a in enumerate(original)}
        config["assetSource"] = {"count": len(original), "slots": [positions.get(a["id"]) for a in assets],
                                 "prefix": asset_prefix(original), "page": canon.hash16(design_assets(assets)), "images": images}
