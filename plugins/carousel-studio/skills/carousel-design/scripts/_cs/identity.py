"""The saved identity (CONTRACT 6.4b): the page templates, and ``compile_post``, which turns a post's words into slides that wear them.

An identity is the creator's own: colours, fonts, corners, the fixed marks, the covers and a set of page templates. The templates that ship live in
``data/identity-templates.json`` and are driven by the identity's tokens, so two creators who use the same template never get the same page. An identity
keeps its own copy of the templates it uses, so a plugin update never changes a saved one.

A template is the free lane's HTML and CSS (``data/free-design.json``) plus a few marks that ``expand`` resolves and removes:

* ``data-field="@title"`` ``@body`` ``@row.title`` ``@row.text`` ``@row.value``: the slide's field under whichever name its type uses.
* ``data-each="rows"``: the element repeats for every point of the slide.
* ``data-if="bridge"``: the element stays only when the slide has that field, picture or drawing. A bound element without a value always goes.
* ``data-icon="@topic"`` ``@row`` ``@sideA`` ``@sideB`` ``@cta`` ``@next`` (``data-or`` names a fallback), ``data-picture="@media"`` ``@photo`` ``@art`` (either one).
* ``data-tone="@cycle"`` ``@checker`` ``@first``: a tone by position; ``@bar``: the longest bar stands out. ``@index`` as the only text: the point's
  number, drawn by the sheet and not typed as copy. ``data-each="lines"`` repeats for the lines of a talk and ``data-from="@who"`` names the speaker.
* ``data-size="@rows"`` ``@steps`` ``@cells`` ``@lead``: the size of a drawing, smaller when the page has many points or long ones.

``limits`` are the most letters and spaces a field may have (``title body row side line``), measured with the longest words in three looks that are as far
apart as an identity may be; ``limits.at`` lowers them from a number of points on (``{"5": {"row": 28}}``). ``line`` is a line of a talk, and of the
closing request the longest piece that has to stay on one line.

Nothing here writes copy: a template that would leave one of the slide's fields out, or show it twice, does not fit that slide.
"""
from __future__ import annotations

import copy
import re
from html import escape
from html.parser import HTMLParser

from . import CSError, canon, drawing, free, icons, paths, text

KINDS = ("step", "number", "versus", "list", "tiles", "check", "quote", "statement", "bars", "menu", "prices", "shot", "photo", "timeline", "chat", "poster", "closing")
CTA_ICONS = {"save": "bookmark", "send": "send", "question": "message-circle", "keyword-dm": "message-circle", "follow": "user-plus"}
TONES = {"@cycle": ("field", "s1", "invert"), "@checker": ("field", None, None, "s1", None, "field"), "@first": ("field", None, "s1", None)}  # None = a plain card
OTHER = {"tiles": ("list",), "timeline": ("list",), "check": ("list",), "list": ("tiles", "timeline"), "bars": ("menu",), "photo": ("shot",),
         "number": ("step",), "step": ("statement",), "statement": ("step",)}  # kinds that may carry a slide none of its own templates can; a screenshot is never cropped like a photo
WIDE = 1.15  # width over height from which a picture counts as a wide one
COPY = ("title", "headline", "body", "sub", "kicker", "bridge", "attribution", "number", "ord")  # the fields a page must show when the slide has them
_VOID = ("br",)
_cache: dict = {}


def shipped() -> dict:
    """``data/identity-templates.json`` with every html and css joined: ``{"base": css, "templates": [...]}``."""
    if "shipped" not in _cache:
        doc = paths.read_json(paths.data_path("identity-templates.json"))
        doc["base"] = "".join(doc["base"])
        doc["templates"] = [dict(t, html="".join(t["html"]), css="".join(t["css"])) for t in doc["templates"]]
        _cache["shipped"] = doc
    return _cache["shipped"]


# ---- the small tree a template is rewritten in ------------------------------------------------------------------------

class _Node:
    __slots__ = ("tag", "attrs", "kids", "text")

    def __init__(self, tag="", attrs=None, text=None):
        self.tag, self.attrs, self.kids, self.text = tag, attrs or {}, [], text

    def clone(self):
        n = _Node(self.tag, dict(self.attrs), self.text)
        n.kids = [k.clone() for k in self.kids]
        return n

    def html(self) -> str:
        if self.text is not None:
            return escape(self.text, quote=False)
        inner = "".join(k.html() for k in self.kids)
        if not self.tag:
            return inner
        head = self.tag + "".join(' %s="%s"' % (k, escape(v or "", quote=True)) for k, v in self.attrs.items())
        return "<%s>" % head if self.tag in _VOID else "<%s>%s</%s>" % (head, inner, self.tag)

    def add_class(self, name: str) -> None:
        self.attrs["class"] = (self.attrs.get("class", "") + " " + name).strip()


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node()
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = _Node(tag, {k: v or "" for k, v in attrs})
        self.stack[-1].kids.append(node)
        if tag not in _VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if len(self.stack) < 2 or self.stack[-1].tag != tag:
            raise CSError("E_TEMPLATE", "a template's elements are not nested well near </%s>" % tag)
        self.stack.pop()

    def handle_data(self, data):
        if data.strip():
            self.stack[-1].kids.append(_Node(text=data))


def _read(html: str) -> _Node:
    r = _Reader()
    r.feed(html)
    r.close()
    if len(r.stack) != 1:
        raise CSError("E_TEMPLATE", "a template leaves <%s> open" % r.stack[-1].tag)
    return r.root


# ---- the slide ----------------------------------------------------------------------------------------------------------

def _full(v) -> bool:
    return v not in (None, "", [], {}) and str(v).strip() != ""


def _length(v) -> int:
    """How many letters and spaces a reader sees: what decides whether words fit, long ones and short ones alike."""
    return len(text.strip_markup(str(v if v is not None else "")))


def _piece(v) -> int:
    """The longest piece of a text that one line has to hold: the page keeps a short word with the next (``decorate`` in src/visual/identity.js)."""
    words, most, size = text.strip_markup(str(v or "")).split(), 0, 0
    letters = [len(re.sub("[^\u0621-\u064a]", "", w)) for w in words] + [0, 0]
    for i, w in enumerate(words):
        size += len(w)
        most = max(most, size)
        short = letters[i] < 3 or w == "\u0648\u0644\u0627" or (i + 2 == len(words) and letters[i + 1] < 4)
        size = size + 1 if short and 0 < letters[i] < 10 and letters[i + 1] < 10 and i + 1 < len(words) else 0
    return most


def rows_of(slide: dict) -> list:
    """The slide's points as ``[{"title": path, "text": path, "value": path, "icon": name}]``."""
    out = []
    for n, item in enumerate(slide.get("items") or []):
        row = {k: "items.%d.%s" % (n, k) for k in ("title", "text", "value") if _full(item.get(k))}
        out.append(dict(row, icon=item.get("icon"), size=_length(" ".join(str(item.get(k)) for k in ("title", "text") if item.get(k)))))
    if not out:
        named = (slide.get("visual") or {}).get("rowIcons") or []
        for n, line in enumerate(slide.get("bullets") or []):
            out.append({"title": "bullets.%d" % n, "icon": named[n] if n < len(named) else None, "size": _length(line)})
    return out


def _number(value) -> float | None:
    m = re.fullmatch(r"\s*([0-9]+(?:[.,][0-9]+)?)\s*(%|٪|)\s*", text.convert_digits(str(value or ""), "western"))
    return float(m.group(1).replace(",", ".")) if m else None


def topic_art(slide: dict, dialect: str = "eg", topic=()) -> dict:
    """The drawing of the slide's subject (``drawing.art``), as the attribute a template writes. ``{}`` when nothing fits."""
    return {"data-" + k: v for k, v in drawing.art(slide, dialect, topic).items()}


def kind_of(slide: dict) -> str:
    """The template family of a slide, from its type and the fields it has."""
    t, rows, media = slide.get("type"), rows_of(slide), slide.get("media") or {}
    if t == "cta":
        return "closing"
    if t == "poster":
        return "poster"
    if (slide.get("demo") or {}).get("lines"):
        return "chat"
    if media.get("assetId"):
        return "shot" if media.get("slot") in ("screenshot", "ui") else "photo"
    if t in ("compare", "myth-fact"):
        return "versus"
    if t in ("quote", "testimonial"):
        return "quote"
    if t in ("rehook", "share"):
        return "statement"
    if t == "timeline":
        return "timeline"
    if t == "offer":
        return "prices"
    if rows and all(r.get("value") for r in rows):
        return "bars" if all(_number(i.get("value")) is not None for i in slide["items"]) else "menu"
    if t == "checklist":
        return "check"
    if t == "grid":
        return "tiles"
    if rows:
        return "list"
    return "number" if slide.get("number") else "step"


JUDGED = (
    frozenset("قبل غلط خطا خاطي خرافه خرافات وهم بلاش لا ممنوع تجنب wrong myth before avoid no bad don't".split() + ["مش صح", "مو صح", "لا تعمل", "الخطا", "الغلط", "الخرافه"]),
    frozenset("بعد صح صحيح صواب حقيقه نعم اعمل سوي افضل احسن right fact after do yes good better".split() + ["الصح", "الصحيح", "الصواب", "الحقيقه"]),
)


def side_marks(slide: dict, dialect: str = "eg", subjects=()) -> list:
    """The drawing of each side of a comparison: ✗ and ✓ only when its words say which side is right, else what each side is about, or none."""
    sides = slide.get("sides") or []
    if ((slide.get("visual") or {}).get("anchor") or {}).get("kind") == "none":
        return [None] * len(sides)
    if slide.get("type") == "myth-fact" or len(sides) == 2 and all(
            icons.normalize(side.get("label")) in words for side, words in zip(sides, JUDGED)):
        return ["x", "check"]
    out: list = []
    for n, side in enumerate(sides):
        words = text.strip_markup(" ".join(str(side.get(k) or "") for k in ("label", "text")))
        names = list(subjects)[n:n + 1] + [hit["name"] for hit in drawing.hits(words, dialect, 8)]
        out.append(next((name for name in names if name not in out), None))
    return out if all(out) or subjects else [None] * len(out)


class _Slide:
    """What a template may ask about one slide."""

    def __init__(self, slide: dict, ctx: dict):
        self.slide, self.ctx, self.rows = slide, ctx, rows_of(slide)
        self.art = topic_art(slide, ctx.get("dialect", "eg"), ctx.get("topic") or ())
        visual = slide.get("visual") or {}
        anchor = visual.get("anchor") or {}
        self.chosen = bool(anchor.get("object") or anchor.get("icon") and icons.has(anchor["icon"]))     # somebody named the slide's drawing
        self.guessed: list = []
        subjects = anchor.get("icons") or visual.get("rowIcons") or []
        self.named = [name for name in subjects if icons.has(name)]
        self.subjects = iter(self.named)
        self.lines = (slide.get("demo") or {}).get("lines") or []
        self.sides = slide.get("sides") or []
        self.media = (slide.get("media") or {}).get("assetId")
        self.person = bool(ctx.get("photo")) and ctx.get("photoKind") == "person" and not self.media
        self.size = (ctx.get("assets") or {}).get(ctx["photo"] if self.person else self.media) or {}
        self.ratio = self.size["width"] / self.size["height"] if self.size.get("width") and self.size.get("height") else None
        values = [_number(i.get("value")) for i in slide.get("items") or []]
        self.top = values.index(max(values)) if values and None not in values else None

    def path(self, ref: str, row: dict | None = None):
        """The real field of a reference, or None when the slide has no such value."""
        s = self.slide
        if ref.startswith("@row."):
            return (row or {}).get(ref[5:])
        for name in {"@title": ("title", "headline"), "@body": ("body", "sub")}.get(ref, (ref,)):
            if name == "ord" and s.get("ord") is not None or _full(free.field_value(s, name)):
                return name
        return None

    def points(self, field):
        if field == "lines":
            return [{"text": "demo.lines.%d.text" % n, "title": "demo.lines.%d.text" % n, "who": x.get("who")}
                    for n, x in enumerate(self.lines)]
        if field == "sides":
            return [{k: "sides.%d.%s" % (n, k) for k in ("label", "text") if _full(x.get(k))}
                    for n, x in enumerate(self.sides)]
        if field == "bullets" and not self.slide.get("bullets"):
            return []
        return self.rows

    def has(self, ref: str, row: dict | None = None) -> bool:
        if ref.startswith("!"):
            return not self.has(ref[1:], row)
        if ref == "@topic":
            return bool(self.art)
        if ref == "@photo":
            return bool(self.ctx.get("photo"))
        if ref in ("@media", "@art"):
            return bool(self.media or ref == "@art" and self.ctx.get("photo"))
        if ref in ("@wide", "@tall"):
            return bool(self.media and self.ratio) and (self.ratio >= WIDE) == (ref == "@wide")
        if ref in ("rows", "@row"):
            return bool(self.rows if ref == "rows" else (row or {}).get("icon"))
        return self.path(ref, row) is not None

    def guess(self, art: dict, at: str = "") -> dict:
        """A drawing the words chose and nobody named: noted, so that somebody looks at it."""
        note = dict({"icon": next(iter(art.values()))}, **({"at": at} if at else {})) if art else None
        if note and note not in self.guessed:
            self.guessed.append(note)
        return art

    def drawing(self, ref: str, row: dict | None = None) -> dict:
        whole = self.art if self.chosen else None
        if ref == "@topic":
            name = next(self.subjects, None)
            return {"data-icon": name} if name else whole or self.guess(self.art)
        if ref == "@row" and row and not row.get("icon"):
            words = " ".join(str(free.field_value(self.slide, row[k]) or "") for k in ("title", "text") if row.get(k))
            own = topic_art({"title": words, "visual": self.slide.get("visual") if not self.art else None}, self.ctx.get("dialect", "eg"))
            return (not own and whole) or self.guess(own or self.art, ".".join((row.get("title") or row.get("text")).split(".")[:2]))
        if ref == "@next":
            return {"data-icon": "arrow-right" if self.ctx.get("dir") == "ltr" else "arrow-left"}
        if ref in ("@sideA", "@sideB"):
            marks, n = side_marks(self.slide, self.ctx.get("dialect", "eg"), self.named), int(ref == "@sideB")
            art = {"data-icon": marks[n]} if len(marks) == 2 and marks[n] else {}
            return art if marks == ["x", "check"] or self.named[n:n + 1] == [marks[n]] else self.guess(art, "sides.%d" % n)
        name = (row or {}).get("icon") if ref == "@row" else CTA_ICONS.get((self.slide.get("cta") or {}).get("kind")) if ref == "@cta" else ref
        return {"data-icon": name} if name and icons.has(name) else {}


# ---- a template on a slide ----------------------------------------------------------------------------------------------

def expand(template: dict, slide: dict, ctx: dict) -> dict:
    """``{"html", "css", "fields", "guessed"}``: the template filled for this slide. The result holds only what the free lane allows; ``guessed`` names
    the drawings the words chose, with the point or the side each one stands at."""
    s, digits, used, rules = _Slide(slide, ctx), ctx.get("digits", "western"), [], []

    def walk(node: _Node, row, index, out: list) -> None:
        if node.text is not None:
            out.append(node)
            return
        a = node.attrs
        each = a.pop("data-each", None)
        if each:
            for i, r in enumerate(s.points(each)):
                walk(node.clone(), r, i, out)
            return
        cond = a.pop("data-if", None)
        if cond and not s.has(cond, row):
            return
        if "data-field" in a:
            path = s.path(a["data-field"], row)
            if path is None:
                return
            a["data-field"] = path
            used.append(path)
        spare = a.pop("data-or", None)
        if a.get("data-icon"):
            art = s.drawing(a["data-icon"], row) or ({"data-icon": spare} if spare else {})
            if not art:
                return
            del a["data-icon"]
            a.update(art)
        if a.get("data-size", "").startswith("@"):  # a page with many points draws them smaller; the lead of a mosaic is the big one
            many, wordy = len(s.rows) > 4, any(r["size"] > 25 for r in s.rows)
            a["data-size"] = {"@rows": "md" if many else "lg", "@steps": "md" if len(s.rows) > 2 else "lg", "@cells": "sm" if many else "md" if wordy else "lg", "@lead": "md" if index else "xl"}[a["data-size"]]
        if a.get("data-picture", "").startswith("@"):
            asset = {"@media": s.media, "@photo": ctx.get("photo"), "@art": s.media or ctx.get("photo")}.get(a["data-picture"])
            if not asset:
                return
            a["data-picture"] = asset
        tone = a.get("data-tone", "")
        if tone.startswith("@"):
            pick = ("field" if index == s.top else "s1") if tone == "@bar" else TONES[tone][(index or 0) % len(TONES[tone])]
            if pick:
                a["data-tone"] = pick
            else:
                del a["data-tone"]
                node.add_class("f-card")
        if a.get("data-from") == "@who":
            a["data-from"] = "me" if (row or {}).get("who") == "me" else "them"
        if len(node.kids) == 1 and node.kids[0].text == "@step":
            node.kids[0].text = text.convert_digits(str(max(1, slide.get("n", 2) - 1)), digits)
        if len(node.kids) == 1 and node.kids[0].text is not None and node.kids[0].text.strip() == "@index":
            node.kids, n = [], (index or 0) + 1
            node.add_class("f-i%d" % n)
            rules.append('.f-i%d::before{content:"%s"}' % (n, text.convert_digits(str(n), digits)))
        kids: list = []
        for kid in node.kids:
            walk(kid, row, index, kids)
        if node.kids and not kids:      # a box whose drawing or words are not there goes with them
            return
        node.kids = kids
        out.append(node)

    root = _Node()
    for kid in _read(template["html"]).kids:
        walk(kid, None, None, root.kids)
    if len(root.kids) != 1 or "f-root" not in root.kids[0].attrs.get("class", "").split():
        raise CSError("E_TEMPLATE", "template %s: one .f-root holds the whole page" % template.get("id"))
    if s.rows:
        root.kids[0].add_class("f-n%d" % len(s.rows))
    if s.person:
        root.kids[0].add_class("f-person")  # a cut-out person stands on the edge of the panel; an object floats in it
    return {"html": root.html(), "css": ctx.get("base", "") + template["css"] + "".join(rules) + _measured(template, s), "fields": used, "guessed": s.guessed}


def _measured(template: dict, s: _Slide) -> str:
    """The rules that carry a number of this slide: the length of a bar, the shape of a picture."""
    out = ""
    if template["kind"] == "bars":
        values = [_number(i.get("value")) or 0 for i in s.slide.get("items") or []]
        share = all("%" in str(i.get("value")) or "٪" in str(i.get("value")) for i in s.slide["items"])
        top, up = 100 if share else max(values + [1]), template.get("shape") == "columns"
        if up:
            top = max(values + [1])  # upright bars compare with the longest one; the figure stands on top of each
        for n, v in enumerate(values, 1):
            out += (".f-col:nth-child(%d) .f-fill{block-size:%d%%}" if up else ".f-row:nth-child(%d) .f-fill{inline-size:%d%%}") % (n, max(4, round((80 if up else 100) * v / top)))
    if s.ratio and (template["kind"] == "shot" or s.person and 'data-picture="@' in template["html"]):
        out += ".f-pic{aspect-ratio:%d / %d}" % (s.size["width"], s.size["height"])
    return out


def shown(slide: dict) -> set:
    """Every field of the slide whose words a page must carry."""
    want = {k for k in COPY if (slide.get("ord") is not None if k == "ord" else _full(free.field_value(slide, k)))}
    want |= {r[k] for r in rows_of(slide) for k in ("title", "text", "value") if r.get(k)}
    want |= {"sides.%d.%s" % (n, k) for n, side in enumerate(slide.get("sides") or []) for k in ("label", "text") if _full(side.get(k))}
    want |= {"demo.lines.%d.text" % n for n, _ in enumerate((slide.get("demo") or {}).get("lines") or [])}
    return want | ({"cta.text"} if _full((slide.get("cta") or {}).get("text")) else set())


def limits_at(template: dict, rows: int) -> dict:
    """The most letters each field may have on this page: ``limits``, and what ``at`` changes from a number of points on."""
    out = {k: v for k, v in (template.get("limits") or {}).items() if k != "at"}
    for n, less in sorted((template.get("limits") or {}).get("at", {}).items()):
        if rows >= int(n):
            out.update(less)
    return out


def misfit(template: dict, slide: dict, ctx: dict) -> str | None:
    """Why this template cannot carry this slide, or None."""
    s, rep = _Slide(slide, ctx), template.get("repeat")
    count = len(s.points(rep["field"])) if rep else len(s.rows)
    limits = limits_at(template, count)
    for need in template.get("needs") or []:
        if not s.has(need):
            return "needs " + need
    if rep and not rep["min"] <= count <= rep["max"]:
        return "%d points" % count
    sizes = [(ref, _length(free.field_value(slide, s.path("@" + ref)))) for ref in ("title", "body") if s.path("@" + ref)]
    sizes += [("row", r["size"]) for r in s.rows] + [("side", _length(x.get("text"))) for x in slide.get("sides") or []] + [("line", _length(x.get("text"))) for x in s.lines]
    sizes.append(("line", _piece((slide.get("cta") or {}).get("text"))))
    for ref, size in sizes:
        if size > limits.get(ref, 999):
            return "%s: %d letters, at most %d here" % (ref, size, limits[ref])
    made, want = expand(template, slide, ctx), shown(slide)
    if s.media and 'data-picture="%s"' % s.media not in made["html"]:
        return "no place for the picture"
    got = made["fields"]
    if set(got) != want or len(got) != len(set(got)):
        return "fields: " + " ".join(sorted(want.symmetric_difference(got)) or ["twice"])
    return None


def choose(slide: dict, templates: list, ctx: dict, previous: str | None = None, used: dict | None = None, avoid=(), beside: str | None = None) -> tuple:
    """``(template, reasons)``: the one that fits, is not the page before it again nor ``beside`` (the same page of the post before), and was used
    least. The same input always gives the same answer.

    ``templates`` are the identity's own; when none of them fits, the shipped ones of the same kind are tried, then the kinds in ``OTHER``. A photo the
    creator took goes on the page made for its shape while that one fits: a wide one above the words, an upright one behind them."""
    taken = (ctx.get("assets") or {}).get((slide.get("media") or {}).get("assetId")) or {}
    unlike = {"photo-b" if taken["width"] >= taken["height"] else "photo-a"} if taken.get("tool") == "photo" else set()
    if unlike - set(avoid):
        found = choose(slide, templates, ctx, previous, used, unlike.union(avoid), beside)
        if found[0]:
            return found
    used, reasons, own = used or {}, {}, [t["id"] for t in templates]
    pool = list(templates)
    if not ctx.get("preset"):
        pool.extend(t for t in shipped()["templates"] if t["id"] not in own)
    for kind in (kind_of(slide),) + (() if ctx.get("preset") else OTHER.get(kind_of(slide), ())):
        for mine in (True, False):
            fits = []
            for order, t in enumerate(pool):
                if t["kind"] != kind or (t["id"] in own) != mine or t["id"] in avoid:
                    continue
                why = misfit(t, slide, ctx)
                if why:
                    reasons[t["id"]] = why
                else:
                    fits.append((t.get("shape", t["id"]) == previous, t["id"] == beside, used.get(t["id"], 0), order, t))
            if fits:
                return min(fits, key=lambda f: f[:4])[4], reasons
    return None, reasons


# ---- a whole post -------------------------------------------------------------------------------------------------------

def look_hash(identity: dict) -> str:
    """What the identity looks like, without the post history, the product logos and the approval."""
    return canon.identity_hash(identity)


def snapshot(identity: dict, product: dict | None = None) -> dict:
    """``style.identity``: the frozen copy one post carries (CONTRACT 6.4b)."""
    snap = {"id": identity["id"], "rev": identity["rev"], "hash": look_hash(identity)}
    snap.update({k: copy.deepcopy(identity[k]) for k in ("tokens", "chrome", "cover")})
    if product:
        snap["product"] = {k: product[k] for k in ("name", "assetId", "show", "ground") if product.get(k)}
    return snap


def _stamp(template_id: str, made: dict) -> str:
    return "%s:%s" % (template_id, canon.fnv1a64(made["html"] + "\n" + made["css"]))


def by_hand(slide: dict) -> bool:
    """A page somebody designed or changed after ``compile_post`` made it."""
    page = slide.get("free")
    if not page or not page.get("html"):
        return False
    made_by = str(page.get("from") or "")
    return made_by != _stamp(made_by.split(":")[0], {"html": page["html"], "css": page.get("css") or ""})


# A drawing belongs to the new topic. Only the way it is placed travels between posts.
STYLE_KEYS = ("visualMode", "rail", "thread", "panorama")
VISUAL_KEYS = ("recipe", "field", "bleed", "tone", "marks", "person")
ANCHOR_KEYS = ("roles", "template", "treatment", "size", "badge", "companion", "pattern", "wordStyle")


def cover_of(doc):
    return doc["look"]["cover"] if "look" in doc else doc["cover"]


def preset_settings(spec):
    def pick(source, keys):
        return {k: copy.deepcopy(source[k]) for k in keys if k in source}

    style = spec["style"]
    slide = next(sl for sl in spec["slides"] if sl["type"] == "cover")
    cover = pick(slide, ("variant", "overrides"))
    visual = slide.get("visual") or {}
    arrangement = pick(visual, VISUAL_KEYS)
    anchor = pick(visual.get("anchor") or {}, ANCHOR_KEYS)
    if anchor:
        arrangement["anchor"] = anchor
    if arrangement:
        cover["visual"] = arrangement
    return {"overrides": copy.deepcopy(style.get("overrides", {})), "style": pick(style, STYLE_KEYS), "cover": cover}


def apply_cover(slide, cover):
    for key in ("variant", "overrides"):
        slide.pop(key, None)
    visual = slide.get("visual", {})
    anchor = visual.get("anchor")
    for key in VISUAL_KEYS:
        visual.pop(key, None)
    settings = copy.deepcopy(cover)
    arrangement = settings.pop("visual", {})
    drawing = arrangement.pop("anchor", {})
    if anchor:
        for key in ANCHOR_KEYS:
            anchor.pop(key, None)
        anchor.update(drawing)
    visual.update(arrangement)
    slide.update(settings)
    if visual:
        slide["visual"] = visual
    else:
        slide.pop("visual", None)


def _around(spec: dict, identity: dict) -> dict:
    """What a template may ask about the post a slide stands in."""
    preset, locale, cover = "look" in identity, spec.get("locale") or {}, cover_of(identity)
    dialect = locale.get("dialect") or "eg"
    return {"dialect": dialect, "digits": locale.get("digits") or "western", "base": "" if preset else shipped()["base"], "photo": cover.get("photo"),
            "photoKind": cover.get("photoKind"), "assets": {a.get("id"): a for a in spec.get("assets") or []}, "preset": preset, "dir": "ltr" if dialect == "en" else "rtl",
            "topic": icons.topic([f for slide in spec["slides"] for f in drawing.said(slide)], dialect)}


def _dropped(identity: dict) -> set:
    """The shipped pages this identity left out. A private copy is authoritative: none of them comes back through the fallback of ``choose``."""
    return set() if "look" in identity or "templates" not in identity else {t["id"] for t in shipped()["templates"]} - {t["id"] for t in identity["templates"] or []}


def _lay(slide: dict, t: dict, ctx: dict, report: dict) -> None:
    """The template on the slide, noted in the report with the drawings it chose by itself."""
    made = expand(t, slide, ctx)
    wrong = free.check_slide(dict(slide, free={"html": made["html"], "css": made["css"]}))[0]
    if wrong:
        raise CSError("E_TEMPLATE", "template %s on %s: %s" % (t["id"], slide["id"], wrong[0]["message"]))
    slide["free"] = {"html": made["html"], "css": made["css"], "from": _stamp(t["id"], made)}
    visual = {k: v for k, v in (slide.get("visual") or {}).items() if k != "tone"}
    if t.get("tone"):
        visual["tone"] = t["tone"]
    if visual:
        slide["visual"] = visual
    else:
        slide.pop("visual", None)
    report["slides"].append({"id": slide["id"], "kind": t["kind"], "template": t["id"]})
    report["templates"].append(t["id"])
    report["guessed"] += [dict(g, id=slide["id"]) for g in made["guessed"]]


def compile_post(spec: dict, identity: dict, *, product: dict | None = None, assets=(), avoid: dict | None = None, recent=()) -> tuple:
    """``(spec, report)``: a copy of the post in the creator's identity. No word of the copy changes.

    It writes the preset settings or ``style.identity`` and, for every page but the cover, ``free`` from the template that fits. It leaves alone the page marked
    ``visual.signature`` and every page a hand touched. ``product`` is one entry of the identity's ``products`` or None; ``assets`` are the identity's own
    pictures as asset rows; ``avoid`` names templates a page may not take (``{"s03": ["step-b"]}``), for a page whose words did not fit once drawn.
    ``recent`` is the list of template ids per earlier post, oldest first, each by its place in the post (None for a page without one). History never
    travels in the identity.
    """
    out = copy.deepcopy(spec)
    style = out.setdefault("style", {})
    preset = "look" in identity
    if preset:
        style.pop("identity", None)
        for key in STYLE_KEYS:
            style.pop(key, None)
        style.update(copy.deepcopy(identity["look"].get("style", {})))
        style.update(presetId=identity["base"], overrides=copy.deepcopy(identity["look"]["overrides"]))
        out.setdefault("ext", {})["look"] = {"id": identity["id"], "rev": identity["rev"], "hash": look_hash(identity)}
    else:
        out.get("ext", {}).pop("look", None)
        if not str(style.get("presetId") or "").startswith("identity@"):
            style["overrides"] = {}
        style.update(presetId="identity@1.0", identity=snapshot(identity, product))
        if style.get("visualMode") in (None, "off"):
            style["visualMode"] = "manual"
    fresh = {a["id"]: a for a in assets}
    out["assets"] = [fresh.pop(a.get("id"), a) for a in out.get("assets") or []] + list(fresh.values())
    cover, ctx = cover_of(identity), _around(out, identity)
    used = {}
    for row in recent[-2:]:
        for i in filter(None, row):
            used[i] = used.get(i, 0) + 1
    neighbour = list(recent[-1]) if recent else []
    report = {"slides": [], "left": [], "kept": [], "guessed": [], "signature": None, "templates": []}
    previous = None
    pool = identity.get("templates") or []
    dropped = _dropped(identity)
    for place, slide in enumerate(out["slides"]):
        visual = slide.get("visual") or {}
        anchor = visual.get("anchor") or {}
        named = anchor.get("object") or (anchor.get("icon") and icons.has(anchor["icon"]))
        if slide.get("type") == "cover":
            if preset:
                apply_cover(slide, cover)
                previous = "full"
                continue
            has_picture = cover.get("photo") or (slide.get("media") or {}).get("assetId") or (out.get("cover") or {}).get("presenter")
            if not named and not has_picture:
                art = drawing.cover_art(out, ctx["dialect"], ctx["topic"])
                slide["visual"] = dict(visual, anchor=dict({"kind": "icon"}, **art))
                report["guessed"].append({"id": slide["id"], "icon": next(iter(art.values()))})
            previous = "full"
            continue
        if visual.get("signature"):
            report["signature"], previous = slide["id"], None
            continue
        if by_hand(slide):
            report["kept"].append(slide["id"])
            previous = None
            continue
        skip = dropped.union((avoid or {}).get(slide["id"], ()))
        closing = next((t for t in pool if t["id"] == identity.get("closing")), None) if slide.get("type") == "cta" else None
        if closing and closing["id"] not in skip and not misfit(closing, slide, ctx):
            t, why = closing, {}
        else:
            t, why = choose(slide, pool, ctx, previous, used, skip, neighbour[place] if place < len(neighbour) else None)
        if not t:
            slide.pop("free", None)
            report["left"].append({"id": slide["id"], "kind": kind_of(slide), "why": why})
            previous = None
            continue
        _lay(slide, t, ctx, report)
        used[t["id"]] = used.get(t["id"], 0) + 3  # a second look in the same post counts more than one in an earlier post
        previous = t.get("shape", t["id"])
    return out, report


def _renamed(template: dict, slide: dict, ctx: dict) -> bool:
    """Whether the slide's drawing was named, or refused, after its page was made. One that the words chose is no reason: the next version may choose another."""
    s, page = _Slide(slide, ctx), slide["free"]["html"]
    none, names = ((slide.get("visual") or {}).get("anchor") or {}).get("kind") == "none", {*s.named, *(s.art.values() if s.chosen else ())}
    drawn = lambda html: [n for n in re.findall(r'data-(?:icon|object)="([^"]+)"', html) if none or n in names]
    return bool(none or names) and drawn(expand(template, slide, ctx)["html"]) != drawn(page)


def refit(spec: dict, identity: dict, named=(), avoid: dict | None = None) -> tuple:
    """``(spec, report)`` for a compiled post that changed since. A page of the look that has no place for one of its slide's words, keeps one for a word
    that is gone, or shows an old figure or another drawing than the one named for it is made again, and so is every page of ``named``: from the template it
    has while that one fits, else from another. The rest of the post stays as it is, its look and its colours too."""
    out = copy.deepcopy(spec)
    slides, pool, ctx, dropped = out["slides"], identity.get("templates") or [], _around(out, identity), _dropped(identity)
    known = {t["id"]: t for t in ([] if ctx["preset"] else shipped()["templates"]) + pool}
    worn = [known.get(str((s.get("free") or {}).get("from") or "").split(":")[0]) for s in slides]
    report = {"slides": [], "left": [], "kept": [], "guessed": [], "signature": None, "templates": []}
    for n, slide in enumerate(slides):
        sid, page, t = slide["id"], slide.get("free") or {}, worn[n]
        if slide.get("type") == "cover" or by_hand(slide) or (slide.get("visual") or {}).get("signature"):
            continue
        if sid not in named:
            fields = re.findall(r'data-field="([^"]+)"', page.get("html") or "")
            if not page or set(fields) == shown(slide) and (not t or _measured(t, _Slide(slide, ctx)) in (page.get("css") or "") and not _renamed(t, slide, ctx)):
                continue
        skip = dropped.union((avoid or {}).get(sid, ()))
        if not t or t["id"] in skip or misfit(t, slide, ctx):
            others = [w["id"] for i, w in enumerate(worn) if w and i != n]
            before, after = worn[n - 1], worn[n + 1] if n + 1 < len(worn) else None
            t, why = choose(slide, pool, ctx, before and before.get("shape", before["id"]), {i: 3 * others.count(i) for i in others}, skip, after and after["id"])
            worn[n] = t
        if t:
            _lay(slide, t, ctx, report)
        else:
            slide.pop("free", None)
            report["left"].append({"id": sid, "kind": kind_of(slide), "why": why})
    return out, report
