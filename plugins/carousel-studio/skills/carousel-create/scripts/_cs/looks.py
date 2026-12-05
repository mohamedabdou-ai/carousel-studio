"""The personal look: what a creator's own style is, and what a brief for one may contain (CONTRACT 6.4a).

A personal look is a shipped look plus a handful of token overrides that the resolver already accepts (`style.overrides`), saved in the brand as
`ext.savedLook = {name, presetId, overrides}`. It is not a new preset folder and it adds no layout. This module is the one place that knows

  * which override paths carry a measurable trait of a reference (palette, type, density, rhythm, stroke, texture), and which traits no override can
    carry (corners are only the base look's),
  * the string form of every value (`"800"`, `"120,150"`, `"0.65,0.85"`, `"#AABBCC"`), the same the resolver (src/core/resolve.js `sanitize`) accepts,
  * the rules of the brief that a creator approves: at least three references from at least two sources, no image or link anywhere in it, every
    override explained by a trait, every recognisable device named as excluded.

The contrast and font checks need the preset itself, so they live in `preset_lint.py --look`; brand_io.py saves only a look whose verdict matches
`look_hash`. Python 3.11, standard library only, no network, no file is read here: a reference image never reaches this module.
"""
from __future__ import annotations

import re

from . import canon

#: The six looks a personal look may sit on. `presence` needs the creator's portrait and binds only the accent, so it is not a base.
BASES = ("creator", "notebook", "poster", "swiss", "interface", "heritage")
#: How a creator reads the bases (styles/index.json): the sentences name them in Arabic, never by id inside an Arabic sentence.
BASE_NAMES = {"swiss": ("سويس", "Swiss"), "creator": ("صانع المحتوى", "Creator"), "notebook": ("دفتر ملاحظات", "Notebook"),
              "poster": ("بوستر", "Poster"), "interface": ("واجهة", "Interface"), "heritage": ("تراثي", "Heritage")}
#: The base that fits a creator who asked for presence: the same heavy Alexandria display and grain, without needing the creator's photos.
PRESENCE_NEAREST = "creator"
#: What every base lets the brand (and so a personal look) change: the five colour roles and the fonts (preset.json `brandBindings`).
BOUND_ROLES = ("bg", "surface", "ink", "inkMuted", "accent")

#: The measurable traits of the brief (what is taken), in the order the trait sheet lists them.
TRAITS = ("palette", "type", "density", "rhythm", "corners", "stroke", "texture")

_FONT_SLOTS = ("display", "heading", "body")
#: The override paths a personal look may set, by the trait each one carries. `corners` has none: corner radius, shadow and outline are the
#: base look's own and no override reaches them (CONTRACT 6.4), so the base is the only way to carry them.
TRAIT_PATHS: dict[str, tuple[str, ...]] = {
    "palette": tuple("roles." + r for r in BOUND_ROLES),
    "type": tuple("type.%s.%s" % (f, k) for f in _FONT_SLOTS for k in ("family", "wght", "lh")) + ("type.latin.family", "type.latin.wght"),
    "density": ("type.scale.h1", "type.scale.h2", "type.scale.title", "type.scale.body", "type.scale.small", "type.scale.micro"),
    "rhythm": ("type.scale.hero", "type.scale.heroTarget", "layout.align", "layout.coverAnchor", "layout.headlineWidth"),
    "corners": (),
    "stroke": ("decor.highlight", "decor.numbering"),
    "texture": ("decor.texture",),
}
PATH_TRAIT = {p: t for t, ps in TRAIT_PATHS.items() for p in ps}
ALLOWED_PATHS = tuple(PATH_TRAIT)

ENUMS = {
    "layout.align": ("start", "center"),
    "layout.coverAnchor": ("top", "center"),
    "decor.highlight": ("bar", "underline", "marker", "color"),
    "decor.numbering": ("ghost", "pill", "plain"),
    "decor.texture": ("none", "grain", "ruled", "grid", "dots", "paper", "pattern"),
}
#: The hero size a look may ask for stays where presets.md section 7 keeps it; the display line height never goes under 1.3 (Arabic dots).
HERO_MAX = 180
DISPLAY_LH_MIN = 1.3

MIN_REFERENCES = 3
MIN_SOURCES = 2
NAME_MAX = 40
TEXT_MAX = 200

_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
_SOURCE = re.compile(r"^[A-Z][0-9]?$")
_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
#: Anything that points at a picture, a page or an account. A brief is words about measured traits, never a pointer to a reference.
_POINTER = re.compile(r"(https?:|www\.|data:|file:|[A-Za-z]:[\\/]|\\\\|(^|\s)@\w|\.(png|jpe?g|webp|gif|heic|mp4|mov)\b|base64)", re.I)


# ---- numbers in the resolver's own forms -----------------------------------------------------------------------------------------


def _num(value):
    """A finite number from a number or a numeric string (JavaScript's `parseFloat` on the string's head is not used: the whole string must be a number)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if value == value and abs(value) != float("inf") else None
    if isinstance(value, str) and _NUMBER.match(value.strip()):
        return float(value.strip())
    return None


def numstr(n: float) -> str:
    """The shortest decimal form, as JavaScript prints a number (`1.35`, `2`, `0.65`)."""
    n = round(float(n), 3)
    if n == int(n):
        return str(int(n))
    return ("%.3f" % n).rstrip("0").rstrip(".")


def _js_round(x: float) -> int:
    """Math.round: halves go up."""
    import math
    return int(math.floor(x + 0.5))


def _range(value, top: int):
    """resolve.js parseRange: one size or two, rounded, 12..top; returns (lo, hi) or None. A string is split on spaces, commas, semicolons and dashes."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        parts = [float(value)]
    elif isinstance(value, str):
        pieces = [p for p in re.split(r"[\s,;\-–—]+", value.strip()) if p]
        if len(pieces) not in (1, 2) or any(not _NUMBER.match(p) for p in pieces):
            return None
        parts = [float(p) for p in pieces]
    else:
        return None
    if len(parts) == 1:
        parts = parts * 2
    lo, hi = _js_round(min(parts)), _js_round(max(parts))
    return (lo, hi) if lo >= 12 and hi <= top else None


def normalize_value(path: str, value):
    """The string the resolver would store for `value` at `path`, or None when it refuses the value. Twin of resolve.js `sanitize` for the paths of a personal look."""
    if path.startswith("roles."):
        if not isinstance(value, str):
            return None
        m = _HEX.match(value.strip())
        if not m:
            return None
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return "#" + h.upper()
    if path.endswith(".family"):
        return value if isinstance(value, str) and _ID.match(value) else None
    if path.endswith(".wght"):
        n = _num(value)
        return str(_js_round(n)) if n is not None and 100 <= n <= 900 else None
    if path.endswith(".lh"):
        n = _num(value)
        return numstr(n) if n is not None and 1 <= n <= 2.2 else None
    if path in ("type.scale.heroTarget", "type.scale.small", "type.scale.micro"):
        n = _num(value)
        if n is None:
            return None
        n = _js_round(n)
        return str(n) if 12 <= n <= 400 else None
    if path.startswith("type.scale."):
        r = _range(value, 400)
        return "%d,%d" % r if r else None
    if path == "layout.headlineWidth":
        if not isinstance(value, str):
            return None
        pieces = [p for p in re.split(r"[\s,;]+", value.strip()) if p]
        if len(pieces) != 2 or any(not _NUMBER.match(p) for p in pieces):
            return None
        a, b = float(pieces[0]), float(pieces[1])
        return "%s,%s" % (numstr(a), numstr(b)) if 0.5 <= a <= b <= 1 else None
    if path in ENUMS:
        return value if isinstance(value, str) and value in ENUMS[path] else None
    return None


# ---- the overrides ---------------------------------------------------------------------------------------------------------------


class Problem(dict):
    """One thing wrong, as `{code, where, params}`. `say()` turns it into a sentence for a creator."""

    def __init__(self, code: str, where: str = "", **params):
        super().__init__(code=code, where=where, params=params)


def check_overrides(overrides, bindings=None, fonts=None):
    """(clean, problems): `clean` maps every accepted path to its string form. `bindings` is the base's `brandBindings` (default: the six bases' shared set);
    `fonts` is an optional set of registry font ids (the lint passes it; the brand writer has no registry and leaves it out)."""
    problems: list[Problem] = []
    clean: dict[str, str] = {}
    if not isinstance(overrides, dict):
        return clean, [Problem("overrides-shape")]
    bound = set(BOUND_ROLES + ("fonts",)) if bindings is None else set(bindings)
    for path in sorted(overrides):
        raw = overrides[path]
        if not isinstance(path, str) or path not in PATH_TRAIT:
            problems.append(Problem("path-unknown", str(path)))
            continue
        if not isinstance(raw, str):
            problems.append(Problem("value-not-string", path))
            continue
        if path.startswith("roles.") and path.split(".", 1)[1] not in bound:
            problems.append(Problem("path-unbound", path))
            continue
        if ".family" in path and "fonts" not in bound:
            problems.append(Problem("path-unbound", path))
            continue
        norm = normalize_value(path, raw)
        if norm is None:
            problems.append(Problem("value-invalid", path, value=raw))
            continue
        if path.endswith(".family") and fonts is not None and norm not in fonts:
            problems.append(Problem("font-unknown", path, value=norm))
            continue
        if raw != norm:
            problems.append(Problem("value-not-canonical", path, value=raw, canonical=norm))
        clean[path] = norm
    if "type.scale.hero" in clean:
        lo, hi = (int(x) for x in clean["type.scale.hero"].split(","))
        if hi > HERO_MAX:
            problems.append(Problem("hero-too-big", "type.scale.hero", value=clean["type.scale.hero"], max=HERO_MAX))
    if "type.display.lh" in clean and float(clean["type.display.lh"]) < DISPLAY_LH_MIN:
        problems.append(Problem("lh-too-tight", "type.display.lh", value=clean["type.display.lh"], min=numstr(DISPLAY_LH_MIN)))
    return clean, problems


def look_hash(presetId: str, overrides: dict) -> str:
    """What an approval is bound to: the base and the string overrides, in canonical form. The name is not part of it (renaming is not a new look)."""
    return canon.hash16({"presetId": presetId, "overrides": {k: overrides[k] for k in sorted(overrides)}})


# ---- the brief a creator approves --------------------------------------------------------------------------------------------------

BRIEF_KEYS = ("schemaVersion", "name", "presetId", "overrides", "references", "traits", "notTaken", "limits")
TRAIT_KEYS = ("id", "seen", "chosen", "paths", "sources", "byRequest", "roleSources")
PALETTE_WHOLESALE = 3        # this many role overrides or more may not all come from one source
DEVICE_KEYS = ("what", "avoid")


def _text(value, where, problems, *, min_len=1, limit=TEXT_MAX):
    if not isinstance(value, str) or not (min_len <= len(value.strip()) <= limit) or re.search(r"[\x00-\x08\x0b-\x1f]", value):
        problems.append(Problem("text-invalid", where, max=limit))
        return None
    if _POINTER.search(value):
        problems.append(Problem("text-pointer", where))
        return None
    return value.strip()


def _only(obj, allowed, where, problems):
    if not isinstance(obj, dict):
        problems.append(Problem("shape", where))
        return False
    for key in obj:
        if key not in allowed:
            problems.append(Problem("key-unknown", "%s.%s" % (where, key) if where else str(key)))
    return True


def brief_hash(brief) -> str:
    """What the creator's approval is bound to: the whole brief as the sheet shows it (name, base, values, references, traits with their sources, what was not
    taken, limits). Any change after the sheet was made is another brief."""
    return canon.hash16(brief)


def brand_hash(brand) -> str:
    """What a render run is bound to on the brand side: the parts of the brand the engine reads when it paints a post (palette, fonts, locks, art support)."""
    visual = (brand or {}).get("visual") if isinstance((brand or {}).get("visual"), dict) else {}
    return canon.hash16({k: visual.get(k) for k in ("palette", "fonts", "locks", "art") if visual.get(k) is not None})


def matrix_cells(preset) -> list:
    """The cells a look is rendered on before it is saved: every slide type of the base preset with each variant the preset styles (`type:variant`), sorted."""
    variants = preset.get("variants") if isinstance(preset, dict) else None
    return sorted("%s:%s" % (t, v) for t, vs in (variants or {}).items() if isinstance(vs, list) for v in vs)


RECORD_KEYS = ("schemaVersion", "kind", "briefHash", "lookHash", "brandHash", "presetId", "presetVersion", "dialect", "cells", "dialectFlags", "sheetSlides")


def check_record(record, *, brief, look, brand, preset, dialect):
    """Problems with the run record of look_sheet.mjs (`look-render.json`): it must exist for exactly this brief, this look and this brand, cover every cell of the
    base preset's matrix with no BLOCK and no FIX, and say that the free text carries no other dialect's markers. The record is a file the script writes beside the
    brief; a later change to the brief, the look or the brand's palette, fonts or locks makes it stale."""
    if not isinstance(record, dict) or record.get("kind") != "look-render" or record.get("schemaVersion") != 1:
        return [Problem("record-missing", "record")]
    problems = []
    if record.get("briefHash") != brief_hash(brief) or record.get("lookHash") != look_hash(look["presetId"], look["overrides"]) or record.get("presetId") != look["presetId"]:
        problems.append(Problem("record-stale", "record", what="brief"))
    if record.get("brandHash") != brand_hash(brand):
        problems.append(Problem("record-stale", "record", what="brand"))
    if record.get("presetVersion") != (preset or {}).get("version"):
        problems.append(Problem("record-stale", "record", what="preset"))
    cells = record.get("cells")
    seen = {}
    for c in cells if isinstance(cells, list) else []:
        if isinstance(c, dict) and isinstance(c.get("type"), str) and isinstance(c.get("variant"), str):
            seen["%s:%s" % (c["type"], c["variant"])] = c
    missing = [c for c in matrix_cells(preset) if c not in seen]
    if missing:
        problems.append(Problem("record-incomplete", "record", have=len(seen), need=len(matrix_cells(preset)), first=missing[0]))
    bad = [k for k, c in seen.items() if c.get("block") != 0 or c.get("fix") != 0]
    if bad:
        problems.append(Problem("record-failed", "record", first=sorted(bad)[0], count=len(bad)))
    if record.get("dialect") != dialect or record.get("dialectFlags") != 0:
        problems.append(Problem("record-dialect", "record", dialect=dialect))
    return problems


def look_settings(data, *, bindings=None, fonts=None):
    """Normalize and check the fields shared by an approved brief and a portable saved look."""
    problems = []
    name = _text(data.get("name"), "name", problems, limit=NAME_MAX)
    if name and name.lower() in BASES + ("presence",):
        problems.append(Problem("name-shipped", "name"))
    base = data.get("presetId")
    if base == "presence":
        problems.append(Problem("base-presence", "presetId", nearest=PRESENCE_NEAREST))
    elif base not in BASES:
        problems.append(Problem("base-unknown", "presetId", value=str(base)[:40]))
    clean, over = check_overrides(data.get("overrides"), bindings, fonts)
    problems += over
    if isinstance(data.get("overrides"), dict) and not clean:
        problems.append(Problem("overrides-empty", "overrides"))
    return {"name": name, "presetId": base, "overrides": clean}, problems


def validate_brief(brief, *, bindings=None, fonts=None):
    """(look, problems). `look` is `{name, presetId, overrides}` ready to be saved, or None. The first problems to read are the two declines:
    `refs-few` (under three references) and `refs-one-source` (all from one creator): the feature stops there and says why."""
    problems: list[Problem] = []
    if not _only(brief, BRIEF_KEYS, "", problems):
        return None, problems
    if brief.get("schemaVersion") != 1:
        problems.append(Problem("schema-version", "schemaVersion"))
    refs = brief.get("references")
    sources = set()
    if not isinstance(refs, list):
        problems.append(Problem("refs-few", "references", have=0, need=MIN_REFERENCES))
    else:
        for i, ref in enumerate(refs):
            where = "references.%d" % i
            if _only(ref, ("source",), where, problems) and isinstance(ref.get("source"), str) and _SOURCE.match(ref["source"]):
                sources.add(ref["source"])
            elif isinstance(ref, dict) and "source" in ref:
                problems.append(Problem("source-label", where + ".source"))
            elif isinstance(ref, dict):
                problems.append(Problem("source-label", where))
        if len(refs) < MIN_REFERENCES:
            problems.append(Problem("refs-few", "references", have=len(refs), need=MIN_REFERENCES))
        elif len(sources) < MIN_SOURCES:
            problems.append(Problem("refs-one-source", "references", have=len(sources), need=MIN_SOURCES))
    look, settings_problems = look_settings(brief, bindings=bindings, fonts=fonts)
    problems += settings_problems
    clean = look["overrides"]
    traits = brief.get("traits")
    claimed: dict[str, str] = {}
    seen_ids: list[str] = []
    if not isinstance(traits, list):
        problems.append(Problem("traits-missing", "traits"))
        traits = []
    for i, t in enumerate(traits):
        where = "traits.%d" % i
        if not _only(t, TRAIT_KEYS, where, problems):
            continue
        tid = t.get("id")
        if tid not in TRAITS or tid in seen_ids:
            problems.append(Problem("trait-id", where + ".id", value=str(tid)[:30]))
            continue
        seen_ids.append(tid)
        _text(t.get("seen"), where + ".seen", problems)
        _text(t.get("chosen"), where + ".chosen", problems)
        paths = t.get("paths", [])
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            problems.append(Problem("shape", where + ".paths"))
            continue
        srcs = t.get("sources", [])
        if not isinstance(srcs, list) or not all(isinstance(x, str) and _SOURCE.match(x) and x in sources for x in srcs) or len(set(srcs)) != len(srcs):
            problems.append(Problem("trait-sources", where + ".sources", trait=tid))
            srcs = []
        by_request = t.get("byRequest", False)
        if not isinstance(by_request, bool):
            problems.append(Problem("shape", where + ".byRequest"))
            by_request = False
        if paths and not srcs:
            problems.append(Problem("trait-no-source", where, trait=tid))
        elif paths and len(srcs) < 2 and not by_request:
            problems.append(Problem("trait-one-source", where, trait=tid, source=srcs[0]))
        elif by_request and (len(srcs) >= 2 or not paths):
            problems.append(Problem("by-request-needless", where, trait=tid))
        role_sources = t.get("roleSources")
        if role_sources is not None and tid != "palette":
            problems.append(Problem("key-unknown", where + ".roleSources"))
        if tid == "palette":
            role_paths = [p for p in paths if p.startswith("roles.")]
            if role_sources is None:
                role_sources = {}
            if not isinstance(role_sources, dict) or set(role_sources) != set(role_paths) or not all(v == "brand" or (isinstance(v, str) and v in sources) for v in role_sources.values()):
                problems.append(Problem("palette-sources", where + ".roleSources"))
            elif len(role_paths) >= PALETTE_WHOLESALE and len(set(role_sources.values())) < 2:
                problems.append(Problem("palette-one-source", where + ".roleSources", source=next(iter(role_sources.values()))))
        for p in paths:
            if PATH_TRAIT.get(p) != tid:
                problems.append(Problem("trait-path", p, trait=tid))
            elif p in claimed:
                problems.append(Problem("trait-path", p, trait=tid))
            else:
                claimed[p] = tid
    for tid in TRAITS:
        if traits and tid not in seen_ids:
            problems.append(Problem("trait-absent", "traits", trait=tid))
    for p in sorted(clean):
        if p not in claimed:
            problems.append(Problem("override-unexplained", p))
    for p in sorted(claimed):
        if p not in clean and not any(q.get("where") == p for q in problems):
            problems.append(Problem("trait-path-phantom", p))
    limits = brief.get("limits", [])
    if not isinstance(limits, list):
        problems.append(Problem("shape", "limits"))
    else:
        for i, lim in enumerate(limits):
            where = "limits.%d" % i
            if _only(lim, ("trait", "why"), where, problems):
                if lim.get("trait") not in TRAITS:
                    problems.append(Problem("trait-id", where + ".trait", value=str(lim.get("trait"))[:30]))
                _text(lim.get("why"), where + ".why", problems)
    nt = brief.get("notTaken")
    if not _only(nt, ("devices",), "notTaken", problems) or not isinstance(nt.get("devices"), list):
        problems.append(Problem("devices-missing", "notTaken.devices"))
    else:
        for i, dev in enumerate(nt["devices"]):
            where = "notTaken.devices.%d" % i
            if not _only(dev, DEVICE_KEYS, where, problems):
                continue
            _text(dev.get("what"), where + ".what", problems)
            avoid = dev.get("avoid", {})
            if not isinstance(avoid, dict):
                problems.append(Problem("shape", where + ".avoid"))
                continue
            for p, v in avoid.items():
                if p in clean and normalize_value(p, v) == clean[p]:
                    problems.append(Problem("device-taken", p, value=clean[p]))
    if any(p["code"] not in ("value-not-canonical",) for p in problems):
        return None, problems
    return look, problems


def declines(problems) -> list[dict]:
    """The problems that mean the feature stops before any design work (never enough evidence to call it a style)."""
    return [p for p in problems if p["code"] in ("refs-few", "refs-one-source")]


# ---- sentences for the creator -----------------------------------------------------------------------------------------------------
# The dialects the plugin keeps: eg, gulf, levant, msa-white, en. A code that has no sentence for a dialect is a bug (test_personal_look checks all).

SAY = {
    "refs-few": {
        "eg": "محتاج {need} بوستات على الأقل عشان نطلّع ستايل، وانت بعتّ {have}. ابعتلي كمان من اللي عاجبك.",
        "gulf": "أحتاج {need} بوستات على الأقل عشان نطلع ستايل، وأنت أرسلت {have}. أرسل لي زيادة من اللي يعجبك.",
        "levant": "بدّي {need} بوستات عالأقل لنطلّع ستايل، وانت بعتّ {have}. ابعتلي كمان من اللي عاجبك.",
        "msa-white": "أحتاج إلى {need} منشورات على الأقل لاستخلاص أسلوب، وقد أرسلتَ {have}. أرسل المزيد مما يعجبك.",
        "en": "A style needs at least {need} posts and you sent {have}. Send a few more you like.",
    },
    "refs-one-source": {
        "eg": "كل البوستات دي من صاحب واحد، وده نسخ مش ستايل. هاتلي بوستات من {need} صنّاع مختلفين على الأقل.",
        "gulf": "كل البوستات من صاحب واحد، وهذا نسخ مو ستايل. هات لي بوستات من {need} صنّاع مختلفين على الأقل.",
        "levant": "كل البوستات من صاحب واحد، وهيدا نسخ مش ستايل. جيبلي بوستات من {need} صنّاع مختلفين عالأقل.",
        "msa-white": "جميع المنشورات من صاحب واحد، وهذا نسخ لا أسلوب. أرسل منشورات من {need} صنّاع مختلفين على الأقل.",
        "en": "Every post is from one creator, which makes a copy, not a style. Send posts from at least {need} different creators.",
    },
    "schema-version": {
        "eg": "نسخة ملف الستايل غلط.",
        "gulf": "نسخة ملف الستايل غلط.",
        "levant": "نسخة ملف الستايل غلط.",
        "msa-white": "نسخة ملف الأسلوب غير صحيحة.",
        "en": "The style file version is wrong.",
    },
    "shape": {
        "eg": "شكل الملف مش مظبوط عند {where}.",
        "gulf": "شكل الملف غير مضبوط عند {where}.",
        "levant": "شكل الملف مش مظبوط عند {where}.",
        "msa-white": "شكل الملف غير صحيح عند {where}.",
        "en": "The file is shaped wrongly at {where}.",
    },
    "key-unknown": {
        "eg": "فيه خانة مش مسموحة في الملف ({where}). الملف بيحتوي على كلام عن الصفات بس.",
        "gulf": "فيه خانة غير مسموحة في الملف ({where}). الملف فيه كلام عن الصفات بس.",
        "levant": "في خانة مش مسموحة بالملف ({where}). الملف فيه كلام عن الصفات بس.",
        "msa-white": "في الملف خانة غير مسموحة ({where}). يحتوي الملف على وصف للصفات فقط.",
        "en": "The file has a field that is not allowed ({where}). It holds words about traits only.",
    },
    "text-invalid": {
        "eg": "النص عند {where} فاضي أو طويل (الحد {max} حرف).",
        "gulf": "النص عند {where} فاضي أو طويل (الحد {max} حرف).",
        "levant": "النص عند {where} فاضي أو طويل (الحد {max} حرف).",
        "msa-white": "النص عند {where} فارغ أو طويل (الحد {max} حرفًا).",
        "en": "The text at {where} is empty or too long (limit {max} characters).",
    },
    "text-pointer": {
        "eg": "النص عند {where} فيه رابط أو اسم حساب أو مسار صورة. الصور والحسابات مش بتتسجّل خالص.",
        "gulf": "النص عند {where} فيه رابط أو اسم حساب أو مسار صورة. الصور والحسابات ما تنحفظ أبدًا.",
        "levant": "النص عند {where} فيه رابط أو اسم حساب أو مسار صورة. الصور والحسابات ما بتنحفظ أبدًا.",
        "msa-white": "النص عند {where} يتضمن رابطًا أو اسم حساب أو مسار صورة. لا تُحفظ الصور ولا الحسابات أبدًا.",
        "en": "The text at {where} holds a link, an account name or a picture path. Pictures and accounts are never recorded.",
    },
    "source-label": {
        "eg": "كل بوست بيتعلّم بحرف مصدره بس (A أو B…)، من غير اسم ولا حساب.",
        "gulf": "كل بوست ينعلّم بحرف مصدره بس (A أو B…)، بدون اسم ولا حساب.",
        "levant": "كل بوست بينعلّم بحرف مصدره بس (A أو B…)، بلا اسم ولا حساب.",
        "msa-white": "يُعلَّم كل منشور بحرف مصدره فقط (A أو B…)، دون اسم أو حساب.",
        "en": "Each post is marked only with the letter of its source (A, B...), never a name or account.",
    },
    "name-shipped": {
        "eg": "الاسم ده اسم ستايل جاهز عندنا. اختار اسم تاني لستايلك.",
        "gulf": "هذا الاسم اسم ستايل جاهز عندنا. اختر اسم ثاني لستايلك.",
        "levant": "هيدا اسم ستايل جاهز عنّا. اختار اسم تاني لستايلك.",
        "msa-white": "هذا الاسم لأسلوب جاهز لدينا. اختر اسمًا آخر لأسلوبك.",
        "en": "That is the name of a shipped look. Pick another name for yours.",
    },
    "base-unknown": {
        "eg": "الستايل الأساسي ده مش من اللي بنبني عليهم. اختار واحد من: {names}.",
        "gulf": "الستايل الأساسي هذا مو من اللي نبني عليهم. اختر واحد من: {names}.",
        "levant": "الستايل الأساسي هيدا مش من اللي منبني عليهم. اختار واحد من: {names}.",
        "msa-white": "هذا الأسلوب الأساسي ليس من الأساليب التي نبني عليها. اختر واحدًا من: {names}.",
        "en": "That base look is not one we build on. Pick one of: {names}.",
    },
    "base-presence": {
        "eg": "ستايل «حضور» محتاج صورك وبيغيّر لون التمييز بس، فمينفعش أساس لستايل شخصي. الأقرب ليه: «{nearest}».",
        "gulf": "ستايل «حضور» يحتاج صورك ويغيّر لون التمييز بس، فما ينفع أساس لستايل شخصي. الأقرب له: «{nearest}».",
        "levant": "ستايل «حضور» بدو صورك وبيغيّر لون التمييز بس، فما بينفع أساس لستايل شخصي. الأقرب إلو: «{nearest}».",
        "msa-white": "أسلوب «حضور» يحتاج إلى صورك ولا يغيّر إلا لون التمييز، فلا يصلح أساسًا لأسلوب شخصي. الأقرب إليه: «{nearest}».",
        "en": "The Presence look needs your photos and only changes the accent, so it cannot be the base of a personal look. The nearest is \"{nearest}\".",
    },
    "trait-sources": {
        "eg": "صفة \"{trait}\": لازم تتكتب المصادر اللي اتشافت فيها بحروفها (A أو B) من اللي عندك فعلًا.",
        "gulf": "صفة \"{trait}\": لازم تنكتب المصادر اللي انشافت فيها بحروفها (A أو B) من اللي عندك فعلًا.",
        "levant": "صفة \"{trait}\": لازم تنكتب المصادر اللي انشافت فيها بحروفها (A أو B) من اللي عندك فعلًا.",
        "msa-white": "صفة \"{trait}\": يجب كتابة المصادر التي ظهرت فيها بحروفها (A أو B) مما أُرسل فعلًا.",
        "en": "Trait \"{trait}\": list the sources it was seen in by letter (A or B), from the sources actually sent.",
    },
    "trait-no-source": {
        "eg": "صفة \"{trait}\" اتطبّقت من غير ما تتذكر في أنهي مصدر اتشافت.",
        "gulf": "صفة \"{trait}\" انطبّقت من غير ما تنذكر في أي مصدر انشافت.",
        "levant": "صفة \"{trait}\" انطبّقت من غير ما تنذكر بأي مصدر انشافت.",
        "msa-white": "طُبّقت صفة \"{trait}\" دون ذكر المصدر الذي ظهرت فيه.",
        "en": "The trait \"{trait}\" was applied without saying which source it was seen in.",
    },
    "trait-one-source": {
        "eg": "صفة \"{trait}\" اتشافت عند صانع واحد ({source}) بس. الستايل بياخد اللي يتكرر بين الصنّاع، فمنأخدهاش إلا لو طلبتها بالاسم.",
        "gulf": "صفة \"{trait}\" انشافت عند صانع واحد ({source}) بس. الستايل ياخذ اللي يتكرر بين الصنّاع، فما نأخذها إلا لو طلبتها بالاسم.",
        "levant": "صفة \"{trait}\" انشافت عند صانع واحد ({source}) بس. الستايل بياخد اللي بيتكرر بين الصنّاع، فما منأخدها إلا إذا طلبتها بالاسم.",
        "msa-white": "صفة \"{trait}\" ظهرت عند صانع واحد ({source}) فقط. يأخذ الأسلوب ما يتكرر بين الصنّاع، فلا تؤخذ إلا إن طلبتها بالاسم.",
        "en": "The trait \"{trait}\" was seen with one creator only ({source}). A style takes what recurs across creators, so it is taken only if you ask for it by name.",
    },
    "by-request-needless": {
        "eg": "علامة «بطلب المستخدم» على صفة \"{trait}\" مالهاش لازمة (اتشافت عند أكتر من صانع أو مفيش بيها تعديل).",
        "gulf": "علامة «بطلب المستخدم» على صفة \"{trait}\" ما لها داعي (انشافت عند أكثر من صانع أو ما فيها تعديل).",
        "levant": "علامة «بطلب المستخدم» عالصفة \"{trait}\" مش لازمة (انشافت عند أكتر من صانع أو ما فيها تعديل).",
        "msa-white": "علامة «بطلب المستخدم» على صفة \"{trait}\" لا داعي لها (ظهرت عند أكثر من صانع أو لا تعديل فيها).",
        "en": "The \"by request\" mark on the trait \"{trait}\" is not needed (it was seen with more than one creator, or nothing is set for it).",
    },
    "palette-sources": {
        "eg": "لكل لون اتغيّر في الألوان لازم يتكتب مصدره: حرف المصدر أو «brand» لو من ألوان البراند.",
        "gulf": "لكل لون تغيّر في الألوان لازم ينكتب مصدره: حرف المصدر أو «brand» لو من ألوان البراند.",
        "levant": "لكل لون تغيّر بالألوان لازم ينكتب مصدره: حرف المصدر أو «brand» إذا من ألوان البراند.",
        "msa-white": "يجب كتابة مصدر كل لون تغيّر في الألوان: حرف المصدر أو «brand» إن كان من ألوان البراند.",
        "en": "Each colour that changed needs its source: the source letter, or \"brand\" when it comes from the brand's own colours.",
    },
    "palette-one-source": {
        "eg": "الألوان كلها جاية من صانع واحد ({source}). ده بالظبط نسخ لباليت حد. لازم لون على الأقل يجي من صانع تاني أو من ألوان البراند.",
        "gulf": "الألوان كلها من صانع واحد ({source}). هذا نسخ لباليت واحد. لازم لون على الأقل يجي من صانع ثاني أو من ألوان البراند.",
        "levant": "الألوان كلها من صانع واحد ({source}). هيدا نسخ لباليت حدا. لازم لون عالأقل يجي من صانع تاني أو من ألوان البراند.",
        "msa-white": "جميع الألوان من صانع واحد ({source}). وهذا نسخ للوحة ألوان واحدة. يجب أن يأتي لون واحد على الأقل من صانع آخر أو من ألوان البراند.",
        "en": "Every colour comes from one creator ({source}), which copies one palette. At least one colour must come from another creator or from the brand's own colours.",
    },
    "record-missing": {
        "eg": "مفيش سجل تجربة الستايل على كل السلايدات. شغّل ورقة الصفات الأول.",
        "gulf": "ما فيه سجل تجربة الستايل على كل الشرائح. شغّل ورقة الصفات أول.",
        "levant": "ما في سجل تجربة الستايل عكل السلايدات. شغّل ورقة الصفات أول.",
        "msa-white": "لا يوجد سجل لتجربة الأسلوب على كل الشرائح. شغّل ورقة الصفات أولًا.",
        "en": "There is no record of the look being rendered on every slide. Run the trait sheet first.",
    },
    "record-stale": {
        "eg": "السجل ده اتعمل لحاجة تانية ({what}) غير اللي بتتحفظ دلوقتي. شغّل ورقة الصفات تاني.",
        "gulf": "هذا السجل انسوى لشي ثاني ({what}) غير اللي ينحفظ الحين. شغّل ورقة الصفات مرة ثانية.",
        "levant": "هيدا السجل انعمل لشي تاني ({what}) غير اللي عم ينحفظ هلق. شغّل ورقة الصفات مرة تانية.",
        "msa-white": "أُعدّ هذا السجل لشيء آخر ({what}) غير ما يُحفظ الآن. شغّل ورقة الصفات من جديد.",
        "en": "This record was made for something else ({what}) than what is being saved. Run the trait sheet again.",
    },
    "record-incomplete": {
        "eg": "التجربة ما غطّتش كل أنواع السلايدات ({have} من {need}، أولها {first}). شغّل ورقة الصفات تاني.",
        "gulf": "التجربة ما غطّت كل أنواع الشرائح ({have} من {need}، أولها {first}). شغّل ورقة الصفات مرة ثانية.",
        "levant": "التجربة ما غطّت كل أنواع السلايدات ({have} من {need}، أولها {first}). شغّل ورقة الصفات مرة تانية.",
        "msa-white": "لم تغطِّ التجربة كل أنواع الشرائح ({have} من {need}، أولها {first}). شغّل ورقة الصفات من جديد.",
        "en": "The run did not cover every slide type ({have} of {need}, first missing {first}). Run the trait sheet again.",
    },
    "record-failed": {
        "eg": "السلايد {first} (و{count} غيره) طلع فيه عيب مانع في الفحص. الستايل مش هيتحفظ قبل ما يتصلّح.",
        "gulf": "الشريحة {first} (و{count} غيرها) طلع فيها عيب مانع في الفحص. الستايل ما ينحفظ قبل ما ينصلح.",
        "levant": "السلايد {first} (و{count} غيره) طلع فيه عيب مانع بالفحص. الستايل ما رح ينحفظ قبل ما ينصلّح.",
        "msa-white": "ظهر في الشريحة {first} (و{count} غيرها) عيب مانع في الفحص. لن يُحفظ الأسلوب قبل إصلاحه.",
        "en": "The slide {first} (and {count} more) has a blocking fault in the check. The look is not saved until it is fixed.",
    },
    "record-dialect": {
        "eg": "الكلام اللي على الورقة ما اتفحصش على لهجة البراند ({dialect}) أو فيه كلمات من لهجة تانية.",
        "gulf": "الكلام اللي على الورقة ما انفحص على لهجة البراند ({dialect}) أو فيه كلمات من لهجة ثانية.",
        "levant": "الكلام اللي عالورقة ما انفحص على لهجة البراند ({dialect}) أو فيه كلمات من لهجة تانية.",
        "msa-white": "لم يُفحص كلام الورقة على لهجة البراند ({dialect}) أو فيه كلمات من لهجة أخرى.",
        "en": "The text on the sheet was not checked against the brand's dialect ({dialect}) or carries another dialect's words.",
    },
    "approved-mismatch": {
        "eg": "اللي اتوافق عليه مش هو اللي على الورقة اللي اتعرضت. اعرض الورقة تاني واستنى موافقة جديدة.",
        "gulf": "اللي انوافق عليه مو هو اللي على الورقة اللي انعرضت. اعرض الورقة مرة ثانية واستنى موافقة جديدة.",
        "levant": "اللي انوافق عليه مش هو اللي عالورقة اللي انعرضت. اعرض الورقة مرة تانية واستنى موافقة جديدة.",
        "msa-white": "ما وُوفق عليه ليس ما في الورقة المعروضة. اعرض الورقة من جديد وانتظر موافقة جديدة.",
        "en": "What was approved is not what the sheet showed. Show the sheet again and wait for a new yes.",
    },
    "dialect-flag": {
        "eg": "الكلام عند {where} فيه \"{value}\" وده من لهجة تانية غير لهجة البراند. اكتبه بلهجة البراند.",
        "gulf": "الكلام عند {where} فيه \"{value}\" وهذا من لهجة ثانية غير لهجة البراند. اكتبه بلهجة البراند.",
        "levant": "الكلام عند {where} فيه \"{value}\" وهيدا من لهجة تانية غير لهجة البراند. اكتبو بلهجة البراند.",
        "msa-white": "في الكلام عند {where} لفظ \"{value}\" من لهجة غير لهجة البراند. اكتبه بلهجة البراند.",
        "en": "The text at {where} has \"{value}\" from a dialect other than the brand's. Write it in the brand's dialect.",
    },
    "overrides-shape": {
        "eg": "خانة القيم لازم تكون قايمة بأسماء وقيم.",
        "gulf": "خانة القيم لازم تكون قايمة بأسماء وقيم.",
        "levant": "خانة القيم لازم تكون قايمة بأسماء وقيم.",
        "msa-white": "خانة القيم يجب أن تكون قائمة بأسماء وقيم.",
        "en": "The values must be a list of names and values.",
    },
    "overrides-empty": {
        "eg": "مفيش أي قيمة مقبولة، فالستايل هيطلع نفس الستايل الأساسي بالظبط.",
        "gulf": "ما فيه أي قيمة مقبولة، فالستايل بيطلع نفس الأساسي بالضبط.",
        "levant": "ما في أي قيمة مقبولة، فالستايل رح يطلع نفس الأساسي بالضبط.",
        "msa-white": "لا توجد أي قيمة مقبولة، فسيطابق الأسلوب الأساسي تمامًا.",
        "en": "No value was accepted, so the look would be identical to its base.",
    },
    "path-unknown": {
        "eg": "الإعداد {where} مش واحد من اللي بنقدر نغيّره في ستايل شخصي.",
        "gulf": "الإعداد {where} مو من اللي نقدر نغيّره في ستايل شخصي.",
        "levant": "الإعداد {where} مش من اللي منقدر نغيّره بستايل شخصي.",
        "msa-white": "الإعداد {where} ليس مما يمكن تغييره في أسلوب شخصي.",
        "en": "{where} is not a setting a personal look can change.",
    },
    "value-not-string": {
        "eg": "القيمة عند {where} لازم تتكتب كنص (مثلًا \"800\").",
        "gulf": "القيمة عند {where} لازم تنكتب كنص (مثلًا \"800\").",
        "levant": "القيمة عند {where} لازم تنكتب كنص (مثلًا \"800\").",
        "msa-white": "يجب كتابة القيمة عند {where} نصًّا (مثل \"800\").",
        "en": "The value at {where} must be written as text (for example \"800\").",
    },
    "path-unbound": {
        "eg": "الستايل الأساسي مش بيسمح بتغيير {where}.",
        "gulf": "الستايل الأساسي ما يسمح بتغيير {where}.",
        "levant": "الستايل الأساسي ما بيسمح بتغيير {where}.",
        "msa-white": "لا يسمح الأسلوب الأساسي بتغيير {where}.",
        "en": "The base look does not allow changing {where}.",
    },
    "value-invalid": {
        "eg": "القيمة \"{value}\" عند {where} مش مقبولة.",
        "gulf": "القيمة \"{value}\" عند {where} غير مقبولة.",
        "levant": "القيمة \"{value}\" عند {where} مش مقبولة.",
        "msa-white": "القيمة \"{value}\" عند {where} غير مقبولة.",
        "en": "The value \"{value}\" at {where} is not accepted.",
    },
    "value-not-canonical": {
        "eg": "القيمة عند {where} اتكتبت \"{value}\" واتحوّلت لـ \"{canonical}\".",
        "gulf": "القيمة عند {where} انكتبت \"{value}\" وتحوّلت لـ \"{canonical}\".",
        "levant": "القيمة عند {where} انكتبت \"{value}\" وتحوّلت لـ \"{canonical}\".",
        "msa-white": "كُتبت القيمة عند {where} \"{value}\" وحُوّلت إلى \"{canonical}\".",
        "en": "The value at {where} was written \"{value}\" and became \"{canonical}\".",
    },
    "font-unknown": {
        "eg": "الخط {value} مش من الخطوط اللي معانا.",
        "gulf": "الخط {value} مو من الخطوط اللي معنا.",
        "levant": "الخط {value} مش من الخطوط اللي معنا.",
        "msa-white": "الخط {value} ليس من الخطوط المتوفرة لدينا.",
        "en": "The font {value} is not one of the bundled fonts.",
    },
    "hero-too-big": {
        "eg": "حجم العنوان {value} أكبر من {max}، والمحرك هيصغّره.",
        "gulf": "حجم العنوان {value} أكبر من {max}، والمحرك بيصغّره.",
        "levant": "حجم العنوان {value} أكبر من {max}، والمحرك رح يصغّره.",
        "msa-white": "حجم العنوان {value} أكبر من {max}، وسيصغّره المحرك.",
        "en": "The headline size {value} is above {max}; the engine would shrink it.",
    },
    "lh-too-tight": {
        "eg": "تباعد سطور العنوان {value} أضيق من {min}، والنقط العربي هتلزق في السطر اللي بعده.",
        "gulf": "تباعد سطور العنوان {value} أضيق من {min}، ونقط الحروف بتلزق بالسطر اللي بعده.",
        "levant": "تباعد سطور العنوان {value} أضيق من {min}، ونقط الحروف رح تلزق بالسطر اللي بعده.",
        "msa-white": "تباعد سطور العنوان {value} أضيق من {min}، فتلامس نقاط الحروف السطر التالي.",
        "en": "The headline line height {value} is under {min}; Arabic dots would touch the next line.",
    },
    "traits-missing": {
        "eg": "ورقة الصفات ناقصة: لازم كل صفة من السبعة تتذكر، حتى لو ما اتقرتش.",
        "gulf": "ورقة الصفات ناقصة: لازم كل صفة من السبع تنذكر، حتى لو ما انقرت.",
        "levant": "ورقة الصفات ناقصة: لازم كل صفة من السبعة تنذكر، حتى لو ما انقرت.",
        "msa-white": "ورقة الصفات ناقصة: يجب ذكر كل صفة من السبع، حتى إن لم تُقرأ.",
        "en": "The trait sheet is incomplete: all seven traits must be listed, even one that could not be read.",
    },
    "trait-id": {
        "eg": "الصفة {value} مش من الصفات السبعة أو اتكررت.",
        "gulf": "الصفة {value} مو من الصفات السبع أو تكررت.",
        "levant": "الصفة {value} مش من الصفات السبعة أو تكررت.",
        "msa-white": "الصفة {value} ليست من الصفات السبع أو تكررت.",
        "en": "The trait {value} is not one of the seven or is listed twice.",
    },
    "trait-absent": {
        "eg": "صفة \"{trait}\" ناقصة من الورقة.",
        "gulf": "صفة \"{trait}\" ناقصة من الورقة.",
        "levant": "صفة \"{trait}\" ناقصة من الورقة.",
        "msa-white": "صفة \"{trait}\" ناقصة من الورقة.",
        "en": "The trait \"{trait}\" is missing from the sheet.",
    },
    "trait-path": {
        "eg": "الإعداد {where} مش تابع لصفة \"{trait}\" أو اتذكر مرتين.",
        "gulf": "الإعداد {where} مو تابع لصفة \"{trait}\" أو انذكر مرتين.",
        "levant": "الإعداد {where} مش تابع لصفة \"{trait}\" أو انذكر مرتين.",
        "msa-white": "الإعداد {where} لا يتبع صفة \"{trait}\" أو ذُكر مرتين.",
        "en": "{where} does not belong to the trait \"{trait}\" or is listed twice.",
    },
    "trait-path-phantom": {
        "eg": "الورقة بتقول إن {where} اتغيّر، لكن مفيش قيمة ليه.",
        "gulf": "الورقة تقول إن {where} تغيّر، لكن ما فيه قيمة له.",
        "levant": "الورقة بتقول إنو {where} تغيّر، بس ما في قيمة إله.",
        "msa-white": "تذكر الورقة أن {where} تغيّر، ولا توجد له قيمة.",
        "en": "The sheet says {where} changed, but it has no value.",
    },
    "override-unexplained": {
        "eg": "القيمة عند {where} مش مذكورة في أي صفة على الورقة، وكل تغيير لازم يظهر لصاحب الستايل.",
        "gulf": "القيمة عند {where} مو مذكورة في أي صفة على الورقة، وكل تغيير لازم يظهر لصاحب الستايل.",
        "levant": "القيمة عند {where} مش مذكورة بأي صفة عالورقة، وكل تغيير لازم يظهر لصاحب الستايل.",
        "msa-white": "القيمة عند {where} غير مذكورة في أي صفة على الورقة، ويجب أن يظهر كل تغيير لصاحب الأسلوب.",
        "en": "The value at {where} is not explained by any trait on the sheet; every change must be visible to the creator.",
    },
    "devices-missing": {
        "eg": "لازم الورقة تقول صراحة اللي ما اتاخدش، حتى لو مفيش علامة مميزة (قايمة فاضية).",
        "gulf": "لازم الورقة تقول صراحة اللي ما انأخذ، حتى لو ما فيه علامة مميزة (قايمة فاضية).",
        "levant": "لازم الورقة تقول صراحة شو ما انأخد، حتى لو ما في علامة مميزة (قايمة فاضية).",
        "msa-white": "يجب أن تنص الورقة صراحةً على ما لم يُؤخذ، حتى لو لم توجد علامة مميزة (قائمة فارغة).",
        "en": "The sheet must say what was not taken, even when no signature device was seen (an empty list).",
    },
    "device-taken": {
        "eg": "الستايل واخد {where} = {value}، وده نفس العلامة اللي الورقة بتقول إنها مستبعدة.",
        "gulf": "الستايل آخذ {where} = {value}، وهذي نفس العلامة اللي الورقة تقول إنها مستبعدة.",
        "levant": "الستايل آخد {where} = {value}، وهيدي نفس العلامة اللي الورقة بتقول إنها مستبعدة.",
        "msa-white": "الأسلوب يأخذ {where} = {value}، وهي العلامة نفسها التي تقول الورقة إنها مستبعدة.",
        "en": "The look takes {where} = {value}, the very device the sheet says is excluded.",
    },
    "path-locked": {
        "eg": "{where} مقفول في البراند، فالستايل مش هيقدر يغيّره.",
        "gulf": "{where} مقفول في البراند، فالستايل ما يقدر يغيّره.",
        "levant": "{where} مقفول بالبراند، فالستايل ما بيقدر يغيّره.",
        "msa-white": "{where} مقفل في البراند، فلا يستطيع الأسلوب تغييره.",
        "en": "{where} is locked by the brand, so the look cannot change it.",
    },
    "look-invalid": {
        "eg": "ستايل عنده مشكلة ({where}).",
        "gulf": "الستايل فيه مشكلة ({where}).",
        "levant": "الستايل فيه مشكلة ({where}).",
        "msa-white": "في الأسلوب مشكلة ({where}).",
        "en": "The look has a problem ({where}).",
    },
}

DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")


def say(problem, dialect: str = "eg") -> str:
    """The sentence for one problem in the creator's dialect (an unknown dialect reads as msa-white)."""
    table = SAY.get(problem["code"]) or SAY["look-invalid"]
    text = table.get(dialect) or table["msa-white"]
    params = dict(problem.get("params") or {})
    params.setdefault("where", problem.get("where", ""))
    params.setdefault("value", "")
    params.setdefault("trait", "")
    params.setdefault("max", "")
    params.setdefault("min", "")
    params.setdefault("need", "")
    params.setdefault("have", "")
    params.setdefault("canonical", "")
    for key in ("source", "first", "count", "what", "dialect"):
        params.setdefault(key, "")
    names = {b: n for b, n in BASE_NAMES.items()}
    params.setdefault("names", "، ".join(n[1] for n in names.values()) if dialect == "en" else "، ".join(n[0] for n in names.values()))
    if params.get("nearest") in names:
        params["nearest"] = names[params["nearest"]][1 if dialect == "en" else 0]
    return text.format(**params)
