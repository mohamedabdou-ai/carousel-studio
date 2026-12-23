"""Check both ends of a template's range. Extract reusable bindings from hand-built pages."""

from __future__ import annotations

import copy
import re
import unicodedata

from . import CSError, canon, free, identity as I, looks, paths, schema, text
from .identity_art import Refusal

REQUIRED = {"step", "list", "number", "versus", "statement", "closing"}
TYPES = dict(
    step="step",
    list="summary",
    tiles="grid",
    check="checklist",
    quote="quote",
    number="stat",
    statement="rehook",
    versus="compare",
    timeline="timeline",
    prices="offer",
    closing="cta",
    menu="grid",
    bars="grid",
    shot="step",
    photo="item",
    poster="poster",
    chat="story-beat",
)
MARKS = {
    "@title",
    "@body",
    "@row.title",
    "@row.label",
    "@row.text",
    "@row.value",
    "@photo",
    "@wide",
    "@tall",
    "@media",
    "@art",
    "@topic",
    "@row",
    "@sideA",
    "@sideB",
    "@next",
    "@cta",
    "@cycle",
    "@checker",
    "@first",
    "@bar",
    "@who",
    "@rows",
    "@steps",
    "@cells",
    "@lead",
}


def own_templates(doc):
    if "look" in doc:
        return doc["templates"]
    shipped = {t["id"]: t for t in I.shipped()["templates"]}
    return [t for t in doc["templates"] if shipped.get(t["id"]) != t]


def nodes(node):
    yield node
    for child in node.kids:
        yield from nodes(child)


def single_symbol(value):
    v = value.strip()
    return not v or len(v) == 1 and unicodedata.category(v)[0] in "SP" and v != "@"


def clean(t):
    """Inspect the source, including branches that neither proof will use and CSS generated text."""
    html, css = t["html"], t["css"]
    if (
        len(html.encode()) > 12000
        or len(css.encode()) > 6000
        or re.search(r"<!|<\?", html)
        or re.search(r"/\*|\\|@|(?:https?:|www\.|url\s*\()", css, re.I)
    ):
        raise Refusal("template", t["id"])
    for literal in re.findall(r"""["']([^"']*)["']""", css):
        if not single_symbol(literal) and re.search(r"""(?:^|[;{])\s*content\s*:\s*["']""" + re.escape(literal), css, re.I):
            raise Refusal("literal", t["id"])
    allowed = free.contract()
    attrs = set(allowed["html"]["attributes"]) | {"data-if", "data-each", "data-or"}

    def field(key):
        return key in ("@title", "@body", "@row.title", "@row.label", "@row.text", "@row.value") or free._field_allowed(
            key, allowed["fields"]["allowed"]
        )

    def condition(key):
        k = key.removeprefix("!")
        return field(k) or k in {"@topic", "@photo", "@media", "@art", "@wide", "@tall", "rows", "@row"}

    if not all(condition(need) for need in t.get("needs", [])):
        raise Refusal("template", t["id"])

    def visit(node, repeating=False):
        if node.tag and (node.tag not in allowed["html"]["tags"] or set(node.attrs) - attrs):
            raise Refusal("template", t["id"])
        if node.text is not None:
            if not single_symbol(node.text) and node.text != "@step" and not (repeating and node.text.strip() == "@index"):
                raise Refusal("literal", t["id"])
            return
        for k, v in node.attrs.items():
            if (
                "@" in v
                and v.removeprefix("!") not in MARKS
                or re.search(r"(?:https?:|www\.|://|javascript:)", v, re.I)
                or k == "data-picture"
                and v not in ("@media", "@photo", "@art")
                or k == "data-field"
                and not field(v)
                or k == "data-if"
                and not condition(v)
                or k == "data-each"
                and (v not in ("rows", "lines", "sides", "bullets") or repeating or v != "lines" and not t.get("repeat"))
            ):
                raise Refusal("literal", t["id"])
        for child in node.kids:
            visit(child, repeating or "data-each" in node.attrs)

    visit(I._read(html))


def proof(t, size, dialect="eg"):
    """A real slide with the template's own fields and repeat count. Limits count letters and spaces, a row's heading and text together."""
    en, big = dialect == "en", size == "max"
    rep, html = t.get("repeat"), t["html"]
    limits = I.limits_at(t, rep[size] if rep else 0)
    refs = {n.attrs["data-field"] for n in nodes(I._read(html)) if "data-field" in n.attrs}
    kind = t["kind"]
    sl = {"id": "s02", "n": 2, "type": TYPES[kind], "visual": {"anchor": {"kind": "icon", "icon": "book-open"}}}

    def words(key, offset=0):
        """As many words as the template takes, or one."""
        pool = (
            "A clear plan for the week starts with one small task you can finish today before moving on to the next step".split()
            if en
            else "خطة بسيطة لكل يوم تبدأ بخطوة صغيرة تقدر تنجزها اليوم ثم تراجع ما فعلت وتختار من القائمة ما يناسب وقتك في الغد".split()
        )
        most = limits.get(key, {"title": 37, "body": 90, "row": 28, "side": 40, "line": 37}[key]) if big else 1
        if not big:
            return pool[offset % len(pool)][:limits.get(key, 40)]
        chosen = ""
        for word in (pool * 6)[offset:]:
            candidate = (chosen + " " + word).strip()
            if len(candidate) > most:
                break
            chosen = candidate
        # Exercise the boundary, including the last partial word.
        return (chosen + " " + pool[0] * 6).strip()[:most].rstrip().ljust(most, "s" if en else "ا")

    for ref in refs:
        if ref in ("@title", "title", "headline"):
            heading = "headline" if limits.get("title", 0) > 160 else "title"
            sl[heading if ref == "@title" else ref] = words("title")
        if ref in ("@body", "body", "sub"):
            sl["body" if ref == "@body" else ref] = words("body", offset=3)
    for ref, value in (
        ("number", {"value": "30", "unit": "min" if en else "دقيقة"}),
        ("ord", 1),
        ("attribution", "Lina" if en else "لينا"),
        ("bridge", "Next" if en else "والخطوة التالية؟"),
        ("kicker", "Plan" if en else "دليل عملي"),
    ):
        if ref in refs and (big or ref in (t.get("needs") or []) or ref in ("number", "ord")):
            sl[ref] = value
    if "cta.text" in refs and (big or kind == "closing"):
        sl["cta"] = {"kind": "save", "text": "Save the plan" if en else "احفظ الخطة"}
    field = rep["field"] if rep else None
    count = rep[size] if rep else 0
    if field == "sides" or any(k.startswith("sides.") for k in refs):
        sl["sides"] = []
        for i, label in enumerate(("Before", "After") if en else ("قبل", "بعد")):
            if field and i >= count:
                break
            side = {"text": words("side", i)}
            if "@row.label" in refs or f"sides.{i}.label" in refs:
                side["label"] = label
            sl["sides"].append(side)
    if field == "bullets":
        sl["bullets"] = [words("row", j) for j in range(count)]
    if field == "rows":
        items = []
        for j in range(count):
            has_text = "@row.text" in refs or f"items.{j}.text" in refs
            line = words("row", j)
            head = len(line)
            if has_text and " " in line:
                head = max(line.rfind(" ", 0, min(41, len(line) // 2 + 2)), 1)
                if len(line) - head > 81:
                    head = 40
            row = {"title": line[:min(head, 40)], "icon": "check"}
            if has_text and line[head:].strip():
                row["text"] = line[head:].strip()[:80]
            if "@row.value" in refs or f"items.{j}.value" in refs:
                row["value"] = str((j + 1) * 10)
            items.append(row)
        sl["items"] = items
    if field == "lines" or kind == "chat" or 'data-each="lines"' in html:
        count = count or (3 if big else 1)
        sl["demo"] = {"lines": [{"who": "me" if i % 2 else "them", "text": words("line", i)} for i in range(count)]}
    if "@media" in html:
        sl["media"] = {"slot": "screenshot" if kind == "shot" else "photo", "assetId": "proof-media"}
    return sl


def context(doc, locale):
    return {
        "base": "" if "look" in doc else I.shipped()["base"],
        "preset": "look" in doc,
        "dialect": locale.get("dialect", "eg"),
        "digits": locale.get("digits", "western"),
        "dir": "ltr" if locale.get("dialect") == "en" else "rtl",
        **I.cover_of(doc),
        "assets": {a["id"]: a for a in doc["assets"]},
    }


def proofs(t, doc, locale):
    try:
        clean(t)
        rep = t.get("repeat")
        if rep and (rep["min"] > rep["max"] or rep["max"] > {"rows": 6, "bullets": 8, "sides": 2, "lines": 3}[rep["field"]]):
            raise Refusal("template", t["id"])
        ctx = context(doc, locale)
        # Exercise photo-only templates even in a kit with no portrait.
        ctx.setdefault("photo", "proof-media")
        wide = "@wide" in t.get("needs", [])
        ctx["assets"]["proof-media"] = {"width": 960 if wide else 540, "height": 720}
        for size in ("min", "max"):
            slide = proof(t, size, ctx["dialect"])
            if t.get("tone"):
                slide["visual"]["tone"] = t["tone"]
            made = I.expand(t, slide, ctx)
            slide["free"] = {k: made[k] for k in ("html", "css")}
            errors = free.check_slide(slide)[0]
            # Reject a malformed proof here, while recovery can still omit just this page.
            errors.extend(e for e in schema.validate_named("spec", slide, def_name="slide")
                          if not (e["path"] == "/sides" and e["keyword"] == "minItems" and rep and rep["field"] == "sides"))
            if errors or len(set(made["fields"])) != len(made["fields"]) or not made["fields"]:
                raise Refusal("template", t["id"], reason=errors[:1], size=size)
            yield size, slide, ctx["assets"]["proof-media"]
    except (CSError, KeyError, TypeError, ValueError, IndexError, RecursionError) as e:
        raise Refusal("template", t["id"], reason=str(e)) from e


# Punctuation and directional or action signs carry the design, unlike a drawing of the subject.
SIGN = re.compile(r"^(?:(?:circle-|square-)?(?:check|x|plus|minus|cross|arrow|chevron|bookmark|quote|send|heart|star|sparkles?|share|thumbs-up|thumbs-down|move|corner|undo|redo|info|ban|circle-alert|triangle-alert|badge-check|badge-x))(?:-.*)?$")
POINT = re.compile(r"^(items|bullets|sides|demo\.lines)\.(\d+)(?:\.(title|text|value|label))?$")


def repeat_rows(root, count, source):
    """Collapse only adjacent siblings whose structure, signs and bindings match in order."""
    def positions(node):
        return {int(m[2]) for n in nodes(node)
                if (m := POINT.fullmatch(n.attrs.get("data-field", ""))) and m[1] == source}

    field = {"items": "rows", "bullets": "bullets", "sides": "sides", "demo.lines": "lines"}[source]
    repeat = {"field": field, "min": count, "max": count}
    for parent in nodes(root):
        for start in range(len(parent.kids) - count + 1):
            run = parent.kids[start:start + count]
            if any(positions(n) != {i} for i, n in enumerate(run)):
                continue
            copies = []
            for i, block in enumerate(run):
                row = block.clone()
                for el in nodes(row):
                    a = el.attrs
                    if m := POINT.fullmatch(a.get("data-field", "")):
                        a["data-field"] = "@row." + (m[3] or "title")
                    if a.get("data-icon") == "@topic":
                        a["data-icon"] = "@row"
                    if field == "lines" and "data-from" in a:
                        a["data-from"] = "@who"
                    if el.text and text.convert_digits(el.text.strip(), "western") == str(i + 1):
                        el.text = "@index"
                    el.attrs = dict(sorted(a.items()))
                copies.append(row)
            if len({n.html() for n in copies}) == 1:
                copies[0].attrs["data-each"] = field
                parent.kids[start:start + count] = copies[:1]
                repeat["min"] = max(1, count - 1)
                return repeat
    return repeat


def restore_indices(root, css, digits):
    """Undo only the exact badge and counter rule emitted together by expand()."""
    for el in nodes(root):
        classes = el.attrs.get("class", "").split()
        if not classes or el.kids or not re.fullmatch(r"f-i[1-8]", classes[-1]):
            continue
        counter = classes[-1]
        rule = '.%s::before{content:"%s"}' % (counter, text.convert_digits(counter[-1], digits))
        if rule not in css:
            continue
        css = css.replace(rule, "", 1)
        if len(classes) > 1:
            el.attrs["class"] = " ".join(classes[:-1])
        else:
            del el.attrs["class"]
        el.kids = [I._Node(text="@index")]
    return css


def extract(slide, doc, locale):
    page, kind = slide["free"], I.kind_of(slide)
    if free.check_slide(slide)[0]:
        raise Refusal("unbound")
    root = I._read(page["html"])
    if any("data-picture" in n.attrs for n in nodes(root)) and not (slide.get("media") or {}).get("assetId"):
        # Free pages can use a direct asset reference without a media slot. Require new media on the next post.
        slide = dict(slide, media={"slot": "photo", "assetId": "proof-media"})
        kind = I.kind_of(slide)
    bindings = [n.attrs["data-field"] for n in nodes(root) if "data-field" in n.attrs]
    if not bindings or set(bindings) != I.shown(slide) or len(set(bindings)) != len(bindings):
        raise Refusal("unbound")
    css = page.get("css", "")
    if not I.by_hand(slide):
        css = restore_indices(root, css, locale.get("digits", "western"))
    if "look" not in doc:
        css = css.removeprefix(I.shipped()["base"])
    limits = {}

    def room(key, size, cap=200):
        if size:
            limits[key] = min(cap, size + max(2, min(8, round(size * .1))))

    room("title", I._length(slide.get("title") or slide.get("headline")), 160 if slide.get("title") else 200)
    room("body", I._length(slide.get("body") or slide.get("sub")))
    t = {"id": "own-" + slide["id"], "kind": kind, "shape": "own-" + slide["id"], "css": css, "limits": limits}
    if (slide.get("visual") or {}).get("tone"):
        t["tone"] = slide["visual"]["tone"]
    for n in nodes(root):
        a = n.attrs
        if (a.get("data-edit") == "step" and len(n.kids) == 1 and n.kids[0].text
                and text.convert_digits(n.kids[0].text.strip(), "western") == str(slide["n"] - 1)):
            n.kids[0].text = "@step"
        if "data-field" in a:
            v = a["data-field"]
            a["data-field"] = {"title": "@title", "headline": "@title", "body": "@body", "sub": "@body"}.get(v, v)
        if "data-picture" in a:
            a["data-picture"] = "@media"
            t["needs"] = ["@media"]
        if "data-object" in a or "data-icon" in a and not SIGN.fullmatch(a["data-icon"]):
            a.pop("data-object", None)
            a["data-icon"] = "@topic"
    lines = (slide.get("demo") or {}).get("lines")
    for source in ("items", "bullets", "sides", "demo.lines"):
        points = lines if source == "demo.lines" else slide.get(source)
        if not points:
            continue
        t["repeat"] = repeat_rows(root, len(points), source)
        if source in ("items", "bullets"):
            cap = 200 if source == "bullets" else 121 if any(x.get("text") for x in points) else 40
            room("row", max(r["size"] for r in I.rows_of(slide)), cap)
            head = root.kids[0]
            head.attrs["class"] = re.sub(r"\s+f-n\d+\b", "", head.attrs.get("class", ""))
        else:
            room("side" if source == "sides" else "line", max(I._length(x.get("text")) for x in points),
                 200 if source == "sides" else 90)
        break
    t["html"] = root.html()
    list(proofs(t, doc, locale))
    if I.misfit(t, slide, context(doc, locale)):
        raise Refusal("unbound")
    return t


def check_settings(doc):
    base = doc["base"].split("@")[0]
    if base not in (*looks.BASES, "presence") or doc["base"] != base + "@1.0":
        raise Refusal("preset")
    preset = paths.read_json(paths.skill_root() / "styles" / base / "preset.json")
    fonts = {f["id"] for f in paths.read_json(paths.skill_root() / "fonts/registry.json")["families"]}
    for settings in (doc["look"], doc["look"]["cover"]):
        _, issues = looks.check_overrides(settings.get("overrides", {}), preset["brandBindings"], fonts)
        if issues:
            raise Refusal("overrides", issues[0]["where"])


def recover(spec):
    style = spec.get("style", {})
    base = style.get("presetId")
    locale = spec.get("locale", {})
    doc = dict(schemaVersion=1, source="post", base=base, assets=[], products=[],
               name="My look" if locale.get("dialect") == "en" else "شكلك الثابت")
    shipped = {}
    if base == "identity@1.0":
        snap = style.get("identity")
        if not snap:
            raise Refusal("preset")
        doc.update({k: copy.deepcopy(snap[k]) for k in ("id", "rev", "tokens", "chrome", "cover")})
        doc["closing"] = "closing-a"
        shipped = {t["id"]: t for t in I.shipped()["templates"]}
        if doc["chrome"].get("own") == "name":
            doc["chrome"].pop("logo", None)
    elif base:
        if not any(sl.get("type") == "cover" for sl in spec.get("slides", [])):
            raise Refusal("preset")
        settings = I.preset_settings(spec)
        doc.update(id="look-" + canon.hash16([base, settings]), rev=1, look=settings)
        check_settings(doc)
        names = looks.BASE_NAMES.get(base.split("@")[0], ("حضور", "Presence"))
        doc["name"] = names[locale.get("dialect") == "en"]
    else:
        raise Refusal("preset")
    ctx = context(doc, locale)
    ctx["assets"] = {a["id"]: a for a in spec.get("assets", [])}
    first, skipped = {}, {}
    for slide in spec["slides"]:
        page = slide.get("free") or {}
        if slide.get("type") == "cover" or not page.get("html"):
            continue
        tid = page.get("from", "").split(":")[0]
        original = None
        if tid in shipped and not I.by_hand(slide):
            try:
                original = I.expand(shipped[tid], slide, ctx)
            except (CSError, KeyError, ValueError):
                pass
        if original and all(original[k] == page.get(k, "") for k in ("html", "css")):
            t = shipped[tid]
        else:
            try:
                t = extract(slide, doc, locale)
            except Refusal as e:
                skipped[slide["id"]] = "skipped" if e.key in ("unbound", "literal") else "proofFailed"
                continue
            except (CSError, ValueError, KeyError, IndexError):
                skipped[slide["id"]] = "proofFailed"
                continue
        first[t["id"]] = t
        if t["kind"] == "closing":
            doc["closing"] = t["id"]
    doc["templates"] = list({**first, **shipped}.values())
    return doc, skipped
