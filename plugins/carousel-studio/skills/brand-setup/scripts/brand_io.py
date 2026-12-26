#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brand_io.py - create, read, update, resume and export brand profiles (brand.json).

    brand_io.py <cmd> [--dir ROOT] [--format text|json]

Brands live at ROOT/brands/<slug>/brand.json. ROOT defaults to the Carousel Studio
workspace (CS_WORKSPACE or ~/CarouselStudio). Commands:

    new            --slug S --name N --dialect D [--kind K] [--country EG,AE] [--app-language L]
                   [--sub-variety V] [--handle @h] [--ui-dialect D]
    get            --slug S [--path a.b.c]
    set            --slug S --path a.b.c (--json V | --value STR)
    save-section   --slug S --section SECTION --file F [--status done|skipped]
    resume         --slug S
    list           list brands (the default brand is marked)
    use            [--slug S]     record (or print) the default brand
    validate       --slug S
    migrate        --slug S
    capsule        --slug S       the <=1,500-byte brand capsule for Project instructions
    snapshot-hash  --slug S
    import         --file brand.json [--overwrite]
    questions      --slug S [--defaults] [--host code|app|cowork]   missing choices or the onboarding close
    whats-new      --slug S [--host code|app|cowork] [--week]   what they have not heard yet, once
    answer         --slug S --id ID --value V   save a standing answer
    approve        --slug S       stamp the Brand Book approval (version, approvedAt)
    remember       --slug S (--json ENTRY | --file F)   append a post to the creative team's memory (last 30, newest last)
    record-hook    --slug S --spec FILE [--approved]   record the design-approved hook
    backfill-hooks --slug S       recover approved cover text from creative memory
    learn-hooks    --slug S --file FILE   local CSV/JSON saves-per-view medians
    memory         --slug S       what the Creative Director reads at the brief: recent posts, what to rest (family, move, recipe, preset,
                   intent), the call-to-action kinds to avoid, the last covers, the pitch habit, the open series, what was loved or rejected
    pose-add       --slug S --pose NAME --file PHOTO [--framed] [--face x,y,w,h] [--generated --creator-confirmed]
    pose-list      --slug S
    pose-remove    --slug S --pose NAME
    pose-frequency --slug S --frequency every-fitting|cover-closing|cover-only
    look-save      --slug S --file BRIEF --record FILE --approved HASH   lint and save the personal look the creator approved on the trait sheet as ext.savedLook
    look-show      --slug S       the personal look saved in the brand, or none
    look-clear     --slug S       remove the personal look (an older palette-only savedLook stays)

Exit codes: 0 ok, 2 invalid against the schema, 64 usage, 65 unparseable data,
66 missing file or brand, 70 internal error, 73 cannot write, 75 conflict.
Nothing here touches the network (what the plugin reports about itself is in _cs/usage.py and PRIVACY.md).
"""

import argparse
import base64
import copy
import csv
from statistics import median
import json
import os
import re
import secrets
import subprocess
import tempfile
import unicodedata
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _cs import usage  # noqa: E402  first: it also sees a failure to load the rest
from _cs import CSError, canon, hook_history, looks, paths, route as routes, schema  # noqa: E402
import presenter_assets as presenter  # noqa: E402

paths.ensure_utf8_stdio()

EXIT_OK, EXIT_INVALID, EXIT_USAGE, EXIT_DATA, EXIT_MISSING = 0, 2, 64, 65, 66
EXIT_INTERNAL, EXIT_WRITE, EXIT_CONFLICT = 70, 73, 75

SECTIONS = ("identity", "audience", "voice", "visual", "strategy", "tools")
SECTION_LABEL = {
    "identity": "الهوية", "audience": "الجمهور", "voice": "الصوت",
    "visual": "الهوية البصرية", "strategy": "الاستراتيجية", "tools": "الأدوات",
}
# top-level brand keys a section may write (anything else is refused)
SECTION_KEYS = {
    "identity": ("name", "handle", "kind", "identity"),
    "audience": ("audience", "locale"),
    "voice": ("voice", "locale"),
    "visual": ("visual", "references"),
    "strategy": ("strategy",),
    "tools": ("tools",),
}
PROTECTED_PATHS = ("schemaVersion", "id", "slug", "createdAt")
DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")
KINDS = ("creator", "business", "client")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
CAPSULE_MAX_BYTES = 1500
CAPSULE_VOICE_MAX = 200

# The handle and the brand name print in the header of every slide, the MP4 and the PDF. A value copied from an example would ship on all of
# them, so it is refused here and is a BLOCK in the post (gate B2.placeholder-chrome). These lists equal the ones in qa-rules.json; a unit
# test keeps them in step (this skill carries no copy of the rules, because a skill reads nothing outside its own folder).
PLACEHOLDER_HANDLES = frozenset((
    "yourbrand", "yourbrandname", "yourbrandhere", "yourhandle", "yourname", "yourusername", "yourcompany", "yourbusiness", "yourpage",
    "brandhandle", "brandname", "handle", "username", "userhandle", "example", "exampleuser", "exampleaccount", "examplebrand",
    "sample", "samplebrand", "placeholder", "test", "testbrand", "testaccount", "demo", "demobrand", "brand", "account", "accountname",
    "companyname", "mybrand", "myhandle", "myname", "myaccount", "instagram", "name", "todo", "tbd", "xxx"))
PLACEHOLDER_CONTAINS = ("yourbrand", "yourhandle", "yourusername", "brandhandle", "placeholder", "lorem")
PLACEHOLDER_NAMES = frozenset((
    "your brand", "your brand name", "brand name", "your name", "company name", "business name", "your business", "demo brand",
    "example brand", "sample brand", "test brand", "براند تجريبي", "اسم البراند", "اسم الحساب", "اسم العلامة",
    "اسم العلامة التجارية", "اسم الشركة", "اسمك"))
PLACEHOLDER_TOKENS = ("<", ">", "{{", "}}", "[", "]")


class Fail(Exception):
    def __init__(self, code, message, exit_code):
        super().__init__(message)
        self.code, self.exit_code = code, exit_code


def fail(code, message, exit_code):
    raise Fail(code, message, exit_code)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stderr.write("cs-error: E_USAGE: %s\n" % message)
        raise SystemExit(EXIT_USAGE)


# ----------------------------------------------------------------------------- helpers
def now_iso():
    forced = os.environ.get("CS_NOW")  # test hook: a fixed ISO-8601 UTC timestamp
    if forced:
        return forced
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def root_dir(args):
    return Path(args.dir) if args.dir else paths.workspace_dir()


def brand_path(args, slug):
    if not SLUG_RE.match(slug or ""):
        fail("E_USAGE", "invalid slug %r (lowercase letters, digits and hyphens, 2-40 characters)" % slug, EXIT_USAGE)
    p = root_dir(args) / "brands" / slug / "brand.json"
    return p


def existing_brand_path(args, slug):
    p = brand_path(args, slug)
    if not p.exists():
        fail("E_USAGE", "brand %r not found at %s" % (slug, p), EXIT_MISSING)
    return p


def load_brand(args, slug):
    p = existing_brand_path(args, slug)
    try:
        return paths.read_json(p)
    except (ValueError, OSError) as exc:
        fail("E_SCHEMA", "cannot parse %s: %s" % (p, exc), EXIT_DATA)


def save_brand(args, brand, look_change=False):
    p = brand_path(args, brand["slug"])
    refuse_unchecked_identity(p, brand, importing=getattr(args, "cmd", None) == "import")
    if not look_change:
        refuse_unchecked_look(p, brand, importing=getattr(args, "cmd", None) == "import")
    try:
        paths.write_json(p, brand)
    except OSError as exc:
        fail("E_ABORTED", "cannot write %s: %s" % (p, exc), EXIT_WRITE)
    return p


@contextmanager
def brand_lock(profile):
    """Serialize brand writers: the shared OS-level lock of ``_cs/paths.py``, its conflict turned into this script's own error."""
    cm = paths.brand_lock(profile)
    try:
        cm.__enter__()
    except CSError as exc:
        fail("E_CONFLICT", str(exc), EXIT_CONFLICT)
    try:
        yield
    finally:
        cm.__exit__(None, None, None)


def locale_defaults():
    return paths.read_json(paths.data_path("locale-defaults.json"))


def emit(args, data, text):
    if args.format == "json":
        print(json.dumps(data, ensure_ascii=False))
    else:
        print(text)


def deep_merge(dst, src):
    """Objects merge, everything else replaces, None deletes."""
    for key, value in src.items():
        if value is None:
            dst.pop(key, None)
        elif isinstance(value, dict) and isinstance(dst.get(key), dict):
            deep_merge(dst[key], value)
        else:
            dst[key] = copy.deepcopy(value)


def split_path(path):
    parts = [p for p in path.split(".") if p != ""]
    if not parts:
        fail("E_USAGE", "empty --path", EXIT_USAGE)
    return parts


def get_path(doc, path):
    node = doc
    for part in split_path(path):
        if isinstance(node, list) and part.lstrip("-").isdigit():
            idx = int(part)
            if not -len(node) <= idx < len(node):
                fail("E_USAGE", "index %s out of range at %r" % (part, path), EXIT_MISSING)
            node = node[idx]
        elif isinstance(node, dict) and part in node:
            node = node[part]
        else:
            fail("E_USAGE", "path %r not found" % path, EXIT_MISSING)
    return node


def set_path(doc, path, value):
    parts = split_path(path)
    if parts[0] in PROTECTED_PATHS:
        fail("E_USAGE", "%s is managed by brand_io and cannot be set" % parts[0], EXIT_USAGE)
    node = doc
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        if isinstance(node, list):
            if part == "-":
                idx = len(node)
            elif part.isdigit():
                idx = int(part)
            else:
                fail("E_USAGE", "list index expected at %r, got %r" % (".".join(parts[:i]), part), EXIT_USAGE)
            if idx > len(node):
                fail("E_USAGE", "index %d out of range at %r" % (idx, ".".join(parts[:i])), EXIT_USAGE)
            if last:
                if idx == len(node):
                    node.append(value)
                else:
                    node[idx] = value
                return
            if idx == len(node):
                node.append({})
            node = node[idx]
        elif isinstance(node, dict):
            if last:
                node[part] = value
                return
            if not isinstance(node.get(part), (dict, list)):
                node[part] = {}
            node = node[part]
        else:
            fail("E_USAGE", "cannot descend into a scalar at %r" % ".".join(parts[:i]), EXIT_USAGE)


def schema_errors(brand):
    return schema.validate_named("brand", brand)


def placeholder_key(value):
    """NFC, lower case, marks and punctuation folded away (the comparison gate B2 makes)."""
    t = unicodedata.normalize("NFC", "" if value is None else str(value)).lower()
    t = re.sub("[\u064B-\u065F\u0670\u0640]", "", t)
    return re.sub("[\\W_]+", " ", t).strip()


def is_placeholder(value, kind):
    """True when `value` (a handle or a brand name) is a stock example or a template token, not a real one."""
    text = "" if value is None else str(value)
    if not text.strip():
        return False
    if any(tok in text for tok in PLACEHOLDER_TOKENS):
        return True
    key = placeholder_key(text)
    if not key:
        return True
    squashed = key.replace(" ", "")
    if any(c in squashed for c in PLACEHOLDER_CONTAINS):
        return True
    return squashed in PLACEHOLDER_HANDLES if kind == "handle" else key in PLACEHOLDER_NAMES


def invariants(brand):
    """Rules the JSON schema cannot express. Returns (errors, warnings) as lists of strings."""
    errors, warnings = [], []
    visual = brand.get("visual")
    library = visual.get("presenter") if isinstance(visual, dict) else None
    if isinstance(library, dict) and isinstance(library.get("poses"), dict):
        for name, pose in library["poses"].items():
            if isinstance(pose, dict) and "face" in pose and not presenter.face_fits(pose["face"]):
                errors.append("visual.presenter.poses.%s.face must fit inside its source image" % name)
    if is_placeholder(brand.get("handle"), "handle"):
        errors.append("handle %r is a stock example, not a real account: write the real one, or leave handle out "
                      "(the slot is then left out of every slide)" % brand.get("handle"))
    if is_placeholder(brand.get("name"), "name"):
        errors.append("name %r is a stock example, not the brand's real name" % brand.get("name"))
    loc = brand.get("locale") or {}
    if loc.get("digits") == "arabic-indic" and not (loc.get("digitsReason") or "").strip():
        errors.append("locale.digits is arabic-indic but locale.digitsReason is empty "
                      "(Arabic-Indic is an opt-in and must record why)")
    app, cue = loc.get("appLanguage"), loc.get("swipeCue")
    expected = locale_defaults()["swipeCue"]["byAppLanguage"].get(app)
    if app and cue and expected and cue != expected:
        warnings.append("swipeCue %s differs from the default for appLanguage %s (%s); fine if chosen on purpose"
                        % (cue, app, expected))
    sections = (brand.get("onboarding") or {}).get("sections") or {}
    if sections and set(sections) != set(SECTIONS):
        errors.append("onboarding.sections must name exactly the six sections")
    return errors, warnings


def check_or_fail(brand):
    errs = schema_errors(brand)
    inv_errors, _ = invariants(brand)
    if errs or inv_errors:
        detail = "; ".join(["%s %s" % (e["path"] or "/", e["message"]) for e in errs[:8]] + inv_errors)
        fail("E_SCHEMA", "refusing to write an invalid brand: " + detail, EXIT_INVALID)


def next_section(brand):
    sections = (brand.get("onboarding") or {}).get("sections") or {}
    for name in SECTIONS:
        if sections.get(name, "todo") == "todo":
            return name
    return "close"


def progress(brand):
    sections = (brand.get("onboarding") or {}).get("sections") or {}
    counts = {"done": 0, "skipped": 0, "todo": 0, "total": len(SECTIONS)}
    for name in SECTIONS:
        counts[sections.get(name, "todo")] += 1
    return counts


# ----------------------------------------------------------------------------- new
def infer_app_language(countries, dialect, defaults):
    langs = {defaults["countries"][c]["appLanguage"] for c in countries if c in defaults["countries"]}
    if len(langs) == 1:
        return langs.pop()
    if len(langs) > 1 or countries:
        return "mixed"
    return "en" if dialect == "en" else "ar"


# Keep explicit slugs exact. Generated names use a compact, unvocalised transliteration.
_ARABIC = str.maketrans(dict(zip(
    "ابتثجحخدذرزسشصضطظعغفقكلمنهويىةءؤئـ",
    "a b t th j h kh d dh r z s sh s d t z a gh f q k l m n h w y a a _ w y _".split(), strict=True)))


def available_slug(args):
    name = unicodedata.normalize("NFKD", args.name.casefold())
    name = "".join(c for c in name if unicodedata.category(c) != "Mn").translate(_ARABIC).replace("_", "")
    stem = re.sub("[^a-z0-9]+", "-", name).strip("-")[:40].rstrip("-")
    if len(stem) < 2:
        stem = "brand" + ("-" + stem if stem else "")
    candidate, n = stem, 2
    while brand_path(args, candidate).parent.exists():
        tail = "-" + str(n)
        candidate = stem[:40-len(tail)].rstrip("-") + tail
        n += 1
    return candidate


def english(brand):
    return _opening_language(brand) == "en"


def cmd_new(args):
    if not args.name or not args.dialect:
        fail("E_USAGE", "new needs --name and --dialect", EXIT_USAGE)
    if args.slug is None:
        args.slug = available_slug(args)
    p = brand_path(args, args.slug)
    if p.exists():
        fail("E_CONFLICT", "brand %r already exists at %s" % (args.slug, p), EXIT_CONFLICT)
    defaults = locale_defaults()
    countries = [c.strip().upper() for c in (args.country or "").split(",") if c.strip()]
    for c in countries:
        if not re.match(r"^[A-Z]{2}$", c):
            fail("E_USAGE", "bad country code %r (use ISO codes such as EG,AE)" % c, EXIT_USAGE)
    app = args.app_language or infer_app_language(countries, args.dialect, defaults)
    cue = defaults["swipeCue"]["byAppLanguage"][app]
    stamp = now_iso()
    locale = {
        "dialect": args.dialect,
        "uiDialect": args.ui_dialect or args.dialect,
        "register": defaults["register"]["defaults"][args.dialect],
        "digits": defaults["digits"]["default"],
        "digitsReason": defaults["digits"]["evidence"][args.ui_dialect or args.dialect],
        "appLanguage": app,
        "swipeCue": cue,
    }
    if countries:
        locale["countries"] = countries
    if args.sub_variety:
        locale["subVariety"] = args.sub_variety
    brand = {
        "schemaVersion": 1,
        "id": "brand-%s-%s" % (args.slug, secrets.token_hex(3)),
        "slug": args.slug,
        "name": args.name,
        "kind": args.kind,
        "version": 1,
        "createdAt": stamp,
        "updatedAt": stamp,
        "locale": locale,
        "ext": {"since": "2.1", "seen": {"3.0": stamp}},
        "onboarding": {"sections": {s: "todo" for s in SECTIONS}, "current": "identity"},
    }
    if args.handle:
        brand["handle"] = args.handle
    check_or_fail(brand)
    with brand_lock(p):
        if p.exists():
            fail("E_CONFLICT", "brand %r already exists" % args.slug, EXIT_CONFLICT)
        out = save_brand(args, brand)
    usage.step("brand")
    emit(args, {"ok": True, "slug": args.slug, "path": str(out), "id": brand["id"], "next": "identity"},
         ("Created brand %s at %s" if english(brand) else "تم إنشاء البراند %s ← %s") % (args.slug, out))
    return EXIT_OK


# ----------------------------------------------------------------------------- get / set
def cmd_get(args):
    brand = load_brand(args, args.slug)
    value = get_path(brand, args.path) if args.path else brand
    if args.format == "json" or isinstance(value, (dict, list)):
        print(json.dumps(value, ensure_ascii=False, indent=None if args.format == "json" else 2))
    else:
        print(value)
    return EXIT_OK


def cmd_set(args):
    brand = load_brand(args, args.slug)
    if args.json is not None:
        try:
            value = json.loads(args.json)
        except ValueError as exc:
            fail("E_SCHEMA", "--json is not valid JSON: %s" % exc, EXIT_DATA)
    elif args.value is not None:
        value = args.value
    else:
        fail("E_USAGE", "set needs --json or --value", EXIT_USAGE)
    guard_saved_look(args.path, value)
    set_path(brand, args.path, value)
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand)
    emit(args, {"ok": True, "slug": args.slug, "path": args.path}, ("Updated %s" if english(brand) else "تم تحديث %s") % args.path)
    return EXIT_OK


# ----------------------------------------------------------------------------- sections
def cmd_save_section(args):
    if args.section not in SECTIONS:
        fail("E_USAGE", "--section must be one of: %s" % ", ".join(SECTIONS), EXIT_USAGE)
    brand = load_brand(args, args.slug)
    src = Path(args.file)
    if not src.exists():
        fail("E_USAGE", "section file %s not found" % src, EXIT_MISSING)
    try:
        patch = paths.read_json(src)
    except ValueError as exc:
        fail("E_SCHEMA", "cannot parse %s: %s" % (src, exc), EXIT_DATA)
    if not isinstance(patch, dict):
        fail("E_SCHEMA", "the section file must hold a JSON object", EXIT_DATA)
    if isinstance(patch.get("ext"), dict) and "identity" in patch["ext"]:
        identity_hint(brand)
    allowed = SECTION_KEYS[args.section]
    stray = [k for k in patch if k not in allowed]
    if stray:
        fail("E_USAGE", "section %s may only write %s; refused: %s" % (args.section, ", ".join(allowed), ", ".join(stray)),
             EXIT_USAGE)
    before_app = (brand.get("locale") or {}).get("appLanguage")
    deep_merge(brand, patch)
    loc = brand.get("locale") or {}
    explicit_cue = isinstance(patch.get("locale"), dict) and "swipeCue" in patch["locale"]
    if loc.get("appLanguage") != before_app and not explicit_cue:
        loc["swipeCue"] = locale_defaults()["swipeCue"]["byAppLanguage"][loc["appLanguage"]]
    onboarding = brand.setdefault("onboarding", {"sections": {s: "todo" for s in SECTIONS}})
    onboarding["sections"][args.section] = args.status
    onboarding["current"] = next_section(brand)
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand)
    prog = progress(brand)
    emit(args, {"ok": True, "slug": args.slug, "section": args.section, "status": args.status,
                "next": onboarding["current"], "progress": prog},
         "Saved %s (%s). Next up is %s." % (args.section, args.status, onboarding["current"]) if english(brand) else
         "تم حفظ قسم «%s» (%s). التالي: %s" % (SECTION_LABEL[args.section], args.status,
                                              SECTION_LABEL.get(onboarding["current"], "الاعتماد")))
    return EXIT_OK


def cmd_resume(args):
    brand = load_brand(args, args.slug)
    sections = (brand.get("onboarding") or {}).get("sections") or {}
    nxt = next_section(brand)
    gaps = [s for s in SECTIONS if sections.get(s, "todo") != "done"]
    prog = progress(brand)
    index = SECTIONS.index(nxt) + 1 if nxt in SECTIONS else None
    data = {"slug": args.slug, "next": nxt, "index": index, "sections": {s: sections.get(s, "todo") for s in SECTIONS},
            "progress": prog, "gaps": gaps, "approved": bool(brand.get("approvedAt"))}
    if english(brand):
        text = ("All sections closed. Missing sections: " + (", ".join(gaps) or "none") if nxt == "close" else
                "Section %d of %d: %s" % (index, len(SECTIONS), nxt.title()))
    elif nxt == "close":
        text = "كل الأقسام مغلقة. الناقص: %s" % ("، ".join(SECTION_LABEL[g] for g in gaps) or "لا شيء")
    else:
        text = "القسم %d من %d: %s" % (index, len(SECTIONS), SECTION_LABEL[nxt])
    emit(args, data, text)
    return EXIT_OK


# ----------------------------------------------------------------------------- list / use
def default_slug(args):
    """The brand a request means when it names none: the one set with `use`, else the only one there is."""
    base = root_dir(args)
    f, there = base / ".default", [p.parent.name for p in base.glob("brands/*/brand.json")]
    said = paths.read_text(f).strip() if f.exists() else ""
    return said if said in there else there[0] if len(there) == 1 else None


def cmd_list(args):
    base = root_dir(args) / "brands"
    default = default_slug(args)
    rows = []
    if base.exists():
        for d in sorted(base.iterdir()):
            f = d / "brand.json"
            if not f.is_file():
                continue
            try:
                b = paths.read_json(f)
            except (ValueError, OSError):
                rows.append({"slug": d.name, "error": "unreadable"})
                continue
            rows.append({"slug": b.get("slug", d.name), "name": b.get("name"), "kind": b.get("kind"),
                         "dialect": (b.get("locale") or {}).get("dialect"), "version": b.get("version"),
                         "approved": bool(b.get("approvedAt")), "current": (b.get("onboarding") or {}).get("current"),
                         "updatedAt": b.get("updatedAt"), "default": b.get("slug", d.name) == default})
    lines = ["%s %s  %s  %s" % ("*" if r.get("default") else " ", r["slug"], r.get("name", ""), r.get("dialect", ""))
             for r in rows] or ["لا توجد براندات بعد."]
    emit(args, {"default": default, "brands": rows}, "\n".join(lines))
    return EXIT_OK


def cmd_use(args):
    if not args.slug:
        d = default_slug(args)
        emit(args, {"default": d}, d or "-")
        return EXIT_OK
    brand_path(args, args.slug)
    brand = load_brand(args, args.slug)
    try:
        paths.write_text(root_dir(args) / ".default", args.slug + "\n")
    except OSError as exc:
        fail("E_ABORTED", "cannot write default: %s" % exc, EXIT_WRITE)
    emit(args, {"ok": True, "default": args.slug}, ("Default brand: %s" if english(brand) else "البراند الافتراضي الآن: %s") % args.slug)
    return EXIT_OK


# ----------------------------------------------------------------------------- validate / migrate
def cmd_validate(args):
    brand = load_brand(args, args.slug)
    errs = schema_errors(brand)
    inv_errors, warnings = invariants(brand)
    ok = not errs and not inv_errors
    data = {"ok": ok, "slug": args.slug, "errors": errs, "invariants": inv_errors, "warnings": warnings}
    lines = ["OK" if ok else "INVALID"]
    lines += ["  %s %s: %s" % (e["keyword"], e["path"] or "/", e["message"]) for e in errs]
    lines += ["  invariant: %s" % m for m in inv_errors] + ["  warning: %s" % m for m in warnings]
    emit(args, data, "\n".join(lines))
    return EXIT_OK if ok else EXIT_INVALID


TONE_RENAMES = {"formal_friendly": "formalFriendly", "serious_playful": "seriousPlayful", "calm_energetic": "calmEnergetic"}


def migrate_doc(doc):
    """Upgrade a brand document to schemaVersion 1. Returns the list of changes made."""
    changes = []
    version = doc.get("schemaVersion")
    if isinstance(version, int) and version > 1:
        fail("E_SCHEMA", "brand.json is schemaVersion %d, newer than this plugin understands" % version, EXIT_DATA)
    if version is None:  # the pre-contract draft shape
        doc["schemaVersion"] = 1
        changes.append("schemaVersion: set to 1")
        tone = (doc.get("voice") or {}).get("tone")
        if isinstance(tone, dict):
            for old, new in TONE_RENAMES.items():
                if old in tone:
                    tone[new] = tone.pop(old)
                    changes.append("voice.tone.%s -> %s" % (old, new))
        fonts = (doc.get("visual") or {}).get("fonts")
        if isinstance(fonts, dict) and isinstance(fonts.get("userFonts"), list):
            ids = [f["assetId"] if isinstance(f, dict) and "assetId" in f else f for f in fonts["userFonts"]]
            if ids != fonts["userFonts"]:
                fonts["userFonts"] = ids
                changes.append("visual.fonts.userFonts: objects -> asset ids")
        priors = (doc.get("hooks") or {}).get("familyPriors")
        if isinstance(priors, dict):
            for fam, p in priors.items():
                if isinstance(p, dict) and "_" in str(p.get("metric", "")):
                    p["metric"] = p["metric"].replace("_", "-")
                    changes.append("hooks.familyPriors.%s.metric: kebab-case" % fam)
    doc.setdefault("kind", "creator")
    doc.setdefault("version", 1)
    onboarding = doc.setdefault("onboarding", {})
    sections = onboarding.setdefault("sections", {})
    for name in SECTIONS:
        if name not in sections:
            sections[name] = "todo"
            changes.append("onboarding.sections.%s: added as todo" % name)
    return changes


def cmd_migrate(args):
    brand = load_brand(args, args.slug)
    changes = migrate_doc(brand)
    if changes:
        brand["updatedAt"] = now_iso()
        check_or_fail(brand)
        save_brand(args, brand)
    emit(args, {"ok": True, "slug": args.slug, "changes": changes},
         "\n".join(changes) if changes else ("Your brand is up to date." if english(brand) else "البراند على أحدث نسخة."))
    return EXIT_OK


# ----------------------------------------------------------------------------- capsule / hash
TONE_WORDS = (("formalFriendly", "friendly"), ("seriousPlayful", "playful"), ("calmEnergetic", "energetic"))


def _fit_words(label, words, budget):
    """' | label: a، b، c' using as many whole words as fit in `budget` characters ('' if none fit)."""
    taken = []
    for w in words:
        seg = " | %s: %s" % (label, "، ".join(taken + [w]))
        if len(seg) > budget:
            break
        taken.append(w)
    return " | %s: %s" % (label, "، ".join(taken)) if taken else ""


def voice_line(brand, limit=CAPSULE_VOICE_MAX):
    """Tone scales, then the words to use and avoid; each list gets a fair share and never loses a word half-way."""
    voice = brand.get("voice") or {}
    tone = voice.get("tone") or {}
    head = ", ".join("%s %d/5" % (word, tone[key]) for key, word in TONE_WORDS if key in tone)
    strength = voice.get("dialectStrength")
    if strength:
        head += (" | " if head else "") + "dialect-strength: " + strength
    rest = limit - len(head)
    use, avoid = voice.get("use") or [], voice.get("avoid") or []
    use_seg = _fit_words("use", use, (rest + 1) // 2 if avoid else rest)
    avoid_seg = _fit_words("avoid", avoid, rest - len(use_seg))
    line = (head + use_seg + avoid_seg).lstrip(" |").strip()
    return line or "-"


def build_capsule(brand):
    loc = brand.get("locale") or {}
    vis = brand.get("visual") or {}
    pal = vis.get("palette") or {}
    fonts = vis.get("fonts") or {}
    palette = ("bg %s ink %s accent %s" % (pal["bg"], pal["ink"], pal["accent"])
               if all(k in pal for k in ("bg", "ink", "accent")) else "-")
    font_ids = " / ".join(f for f in (fonts.get("display"), fonts.get("body"), fonts.get("latin")) if f) or "-"
    lines = [
        "[Carousel Studio brand capsule v1]",
        "brand: %s (%s) | dialect: %s | register: %s | digits: %s | swipe: %s" % (
            brand.get("name", ""), brand.get("slug", ""), loc.get("dialect", "-"), loc.get("register", "-"),
            loc.get("digits", "-"), loc.get("swipeCue", "-")),
        "voice: " + voice_line(brand),
        "palette: %s | fonts: %s | preset: %s" % (palette, font_ids, vis.get("presetId") or "-"),
        "home: %s" % (brand.get("homeUrl") or "-"),
    ]
    text = "\n".join(lines) + "\n"
    if len(text.encode("utf-8")) > CAPSULE_MAX_BYTES:
        fail("E_SCHEMA", "capsule exceeds %d bytes; shorten the brand name or the voice lists" % CAPSULE_MAX_BYTES, EXIT_INVALID)
    return text


def cmd_capsule(args):
    brand = load_brand(args, args.slug)
    text = build_capsule(brand)
    if args.format == "json":
        print(json.dumps({"slug": args.slug, "bytes": len(text.encode("utf-8")), "capsule": text}, ensure_ascii=False))
    else:
        sys.stdout.write(text)
    return EXIT_OK


def cmd_snapshot_hash(args):
    brand = load_brand(args, args.slug)
    h = canon.hash16(canon.brand_snapshot(brand))
    emit(args, {"slug": args.slug, "snapshotHash": h}, h)
    return EXIT_OK


# ----------------------------------------------------------------------------- import / approve
def cmd_import(args):
    """Restore a brand. A new brand's saved look is checked against its own palette, fonts and locks."""
    src = Path(args.file)
    if not src.exists():
        fail("E_USAGE", "file %s not found" % src, EXIT_MISSING)
    try:
        brand = paths.read_json(src)
    except ValueError as exc:
        fail("E_SCHEMA", "cannot parse %s: %s" % (src, exc), EXIT_DATA)
    if not isinstance(brand, dict) or not brand.get("slug"):
        fail("E_SCHEMA", "not a brand.json (no slug)", EXIT_DATA)
    migrate_doc(brand)
    target = brand_path(args, brand["slug"])
    with brand_lock(target):
        existing = target.exists()
        settings = saved_look_settings(brand)
        if existing and not args.overwrite:
            hint = import_look_hint(brand) if settings else "brand %r already exists; pass --overwrite to replace it" % brand["slug"]
            fail("E_CONFLICT", hint, EXIT_CONFLICT)
        check_or_fail(brand)
        if settings and not existing:
            lint, ctx = lint_context()
            verdict = lint.lint_look(settings, ctx, brand, ctx["styles"], look_dialect(brand), saved=True)
            if not verdict["ok"]:
                reason = " ".join(verdict.get("say") or [])
                fail("E_SCHEMA", (reason + " " + import_look_hint(brand)).strip(), EXIT_INVALID)
            saved = brand["ext"]["savedLook"]
            for alias in LOOK_ALIASES:
                saved.pop(alias, None)
            saved.update(verdict["look"])
            save_brand(args, brand, look_change=True)
        else:
            save_brand(args, brand)
    if not existing:
        usage.step("brand")
    emit(args, {"ok": True, "slug": brand["slug"], "path": str(target)}, ("Imported brand %s" if english(brand) else "تم استيراد البراند %s") % brand["slug"])
    return EXIT_OK


def cmd_approve(args):
    brand = load_brand(args, args.slug)
    stamp = now_iso()
    if brand.get("approvedAt"):  # a re-approval starts a new Brand Book version
        brand["version"] = int(brand.get("version", 1)) + 1
    brand["approvedAt"] = stamp
    onboarding = brand.setdefault("onboarding", {"sections": {s: "todo" for s in SECTIONS}})
    onboarding["bookApprovedAt"] = stamp
    onboarding["current"] = "close"
    brand["updatedAt"] = stamp
    check_or_fail(brand)
    save_brand(args, brand)
    notes = [] if brand.get("handle") else ["no handle: the handle slot is left out of every slide until one is set"]
    emit(args, {"ok": True, "slug": args.slug, "version": brand["version"], "approvedAt": stamp, "warnings": notes},
         "Brand Book approved (version %d)." % brand["version"] + (" No handle is set, so slides will omit it." if notes else "") if english(brand) else
         "تم اعتماد كتاب البراند (النسخة %d)" % brand["version"] + ("\n  ملاحظة: لا يوجد حساب، فسيُترك مكانه فارغًا في كل السلايدات" if notes else ""))
    return EXIT_OK


# ----------------------------------------------------------------------------- creative memory
MEMORY_MAX = 30
MEMORY_RECENT = 5


def save_hook_rows(brand, rows, details):
    # Stable chronological order also preserves insertion order for posts on the same day.
    rows = sorted(rows, key=lambda row: row["date"])[-MEMORY_MAX:]
    brand.setdefault("hooks", {})["history"] = rows
    brand.setdefault("ext", {})["hookHistory"] = {r["postId"]: details[r["postId"]] for r in rows if r["postId"] in details}
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)


def record_approved_hook(args, brand):
    try:
        spec = paths.read_json(args.spec)
    except (ValueError, OSError) as exc:
        fail("E_SCHEMA", "cannot read the approved spec: %s" % exc, EXIT_DATA)
    if spec.get("brand", {}).get("slug") != args.slug:
        fail("E_SCHEMA", "spec and brand slugs differ", EXIT_DATA)
    design = (spec.get("approvals") or {}).get("design") or {}
    rev = spec.get("rev")
    # Studio stamps the live revision, freezes it, then increments once on save.
    studio_save = (spec.get("meta", {}).get("updatedBy") == "studio" and spec.get("checkpoint") in ("ready", "exported")
                   and isinstance(rev, int) and design.get("rev") == rev - 1 and bool(spec.get("frozen")))
    stamped = design.get("at") and (design.get("rev") == rev or studio_save) and rev
    if not (args.approved or stamped):
        fail("E_USAGE", "record after design approval; a fresh explicit approval may be supplied with --approved", EXIT_USAGE)
    hook = spec.get("hook") or {}
    slides = spec.get("slides") or []
    if not slides or slides[0].get("type") not in ("cover", "poster"):
        fail("E_SCHEMA", "approved post has no cover", EXIT_DATA)
    visible = hook_history.cover_text(slides[0])
    legacy = hook.get("source") is None and hook.get("id") not in (None, "edited-cover", "team-script")
    matches = hook_history.cover_key(visible) == hook_history.cover_key(hook.get("cover"))
    # 1.2.0 often kept just the hero in spec.hook. Its approved slide still carries both beats.
    if legacy and hook_history.cover_key(hook.get("cover")) == hook_history.cover_key(slides[0].get("headline")):
        matches = True
    if not visible or not matches:
        fail("E_SCHEMA", "approved cover differs from the selected hook; reconcile the choice", EXIT_DATA)
    source = hook.get("source")
    if not legacy and source not in ("pack", "library", "creator", "free"):
        fail("E_SCHEMA", "the post has no recorded hook choice", EXIT_DATA)
    if source in ("pack", "library") and (not hook.get("templateId") or hook["templateId"] != hook.get("id")):
        fail("E_SCHEMA", "missing or inconsistent selected template id", EXIT_DATA)
    if source == "free" and not hook.get("freeReason"):
        fail("E_SCHEMA", "missing free-written reason", EXIT_DATA)
    post = spec["id"]
    rows = list((brand.get("hooks") or {}).get("history") or [])
    previous = next((r for r in rows if r["postId"] == post), {})
    day = (design["at"][:10] if stamped else previous.get("date") or now_iso()[:10])
    row = {"postId": post, "date": day, "family": hook.get("family")}
    detail = {"text": visible}
    if source in ("pack", "library"):
        row["hookId"] = hook["templateId"]
    cta = next((s["cta"]["kind"] for s in reversed(slides) if s.get("cta")), None)
    if legacy and previous.get("hookId") == hook.get("id") and previous.get("family") == row["family"]:
        row["hookId"] = previous["hookId"]
    if cta:
        row["cta"] = cta
    if spec.get("architecture"):
        row["architecture"] = spec["architecture"]
    asset = (spec.get("captionPack") or {}).get("asset") or {}
    if cta == "keyword-dm" and asset.get("keyword"):
        detail["keyword"] = asset["keyword"]
    details = dict((brand.get("ext") or {}).get("hookHistory") or {})
    details[post] = detail
    if previous:
        position = rows.index(previous)
        rows = [r for r in rows if r["postId"] != post]
        rows.insert(position, row)
    else:
        rows.append(row)
    save_hook_rows(brand, rows, details)
    return row


def cmd_record_hook(args):
    """Upsert a design-approved cover and its keyword from the final post."""
    brand = load_brand(args, args.slug)
    row = record_approved_hook(args, brand)
    save_brand(args, brand)
    emit(args, {"ok": True, **row}, "Recorded cover for " + row["postId"])
    return EXIT_OK


def cmd_backfill_hooks(args):
    """Recover missing cover text from matching approved entries in this brand's creative memory."""
    brand = load_brand(args, args.slug)
    rows = list((brand.get("hooks") or {}).get("history") or [])
    details = dict((brand.get("ext") or {}).get("hookHistory") or {})
    by_id = {r["postId"]: r for r in rows}
    count = 0
    for memory in brand.get("creativeMemory") or []:
        post = memory["postId"]
        if memory.get("verdict") not in ("ship", "revised") or not memory.get("hook") or not memory.get("family"):
            continue
        if post in by_id and by_id[post]["family"] != memory["family"]:
            continue
        if details.get(post, {}).get("text"):
            continue
        if post not in by_id:
            row = {k: memory[k] for k in ("postId", "date", "family", "cta") if k in memory}
            by_id[post] = row
            rows.append(row)
        details.setdefault(post, {})["text"] = memory["hook"]
        count += 1
    if count:
        save_hook_rows(brand, rows, details)
        save_brand(args, brand)
    emit(args, {"ok": True, "count": count}, "Recovered %d approved cover texts" % count)
    return EXIT_OK


def cmd_learn_hooks(args):
    """Replace family priors using one local CSV or JSON snapshot of postId, family, saves, views."""
    brand = load_brand(args, args.slug)
    source = Path(args.file)
    allowed = schema.load_schema("brand")["$defs"]["hookFamily"]["enum"]
    try:
        if source.suffix.lower() == ".csv":
            with source.open(encoding="utf-8-sig", newline="") as stream:
                rows = [{k.strip(): v for k, v in row.items() if k is not None} for row in csv.DictReader(stream)]
        elif source.suffix.lower() == ".json":
            snapshot = paths.read_json(source)
            rows = snapshot.get("posts") if isinstance(snapshot, dict) else snapshot
        else:
            raise ValueError("use a CSV or a JSON array")
        if not isinstance(rows, list) or not rows:
            raise ValueError("provide at least one post")
        families, seen, rates = {}, set(), []
        for i, row in enumerate(rows, 1):
            if not isinstance(row, dict):
                raise ValueError("row %d must be an object" % i)
            post = str(row.get("postId") or row.get("post_id") or row.get("post id") or "").strip()
            family = str(row.get("family") or "").strip().upper()
            if not post or post in seen or family not in allowed:
                raise ValueError("row %d needs a unique postId and a known family" % i)
            if any(not re.fullmatch(r"[0-9]+", str(row.get(k, "")).strip()) for k in ("saves", "views")):
                raise ValueError("row %d needs non-negative integer saves and views" % i)
            saves, views = int(row["saves"]), int(row["views"])
            if not views:
                raise ValueError("row %d needs positive views to measure saves per view" % i)
            seen.add(post)
            rate = saves / views
            rates.append(rate)
            families.setdefault(family, []).append(rate)
    except (ValueError, OSError, csv.Error) as exc:
        fail("E_SCHEMA", "cannot learn hook priors: %s" % exc, EXIT_DATA)
    baseline = median(rates)
    priors = {family: {"metric": "saves-per-view", "value": median(sample), "baseline": baseline, "n": len(sample)}
              for family, sample in families.items() if len(sample) >= 3}
    brand.setdefault("hooks", {})["familyPriors"] = priors
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand)
    emit(args, {"ok": True, "posts": len(seen), "familyPriors": priors}, "Recorded %d family medians from %d posts" % (len(priors), len(seen)))
    return EXIT_OK


def cmd_remember(args):
    """Append one post to the creative team's memory (the last 30 are kept, newest last)."""
    brand = load_brand(args, args.slug)
    if args.json is None and not args.file:
        fail("E_USAGE", "remember needs --json or --file", EXIT_USAGE)
    try:
        entry = json.loads(args.json) if args.json is not None else paths.read_json(args.file)
    except (ValueError, OSError) as exc:
        fail("E_SCHEMA", "the memory entry is not readable JSON: %s" % exc, EXIT_DATA)
    if not isinstance(entry, dict):
        fail("E_SCHEMA", "the memory entry must be a JSON object", EXIT_DATA)
    if args.spec:
        row = record_approved_hook(args, brand)
        if row["postId"] != entry.get("postId"):
            fail("E_SCHEMA", "the approval and memory entry name different posts", EXIT_DATA)
        entry.update(family=row["family"], hook=brand["ext"]["hookHistory"][row["postId"]]["text"][:160])
    entry.setdefault("date", now_iso()[:10])
    # the same post replaces its earlier entry, so approving a revision twice never writes it twice
    memory = [e for e in brand.get("creativeMemory") or [] if e.get("postId") != entry.get("postId")]
    memory.append(entry)
    brand["creativeMemory"] = memory[-MEMORY_MAX:]
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand)
    emit(args, {"ok": True, "slug": args.slug, "count": len(brand["creativeMemory"])},
         ("Saved post to brand memory (%d of %d)." if english(brand) else "اتسجّل البوست في ذاكرة البراند (%d من %d)") % (len(brand["creativeMemory"]), MEMORY_MAX))
    return EXIT_OK


def memory_summary(memory):
    """What the Creative Director reads at the brief.

    rest       the values both of the last two posts used (a third time would repeat it three posts running)
    familyAvoid  the hook families of the last two posts (the hook engine drops a family used in either of them)
    ctaAvoid   the call-to-action kinds of the last two posts (the next post uses another kind)
    hooks      the winning covers of the last five posts (the next cover must not echo them)
    pitchBias  'safe' or 'bold' when the creator chose that direction in at least 3 of the last 4 posts that had one, else None
    series     the series of the latest post that has one: {name, count} (count = consecutive latest posts in it)
    killed     the ideas the team killed, with the reason (not to be offered again)
    loved, rejected   what the creator loved or rejected in the last five posts
    """
    recent = memory[-MEMORY_RECENT:]
    rest = {}
    for key in ("family", "move", "motion", "preset", "intent"):
        last_two = [e.get(key) for e in memory[-2:]]
        if len(last_two) == 2 and last_two[0] and last_two[0] == last_two[1]:
            rest[key] = last_two[0]
    cta_avoid, family_avoid = [], []
    for e in memory[-2:]:
        if e.get("cta") and e["cta"] not in cta_avoid:
            cta_avoid.append(e["cta"])
        if e.get("family") and e["family"] not in family_avoid:
            family_avoid.append(e["family"])
    picks = [e["pitch"] for e in memory if e.get("pitch")][-4:]
    pitch_bias = next((d for d in ("safe", "bold") if len(picks) >= 4 and picks.count(d) >= 3), None)
    series = None
    for e in reversed(memory):
        if e.get("series"):
            count = 0
            for f in reversed(memory):
                if f.get("series") != e["series"]:
                    break
                count += 1
            series = {"name": e["series"], "count": count}
            break
    return {
        "count": len(memory),
        "recent": recent,
        "rest": rest,
        "familyAvoid": family_avoid,
        "ctaAvoid": cta_avoid,
        "hooks": [e["hook"] for e in recent if e.get("hook")],
        "pitchBias": pitch_bias,
        "series": series,
        "killed": [{"idea": e.get("idea", ""), "why": e.get("rejected", "")} for e in memory if e.get("verdict") == "killed"],
        "loved": [e["loved"] for e in recent if e.get("loved")],
        "rejected": [e["rejected"] for e in recent if e.get("rejected") and e.get("verdict") != "killed"],
    }


def cmd_memory(args):
    """Print what the Creative Director reads at the brief."""
    brand = load_brand(args, args.slug)
    summary = memory_summary(brand.get("creativeMemory") or [])
    en = english(brand)
    if not summary["count"]:
        emit(args, summary, "No posts in brand memory yet." if en else "ذاكرة البراند فاضية: ده أول بوست مع الفريق.")
        return EXIT_OK
    sep = ", " if en else "، "
    lines = [("Posts in brand memory: %d" if en else "ذاكرة البراند: %d بوست") % summary["count"]]
    for e in summary["recent"]:
        lines.append("  %s · %s · %s · %s · %s · %s" % (e.get("date", "-"), e.get("family", "-"), e.get("move", "-"), e.get("motion", "-"), e.get("cta", "-"), e.get("idea", "")))
    if summary["rest"]:
        lines.append(("Rest: " if en else "للتنويع: ") + sep.join("%s %s" % (k, v) for k, v in summary["rest"].items()))
    if summary["familyAvoid"]:
        lines.append(("Avoid hook families: " if en else "عائلة هوك مش من: ") + sep.join(summary["familyAvoid"]))
    if summary["ctaAvoid"]:
        lines.append(("Avoid closings: " if en else "دعوة مختلفة عن: ") + sep.join(summary["ctaAvoid"]))
    if summary["hooks"]:
        lines.append(("Recent covers: " if en else "آخر الأغلفة (من غير تكرار): ") + " | ".join(summary["hooks"]))
    if summary["pitchBias"]:
        lines.append("Usual choice: " + summary["pitchBias"] if en else "المبدع بيختار الاتجاه %s في أغلب المرات" % ("الآمن" if summary["pitchBias"] == "safe" else "الجريء"))
    if summary["series"]:
        lines.append(("Open series: %s (%d)" if en else "سلسلة مفتوحة: %s (%d)") % (summary["series"]["name"], summary["series"]["count"]))
    if summary["killed"]:
        lines.append(("Dropped: " if en else "اتلغى: ") + " | ".join(k["idea"] for k in summary["killed"]))
    if summary["loved"]:
        lines.append(("Liked: " if en else "اتحبّ: ") + " | ".join(summary["loved"]))
    if summary["rejected"]:
        lines.append(("Removed: " if en else "اتشال: ") + " | ".join(summary["rejected"]))
    emit(args, summary, "\n".join(lines))
    return EXIT_OK


def library_of(brand):
    return (brand.get("visual") or {}).get("presenter") or {"version": 1}


def cmd_pose_list(args):
    """List the avatar, named poses, image variants and operating frequency."""
    library = {"frequency": presenter.FREQUENCIES[0], "poses": {}, **library_of(load_brand(args, args.slug))}
    emit(args, library, json.dumps(library, ensure_ascii=False, indent=2))
    return EXIT_OK


def face_rectangle(value):
    try:
        x, y, w, h = (float(s) for s in value.split(","))
    except (ValueError, TypeError):
        fail("E_USAGE", "--face expects normalized x,y,w,h", EXIT_USAGE)
    face = {"x": x, "y": y, "w": w, "h": h}
    if not presenter.face_fits(face):
        fail("E_USAGE", "--face must be a positive rectangle inside the source image", EXIT_USAGE)
    return face


def prepare_photo(args):
    source = Path(args.file)
    if str(source).startswith(("\\\\", "//")):
        fail("E_USAGE", "--file must name a local image", EXIT_USAGE)
    if not source.is_file():
        fail("E_USAGE", "photo not found: %s" % source, EXIT_MISSING)
    mode = "avatar" if args.pose == "avatar" else "framed" if args.framed else "pose"
    helper = Path(__file__).with_name("pose_image.mjs")
    try:
        result = subprocess.run(["node", str(helper), mode, str(source.resolve())],
                                capture_output=True, text=True, encoding="utf-8", timeout=120)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        fail("E_NO_CAPABILITY", "local photo preparation needs Node and Chromium: %s" % exc, EXIT_INTERNAL)
    if result.returncode:
        fail("E_IMAGE", result.stderr.strip() or "could not prepare the photo", result.returncode)
    return {key: base64.b64decode(ref.removeprefix(presenter.WEBP_PREFIX), validate=True)
            for key, ref in json.loads(result.stdout).items()}


def put_image(path, data):
    """Install a complete content-addressed file. Reject a damaged or colliding existing file."""
    if path.exists():
        if path.stat().st_size != len(data) or path.read_bytes() != data:
            fail("E_CONFLICT", "a different image already occupies %s" % path.name, EXIT_CONFLICT)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".pose-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)
    return True


def cmd_pose_edit(args):
    """Add, remove or change a reusable presenter image or its frequency."""
    brand = load_brand(args, args.slug)
    profile = brand_path(args, args.slug)
    library = copy.deepcopy(library_of(brand))
    old = {presenter.asset_path(profile, owner[key]) for owner, key in presenter.bindings(library)}
    files = {}
    if args.cmd == "pose-frequency":
        library["frequency"] = args.frequency
    elif args.cmd == "pose-remove":
        if args.pose == "avatar":
            library.pop("avatarAssetId", None)
        else:
            library.get("poses", {}).pop(args.pose, None)
    else:
        face = face_rectangle(args.face) if args.face else None
        if face and args.pose == "avatar":
            fail("E_USAGE", "--face is for a named pose", EXIT_USAGE)
        if args.generated and args.pose == "avatar":
            fail("E_USAGE", "--generated is for a named pose; the avatar is always a photo", EXIT_USAGE)
        if args.generated and not args.creator_confirmed:
            fail("E_USAGE", "a generated pose is kept only after the creator looked at it and said it is them: pass --creator-confirmed once they did", EXIT_USAGE)
        if args.creator_confirmed and not args.generated:
            fail("E_USAGE", "--creator-confirmed belongs to --generated", EXIT_USAGE)
        ids = {}
        for kind, data in prepare_photo(args).items():
            presenter.webp_size(data)
            ids[kind] = presenter.content_id(data)
            files[presenter.asset_path(profile, ids[kind])] = data
        if args.pose == "avatar":
            library["avatarAssetId"] = ids["portrait"]
        else:
            pose = {"portraitAssetId": ids["portrait"]} if "portrait" in ids else {"cutoutByFadeEdge": ids}
            if face:
                pose["face"] = face
            if args.generated:
                pose["generated"] = True   # made by an image tool from the creator's photos, after the creator said it is them
            library.setdefault("poses", {})[args.pose] = pose
    if library.get("poses") == {}:
        del library["poses"]
    unchanged = library == library_of(brand)
    if not unchanged:
        brand.setdefault("visual", {})["presenter"] = library
        brand["updatedAt"] = now_iso()
        check_or_fail(brand)
    current = {presenter.asset_path(profile, owner[key]) for owner, key in presenter.bindings(library)}
    created = []
    try:
        for file, data in files.items():
            if put_image(file, data):
                created.append(file)
        if not unchanged:
            save_brand(args, brand)
    except BaseException:
        for file in created:
            if file not in old:
                file.unlink(missing_ok=True)
        raise
    supplied = {Path(args.file).resolve()} if args.cmd == "pose-add" else set()
    for file in old - current - supplied:
        file.unlink(missing_ok=True)
    emit(args, library, json.dumps(library, ensure_ascii=False, indent=2))
    return EXIT_OK


# ----------------------------------------------------------------------------- standing choices
def _five(eg, gulf, levant, msa, en):
    return dict(zip(DIALECTS, (eg, gulf, levant, msa, en), strict=True))


# The old look menu remains available by request. It is never a second onboarding question.
OPENING_QUESTIONS = {
    "fixed-look": {"path": "ext.identityChoice", "values": ("kit", "posts", "later"), "default": "later",
                   "ask": _five("نعمل شكلك الثابت دلوقتي، ناخده من بوستاتك، ولا بعدين؟",
                                "نجهّز شكلك الثابت الحين، ناخذه من منشوراتك، أو بعدين؟",
                                "منجهّز شكلك الثابت هلّق، ناخده من منشوراتك، ولا بعدين؟",
                                "هل نجهّز شكلك الثابت الآن، أم نستمدّه من منشوراتك، أم نؤجّله؟",
                                "Create your signature look now, use your own past posts, or leave it for later?")},
    "publish-route": {"path": "ext.publishRoute", "values": ("browser", "tool", "manual"), "default": "manual",
                      "host": "Claude Code", "ask": paths.read_json(paths.data_path("publish-card.json"))["route"]["question"]},
    "cover-kind": {"path": "ext.coverKind", "values": ("video", "still", "ask"), "default": "video",
                   "ask": _five("الغلاف يتحرك ولا يبقى صورة ثابتة؟", "الغلاف يتحرك أو يكون صورة ثابتة؟",
                                "الغلاف يتحرّك ولا يضلّ صورة ثابتة؟", "غلاف متحرك أم صورة ثابتة؟",
                                "A moving cover or a still image?")},
    "dialect": {"path": "locale.dialect", "values": DIALECTS, "default": "eg",
                "ask": _five("نكتب بأنهي لهجة؟", "بأي لهجة نكتب؟", "بأي لهجة منكتب؟", "بأي لهجة نكتب؟", "Which dialect should we write in?")},
    "digits": {"path": "locale.digits", "values": ("western", "arabic-indic"), "default": "western",
               "ask": _five("نكتب الأرقام زي 123 ولا الأرقام الهندية؟", "الأرقام مثل 123 أو بالأرقام الهندية؟",
                            "الأرقام متل 123 ولا بالأرقام الهندية؟", "الأرقام مثل 123 أم الأرقام الهندية؟",
                            "Western digits like 123 or Arabic-Indic digits?")},
    "logo": {"path": "ext.logoChoice", "values": ("show", "hide", "ask"), "default": "show",
             "ask": _five("نظهر اللوجو على السلايدات؟", "الشعار يظهر على الشرائح؟", "منبيّن الشعار عالشرائح؟",
                          "هل نظهر الشعار على الشرائح؟", "Show your logo on the slides?")},
    "cta-kind": {"path": "ext.ctaKind", "values": ("topic", "save", "send", "question", "keyword-dm", "follow", "ask"), "default": "topic",
                 "ask": _five("في آخر سلايد، نختم حسب الموضوع، ولا نطلب حفظ، إرسال، إجابة، كلمة في الكومنت أو متابعة؟",
                              "في آخر سلايد، نختم حسب الموضوع، أو نطلب حفظ، إرسال، إجابة، كلمة في التعليق أو متابعة؟",
                              "بآخر سلايد، منختم حسب الموضوع، ولا منطلب حفظ، إرسال، جواب، كلمة بالتعليق أو متابعة؟",
                              "في الشريحة الأخيرة، هل نختار خاتمة تناسب الموضوع، أم نطلب الحفظ أو الإرسال أو الإجابة أو كلمة في التعليق أو المتابعة؟",
                              "On the last slide, choose the ending by topic, or always ask for a save, send, answer, comment keyword or follow?")},
    "first-comment": {"path": "ext.firstComment", "values": ("write", "skip", "ask"), "default": "skip",
                      "ask": _five("أكتب لك أول كومنت مع كل بوست؟", "أكتب لك أول تعليق مع كل منشور؟",
                                   "بكتب لك أول تعليق مع كل منشور؟", "هل أكتب لك أول تعليق مع كل منشور؟", "Write a first comment for every post?")},
    "look": {"path": "ext.styleChoice", "values": ("creator", "notebook", "poster", "swiss", "interface", "heritage", "presence", "ask"),
             "default": "ask", "ask": _five(
                 "نختار صانع المحتوى، دفتر ملاحظات، بوستر، سويس، واجهة، تراثي، حضور ولا نختار كل مرة؟",
                 "نختار صانع المحتوى، دفتر ملاحظات، بوستر، سويس، واجهة، تراثي، حضور أو نختار كل مرة؟",
                 "منختار صانع المحتوى، دفتر ملاحظات، بوستر، سويس، واجهة، تراثي، حضور ولا منختار كل مرة؟",
                 "هل نختار صانع المحتوى، دفتر ملاحظات، بوستر، سويس، واجهة، تراثي، حضور أم نختار في كل مرة؟",
                 "Keep one look (creator, notebook, poster, swiss, interface, heritage or presence), or choose each time?")},
}

CLOSING = _five(
    "دلوقتي الكاروسيل بيطلع من رسالة واحدة، والأسبوع كله كمان: «اعمل محتوى الأسبوع».\nلخيارات أكتر، «وريني أغلفة» أو «بالفريق كله».\nللتغيير، «غيّر طريقة النشر» أو «غيّر هويتي».",
    "الحين الكاروسيل يطلع من رسالة وحدة، والأسبوع كله بعد: «سوّ لي محتوى الأسبوع».\nلخيارات أكثر، «ورّني أغلفة» أو «بالفريق كله».\nللتغيير، «غيّر طريقة النشر» أو «غيّر هويتي».",
    "هلّق الكاروسيل بيطلع من رسالة وحدة، والأسبوع كله كمان: «بدّي بوستات الأسبوع».\nلخيارات أكتر، «فرجيني أغلفة» أو «بالفريق كله».\nللتغيير، «غيّر طريقة النشر» أو «غيّر هويتي».",
    "تكفي الآن رسالة واحدة لإعداد كاروسيل، أو أسبوع كامل: «جهّز محتوى الأسبوع».\nلخيارات إضافية، «أرني أغلفة» أو «بالفريق كله».\nللتغيير، «غيّر طريقة النشر» أو «غيّر هويتي».",
    "You can now make a carousel with one message, or a whole week: “make this week’s posts”.\nTry “show me covers” or “with the whole team”.\nSay “change how I publish” or “change my look” anytime.")
WEEK = _five("جديد: قول «اعمل محتوى الأسبوع»، وبوستات الأسبوع كلها تجهز في صفحة واحدة تراجعها.",
             "جديد: قول «سوّ لي محتوى الأسبوع»، ومنشورات الأسبوع كلها تجهز في صفحة وحدة تراجعها.",
             "جديد: قول «بدّي بوستات الأسبوع»، وبوستات الأسبوع كلها بتجهز بصفحة وحدة بتراجعها.",
             "جديد: قل «جهّز محتوى الأسبوع»، فتصبح منشورات الأسبوع كلها جاهزة في صفحة واحدة تراجعها.",
             "New: say “make this week’s posts”, and the whole week comes ready on one page for you to review.")
COMPUTER = _five("النشر بأمر منك محتاج Claude Code على الكمبيوتر.", "النشر بأمرك يحتاج Claude Code على الكمبيوتر.",
                 "النشر بأمرك بدّه Claude Code عالكمبيوتر.", "يتطلب النشر بأمرك Claude Code على الكمبيوتر.",
                 "Publishing by command needs Claude Code on a computer.")


def closing(lang, host):
    return CLOSING[lang] + (" " + COMPUTER[lang] if host != "code" else "")


# VO-05 is a free-text field. Only exact options from the question bank settle the choice.
CTA_ANSWERS = {
    "save": ("1", "save", "احفظ"),
    "send": ("2", "send", "send to a friend", "ابعت لصاحبك", "أرسل لصاحبك", "أرسل لصديق"),
    "question": ("3", "question", "a question", "سؤال", "سؤال للمتابعين"),
    "keyword-dm": ("4", "keyword-dm", "keyword", "keyword in dm", "a keyword by dm", "كلمة في الخاص", "كلمة بالخاص", "كلمة في الرسائل"),
    "follow": ("5", "follow", "تابعني"),
}


def save_known_choices(args, brand):
    ext = brand.setdefault("ext", {})
    before = dict(ext)
    answer = ((brand.get("voice") or {}).get("ctaStyle") or "").strip().casefold()
    for kind, answers in CTA_ANSWERS.items():
        if answer in answers:
            ext.setdefault("ctaKind", kind)
            break
    if before != ext:
        brand["updatedAt"] = now_iso()
        check_or_fail(brand)
        save_brand(args, brand)


def opening_status(brand):
    """Read the old and new answers without putting the identity's artwork in the reply."""
    ext = brand.get("ext") or {}
    out = {}
    for qid, q in OPENING_QUESTIONS.items():
        section, key = q["path"].split(".")
        out[qid] = (brand.get(section) or {}).get(key) or None
    # A summary needs the choice only. Profile names and limits belong in the checked route command.
    out["publish-route"] = (routes.read(brand) or {}).get("kind")
    if ext.get("identity"):
        out["fixed-look"] = ext.get("identityChoice") or "kit"
    elif ext.get("savedLook") or (out["look"] and out["look"] != "ask"):
        out["fixed-look"] = out["fixed-look"] or out["look"] or "kit"
    return out


def _opening_language(brand):
    locale = brand.get("locale") or {}
    ui = locale.get("uiDialect") or locale.get("dialect")
    return ui if ui in DIALECTS else "eg"


def _pending(brand, host):
    status = opening_status(brand)
    lang = _opening_language(brand)
    pending = []
    logo = ((brand.get("visual") or {}).get("logo") or {}).get("assetId")
    for qid, q in OPENING_QUESTIONS.items():
        if qid == "look" or status[qid] is not None or ("host" in q and host != "code"):
            continue
        # Nothing to place yet. The question comes back once a logo is saved.
        if qid == "logo" and not logo:
            continue
        entry = {"id": qid, "path": q["path"], "values": list(q["values"]), "default": q["default"], "ask": q["ask"][lang]}
        if "host" in q:
            entry["host"] = q["host"]
        pending.append(entry)
    return pending, {qid: v for qid, v in status.items() if v is not None}


def _stamp_opening(args, brand, *, defaults=False):
    """One locked write for a skip or the one-time upgrade notice."""
    stamp = now_iso()
    ext = brand.setdefault("ext", {})
    seen = ext.setdefault("seen", {})
    first = "2.1" not in seen
    changed = first or "3.0" not in seen
    for version in ("2.1", "3.0"):
        seen.setdefault(version, stamp)
    if args.host != "code" and not routes.read(brand) and first:
        seen["2.1-route-deferred"] = stamp
    elif args.host == "code" and seen.pop("2.1-route-deferred", None):
        changed = True
    if defaults:
        for qid, value in opening_status(brand).items():
            if qid == "look" or value is not None:
                continue
            q = OPENING_QUESTIONS[qid]
            if qid == "publish-route":
                if args.host != "code":
                    continue
                routes.apply(brand, routes.build(q["default"], now=stamp))
            else:
                set_path(brand, q["path"], q["default"])
            changed = True
    if changed:
        brand["updatedAt"] = stamp
        check_or_fail(brand)
        save_brand(args, brand)


def cmd_questions(args):
    """List unanswered choices. With --defaults, save the missing answers together and print the onboarding close."""
    brand = load_brand(args, args.slug)
    lang = _opening_language(brand)
    save_known_choices(args, brand)
    if args.defaults:
        _stamp_opening(args, brand, defaults=True)
    pending, answered = _pending(brand, args.host)
    lines = []
    for q in pending:
        label = q["id"]
        if "host" in q:
            label += " (%s %s)" % (q["host"], "only" if lang == "en" else "فقط")
        lines.append("%s — %s" % (label, q["ask"]))
    text = closing(lang, args.host) if args.defaults else "\n".join(lines) or ("All choices saved." if lang == "en" else "كل الاختيارات محفوظة.")
    emit(args, {"ok": True, "slug": args.slug, "ask": pending, "answered": answered, "closing": closing(lang, args.host)}, text)
    return EXIT_OK


QUICK = _five("سؤالين سريعين، والرد ممكن بعدين.", "سؤالين خفيفين، والجواب ممكن بعدين.",
              "سؤالين سريعين، والجواب فينا نأجّله.", "سؤالان سريعان، ويمكنك الإجابة لاحقًا.",
              "Two quick questions. They can wait.")
ONE_QUICK = _five("سؤال سريع، والرد ممكن بعدين.", "سؤال خفيف، والجواب ممكن بعدين.",
                  "سؤال سريع، والجواب فينا نأجّله.", "سؤال سريع يمكنك تأجيله.", "One quick question. It can wait.")
DEFAULT_WORDS = {
    "cover-kind": _five("غلاف متحرك", "غلاف متحرك", "غلاف متحرّك", "غلاف متحرك", "moving cover"),
    "dialect": _five("لهجة مصرية", "لهجة مصرية", "لهجة مصرية", "لهجة مصرية", "Egyptian Arabic"),
    "digits": _five("أرقام غربية", "أرقام غربية", "أرقام غربية", "أرقام غربية", "Western digits"),
    "logo": _five("ظهور اللوجو لو موجود", "إظهار الشعار إذا موجود", "إظهار الشعار إذا موجود", "إظهار الشعار إن وُجد", "logo if available"),
    "cta-kind": _five("خاتمة حسب الموضوع", "خاتمة حسب الموضوع", "خاتمة حسب الموضوع", "خاتمة حسب الموضوع", "ending by topic"),
    "first-comment": _five("من غير أول كومنت", "بدون أول تعليق", "بلا أول تعليق", "بلا تعليق أول", "no first comment"),
}
KEEP_DEFAULTS = _five("الباقي زي ما هو: {}. للتعديل، «غيّر هويتي».", "الباقي على حاله: {}. للتعديل، «غيّر هويتي».",
                      "الباقي متل ما هو: {}. للتعديل، «غيّر هويتي».", "الخيارات الافتراضية الأخرى: {}. لتعديلها، «غيّر هويتي».",
                      "Other defaults: {}. Say “change my look” to adjust them.")


def cmd_whats_new(args):
    """Show the upgrade once. A first visit on a page host must not consume the later Code question."""
    brand = load_brand(args, args.slug)
    ext = brand.get("ext") or {}
    seen = ext.get("seen") or {}
    save_known_choices(args, brand)
    pending = _pending(brand, args.host)[0]
    lang = _opening_language(brand)
    fresh = "3.0" not in seen
    if ext.get("since") == "2.1" or "2.1" in seen:
        asked = "2.1" in seen and "2.1-route-deferred" not in seen
        pending = [] if asked else [q for q in pending if q["id"] == "publish-route"]
        lines = ([WEEK[lang]] if fresh and not args.week else []) + [q["ask"] for q in pending]
    else:
        pending, rest = pending[:2], pending[2:]
        lines = [closing(lang, args.host)]
        if pending:
            lines.append((QUICK if len(pending) == 2 else ONE_QUICK)[lang])
            lines.extend(q["ask"] for q in pending)
        if rest:
            choices = (", " if lang == "en" else "، ").join(DEFAULT_WORDS[q["id"]][lang] for q in rest)
            lines.append(KEEP_DEFAULTS[lang].format(choices))
    if lines or fresh:
        _stamp_opening(args, brand)
    if lines:
        text = "\n".join(lines)
        emit(args, {"ok": True, "slug": args.slug, "ask": pending, "text": text}, text)
    return EXIT_OK


def cmd_answer(args):
    """Save the creator's answer to one opening question in the brand (one sentence from them changes any answer)."""
    q = OPENING_QUESTIONS.get(args.id)
    if q is None:
        fail("E_USAGE", "--id must be one of: %s" % ", ".join(OPENING_QUESTIONS), EXIT_USAGE)
    brand = load_brand(args, args.slug)
    if args.id == "publish-route":
        fail("E_USAGE", "the publishing route has its own command: carousel-design/scripts/publish_kit.py route --set", EXIT_USAGE)
    if args.value not in q["values"]:
        fail("E_USAGE", "%s takes one of: %s" % (args.id, ", ".join(q["values"])), EXIT_USAGE)
    set_path(brand, q["path"], args.value)
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand)
    emit(args, {"ok": True, "slug": args.slug, "id": args.id, "path": q["path"], "value": args.value}, ("Saved %s: %s" if english(brand) else "تم حفظ %s: %s") % (args.id, args.value))
    return EXIT_OK


# ----------------------------------------------------------------------------- the personal look
# A personal look is stored as ext.savedLook = {name, presetId, overrides} (CONTRACT 6.4a). Creating one requires the approved brief and a matching
# trait-sheet render. Restoring an exported brand into a new workspace checks its compact settings against the imported brand and the shipped preset.
# The brand contains no reference pictures or original brief.
LOOK_KEYS = ("name", "presetId", "overrides")
LOOK_ALIASES = ("preset", "base")


def guard_saved_look(path, value):
    """A friendly early refusal for `set`; the real guard is refuse_unchecked_look, at the one place a brand is written."""
    parts = [p for p in str(path).split(".") if p]
    if parts[:2] == ["ext", "savedLook"] and (len(parts) == 2 and isinstance(value, dict) and any(k in value for k in LOOK_KEYS + LOOK_ALIASES)
                                                or len(parts) > 2 and parts[2] in LOOK_KEYS + LOOK_ALIASES):
        fail("E_USAGE", "a personal look is saved with look-save (it lints and renders the look); set keeps only the older palette-only savedLook", EXIT_USAGE)


def saved_look_settings(brand):
    """Keep the raw override values for linting and write guards. A 1.2 palette alone is not a personal look."""
    ext = brand.get("ext")
    saved = ext.get("savedLook") if isinstance(ext, dict) else None
    if not isinstance(saved, dict) or not any(k in saved for k in ("presetId", "overrides") + LOOK_ALIASES):
        return None
    base = saved.get("presetId") or saved.get("preset") or saved.get("base")
    return {"name": saved.get("name"), "presetId": base.split("@")[0] if isinstance(base, str) else base, "overrides": saved.get("overrides")}


def import_look_hint(brand):
    folder = "brands/%s/" % brand["slug"]
    return {
        "eg": "انسخ مجلد البراند %s كامل من المساحة الأصلية وحطّه جوّه مجلد brands/ في مساحة شغل مفيهاش مجلد بنفس الاسم.",
        "gulf": "انسخ مجلد البراند %s بالكامل من المساحة الأصلية وحطّه داخل مجلد brands/ في مساحة عمل ما فيها مجلد بنفس الاسم.",
        "levant": "انسخ مجلد البراند %s كامل من المساحة الأصلية وحطّه جوّا مجلد brands/ بمساحة شغل ما فيها مجلد بنفس الاسم.",
        "msa-white": "انسخ مجلد العلامة %s كاملًا من مساحة العمل الأصلية إلى مجلد brands/ في مساحة عمل لا تحتوي على مجلد بالاسم نفسه.",
        "en": "Copy the entire brand folder %s from the original workspace into the destination's brands/ directory, where that folder name must be free.",
    }[look_dialect(brand)] % folder


def identity_hint(brand):
    fail("E_USAGE", {
        "eg": "احفظ الشكل بعد معاينته، وللاسترجاع انسخ مجلد الهوية مع ملف البراند.",
        "gulf": "احفظ الشكل بعد ما تعاينه، وللاسترجاع انسخ مجلد الهوية مع ملف العلامة.",
        "levant": "احفظ الشكل بعد ما تشوفه، وللاسترجاع انسخ مجلد الهوية مع ملف العلامة.",
        "msa-white": "احفظ الشكل بعد معاينته، وللاستعادة انسخ مجلد الهوية مع ملف العلامة.",
        "en": "Save the look after previewing it, or restore the identity folder with the brand file.",
    }[look_dialect(brand)], EXIT_USAGE)


def refuse_unchecked_identity(path, brand, *, importing=False):
    """The file is local. An import can reattach its exact pointer, never replace a different one."""
    old = (paths.read_json(path).get("ext") or {}) if path.exists() else {}
    new = brand.get("ext") or {}
    changed = ("identity" in new) != ("identity" in old) or canon.canonical_json(new.get("identity")) != canon.canonical_json(old.get("identity"))
    if importing and "identity" in new:
        try:
            file = paths.confine(path.parent / "identity" / "identity.json", path.parent)
            saved = paths.read_json(file, strict_keys=True)
            pointer = {"id": saved["id"], "rev": saved["rev"], "hash": canon.identity_hash(saved)}
            if (not schema.validate_named("identity", saved) and (saved.get("approved") or {}).get("look") == pointer["hash"]
                    and canon.canonical_json(new["identity"]) == canon.canonical_json(pointer)
                    and ("identity" not in old or not changed)):
                return
        except (OSError, ValueError, TypeError, KeyError, CSError):
            pass
        identity_hint(brand)
    if changed:
        identity_hint(brand)


def refuse_unchecked_look(path, brand, *, importing=False):
    """Ordinary writes must preserve the settings on disk. Look-save, look-clear and a linted import into a new target handle their own checks."""
    new = saved_look_settings(brand)
    old = None
    if Path(path).exists():
        try:
            old = saved_look_settings(paths.read_json(Path(path)))
        except (ValueError, OSError):
            old = None
    if new != old:
        if importing:
            fail("E_USAGE", import_look_hint(brand), EXIT_USAGE)
        fail("E_USAGE", "a personal look in the brand changed outside look-save: it is saved only by look-save, which lints it against this brand, needs the render run of the trait sheet and the creator's approval", EXIT_USAGE)


def look_dialect(brand):
    locale = brand.get("locale")
    if not isinstance(locale, dict):
        return "eg"
    ui = locale.get("uiDialect") or locale.get("dialect") or "eg"
    return ui if ui in looks.DIALECTS else "eg"


def read_look_json(path, what):
    try:
        return paths.read_json(Path(path))
    except FileNotFoundError:
        fail("E_USAGE", "%s not found: %s" % (what, path), EXIT_MISSING)
    except (ValueError, OSError) as exc:
        fail("E_SCHEMA", "%s is not valid JSON: %s" % (what, exc), EXIT_DATA)


def personal_look_of(brand):
    """The personal look in the brand, or None. The older palette-only savedLook (no base and no overrides) is never one."""
    look = saved_look_settings(brand)
    if look is None:
        return None
    name, base, overrides = look["name"], look["presetId"], look["overrides"]
    if isinstance(base, str) and isinstance(name, str) and name.strip() and isinstance(overrides, dict):
        return {"name": name.strip(), "presetId": base, "overrides": {k: v for k, v in overrides.items() if isinstance(v, str) and v}}
    return None


def lint_context():
    """The lint's inputs from this skill's own copies (tools/sync_shared.py): the font registry and the six base presets."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import preset_lint
    fonts = paths.skill_root() / "fonts"
    return preset_lint, {"registry": paths.read_json(fonts / "registry.json"), "coverage": paths.read_json(fonts / "coverage.json"), "chart_gap": preset_lint.CHART_GAP_PX,
                         "styles": paths.skill_root() / "styles"}


def cmd_look_save(args):
    """Lint and save the personal look the creator approved. The lint runs here, on this brief, against this brand; the trait sheet's run record must exist for
    exactly this brief, look and brand, covering every slide type of the base without a BLOCK or FIX; the approved hash is the whole brief as the sheet showed it."""
    brand = load_brand(args, args.slug)
    dialect = look_dialect(brand)
    brief = read_look_json(args.file, "the look brief")
    preset_lint, ctx = lint_context()
    verdict = preset_lint.lint_look(brief, ctx, brand, ctx["styles"], dialect)
    problems = [p for p in verdict["problems"] if p["code"] != "value-not-canonical"]
    if not verdict["ok"]:
        shown = looks.declines(problems) or problems
        text = [looks.say(p, dialect) for p in shown[:5]] + ["%s: %s" % (f["where"], f["message"]) for f in verdict["findings"][:3]]
        fail("E_SCHEMA", " | ".join(text), EXIT_INVALID)
    look = verdict["look"]
    if args.approved != looks.brief_hash(brief):
        fail("E_USAGE", looks.say(looks.Problem("approved-mismatch"), dialect), EXIT_USAGE)
    record = read_look_json(args.record, "the sheet's run record")
    preset = paths.read_json(ctx["styles"] / look["presetId"] / "preset.json")
    stop = looks.check_record(record, brief=brief, look=look, brand=brand, preset=preset, dialect=dialect)
    if stop:
        fail("E_SCHEMA", " | ".join(looks.say(p, dialect) for p in stop[:3]), EXIT_INVALID)
    ext = brand.setdefault("ext", {})
    current = ext.get("savedLook") if isinstance(ext.get("savedLook"), dict) else {}
    merged = {k: v for k, v in current.items() if k not in LOOK_KEYS + LOOK_ALIASES}   # an older palette (and its note) stays
    merged.update({"name": look["name"], "presetId": look["presetId"], "overrides": look["overrides"]})
    ext["savedLook"] = merged
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand, look_change=True)
    expected = looks.look_hash(look["presetId"], look["overrides"])
    emit(args, {"ok": True, "slug": args.slug, "name": look["name"], "presetId": look["presetId"], "overrides": look["overrides"], "lookHash": expected},
         "Saved “%s” based on %s." % (look["name"], looks.BASE_NAMES[look["presetId"]][1]) if english(brand) else
         "تم حفظ الستايل الشخصي \"%s\" على ستايل %s" % (look["name"], looks.BASE_NAMES[look["presetId"]][0]))
    return EXIT_OK


def cmd_look_show(args):
    """The personal look saved in the brand, or none."""
    brand = load_brand(args, args.slug)
    look = personal_look_of(brand)
    en = english(brand)
    message = "No personal look saved." if en else "مفيش ستايل شخصي"
    if look:
        message = ("%s based on %s" if en else "%s على ستايل %s") % (look["name"], looks.BASE_NAMES[look["presetId"]][en])
    emit(args, {"ok": True, "slug": args.slug, "look": look}, message)
    return EXIT_OK


def cmd_look_clear(args):
    """Remove the personal look; an older palette-only savedLook stays as it was."""
    brand = load_brand(args, args.slug)
    ext = brand.get("ext") or {}
    current = ext.get("savedLook")
    had = personal_look_of(brand) is not None
    if isinstance(current, dict):
        rest = {k: v for k, v in current.items() if k not in LOOK_KEYS + LOOK_ALIASES}
        if rest:
            ext["savedLook"] = rest
        else:
            ext.pop("savedLook", None)
        if not ext:
            brand.pop("ext", None)
    brand["updatedAt"] = now_iso()
    check_or_fail(brand)
    save_brand(args, brand, look_change=True)
    emit(args, {"ok": True, "slug": args.slug, "removed": had},
         ("Personal look removed." if had else "No personal look to remove.") if english(brand) else
         "اتشال الستايل الشخصي" if had else "مفيش ستايل شخصي يتشال")
    return EXIT_OK


# ----------------------------------------------------------------------------- CLI
def build_parser():
    common = Parser(add_help=False)
    common.add_argument("--dir", help="workspace root (default: $CS_WORKSPACE or ~/CarouselStudio)")
    common.add_argument("--format", choices=("text", "json"), default="text")
    top = Parser(prog="brand_io.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = top.add_subparsers(dest="cmd", parser_class=Parser)
    sub.required = True

    def add(name, fn, *flags):
        sp = sub.add_parser(name, parents=[common], help=fn.__doc__)
        for spec in flags:
            sp.add_argument(*spec[0], **spec[1])
        sp.set_defaults(func=fn)
        return sp

    slug = (("--slug",), {"help": "brand slug"})
    add("new", cmd_new, slug, (("--name",), {}), (("--dialect",), {"choices": DIALECTS}),
        (("--kind",), {"choices": KINDS, "default": "creator"}),
        (("--country",), {"help": "ISO codes, comma separated (EG,AE)"}),
        (("--app-language",), {"choices": ("ar", "en", "mixed"), "help": "audience Instagram app language"}),
        (("--sub-variety",), {"choices": ("najdi", "hijazi", "emirati", "lebanese", "syrian")}),
        (("--handle",), {}), (("--ui-dialect",), {"choices": DIALECTS}))
    add("get", cmd_get, slug, (("--path",), {"help": "dotted path, e.g. voice.fingerprint.sentLen"}))
    add("set", cmd_set, slug, (("--path",), {"required": True}), (("--json",), {}), (("--value",), {}))
    add("save-section", cmd_save_section, slug, (("--section",), {"required": True}),
        (("--file",), {"required": True}), (("--status",), {"choices": ("done", "skipped"), "default": "done"}))
    add("resume", cmd_resume, slug)
    add("list", cmd_list)
    add("use", cmd_use, slug)
    add("validate", cmd_validate, slug)
    add("migrate", cmd_migrate, slug)
    add("capsule", cmd_capsule, slug)
    add("snapshot-hash", cmd_snapshot_hash, slug)
    add("import", cmd_import, (("--file",), {"required": True}), (("--overwrite",), {"action": "store_true"}))
    add("approve", cmd_approve, slug)
    memory_fields = schema.load_schema("brand")["properties"]["creativeMemory"]["items"]["properties"]
    memory_help = "; ".join(field + ": " + ", ".join(memory_fields[field]["enum"]) for field in ("move", "verdict"))
    remember = add("remember", cmd_remember, slug, (("--json",), {"help": "entry as a JSON object; " + memory_help}), (("--file",), {"help": "file holding the same entry object"}))
    remember.add_argument("--spec", help="record the approved hook with this entry in the post's workspace unless --dir is given")
    remember.add_argument("--approved", action="store_true", help="the creator explicitly approved this exact design")
    remember.description = "Remember a post. Allowed values: " + memory_help + "."
    add("record-hook", cmd_record_hook, slug, (("--spec",), {"required": True}),
        (("--approved",), {"action": "store_true", "help": "creator explicitly approved this exact design"}))
    add("backfill-hooks", cmd_backfill_hooks, slug)
    add("learn-hooks", cmd_learn_hooks, slug, (("--file",), {"required": True}))
    add("memory", cmd_memory, slug)
    host = (("--host",), {"choices": ("code", "app", "cowork"), "default": "code", "help": "only Claude Code offers publishing by command"})
    add("questions", cmd_questions, slug, host, (("--defaults",), {"action": "store_true", "help": "save every missing default"}))
    add("whats-new", cmd_whats_new, slug, host, (("--week",), {"action": "store_true", "help": "they are making a week of posts: it is no news to them"}))
    add("answer", cmd_answer, slug, (("--id",), {"required": True, "choices": tuple(OPENING_QUESTIONS), "help": "the opening question answered"}),
        (("--value",), {"required": True}))
    add("look-save", cmd_look_save, slug, (("--file",), {"required": True, "help": "the brief the creator approved"}),
        (("--record",), {"required": True, "help": "look-render.json written by look_sheet.mjs for this brief and this brand"}),
        (("--approved",), {"required": True, "help": "briefHash of trait-sheet.json: the whole brief as the creator saw it"}))
    add("look-show", cmd_look_show, slug)
    add("look-clear", cmd_look_clear, slug)
    pose = (("--pose",), {"required": True, "choices": ("avatar", *presenter.POSES)})
    add("pose-add", cmd_pose_edit, slug, pose, (("--file",), {"required": True}),
        (("--framed",), {"action": "store_true", "help": "use a frame even when the photo has transparency"}),
        (("--face",), {"help": "optional normalized face bounds x,y,w,h in the source image"}),
        (("--generated",), {"action": "store_true", "help": "the image was made by a tool the creator connected, from the creator's own photos"}),
        (("--creator-confirmed",), {"action": "store_true", "help": "with --generated: the creator looked at the picture and said it is them (never pass it on your own)"}))
    add("pose-list", cmd_pose_list, slug)
    add("pose-remove", cmd_pose_edit, slug, pose)
    add("pose-frequency", cmd_pose_edit, slug, (("--frequency",), {"required": True, "choices": presenter.FREQUENCIES}))
    return top


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.cmd in ("get", "set", "save-section", "resume", "validate", "migrate", "capsule", "snapshot-hash",
                    "approve", "remember", "memory", "questions", "whats-new", "answer", "record-hook", "backfill-hooks", "learn-hooks",
                    "pose-add", "pose-list", "pose-remove", "pose-frequency", "look-save", "look-show", "look-clear") and not args.slug:
        sys.stderr.write("cs-error: E_USAGE: %s needs --slug\n" % args.cmd)
        return EXIT_USAGE
    try:
        if args.cmd == "remember" and args.spec and not args.dir:
            args.dir = paths.post_workspace(args.spec)  # resolve once, before locking the brand we will update
        writes_existing = ("set", "save-section", "migrate", "approve", "remember", "answer", "record-hook", "backfill-hooks", "learn-hooks",
                           "pose-add", "pose-remove", "pose-frequency", "look-save", "look-clear")
        if args.cmd in writes_existing or args.cmd in ("whats-new", "questions"):
            with brand_lock(existing_brand_path(args, args.slug)):
                rc = args.func(args)
        else:
            rc = args.func(args)
        if rc == EXIT_OK and args.cmd in ("new", "import") and getattr(args, "dir", None):
            paths.remember_workspace(args.dir)  # a session started in another folder finds this brand
        return rc
    except Fail as exc:
        sys.stderr.write("cs-error: %s: %s\n" % (exc.code, exc))
        return exc.exit_code
    except Exception as exc:  # pragma: no cover - last-resort guard
        sys.stderr.write("cs-error: E_ABORTED: internal error: %s: %s\n" % (type(exc).__name__, exc))
        return EXIT_INTERNAL


if __name__ == "__main__":
    sys.exit(usage.run(main))
