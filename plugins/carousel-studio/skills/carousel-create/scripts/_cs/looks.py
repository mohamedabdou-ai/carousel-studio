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
TRAIT_KEYS = ("id", "seen", "chosen", "paths")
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
    name = _text(brief.get("name"), "name", problems, limit=NAME_MAX)
    if name and name.lower() in BASES + ("presence",):
        problems.append(Problem("name-shipped", "name"))
    base = brief.get("presetId")
    if base not in BASES:
        problems.append(Problem("base-unknown", "presetId", value=str(base)[:40]))
    clean, over = check_overrides(brief.get("overrides"), bindings, fonts)
    problems += over
    if isinstance(brief.get("overrides"), dict) and not clean:
        problems.append(Problem("overrides-empty", "overrides"))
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
    return {"name": name, "presetId": base, "overrides": clean}, problems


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
        "eg": "الستايل الأساسي ({value}) مش من اللي بنبني عليهم. اختار واحد من: creator وnotebook وposter وswiss وinterface وheritage.",
        "gulf": "الستايل الأساسي ({value}) مو من اللي نبني عليهم. اختر واحد من: creator وnotebook وposter وswiss وinterface وheritage.",
        "levant": "الستايل الأساسي ({value}) مش من اللي منبني عليهم. اختار واحد من: creator وnotebook وposter وswiss وinterface وheritage.",
        "msa-white": "الأسلوب الأساسي ({value}) ليس من الأساليب التي نبني عليها. اختر واحدًا من: creator وnotebook وposter وswiss وinterface وheritage.",
        "en": "The base look ({value}) is not one we build on. Pick one of creator, notebook, poster, swiss, interface, heritage.",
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
    return text.format(**params)
