#!/usr/bin/env python3
"""Make, check, preview and approve a creator's private look (CONTRACT 6.4b)."""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
# ruff: noqa: E402  # Disable bytecode before loading the bundled helpers.
from _cs import usage  # first: it also sees a failure to load the rest
from _cs import CSError, approval, canon, identity as I, paths, publish, schema, studio_page, text
from _cs.identity_art import Refusal, embedded, picture, proposals, roles, unpack_picture, write_picture
from _cs.identity_templates import REQUIRED, check_settings, own_templates, proofs, recover
from _cs.identity_words import DIALECTS, label, sample, say

SIZE = 150_000
HOME_CAP = 3_000_000
LOGO_CAP = 40_000
SLUG = re.compile(r"[a-z0-9][a-z0-9-]{1,39}")
LEDGER = ".identity-context.json"


def read(path):
    try:
        return paths.read_json(path, strict_keys=True)
    except ValueError as exc:
        raise Refusal("schema", str(exc), file=str(path)) from exc


def profile_for(slug, root):
    if not SLUG.fullmatch(slug or ""):
        raise Refusal("brand", "invalid --slug", exit=64)
    profile = paths.confine(root / "brands" / slug / "brand.json", root / "brands")
    if not profile.is_file():
        raise Refusal("brand", "missing brand", file=str(profile), exit=66)
    return profile


def identity_path(profile):
    return paths.confine(profile.parent / "identity" / "identity.json", profile.parent)


def load(file):
    if file.stat().st_size > SIZE:
        raise Refusal("size", "identity JSON exceeds 150 KB", file=str(file))
    return read(file)


def dialect(brand):
    loc = brand.get("locale") or {}
    return next((v for v in (loc.get("uiDialect"), loc.get("dialect")) if v in DIALECTS), "eg")


def brand_hash(brand):
    loc = brand.get("locale") or {}
    return canon.hash16([brand.get("name"), brand.get("handle"), loc.get("digits"), loc.get("dialect"), loc.get("uiDialect")])


def pointer(doc):
    return {"id": doc["id"], "rev": doc["rev"], "hash": I.look_hash(doc)}


def saved(profile, brand):
    p = identity_path(profile)
    ref = (brand.get("ext") or {}).get("identity")
    if not ref or not p.is_file():
        raise Refusal("empty", "no saved identity", file=str(p), exit=66)
    doc = load(p)
    if ref != pointer(doc) or doc.get("approved", {}).get("look") != ref["hash"]:
        raise Refusal("approval", "saved identity does not match the approved brand pointer", file=str(p))
    return doc


def packed(doc):
    raw = json.dumps(doc, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if len(raw.encode()) > SIZE:
        raise Refusal("size", "150 KB")
    return raw


def check_shape(doc):
    if "look" in doc and isinstance(doc["look"], dict) and isinstance(doc["look"].get("cover"), dict):
        check_settings(doc)
    errors = schema.validate_named("identity", doc)
    if errors:
        raise Refusal("schema", errors[0]["path"], errors=errors[:4])
    packed(doc)
    for key in ("assets", "templates"):
        if len({x["id"] for x in doc[key]}) != len(doc[key]):
            raise Refusal("schema", "duplicate id in " + key)
    if len({p["name"].casefold() for p in doc["products"]}) != len(doc["products"]):
        raise Refusal("products", "duplicate product name")
    if "look" in doc:
        if not referenced(doc).issubset({a["id"] for a in doc["assets"]}):
            raise Refusal("picture", "template references an unknown asset")
        if "closing" in doc and not any(t["kind"] == "closing" and t["id"] == doc["closing"] for t in doc["templates"]):
            raise Refusal("template", doc["closing"])
        return
    if not REQUIRED.issubset(t["kind"] for t in doc["templates"]) or not any(
        t["kind"] == "closing" and t["id"] == doc["closing"] for t in doc["templates"]
    ):
        raise Refusal("template", doc["closing"])
    ids = {a["id"] for a in doc["assets"]}
    chrome = doc["chrome"]
    if (chrome["own"] != "name" and not chrome.get("logo")) or not referenced(doc).issubset(ids):
        raise Refusal("picture", "missing logo or unknown asset reference")
    if "photo" in doc["cover"] and not doc["cover"].get("photoKind"):
        raise Refusal("photo", "cover.photo requires photoKind")


def referenced(doc, products=True):
    keys = {doc.get("chrome", {}).get("logo"), I.cover_of(doc).get("photo")} - {None}
    return keys | ({p["assetId"] for p in doc["products"]} if products else set())


def pictures(doc, folder):
    result = {}
    for row in doc["assets"]:
        file = paths.confine(folder / row["file"], folder)
        info, data, _, _ = picture(file, key=row["id"])
        if any(info[k] != row[k] for k in ("width", "height", "mime")) or (
            re.fullmatch(r"im-[0-9a-f]{20}", row["id"]) and not info["file"].startswith(row["id"] + ".")
        ) or (
            re.fullmatch(r"im-[0-9a-f]{20}", file.stem) and file.name != info["file"]
        ):
            raise Refusal("picture", "image dimensions, MIME type or content changed", file=str(file))
        result[row["id"]] = (row, file, data)
    return result


def no_node(error):
    """A look is checked by programs that run on Node. The system's own words for a missing one name no program at all."""
    return Refusal("node", "node is not on this computer" if isinstance(error, FileNotFoundError) else str(error))


def inspect(doc, folder, brand):
    check_shape(doc)
    handle = (brand.get("handle") or "").lstrip("@").casefold()
    names = [doc["name"]] + ([doc["chrome"]["name"]] if "name" in doc.get("chrome", {}) else [])
    for prod in doc["products"]:
        names.extend([prod["name"], *prod["aliases"]])
    for v in names:
        if (
            not v.strip()
            or re.search(r"(?i)://|www\.|(?:[\w-]+\.)+[a-z]{2,}(?:\b|/)", v)
            and v.casefold() != "@" + handle
            or "@" in v
            and (not handle or v.casefold() != "@" + handle)
        ):
            raise Refusal("literal", "empty name, URL or another account in a display name or alias")
    for t in doc["templates"]:
        list(proofs(t, doc, brand.get("locale", {})))
    images = pictures(doc, folder)
    try:
        run = subprocess.run(
            ["node", str(Path(__file__).with_name("identity_sheet.mjs")), "--sanitize"],
            input=json.dumps({"base": doc["base"], "look": doc["look"]} if "look" in doc else I.snapshot(doc)),
            encoding="utf8",
            capture_output=True,
            timeout=20,
            check=True,
        )
        checked = json.loads(run.stdout)
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        raise no_node(e) from e
    if checked["issues"]:
        issue = checked["issues"][0]
        raise Refusal("font" if issue.startswith("type.") else "contrast", issue, errors=checked["issues"])
    return images, {
        "look": I.look_hash(doc),
        "engine": checked["engine"],
        "brandHash": brand_hash(brand),
        "pictures": {k: hashlib.sha256(images[k][2]).hexdigest() for k in sorted(referenced(doc, False))},
        "own": [t["id"] for t in own_templates(doc)],
    }


def shapes(post):
    """The template of each slide by its place in the post, None where a page has none."""
    return [str((sl.get("free") or {}).get("from") or "").split(":")[0] or None for sl in post["slides"]]


def recent(file, spec):
    """The shapes of the two posts before this one, the nearest last. Look only beside the current post, in either workspace layout."""
    prior = []
    slug = (spec.get("brand") or {}).get("slug")
    if not slug:
        return []
    for sibling in file.resolve().parent.parent.iterdir():
        p = sibling / "spec.json"
        if not sibling.is_dir() or sibling.is_symlink() or p.is_symlink() or not p.is_file() or sibling == file.resolve().parent:
            continue
        try:
            other = read(p)
            if (other.get("brand") or {}).get("slug") == slug and other["id"] < spec["id"]:
                prior.append((other["id"], shapes(other)))
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            continue
    return [ids for _, ids in sorted(prior)[-2:]]


def normalized(v):
    flat = unicodedata.normalize("NFKC", v).casefold().replace("ـ", "")
    return "".join(c for c in flat if not unicodedata.combining(c))


def match_product(spec, products, product=None):
    if product is not None:
        if product.casefold() == "none":
            return None
        for p in products:
            if normalized(product) in map(normalized, [p["name"], *p["aliases"]]):
                return p
        if not 1 <= len(product.strip()) <= 40 or re.search(r"@|://|www\.", product):
            raise Refusal("products", "use a product name of 1 to 40 characters without a handle or URL")
        return {"name": product.strip(), "show": "name"}
    cover = next((sl for sl in spec["slides"] if sl.get("type") == "cover"), {})
    title = normalized(text.strip_markup(" ".join(str(cover.get(k) or "") for k in ("headline", "title", "kicker", "sub", "body"))))
    topic = normalized((spec.get("brief") or {}).get("topic", ""))
    hits = []
    for i, p in enumerate(products):
        for alias in [p["name"], *p["aliases"]]:
            word = re.escape(normalized(alias.strip())).replace(r"\ ", r"\s+")
            pattern = re.compile(r"(?<!\w)(?:[وف]?(?:بال|كال|لل|ال|ل|ب))?" + word + r"(?!\w)")
            on_cover = bool(pattern.search(title))
            if on_cover or pattern.search(topic):
                hits.append((on_cover, len(p["name"]), -i))
    return products[-max(hits)[2]] if hits else None


def visible_assets(doc):
    keys = referenced(doc, False)
    if "look" not in doc and doc["chrome"]["own"] == "name" and doc["chrome"].get("logo") != doc["cover"].get("photo"):
        keys.discard(doc["chrome"].get("logo"))
    return keys


def compile_design(spec, doc, images, *, product=None, avoid=None, history=()):
    selected = match_product(spec, doc["products"], product)
    no_logo = "look" in doc
    if no_logo:
        selected = None
    active = visible_assets(doc)
    if selected and selected.get("assetId") and selected.get("show") != "name":
        active.add(selected["assetId"])
    if selected and selected.get("show") == "name":
        selected = {"name": selected["name"], "show": "name"}
    before = copy.deepcopy(spec)
    old = (before.get("style") or {}).pop("identity", {}) or {}
    old_ids = {old.get("chrome", {}).get("logo"), old.get("cover", {}).get("photo"), old.get("product", {}).get("assetId")}
    # Never remove a post's own media or overwrite an unrelated picture with a colliding id.
    keep = studio_page.asset_ids(before)
    before["assets"] = [a for a in before.get("assets", []) if a["id"] not in old_ids or a["id"] in keep]
    assets = [embedded(*images[k]) for k in sorted(active)]
    by_id = {a["id"]: a for a in before["assets"]}
    if any(a["id"] in by_id and by_id[a["id"]]["ref"] != a["ref"] for a in assets):
        raise Refusal("picture")
    out, report = I.compile_post(before, doc, assets=assets, product=selected, avoid=avoid, recent=history)
    # Regenerating the closing can drop its old portrait. Keep it only when a surviving hand page still refers to it.
    used = studio_page.asset_ids(out)
    out["assets"] = [a for a in out["assets"] if a["id"] not in old_ids or a["id"] in used]
    report["product"] = out["style"].get("identity", {}).get("product")
    report["productNotice"] = say(dialect(spec), "noLogo") if no_logo else None
    report["missingLogo"] = bool(selected and not selected.get("assetId"))
    return out, report


def apply_post(args, doc, images, brand):
    file = args.spec.resolve()
    with paths.post_lock(file, wait=3.0):
        original = file.read_bytes()
        spec = read(file)
        if not args.file and spec.get("brand", {}).get("slug") != brand["slug"]:
            raise Refusal("brand", "spec and brand slugs differ", file=str(file))
        before = copy.deepcopy(spec)
        ids = {sl["id"] for sl in spec["slides"] if sl["type"] != "cover"}
        if args.signature:
            if args.signature not in ids:
                raise Refusal("schema", "unknown signature slide " + args.signature, file=str(file), exit=64)
            for sl in spec["slides"]:
                if sl["id"] == args.signature:
                    sl.setdefault("visual", {})["signature"] = True
                    if not I.by_hand(sl):       # a page of the look is no hand-made one
                        sl.pop("free", None)
                elif (sl.get("visual") or {}).get("signature"):
                    del sl["visual"]["signature"]
        avoid = {}
        for entry in args.avoid:
            sid, _, tid = entry.partition("=")
            if sid not in ids or not tid:
                raise Refusal("template", "--not needs an inner slide and template: " + entry, file=str(file), exit=64)
            if tid == "hand":
                slide = next(s for s in spec["slides"] if s["id"] == sid)
                slide.pop("free", None)
                visual = slide.get("visual") or {}
                visual.pop("signature", None)
                if not visual:
                    slide.pop("visual", None)
                if spec.get("assets"):      # its drawing (draw.py --slide) was made for that page alone
                    spec["assets"] = [a for a in spec["assets"] if a["id"] != "draw-" + sid]
                ((spec.get("ext") or {}).get("assetChecks") or {}).pop("draw-" + sid, None)
            else:
                avoid.setdefault(sid, []).append(tid)
        again = args.refit is not None
        if again:
            if set(args.refit) - ids:
                raise Refusal("schema", "--refit names no inner slide of this post: " + " ".join(sorted(set(args.refit) - ids)), file=str(file), exit=64)
            out, report = I.refit(spec, doc, {*args.refit, *(entry.partition("=")[0] for entry in args.avoid)}, avoid)
            report.update(product=None, productNotice=None, missingLogo=False)
        else:
            out, report = compile_design(spec, doc, images, product=args.product, avoid=avoid, history=recent(file, spec))
        for row in report["left"]:
            if row["id"] + "=hand" in args.avoid and "look" not in doc:
                raise Refusal("template", "%s has no fitting template: %s" % (row["id"], row["why"]), file=str(file))
        if args.file and not again:
            out.setdefault("ext", {})["lookDraft"] = True
        elif not again:
            out.get("ext", {}).pop("lookDraft", None)
        if out != before:
            out["rev"] = before["rev"] + 1
            out.setdefault("meta", {}).update(updatedBy="tool", updatedAt=publish.now_iso())
            approval.reconcile(before, out, brand or None, approval.media_digests(out, file.parent))
            errors = schema.validate_named("spec", out)
            if errors:
                raise Refusal("schema", errors[0]["path"], errors=errors[:5], file=str(file))
            if file.read_bytes() != original:
                raise Refusal("busy")
            paths.write_json(file, out)
        matched = {row["id"]: row for row in report["slides"]}
        left = {row["id"]: row for row in report["left"]}
        guesses: dict = {}
        for row in report["guessed"]:
            guesses.setdefault(row["id"], []).append(row["icon"])
        report["pages"] = []
        for sl in out["slides"]:
            sid = sl["id"]
            if again and sid not in matched and sid not in left:
                continue
            row = {"id": sid, "status": "template"}
            if sl["type"] == "cover":
                row.update(status="cover", variant=I.cover_of(doc).get("variant", "auto"))
            elif sid == report["signature"]:
                row.update(status="signature")
            elif sid in report["kept"]:
                row.update(status="hand")
            elif sid in left:
                row.update(left[sid], status="needs-design")
            else:
                row.update(matched[sid])
            if sid in guesses:
                row["guessed"] = " ".join(dict.fromkeys(guesses[sid]))
            report["pages"].append(row)
        report["rev"] = out["rev"]
        report["cover"] = I.cover_of(doc).get("variant", "auto")
        report["draft"] = bool(args.file)
        return report


def record_ok(path, info):
    record = read(path)
    if record.get("kind") != "identity-render" or record.get("schemaVersion") != 1 or record.get("engine") != info["engine"]:
        return False
    for d in record.get("drafts", []):
        if any(d.get(k) != info[k] for k in ("look", "brandHash", "pictures")) or d.get("ok") is not True or d.get("errors"):
            continue
        pages = d.get("pages", [])
        if not pages or any(p.get("BLOCK") != [] or p.get("FIX") != [] for p in pages):
            continue
        shown = [p for p in pages if p.get("size") == "demo"]
        if not shown or shown[0].get("template") != "cover":
            continue
        seen = {(p.get("template"), p.get("size")) for p in pages}
        if all((tid, size) in seen for tid in info["own"] for size in ("min", "max")):
            return True
    return False


def verify_post(post, brand, doc, images):
    if not post:
        raise Refusal("kit", "--via post requires --post DIR", exit=64)
    if not (post / "spec.json").is_file():
        raise Refusal("kit", "missing post spec", file=str(post / "spec.json"), exit=66)
    file = post / "spec.json"
    with paths.post_lock(file, wait=3.0):
        spec = read(file)
        style = spec.get("style") or {}
        snap = style.get("identity") or {}
        if style.get("presetId") != doc["base"] or spec.get("brand", {}).get("slug") != brand["slug"]:
            raise Refusal("kit", "brand or preset differs from the draft", file=str(file))
        # A finished 2.0 post has no pointer, and ``from-post`` lists the pages of the post first, so its code is a new one.
        # Read the look out of the post again and compare what the creator saw.
        recovered, _ = recover(spec)
        originals = {t["id"]: t for t in recovered["templates"]}
        parts = ("look",) if "look" in doc else ("tokens", "chrome", "cover")
        closing = recovered.get("closing")
        same = (
            all(recovered[k] == doc[k] for k in parts)
            and all(originals.get(t["id"]) == t for t in doc["templates"])
            and (doc.get("closing") == closing or closing not in {t["id"] for t in doc["templates"]})
        )
        if not same and "look" in doc:
            if (spec.get("ext", {}).get("look") or {}).get("hash") != I.look_hash(doc):
                raise Refusal("kit", "post and draft look codes differ", file=str(file))
            replay, _ = I.compile_post(spec, doc)
            if replay != spec:
                raise Refusal("kit", "compiling the draft changes the reviewed post", file=str(file))
        elif not same:
            expected = I.snapshot(doc)
            if any(snap.get(k) != expected[k] for k in ("hash", "tokens", "chrome", "cover")):
                raise Refusal("kit", "the post uses different identity settings", file=str(file))
        assets = {a["id"]: a for a in spec.get("assets", [])}
        for k in visible_assets(doc):
            if assets.get(k, {}).get("ref") != embedded(*images[k])["ref"]:
                raise Refusal("kit", "picture differs from the draft: " + k, file=str(file))
        state = publish.kit_state(post, spec, brand)
        manifest = state.get("manifest") or {}
        if (
            state["state"] != "current"
            or not manifest.get("files")
            or manifest.get("specId") != spec.get("id")
            or any(f.get("sev") == "BLOCK" and not f.get("overridden") for f in (spec.get("qa") or {}).get("results", []))
        ):
            raise Refusal("kit", "expected a current unblocked export for this post (kit state: %s)" % state["state"], file=str(file))


def store(profile, brand, doc, images, *, product=False):
    target = identity_path(profile)
    old = load(target) if target.exists() else None
    if not product:
        doc["rev"] = (old or {}).get("rev", 0) + 1
        brand.setdefault("ext", {})["identity"] = pointer(doc)
        brand["updatedAt"] = publish.now_iso()
        errors = schema.validate_named("brand", brand)
        if errors:
            raise Refusal("brand", errors[0]["path"], file=str(profile), errors=errors[:4])
    # Products have a separate editing command. A look shown before a catalogue change must not roll it back.
    if old and not product:
        doc["products"] = old["products"]
        live = pictures(old, target.parent)
        keys = referenced(doc, False)
        for item in doc["products"]:
            key = item["assetId"]
            if key in keys and images[key][2] != live[key][2]:
                raise Refusal("picture", key)
            images[key] = live[key]
        doc["assets"] = [images[key][0] for key in sorted(referenced(doc))]
        check_shape(doc)
    # Content-addressed filenames also preserve the previous revision's images.
    for row in doc["assets"]:
        _, file, data = images[row["id"]]
        row["file"] = "im-" + hashlib.sha256(data).hexdigest()[:20] + file.suffix.lower()
        write_picture(target.parent, row, data)
    payload = packed(doc)
    if product:
        paths.write_text(target, payload)
        return
    if old:
        paths.write_json(target.with_name("identity.prev.json"), old)
    paths.write_text(target, payload)
    try:
        paths.write_json(profile, brand)
    except OSError:
        if old:
            paths.write_json(target, old)
        else:
            target.rename(target.with_name("identity.unsaved.json"))
        raise


def demo_proof(folder, info):
    return {**{k: info[k] for k in ("look", "brandHash", "pictures")},
            "demo": publish.sha256_file(folder / "demo.json")}


def save(args, profile, brand):
    doc = load(args.file)
    images, info = inspect(doc, args.file.parent, brand)
    if args.approved != info["look"]:
        raise Refusal("approval", "--approved does not match the current draft")
    if args.record:
        if not args.record.is_file():
            raise Refusal("record", "missing render record", file=str(args.record), exit=66)
        if not record_ok(args.record, info):
            raise Refusal("record", "render record did not pass for this look and brand", file=str(args.record))
    elif info["own"] and "look" not in doc:
        raise Refusal("record", "custom template requires a successful render record: " + info["own"][0])
    elif args.via == "post":
        verify_post(args.post, brand, doc, images)
    elif args.via == "page":
        folder = args.demo or args.file.parent
        proof = folder / "demo-proof.json"
        if not proof.is_file():
            raise Refusal("record", "missing demo proof. Run identity.py demo for this draft", file=str(proof), exit=66)
        if read(proof) != demo_proof(folder, info):
            raise Refusal("record", "demo, look, brand or pictures changed. Run identity.py demo again", file=str(proof))
    doc["approved"] = {"at": publish.now_iso(), "look": info["look"], "via": args.via or "render"}
    store(profile, brand, doc, images)
    return {**pointer(doc), "look": info["look"], "name": doc["name"]}


def clear(profile, brand):
    folder = identity_path(profile).parent
    if not folder.exists():
        raise Refusal("empty", "no saved identity folder", file=str(folder), exit=66)
    stamp = publish.now_iso().replace(":", "-")
    moved = folder.with_name("identity.removed-" + stamp)
    n = 1
    while moved.exists():
        n += 1
        moved = folder.with_name("identity.removed-" + stamp + "-" + str(n))
    brand.get("ext", {}).pop("identity", None)
    brand["updatedAt"] = publish.now_iso()
    folder.rename(moved)
    try:
        paths.write_json(profile, brand)
    except OSError:
        moved.rename(folder)
        raise
    return {"folder": str(moved)}


def product(args, profile, brand):
    doc = saved(profile, brand)
    if args.action != "list":
        folder = identity_path(profile).parent
        images = pictures(doc, folder)
        remaining = [p for p in doc["products"] if normalized(p["name"]) != normalized(args.name)]
        if args.action == "add":
            if len(remaining) >= 12:
                raise Refusal("products", "the identity already holds 12 products")
            row, data, _, _ = picture(args.logo)
            file = args.logo
            if len(data) > LOGO_CAP:
                row, file, data = small_logos({row["id"]: (row, file, data)}, folder)[row["id"]]
            remaining.append(dict(name=args.name, aliases=args.alias, assetId=row["id"], ground=args.ground, show=args.show))
            images[row["id"]] = (row, file, data)
        elif len(remaining) == len(doc["products"]):
            raise Refusal("products", "no saved product with this name", file=str(identity_path(profile)))
        doc["products"] = remaining
        doc["assets"] = [row for k, (row, _, _) in images.items() if k in referenced(doc)]
        check_shape(doc)
        for p in remaining:
            if any(not v.strip() or re.search(r"@|://|www\.", v) for v in [p["name"], *p["aliases"]]):
                raise Refusal("literal")
        store(profile, brand, doc, images, product=True)
    return {"products": doc["products"], "look": I.look_hash(doc)}


def uri(row, data):
    return "data:" + row["mime"] + ";base64," + base64.b64encode(data).decode("ascii")


def small_logos(images, folder):
    """One offline page helper for large marks. Already portable files stay byte-identical."""
    try:
        scaled = studio_page.helper("logos", {k: uri(row, data) for k, (row, _, data) in images.items()})
        result = {}
        for key in images:
            data = base64.b64decode(scaled[key], validate=True)
            if len(data) > LOGO_CAP:
                raise Refusal("homeSize")
            file = "im-" + hashlib.sha256(data).hexdigest()[:20] + ".webp"
            write_picture(folder, {"file": file}, data)
            row = picture(folder / file)[0]
            result[key] = row, folder / file, data
        return result
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as e:
        raise Refusal("homeSize") from e


def home_preview(doc, brand, images):
    spec = read(paths.data_path("look-sample.spec.json"))
    spec.pop("frozen", None)
    spec.pop("sources", None)
    spec["locale"].update({k: v for k, v in brand.get("locale", {}).items() if k in spec["locale"] or k == "uiDialect"})
    spec["slides"] = sample(spec["locale"]["dialect"])[:3]
    if "look" in doc:
        # Match the sample's optional fields to the creator's pages without copying text from a real post.
        step, listing = spec["slides"][1:]
        plain = {k: v for k, v in step.items() if k != "ord"}
        short = dict(plain, body="Start with one task." if spec["locale"]["dialect"] == "en" else "ابدأ بمهمة واحدة.")
        check = dict(type="checklist", title=listing["title"], bullets=[x["title"] for x in listing["items"]])
        ctx = dict(preset=True, base="", dialect=spec["locale"]["dialect"], digits=spec["locale"]["digits"])
        for i, choices in enumerate(((step, plain, short, dict(type="step", title=step["title"])), (listing, check)), 1):
            for candidate in choices:
                if I.choose(candidate, doc["templates"], ctx)[0]:
                    spec["slides"][i] = candidate
                    break
    for i, slide in enumerate(spec["slides"], 1):
        slide.update(n=i, id="s%02d" % i)
    spec["brief"]["topic"] = spec["slides"][0]["headline"]
    spec["brand"] = {"slug": brand["slug"]}
    # Store the picture only once. The panel joins each preview asset to the matching URI by id.
    assets = [{**{key: v for key, v in a.items() if key != "file"},
               "kind": "svg" if a["mime"] == "image/svg+xml" else "image", "aiGenerated": False}
              for a in doc["assets"] if a["id"] in visible_assets(doc)]
    preview, _ = I.compile_post(spec, doc, assets=assets)
    return preview


def home_block(profile, brand):
    """The active, approved look alone. Previous revisions and the render ledger stay local."""
    file = identity_path(profile)
    doc = saved(profile, brand)
    check_shape(doc)
    images = pictures(doc, file.parent)
    large = {p["assetId"]: images[p["assetId"]] for p in doc["products"] if len(images[p["assetId"]][2]) > LOGO_CAP}
    if large:
        # Older catalogues predate small logos. Do not mutate the local catalogue or the cover it shares a file with.
        with tempfile.TemporaryDirectory() as work:
            converted = small_logos(large, Path(work))
        for p in doc["products"]:
            if p["assetId"] in converted:
                row, path, data = converted[p["assetId"]]
                p["assetId"] = row["id"]
                images[row["id"]] = row, path, data
        doc["assets"] = [images[k][0] for k in sorted(referenced(doc))]
    block = {"identity": doc, "pictures": {a["id"]: uri(a, images[a["id"]][2]) for a in doc["assets"]},
             "preview": home_preview(doc, brand, images)}
    original = file.read_bytes().decode("utf8")
    if not large and packed(doc) != original:
        block["original"] = original
    if len(json.dumps(block, ensure_ascii=False, separators=(",", ":")).encode()) > HOME_CAP:
        raise Refusal("homeSize")
    return block


def restore_home(block, profile, brand):
    """Validate the whole package in isolation before installing a single file."""
    if len(json.dumps(block, ensure_ascii=False, separators=(",", ":")).encode()) > HOME_CAP:
        raise Refusal("homeSize")
    doc = block["identity"]
    check_shape(doc)
    ref = pointer(doc)
    if ref != (brand.get("ext") or {}).get("identity") or doc.get("approved", {}).get("look") != ref["hash"]:
        raise Refusal("homeMismatch")
    raw = block.get("original", packed(doc))
    if len(raw.encode()) > SIZE or json.loads(raw.encode(), object_pairs_hook=paths._no_duplicates) != doc:
        raise Refusal("homeMismatch")
    target = identity_path(profile)
    marks = {p["assetId"] for p in doc["products"]}
    with tempfile.TemporaryDirectory() as work:
        for row in doc["assets"]:
            prefix = "data:" + row["mime"] + ";base64,"
            source = block["pictures"][row["id"]]
            if not source.startswith(prefix):
                raise Refusal("picture")
            data = base64.b64decode(source[len(prefix):], validate=True)
            if row["id"] in marks and len(data) > LOGO_CAP:
                raise Refusal("homeSize")
            write_picture(Path(work), row, data)
        verified = pictures(doc, Path(work))
        for row, _, data in verified.values():
            write_picture(target.parent, row, data)
    # The private file may come from a Windows editor. Preserve its exact line endings.
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        stream.write(raw.encode("utf8"))
    try:
        os.replace(stream.name, target)
    finally:
        Path(stream.name).unlink(missing_ok=True)


def write_draft(folder, doc, brand, name="draft.identity.json"):
    doc.pop("approved", None)
    images, info = inspect(doc, folder, brand)
    paths.write_text(folder / name, packed(doc))
    loc = brand.get("locale") or {}
    paths.write_json(
        folder / LEDGER, {"slug": brand.get("slug"), "locale": {k: loc[k] for k in ("dialect", "uiDialect", "digits") if k in loc}}
    )
    return {"file": str((folder / name).resolve()), "name": doc["name"], "look": info["look"], "missing": []}


def change(args, profile, brand):
    src = args.file or identity_path(profile)
    doc = load(src) if args.file else saved(profile, brand)
    check_shape(doc)
    for assignment in args.set:
        key, sep, value = assignment.partition("=")
        parts = key.split(".")
        if "overrides" in parts[:-1]:
            end = parts.index("overrides") + 1
            parts = parts[:end] + [".".join(parts[end:])]
        if not sep or parts[0] not in ("look", "tokens", "chrome", "cover", "closing", "name", "templates"):
            raise Refusal("schema", "invalid --set path: " + key, exit=64)
        try:
            if "overrides" not in parts[:-1] or value == "null":
                value = json.loads(value)
        except ValueError:
            pass
        target = doc
        for part in parts[:-1]:
            target = target[int(part)] if isinstance(target, list) else target.setdefault(part, {})
        if isinstance(target, list):
            target[int(parts[-1])] = value
        elif value is None:
            target.pop(parts[-1], None)
        else:
            target[parts[-1]] = value
    if "look" in doc and (args.photo or args.logo or args.colors):
        raise Refusal("overrides", "preset drafts use look.overrides instead of --photo, --logo or --colors", exit=64)
    if args.colors:
        doc["tokens"]["roles"] = roles([v.strip() for v in args.colors.split(",")])
    if args.closing:
        doc["closing"] = args.closing
    for tid in args.drop_template:
        if not any(t["id"] == tid for t in doc["templates"]):
            raise Refusal("template", tid)
        doc["templates"] = [t for t in doc["templates"] if t["id"] != tid]
        if "look" in doc and doc.get("closing") == tid:
            doc.pop("closing")
    images = pictures(doc, src.parent)
    for key, file in (("logo", args.logo), ("photo", args.photo)):
        if not file:
            continue
        row, data, _, cut = picture(file, photo=key == "photo")
        images[row["id"]] = (row, file, data)
        if key == "logo":
            doc["chrome"].update(logo=row["id"], own="logo+name")
        else:
            kind = args.photo_kind or doc["cover"].get("photoKind")
            if not kind:
                raise Refusal("photo", missing=["photoKind"])
            doc["cover"].pop("face", None)
            doc["cover"].update(photo=row["id"], photoKind=kind)
            if not cut:
                doc["cover"]["variant"] = "id-frame"
    doc["assets"] = []
    for k, (row, _, data) in images.items():
        if k in referenced(doc):
            write_picture(args.out, row, data)
            doc["assets"].append(row)
    return write_draft(args.out, doc, brand)


def from_post(args, brand):
    spec = read(args.spec)
    doc, skipped = recover(spec)
    for a in spec.get("assets", []):
        if a["id"] not in referenced(doc, False):
            continue
        file = unpack_picture(args.out, a["ref"])
        key = a["id"]
        # A portable page may have recompressed a large PNG. Use its actual bytes for the new draft.
        if re.fullmatch(r"im-[0-9a-f]{20}", key) and file.stem != key:
            for obj, k in ((doc["chrome"], "logo"), (doc["cover"], "photo")):
                if obj.get(k) == key:
                    obj[k] = file.stem
            key = file.stem
        row = picture(file, key=key)[0]
        doc["assets"].append(row)
    if own_templates(doc):
        reject_unfit(doc, args.out, brand, skipped)
    result = write_draft(args.out, doc, brand)
    digits = (brand.get("locale") or {}).get("digits", "western")
    result["skipped"] = [{"id": k, "reason": say(dialect(brand), skipped[k], text.convert_digits(str(int(k[1:])), digits))}
                         for k in sorted(skipped)]
    return result


def reject_unfit(doc, folder, brand, skipped):
    """Proof each hand page in its actual preset. Keep no page with a failed render."""
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as work:
        images = pictures(doc, folder)
        args = argparse.Namespace(spec=None, out=Path(work))
        run = demo(args, doc, images, brand, {})
        try:
            result = subprocess.run(
                ["node", str(Path(__file__).with_name("identity_sheet.mjs")), "--proofs"],
                input=json.dumps({"brand": brand, "posts": run["posts"]}), capture_output=True, encoding="utf8",
                timeout=120, check=True,
            )
            proofs_run = json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError) as e:
            raise no_node(e) from e
    blind = isinstance(proofs_run, dict)  # {"noBrowser": true}
    passed = set() if blind else {(p["template"], p["size"]) for p in proofs_run if not p["BLOCK"] and not p["FIX"]}
    failed = {t["id"] for t in own_templates(doc) if any((t["id"], size) not in passed for size in ("min", "max"))}
    for tid in failed:
        skipped[tid.removeprefix("own-")] = "noBrowser" if blind else "proofFailed"
    doc["templates"] = [t for t in doc["templates"] if t["id"] not in failed]
    if doc.get("closing") in failed:
        doc.pop("closing")
        if "look" not in doc:
            doc["closing"] = "closing-a"


def proof_picture(size):
    # Local, type-free still for a picture binding. The page under test never needs a customer's photo.
    w, h = size["width"], size["height"]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d"><rect width="100%%" height="100%%" fill="#E9E2FF"/>'
        '<circle cx="50%%" cy="50%%" r="165" fill="#A893FF"/><circle cx="62%%" cy="48%%" r="90" fill="#302B61"/></svg>'
    ) % (w, h)
    return dict(
        id="proof-media",
        kind="svg",
        ref="data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(),
        mime="image/svg+xml",
        aiGenerated=False,
        **size,
    )


def demo(args, doc, images, brand, info):
    spec = read(args.spec or paths.data_path("look-sample.spec.json"))
    spec.pop("frozen", None)
    spec["approvals"] = {}
    spec["style"] = {"presetId": "identity@1.0", "overrides": {}}
    spec["brand"] = {"slug": brand.get("slug") or "sample", "snapshotHash": canon.hash16(canon.brand_snapshot(brand))}
    loc = spec["locale"]
    loc.update(
        {
            k: v
            for k, v in brand.get("locale", {}).items()
            if k in ("dialect", "digits", "register", "appLanguage", "swipeCue", "uiDialect")
        }
    )
    if not args.spec:
        spec["slides"] = sample(loc["dialect"])
        spec["brief"]["topic"] = spec["slides"][0]["headline"]
        spec.pop("sources", None)
        for i, sl in enumerate(spec["slides"], 1):
            sl.update(id="s%02d" % i, n=i)
    else:
        for sl in spec["slides"]:
            sl.pop("variant", None)
            sl.pop("free", None)
            if sl.get("visual"):
                sl["visual"].pop("signature", None)
    spec.setdefault("ext", {})["identityDemo"] = True
    out, report = compile_design(spec, doc, images)
    posts = []

    def add(name, post, pages, preview=False):
        errors = schema.validate_named("spec", post)
        # A one-side boundary exercises the template even though a published comparison always has two sides.
        if not preview:
            errors = [e for e in errors if not (e["path"] == "/slides/1/sides" and e["keyword"] == "minItems")]
        if errors:
            raise Refusal("schema", errors[0]["path"], errors=errors[:4])
        file = (args.out / (name + ".json")).resolve()
        paths.write_json(file, post)
        posts.append({"file": str(file), "preview": preview, "pages": pages})

    def page(sl):
        return {
            "id": sl["id"],
            "size": "demo",
            "template": (sl.get("free") or {}).get("from", "cover" if sl["type"] == "cover" else "hand").split(":")[0],
        }

    add("demo", out, [page(sl) for sl in out["slides"]], True)
    for t in own_templates(doc):
        for size, slide, dim in proofs(t, doc, loc):
            post = copy.deepcopy(out)
            post["slides"] = [copy.deepcopy(out["slides"][0]), slide]
            if "proof-media" in slide["free"]["html"]:
                post["assets"].append(proof_picture(dim))
            add("proof-" + t["id"] + "-" + size, post, [{"id": "s02", "size": size, "template": t["id"]}])
    return dict(info, posts=posts, pages=[p for post in posts for p in post["pages"]], left=report["left"])


def parser():
    class Parser(argparse.ArgumentParser):
        def error(self, message):
            raise Refusal("schema", message, exit=64)

    common = Parser(add_help=False, argument_default=argparse.SUPPRESS)
    common.add_argument("--dir", type=Path)
    common.add_argument("--format", choices=("json", "text"))
    root = Parser(description=__doc__, parents=[common])
    commands = root.add_subparsers(dest="cmd", required=True)

    def cmd(name, *keys):
        p = commands.add_parser(name, parents=[common])
        for k in keys:
            p.add_argument("--" + k, type=str if k == "slug" else Path, required=True)
        return p

    def source(p, brand=False):
        g = p.add_mutually_exclusive_group(required=True)
        g.add_argument("--file", type=Path)
        g.add_argument("--slug")
        if brand:
            g.add_argument("--brand", type=Path)

    a = cmd("propose", "slug", "out")
    a.add_argument("--count", type=int, choices=[1, 2], default=2)
    a.add_argument("--pair")
    b = cmd("draft", "out")
    source(b)
    b.add_argument("--set", action="append", default=[])
    b.add_argument("--drop-template", action="append", default=[])
    b.add_argument("--closing")
    for p in (a, b):
        p.add_argument("--logo", type=Path)
        p.add_argument("--photo", type=Path)
        p.add_argument("--photo-kind", choices=["person", "object"])
        p.add_argument("--colors")
    cmd("check", "file").add_argument("--brand", type=Path)
    p = cmd("demo", "file", "out")
    p.add_argument("--spec", type=Path)
    p.add_argument("--brand", type=Path)
    p = cmd("save", "slug", "file")
    p.add_argument("--approved", required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--record", type=Path)
    g.add_argument("--via", choices=["page", "post"])
    p.add_argument("--post", type=Path)
    p.add_argument("--demo", type=Path, help="--via page: directory from demo --out (default: draft directory)")
    cmd("show", "slug")
    cmd("clear", "slug")
    cmd("from-post", "spec", "out")
    p = cmd("compile", "spec")
    source(p, True)
    p.add_argument("--product")
    p.add_argument("--signature")
    p.add_argument("--not", dest="avoid", action="append", default=[], metavar="SLIDE=PAGE", help="a page of the look this slide may not take, or SLIDE=hand to drop the one made by hand")
    p.add_argument("--refit", nargs="*", metavar="SLIDE", help="after a change: make again only the pages that no longer hold their slide's words or the drawing named for it, these ones, and those --not names")
    ops = cmd("product").add_subparsers(dest="action", required=True)
    for action in ("add", "remove", "list"):
        p = ops.add_parser(action, parents=[common])
        p.add_argument("--slug", required=True)
        if action != "list":
            p.add_argument("--name", required=True)
        if action == "add":
            p.add_argument("--logo", type=Path, required=True)
            p.add_argument("--alias", action="append", default=[])
            p.add_argument("--ground", choices=["light", "dark"], default="light")
            p.add_argument("--show", choices=["logo", "logo+name", "name"], default="logo+name")
    return root


def context(args):
    root = getattr(args, "dir", None) or (paths.post_workspace(args.spec) if getattr(args, "spec", None) else paths.workspace_dir())
    if getattr(args, "slug", None):
        profile = profile_for(args.slug, root)
        return profile, read(profile)
    if getattr(args, "brand", None):
        return args.brand.resolve(), read(args.brand)
    hint = {}
    if getattr(args, "file", None):
        file = args.file.parent / LEDGER
        if file.is_file():
            hint = read(file)
        elif args.file.parent.name == "identity" and (args.file.parent.parent / "brand.json").is_file():
            hint = read(args.file.parent.parent / "brand.json")
    if getattr(args, "spec", None):
        spec = read(args.spec)
        hint = {"slug": (spec.get("brand") or {}).get("slug"), "locale": spec.get("locale", {})}
    if SLUG.fullmatch(hint.get("slug") or ""):
        file = root / "brands" / hint["slug"] / "brand.json"
        if file.is_file():
            return file, read(file)
    return None, hint


def run(args, profile, brand):
    cmd, lang = args.cmd, dialect(brand)
    if cmd in ("save", "clear", "product"):
        with paths.brand_lock(profile):
            brand = read(profile)
            if cmd == "save":
                result = save(args, profile, brand)
                return result, say(lang, "saved", result["name"])
            if cmd == "clear":
                return clear(profile, brand), say(lang, "clear")
            result = product(args, profile, brand)
            return result, (
                "، ".join(p["name"] for p in result["products"]) or say(lang, "noProducts")
            ) if args.action == "list" else say(lang, "product")
    if cmd == "propose":
        shown = identity_path(profile)
        drafts = proposals(
            brand,
            count=args.count,
            pair=args.pair,
            current=load(shown) if (brand.get("ext") or {}).get("identity") and shown.exists() else None,
            colors=args.colors.split(",") if args.colors else None,
            logo=args.logo,
            photo=args.photo,
            photo_kind=args.photo_kind,
            out=args.out,
        )
        rows = [write_draft(args.out, doc, brand, str(i) + ".identity.json") for i, doc in enumerate(drafts, 1)]
        return {"drafts": rows, "missing": []}, say(lang, "pairReady" if len(rows) == 2 else "draft")
    if cmd == "draft":
        return change(args, profile, brand), say(lang, "draft")
    if cmd == "from-post":
        r = from_post(args, brand)
        return r, " ".join([say(lang, "draft")] + [x["reason"] for x in r["skipped"]])
    if cmd == "show":
        doc = saved(profile, brand)
        if "look" in doc:
            return dict(pointer(doc), name=doc["name"], base=doc["base"], look=I.look_hash(doc),
                        cover=I.cover_of(doc).get("variant", "auto")), doc["name"]
        return dict(
            pointer(doc), name=doc["name"], look=I.look_hash(doc), cover=doc["cover"]["variant"], chrome=doc["chrome"]["arrangement"]
        ), " · ".join([doc["name"], label(lang, doc["chrome"]["arrangement"]), label(lang, I.cover_of(doc).get("variant", "auto"))])
    file = args.file or identity_path(profile)
    doc = load(file) if args.file else saved(profile, brand)
    images, info = inspect(doc, file.parent, brand)
    if cmd == "check":
        return info, say(lang, "ok") + " " + info["look"]
    if cmd == "demo":
        result = demo(args, doc, images, brand, info)
        paths.write_json(args.out / "demo-proof.json", demo_proof(args.out, info))
        return result, say(lang, "draft")
    report = apply_post(args, doc, images, brand)
    report["look"] = info["look"]
    lines = [say(lang, "compile"), doc["name"] if "look" in doc else label(lang, report["cover"])]
    if report["productNotice"]:
        report["productNotice"] = say(lang, "noLogo")
        lines.append(report["productNotice"])

    def num(sid):
        return text.convert_digits(str(int(sid[1:])), brand.get("locale", {}).get("digits", "western"))

    for row in report["slides"]:
        lines.append(num(row["id"]) + " · " + label(lang, row["kind"]))
    for sid in report["kept"] + ([report["signature"]] if report["signature"] else []):
        lines.append(say(lang, "kept", num(sid)))
    for key in ("left", "guessed"):
        lines.extend(say(lang, "native" if key == "left" and "look" in doc else key, num(sid)) for sid in dict.fromkeys(row["id"] for row in report[key]))
    if report["product"]:
        name = report["product"]["name"]
        lines.append(say(lang, "missing", name) if report["missingLogo"] else name)
    return report, "\n".join(lines + [info["look"]])


def main(argv=None):
    paths.ensure_utf8_stdio()
    lang = "eg"
    args = profile = None
    status = 0
    try:
        args = parser().parse_args(argv)
        profile, brand = context(args)
        lang = dialect(brand)
        data, message = run(args, profile, brand)
        result = dict(data, ok=True, message=message)
    except (
        Refusal,
        CSError,
        ValueError,
        OSError,
        KeyError,
        TypeError,
        IndexError,
        AttributeError,
        RecursionError,
        OverflowError,
    ) as e:
        if isinstance(e, Refusal):
            key, detail, data = e.key, e.detail, e.data
        else:
            key, detail, data = "busy" if getattr(e, "code", None) == "E_CONFLICT" else "schema", str(e), {}
        status = data.get("exit", 66 if isinstance(e, FileNotFoundError) else 64 if getattr(e, "code", None) == "E_USAGE" else 65)
        source = data.get("file") or getattr(e, "filename", None)
        if not source and args:
            source = getattr(args, "file", None) or getattr(args, "spec", None) or profile
        errors = data.get("errors") or []
        cause = errors[0].get("message") if errors and isinstance(errors[0], dict) else ""
        reason = ": ".join(str(s) for s in (key, detail, cause or (e.__cause__ if not detail else None)) if s)
        print("%s: %s" % (source or "identity.py", reason.replace("\r", " ").replace("\n", " ")), file=sys.stderr)
        message = say(lang, key)
        result = dict(data, ok=False, error=key, detail=detail, message=message)
    argslist = argv if argv is not None else sys.argv[1:]
    if "--format=json" in argslist or any(a == "--format" and b == "json" for a, b in zip(argslist, argslist[1:])):
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(message)
    return status


if __name__ == "__main__":
    sys.exit(usage.run(main))
