"""Check both ends of a template's range. Extract reusable bindings from hand-built pages."""

from __future__ import annotations

import copy
import re
import unicodedata

from _cs import CSError, free, identity as I, text
from identity_art import Refusal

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
    "@row.text",
    "@row.value",
    "@photo",
    "@wide",
    "@tall",
    "@media",
    "@art",
    "@topic",
    "@row",
    "@next",
    "@cta",
    "@cycle",
    "@checker",
    "@first",
    "@bar",
    "@who",
    "@rows",
    "@cells",
    "@lead",
}


def own_templates(doc):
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
        return key in ("@title", "@body", "@row.title", "@row.text", "@row.value") or free._field_allowed(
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
            if not single_symbol(node.text) and not (repeating and node.text.strip() == "@index"):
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
                and (v not in ("rows", "lines") or repeating or v == "rows" and not t.get("repeat"))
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
        if key == "row" and "@row.text" not in refs:
            most = min(most, 40)  # the title of an item is never longer
        chosen = []
        for word in (pool * 5)[offset:]:
            if chosen and len(" ".join(chosen + [word])) > most:
                break
            chosen.append(word)
        return " ".join(chosen)

    for ref in refs:
        if ref in ("@title", "title", "headline"):
            sl["title" if ref == "@title" else ref] = words("title")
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
    if any(k.startswith("sides.") for k in refs):
        sl["sides"] = [
            {"label": v, "text": words("side", offset=i)} for i, v in enumerate(("Before", "After") if en else ("قبل", "بعد"))
        ]
    if rep:
        count = rep[size]
        items = []
        for j in range(count):
            line = words("row", offset=j).split()
            head = (len(line) + 1) // 2 if "@row.text" in refs else len(line)
            row = {"title": " ".join(line[:head]), "icon": "check"}
            if line[head:]:
                row["text"] = " ".join(line[head:])
            if "@row.value" in refs:
                row["value"] = str((j + 1) * 10)
            items.append(row)
        sl["items"] = items
    if kind == "chat" or 'data-each="lines"' in html:
        sl["demo"] = {"lines": [{"who": "me" if i % 2 else "them", "text": words("line", offset=i)} for i in range(3 if big else 1)]}
    if "@media" in html:
        sl["media"] = {"slot": "screenshot" if kind == "shot" else "photo", "assetId": "proof-media"}
    return sl


def context(doc, locale):
    return {
        "base": I.shipped()["base"],
        "dialect": locale.get("dialect", "eg"),
        "digits": locale.get("digits", "western"),
        "dir": "ltr" if locale.get("dialect") == "en" else "rtl",
        **doc["cover"],
        "assets": {a["id"]: a for a in doc["assets"]},
    }


def proofs(t, doc, locale):
    try:
        clean(t)
        rep = t.get("repeat")
        if rep and (rep["min"] > rep["max"] or rep["max"] > 6):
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
            if errors or len(set(made["fields"])) != len(made["fields"]) or not made["fields"]:
                raise Refusal("template", t["id"], reason=errors[:1], size=size)
            yield size, slide, ctx["assets"]["proof-media"]
    except (CSError, KeyError, TypeError, ValueError, IndexError, RecursionError) as e:
        raise Refusal("template", t["id"], reason=str(e)) from e


def repeat_rows(root, count):
    """Collapse only contiguous sibling blocks with identical structure and sequential bindings."""
    if count < 2:
        return False

    def positions(node):
        return {
            int(v[1]) for n in nodes(node) if (v := re.fullmatch(r"items\.(\d+)\.(title|text|value)", n.attrs.get("data-field", "")))
        }

    for parent in nodes(root):
        for start in range(len(parent.kids) - count + 1):
            run = parent.kids[start : start + count]
            if any(positions(n) != {i} for i, n in enumerate(run)):
                continue
            copies = []
            for row in run:
                row = row.clone()
                for el in nodes(row):
                    if "data-field" in el.attrs:
                        el.attrs["data-field"] = re.sub(r"^items\.\d+\.", "@row.", el.attrs["data-field"])
                copies.append(row)
            if len({n.html() for n in copies}) == 1:
                copies[0].attrs["data-each"] = "rows"
                parent.kids[start : start + count] = copies[:1]
                return True
    return False


def extract(slide, doc, locale):
    page, kind = slide["free"], I.kind_of(slide)
    if free.check_slide(slide)[0]:
        raise Refusal("unbound")
    root = I._read(page["html"])
    bindings = [n.attrs["data-field"] for n in nodes(root) if "data-field" in n.attrs]
    if not bindings or set(bindings) != I.shown(slide) or len(set(bindings)) != len(bindings):
        raise Refusal("unbound")
    css = page.get("css", "").removeprefix(I.shipped()["base"])
    t = {
        "id": "own-" + slide["id"],
        "kind": kind,
        "shape": "own-" + slide["id"],
        "css": css,
        "limits": {
            "title": max(24, len(text.strip_markup(slide.get("title") or slide.get("headline") or ""))),
            "body": max(50, len(text.strip_markup(slide.get("body") or slide.get("sub") or ""))),
        },
    }
    if (slide.get("visual") or {}).get("tone"):
        t["tone"] = slide["visual"]["tone"]
    for n in nodes(root):
        attrs = n.attrs
        if "data-field" in attrs:
            v = attrs["data-field"]
            attrs["data-field"] = {"title": "@title", "headline": "@title", "body": "@body", "sub": "@body"}.get(v, v)
        if "data-picture" in attrs:
            key = attrs["data-picture"]
            if key == (slide.get("media") or {}).get("assetId"):
                attrs["data-picture"] = "@media"
            elif key == doc["cover"].get("photo"):
                attrs["data-picture"] = "@photo"
                t["needs"] = ["@photo"]
            else:
                raise Refusal("unbound")
    count = len(slide.get("items", []))
    if count:
        if not repeat_rows(root, count):
            raise Refusal("unbound")
        t["repeat"] = {"field": "rows", "min": 2, "max": max(5, count)}
        t["limits"]["row"] = max([16] + [r["size"] for r in I.rows_of(slide)])
        head = root.kids[0]
        head.attrs["class"] = re.sub(r"\s+f-n\d+\b", "", head.attrs.get("class", ""))
    t["html"] = root.html()
    list(proofs(t, doc, locale))
    if I.misfit(t, slide, context(doc, locale)):
        raise Refusal("unbound")
    return t


def recover(spec):
    style = spec.get("style", {})
    snap = style.get("identity")
    if not snap or style.get("presetId") != "identity@1.0":
        raise Refusal("preset")
    locale = spec.get("locale", {})
    doc = {k: copy.deepcopy(snap[k]) for k in ("id", "rev", "tokens", "chrome", "cover")}
    doc.update(
        schemaVersion=1,
        source="post",
        base="identity@1.0",
        name="My look" if locale.get("dialect") == "en" else "شكلي",
        assets=[],
        products=[],
        closing="closing-a",
    )
    shipped = {t["id"]: t for t in I.shipped()["templates"]}
    if doc["chrome"].get("own") == "name":
        doc["chrome"].pop("logo", None)
    ctx = context(doc, locale)
    ctx["assets"] = {a["id"]: a for a in spec.get("assets", [])}
    first, skipped = {}, []
    for slide in spec["slides"]:
        if slide.get("type") == "cover":
            continue
        page = slide.get("free") or {}
        tid = page.get("from", "").split(":")[0]
        # A private variant may retain a shipped id. Only reuse the shipped source when it makes this exact page.
        original = None
        if tid in shipped and not I.by_hand(slide):
            try:
                original = I.expand(shipped[tid], slide, ctx)
            except (CSError, KeyError, ValueError):
                pass
        if original and all(original[k] == page.get(k, "") for k in ("html", "css")):
            t = shipped[tid]
        elif page.get("html"):
            try:
                t = extract(slide, doc, locale)
            except (Refusal, CSError, ValueError, KeyError, IndexError):
                skipped.append(slide["id"])
                continue
        else:
            skipped.append(slide["id"])
            continue
        first[t["id"]] = t
        if t["kind"] == "closing":
            doc["closing"] = t["id"]
    doc["templates"] = list({**first, **shipped}.values())
    return doc, skipped
