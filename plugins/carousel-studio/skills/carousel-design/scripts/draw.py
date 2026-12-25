#!/usr/bin/env python3
"""A drawing for a post's cover, or for a slide made by hand: plain shapes in the creator's own colours (references/drawings.md).

  draw.py brief --spec F                       what to draw with: colours, line, corners, room, and what the last posts drew
  draw.py put   --spec F --file D.svg --alt T  check the drawing and set it on the cover (exit 1 and a list when something needs fixing)
  draw.py drop  --spec F                       take it off: the cover goes back to the creator's own picture or the pack's icon
  ... --slide s04                              the same for an inner slide. Its first drawing brings a page in the creator's look, as two files to
                                               change: free/s04.html and free/s04.css

No image tool, no network: Claude writes the shapes. Python 3.11, standard library only.
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.dont_write_bytecode = True
# ruff: noqa: E402  # Disable bytecode before loading the bundled helpers.
from _cs import usage  # first: it also sees a failure to load the rest
from _cs import CSError, approval, color, free, identity, paths, publish, schema

TOOL = "drawing"            # assets[].tool of a drawing: how the other tools know one
NS = "http://www.w3.org/2000/svg"
MOST = 60_000               # bytes of one drawing
ROOMS = {"main": {"viewBox": "0 0 900 540", "ratio": (1.25, 2.4), "line": 12},      # alone under the headline
         "beside": {"viewBox": "0 0 600 600", "ratio": (0.7, 1.45), "line": 16},    # the small object beside a person
         "slide": {"viewBox": "0 0 900 560", "ratio": (1.0, 2.8), "line": 10}}      # on the page of an inner slide, under or over its words
# The page of a drawing on an inner slide: the words of the slide in the type of the look, and the drawing in all the room that is left.
SCENE = '<div class="f-scene" data-picture="draw-%s" data-fit="contain"></div>'
PAGE = """<div class="f-root">
 <p class="f-body" data-field="kicker"></p>
 <div class="f-top" data-if="ord"><div class="f-num f-mid" data-tone="field" data-role="number" data-field="ord"></div><h2 class="f-title f-grow" data-field="@title"></h2></div>
 <h2 class="f-title" data-if="!ord" data-field="@title"></h2>
 <p class="f-title" data-role="number" data-field="number"></p>
 <p class="f-body" data-field="@body"></p>
 """ + SCENE + """
 <div class="f-rows" data-if="rows"><div class="f-row" data-each="rows"><p class="f-h" data-field="@row.value"></p><p class="f-h" data-field="@row.title"></p><p class="f-body" data-field="@row.text"></p></div></div>
 <div class="f-rows" data-if="sides.0.label"><div class="f-row" data-each="sides"><p class="f-h" data-field="@row.label"></p><p class="f-body" data-field="@row.text"></p></div></div>
 <div class="f-chat f-talk" data-if="demo.lines.0.text"><p class="f-body" data-each="lines" data-from="@who" data-field="@row.text"></p></div>
 <p class="f-body" data-field="attribution"></p>
 <div class="f-next" data-if="bridge"><span data-field="bridge"></span><span data-icon="@next" data-size="sm"></span></div>
</div>"""
PAGE_CSS = (".f-root{padding-block-end:0}.f-top{display:flex;align-items:center;gap:32px}"
            ".f-num{flex:none;inline-size:136px;block-size:136px;border-radius:var(--cs-art-r-tile);font-family:var(--cs-font-display);font-size:84px;line-height:1}"
            ".f-scene{flex:1 1 0;min-block-size:0}.f-rows{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:calc(var(--cs-id-gap) * .75)}"
            ".f-n3 .f-rows{grid-template-columns:repeat(3,minmax(0,1fr))}.f-row{display:flex;flex-direction:column;gap:var(--cs-id-tight)}.f-talk{gap:20px}")
SHAPES = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
OUTLINE_ONLY = {"line", "polyline"}
GEOMETRY = ("d", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2", "points", "transform", "fill-rule",
            "stroke-linecap", "stroke-linejoin")
SILENT = {"id", "class", "version", "role", "focusable", "xmlns", "space", "width", "height", "viewBox", "preserveAspectRatio"}
NUM = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


# ---------------------------------------------------------------------------
# What to draw with
# ---------------------------------------------------------------------------


def cover_slide(spec):
    return next((s for s in spec.get("slides") or [] if s.get("type") == "cover"), None)


def drawing_of(spec, sid=None):
    """The drawing on this post's cover, or on one inner slide, or None."""
    used = "draw-" + sid if sid else ((cover_slide(spec) or {}).get("media") or {}).get("assetId")
    return next((a for a in spec.get("assets") or [] if a.get("id") == used and a.get("tool") == TOOL), None)


def setting(spec, sid=None):
    """The look a drawing has to fit, or why this cover (or this inner slide) takes none."""
    look, slide = (spec.get("style") or {}).get("identity") or {}, cover_slide(spec)
    cover = look.get("cover") or {}
    if not slide:
        return None, "the post has no cover"
    if not str(cover.get("variant") or "").startswith("id-"):
        return None, "this look draws its own " + ("pictures" if sid else "cover")
    if not sid and (slide.get("media") or {}).get("assetId") and not drawing_of(spec):
        return None, "the post has its own cover picture"
    roles, art = look["tokens"]["roles"], look["tokens"]["art"]
    # Dark lines and light fills read on every ground, so a look whose own ground is dark swaps the two.
    line = min((roles["ink"], roles["bg"]), key=color.luminance)
    paper = max((roles["surface"], roles["ink"]), key=color.luminance)
    main, accent = roles.get("accent2") or roles["accent"], roles["accent"]
    colors = {"line": line, "paper": paper, "main": main, "mainDark": color.mix(main, line, 0.55), "mainLight": color.mix(main, paper, 0.5),
              "second": color.mix(accent, line, 0.6), "secondLight": color.mix(accent, paper, 0.5), "touch": accent}
    person = (spec.get("cover") or {}).get("presenter") or (cover.get("photoKind") == "person" and cover.get("photo"))
    place = "slide" if sid else "beside" if person else "main"
    room = ROOMS[place]
    return {"place": place, "viewBox": room["viewBox"], "ratio": room["ratio"], "ground": color.to_hex(color.parse(roles["bg"])) if sid else accent,
            "colors": {k: color.to_hex(color.parse(v)) for k, v in colors.items()}, "line": room["line"] if art["outline"] else 0,
            "corners": "round" if art["radius"] >= 24 else "soft" if art["radius"] > 8 else "straight"}, None


def drawn_before(file, spec):
    """What the covers of the creator's last posts already show, oldest first."""
    slug, rows = (spec.get("brand") or {}).get("slug"), []
    folder = file.parent.parent
    names = sorted(p.name for p in folder.iterdir() if p.is_dir() and not p.is_symlink() and p.name < file.parent.name) if folder.is_dir() else []
    for name in names[-8:]:
        try:
            other = paths.read_json(folder / name / "spec.json")
            found = drawing_of(other) if (other.get("brand") or {}).get("slug") == slug else None
        except (OSError, ValueError, AttributeError, TypeError):
            continue
        if found and found.get("alt"):
            rows.append(found["alt"])
    return rows[-6:]


# ---------------------------------------------------------------------------
# Where the shapes are
# ---------------------------------------------------------------------------


def times(a, b):
    """One transform after another, as SVG nests them."""
    return (a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5])


def at(m, x, y):
    return m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]


def matrix(value):
    m = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    rest = re.sub(r"(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)", "", value or "")
    if rest.strip(" ,\t\r\n"):
        raise ValueError("transform " + value)
    for name, inside in re.findall(r"(\w+)\s*\(([^)]*)\)", value or ""):
        v = [float(n) for n in NUM.findall(inside)]
        if name == "matrix":
            step = tuple(v[:6])
        elif name == "translate":
            step = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale":
            step = (v[0], 0, 0, v[1] if len(v) > 1 else v[0], 0, 0)
        elif name == "rotate":
            c, s, x, y = math.cos(math.radians(v[0])), math.sin(math.radians(v[0])), *(v[1:3] if len(v) > 2 else (0, 0))
            step = (c, s, -s, c, x - c * x + s * y, y - s * x - c * y)
        else:
            t = math.tan(math.radians(v[0]))
            step = (1, 0, t, 1, 0, 0) if name == "skewX" else (1, t, 0, 1, 0, 0)
        m = times(m, step)
    return m


def arc(x1, y1, rx, ry, turn, large, sweep, x2, y2):
    """Points along an elliptical arc (SVG 1.1, F.6.5)."""
    rx, ry = abs(rx), abs(ry)
    if not rx or not ry or (x1, y1) == (x2, y2):
        return [(x2, y2)]
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    dx, dy = (x1 - x2) / 2, (y1 - y2) / 2
    px, py = c * dx + s * dy, -s * dx + c * dy
    grow = max(1.0, math.sqrt((px / rx) ** 2 + (py / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    low = (rx * py) ** 2 + (ry * px) ** 2
    k = math.sqrt(max(0.0, (rx * ry) ** 2 - low) / low) * (-1 if large == sweep else 1)
    qx, qy = k * rx * py / ry, -k * ry * px / rx
    cx, cy = c * qx - s * qy + (x1 + x2) / 2, s * qx + c * qy + (y1 + y2) / 2
    start = math.atan2((py - qy) / ry, (px - qx) / rx)
    sweep_by = math.atan2((-py - qy) / ry, (-px - qx) / rx) - start
    if sweep and sweep_by < 0:
        sweep_by += 2 * math.pi
    if not sweep and sweep_by > 0:
        sweep_by -= 2 * math.pi
    out = []
    for i in range(1, 25):
        a = start + sweep_by * i / 24
        out.append((cx + c * rx * math.cos(a) - s * ry * math.sin(a), cy + s * rx * math.cos(a) + c * ry * math.sin(a)))
    out[-1] = (x2, y2)
    return out


def points(d):
    """The outline of a path as points close enough to measure it by."""
    out, pos, cmd = [], 0, None
    x = y = sx = sy = 0.0
    ctrl = None
    need = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4, "T": 2, "A": 7, "Z": 0}

    def skip():
        nonlocal pos
        while pos < len(d) and d[pos] in " ,\t\r\n":
            pos += 1

    def number(flag=False):
        nonlocal pos
        skip()
        if flag:
            if d[pos : pos + 1] not in ("0", "1"):
                raise ValueError("arc flag in a path")
            pos += 1
            return float(d[pos - 1])
        m = NUM.match(d, pos)
        if not m:
            raise ValueError("a path stops in the middle: " + d[max(0, pos - 12) : pos + 12])
        pos = m.end()
        return float(m.group())

    while True:
        skip()
        if pos >= len(d):
            return out
        if d[pos].isalpha():
            cmd = d[pos]
            pos += 1
        elif cmd is None or cmd in "Zz":
            raise ValueError("a path that does not start with a command")
        up, rel = cmd.upper(), cmd.islower()
        if up not in need:
            raise ValueError("path command " + cmd)
        if up == "Z":
            x, y, ctrl = sx, sy, None
            out.append((x, y))
            continue
        v = [number(up == "A" and i in (3, 4)) for i in range(need[up])]
        if rel:
            if up == "H":
                v[0] += x
            elif up == "V":
                v[0] += y
            elif up == "A":
                v[5], v[6] = v[5] + x, v[6] + y
            else:
                v = [n + (y if i % 2 else x) for i, n in enumerate(v)]
        old = (x, y)
        if up == "H":
            x = v[0]
        elif up == "V":
            y = v[0]
        else:
            x, y = v[-2:]
        if up == "M":
            sx, sy = x, y
            cmd = "l" if rel else "L"
        if up == "A":
            out += arc(*old, *v)
            ctrl = None
            continue
        if up in "CSQT":
            if up == "C":
                a, b, ctrl = tuple(v[:2]), tuple(v[2:4]), ("C", v[2], v[3])
            elif up == "S":
                a = (2 * old[0] - ctrl[1], 2 * old[1] - ctrl[2]) if ctrl and ctrl[0] == "C" else old
                b, ctrl = tuple(v[:2]), ("C", v[0], v[1])
            else:
                q = tuple(v[:2]) if up == "Q" else (2 * old[0] - ctrl[1], 2 * old[1] - ctrl[2]) if ctrl and ctrl[0] == "Q" else old
                a, b = (tuple(p + 2 / 3 * (n - p) for p, n in zip(end, q)) for end in (old, (x, y)))
                ctrl = ("Q", *q)
            for i in range(1, 17):
                t = i / 16
                u = 1 - t
                out.append(tuple(u**3 * p + 3 * u * u * t * n + 3 * u * t * t * m + t**3 * e for p, n, m, e in zip(old, a, b, (x, y))))
            continue
        ctrl = None
        out.append((x, y))


def outline(tag, el):
    """The points of one shape before its transforms."""
    def n(key, default=0.0):
        return float(str(el.get(key, default)).removesuffix("px"))

    if tag == "path":
        return points(el.get("d", ""))
    if tag == "rect":
        x, y, w, h = n("x"), n("y"), n("width"), n("height")
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    if tag in ("circle", "ellipse"):
        rx, ry = (n("r"), n("r")) if tag == "circle" else (n("rx"), n("ry"))
        return [(n("cx") + rx * math.cos(a * math.pi / 16), n("cy") + ry * math.sin(a * math.pi / 16)) for a in range(32)]
    if tag == "line":
        return [(n("x1"), n("y1")), (n("x2"), n("y2"))]
    v = [float(m) for m in NUM.findall(el.get("points", ""))]
    return list(zip(v[::2], v[1::2]))


def bounds(rows):
    boxes = [r["box"] for r in rows]
    return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)


# ---------------------------------------------------------------------------
# What is accepted
# ---------------------------------------------------------------------------


def paint(value, look, where, problems):
    """A colour as the brief writes it, ``none``, or None after saying what is wrong."""
    value = value.strip()
    if value.lower() == "none":
        return "none"
    try:
        hexed = color.to_hex(color.parse(value))
    except CSError:
        hexed = None
    if hexed in look["colors"].values():
        return hexed
    problems.append("%s uses %s: draw with the brief's own colours only (%s)" % (where, value, ", ".join(sorted(set(look["colors"].values())))))
    return None


def check(data, look):
    """``(svg text, viewBox, problems)``. The text holds nothing but the shapes, cropped to what is drawn."""
    if len(data) > MOST:
        return None, None, ["the file is %d KB; a drawing needs less than %d" % (len(data) // 1024, MOST // 1024)]
    source = data.decode("utf-8-sig")
    if re.search(r"<!DOCTYPE|<!ENTITY", source, re.I):
        return None, None, ["no DOCTYPE or ENTITY"]
    try:
        root = ElementTree.fromstring(source)
    except ElementTree.ParseError as e:
        return None, None, ["not a valid SVG: %s" % e]
    if root.tag.split("}")[-1] != "svg":
        return None, None, ["the file does not start with <svg>"]
    problems, rows, line = [], [], look["line"]

    def walk(el, state, target, top=False):
        for child in el:
            if not isinstance(child.tag, str):
                continue
            tag = child.tag.split("}")[-1]
            if tag not in SHAPES and tag != "g":
                problems.append("<%s> is not allowed: only %s and g" % (tag, ", ".join(sorted(SHAPES))))
                continue
            where = "shape %d (%s)" % (len(rows) + 1, tag) if tag != "g" else "a <g>"
            own = dict(state)
            attrs = {}
            for key, value in child.attrib.items():
                key = key.split("}")[-1]
                if key in ("fill", "stroke"):
                    own[key] = paint(value, look, where, problems)
                    attrs[key] = value.strip()
                elif key == "stroke-width":
                    try:
                        own["width"] = float(value.removesuffix("px"))
                    except ValueError:
                        problems.append("%s: stroke-width must be a number" % where)
                    attrs[key] = value
                elif key in GEOMETRY:
                    attrs[key] = value
                elif key not in SILENT and not key.startswith(("data-", "aria-")):
                    problems.append("%s uses %s: flat shapes only, with fill, stroke and stroke-width" % (where, key))
            made = ElementTree.SubElement(target, "{%s}%s" % (NS, tag), attrs)
            try:
                own["m"] = times(state["m"], matrix(child.get("transform")))
                if tag == "g":
                    walk(child, own, made)
                    continue
                shape = [at(own["m"], *p) for p in outline(tag, child)]
            except (ValueError, IndexError) as e:
                problems.append("%s cannot be read: %s" % (where, e))
                continue
            if not shape:
                problems.append("%s draws nothing" % where)
                continue
            fill = "none" if tag in OUTLINE_ONLY and own["fill"] is False else own["fill"]
            if fill is False:
                problems.append('%s has no fill: write one of the brief\'s colours or fill="none"' % where)
                fill = None
            scale = math.sqrt(abs(own["m"][0] * own["m"][3] - own["m"][1] * own["m"][2]))
            stroke = own["stroke"] if own["stroke"] not in (False, "none") else None
            width = own["width"] * scale if stroke else 0.0
            if fill == "none" and not stroke:
                problems.append("%s has neither a fill nor a stroke" % where)
            if stroke and width < max(5.0, 0.5 * line):
                problems.append("%s has a line of %.0f: too thin to see on a phone, use %d" % (where, width, line or 12))
            xs, ys, half = [p[0] for p in shape], [p[1] for p in shape], width / 2
            rows.append({"n": len(rows) + 1, "tag": tag, "fill": fill, "stroke": stroke, "width": width,
                         "box": (min(xs) - half, min(ys) - half, max(xs) + half, max(ys) + half)})

    clean = ElementTree.Element("{%s}svg" % NS)
    for key in root.attrib:
        name = key.split("}")[-1]
        if name not in SILENT and name not in ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin") and not name.startswith(("data-", "aria-")):
            problems.append("<svg> uses %s: flat shapes only" % name)
    state = {"fill": False, "stroke": False, "width": 1.0, "m": matrix("")}
    # What the root sets for every shape moves to a group, because the root is written again.
    group = {k: root.get(k) for k in ("fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin") if root.get(k)}
    top = ElementTree.SubElement(clean, "{%s}g" % NS, group) if group else clean
    for key in ("fill", "stroke"):
        if key in group:
            state[key] = paint(group[key], look, "<svg>", problems)
    if "stroke-width" in group:
        state["width"] = float(NUM.search(group["stroke-width"] + " 1").group())
    walk(root, state, top)
    if not rows:
        return None, None, problems or ["the drawing is empty"]
    x0, y0, x1, y1 = bounds(rows)
    w, h = x1 - x0, y1 - y0

    def size(r):
        return (r["box"][2] - r["box"][0]) * (r["box"][3] - r["box"][1])

    filled = [r for r in rows if r["fill"] not in (None, "none")]
    if filled and max(filled, key=size)["fill"] == look["ground"]:
        problems.append("shape %d is the biggest and has the colour of the ground behind it (%s): give it another one" % (max(filled, key=size)["n"], look["ground"]))
    lined = [r for r in rows if r["stroke"] == look["colors"]["line"]]
    if line:
        if not lined:
            problems.append("no outline: every outer shape needs stroke %s, stroke-width %d" % (look["colors"]["line"], line))
        else:
            reach = bounds(lined)
            free = [r for r in rows if r["fill"] == "none" and r["stroke"] and color.contrast(r["stroke"], look["ground"]) >= 3]     # steam, a string: a line by itself
            bare = [r["n"] for r in rows if r not in lined and r not in free and (r["box"][0] < reach[0] - 0.02 * w or r["box"][1] < reach[1] - 0.02 * h
                    or r["box"][2] > reach[2] + 0.02 * w or r["box"][3] > reach[3] + 0.02 * h)]
            if bare:
                problems.append("outer shape %s has no outline: give it stroke %s, stroke-width %d" % (", ".join(map(str, bare)), look["colors"]["line"], line))
    # Three pixels in the 130 px tile of the profile page.
    dots = [r["n"] for r in rows if max(r["box"][2] - r["box"][0], r["box"][3] - r["box"][1]) < 0.024 * w]
    if len(dots) > 4:
        problems.append("%d shapes are too small to see on a phone (%s): drop them or draw them bigger" % (len(dots), ", ".join(map(str, dots))))
    if len(rows) < 4:
        problems.append("only %d shapes: that is an icon; draw the thing with its parts" % len(rows))
    if len(rows) > 90:
        problems.append("%d shapes: too much for one glance, keep under 90" % len(rows))
    low, high = look["ratio"]
    if not low <= w / h <= high:
        problems.append("the drawing is %.1f times as wide as it is tall and the cover has room for %.1f to %.1f: %s" % (
            w / h, low, high, "put things side by side" if w / h < low else "make it taller"))
    if problems:
        return None, None, problems
    pad = 2.0
    view = (x0 - pad, y0 - pad, w + 2 * pad, h + 2 * pad)
    clean.set("viewBox", " ".join("%.1f" % v for v in view))
    # Twice the size it is shown at, for the browsers that turn an SVG into pixels at its own size.
    clean.set("width", str(round(float("%.1f" % view[2]) * 2)))
    clean.set("height", str(round(float("%.1f" % view[3]) * 2)))
    ElementTree.register_namespace("", NS)
    return ElementTree.tostring(clean, encoding="unicode"), view, []


# ---------------------------------------------------------------------------
# The post
# ---------------------------------------------------------------------------


def take_off(spec, sid=None):
    old, slide = drawing_of(spec, sid), cover_slide(spec)
    if not old:
        return False
    if not sid:
        slide.pop("media", None)
    spec["assets"] = [a for a in spec["assets"] if a["id"] != old["id"]]
    checks = (spec.get("ext") or {}).get("assetChecks") or {}
    checks.pop(old["id"], None)
    if not checks:
        (spec.get("ext") or {}).pop("assetChecks", None)
    return True


def page(spec, slide):
    """The page of a slide's drawing: ``{"html", "css", "fields"}``, or None when it has words this page has no place for."""
    locale = spec.get("locale") or {}
    dialect = locale.get("dialect") or "eg"
    lone = slide.get("ord") is not None and sum(s.get("ord") is not None for s in spec.get("slides") or []) < 2     # one step alone needs no number
    words = {k: v for k, v in slide.items() if k != "ord" or not lone}
    made = identity.expand({"id": "drawing", "kind": "step", "html": PAGE % slide["id"], "css": PAGE_CSS}, words, {
        "dialect": dialect, "digits": locale.get("digits") or "western", "dir": "ltr" if dialect == "en" else "rtl", "base": identity.shipped()["base"]})
    made["html"] = re.sub(r'><(?=h2|p |div class="f-(?:top|scene|rows|chat|next))', ">\n<", made["html"])
    made["css"] = made["css"].replace("}", "}\n").strip()
    fits = sorted(made["fields"]) == sorted(identity.shown(words)) and not free.check_slide(dict(slide, free={k: made[k] for k in ("html", "css")}))[0]
    return made if fits else None


def put_on(spec, svg, alt, sid=None):
    data = svg.encode("utf-8")
    root = ElementTree.fromstring(svg)
    take_off(spec, sid)
    asset = {"id": "draw-" + (sid or hashlib.sha256(data).hexdigest()[:16]), "kind": "svg", "ref": "data:image/svg+xml;base64," + base64.b64encode(data).decode("ascii"),
             "mime": "image/svg+xml", "width": int(root.get("width")), "height": int(root.get("height")), "bytes": len(data),
             "aiGenerated": True, "tool": TOOL, "mirror": "never", "alt": alt}
    spec.setdefault("assets", []).append(asset)
    if not sid:     # an inner slide shows it through its own HTML
        cover_slide(spec)["media"] = {"slot": "photo", "assetId": asset["id"], "calmZone": "bottom"}
    # No letters by construction: a drawing with a text element never gets here.
    spec.setdefault("ext", {}).setdefault("assetChecks", {})[asset["id"]] = {
        "textChecked": True, "at": publish.now_iso(), "bytesHash": approval.image_hash(asset)}
    return asset


def edit(file, brand, change):
    """One edit of a post under its lock, with the approvals it undoes."""
    with paths.post_lock(file, wait=3.0):
        original = file.read_bytes()
        spec = paths.read_json(file, strict_keys=True)
        before = copy.deepcopy(spec)
        result = change(spec)
        if spec != before:
            spec["rev"] = before["rev"] + 1
            spec.setdefault("meta", {}).update(updatedBy="tool", updatedAt=publish.now_iso())
            approval.reconcile(before, spec, brand, approval.media_digests(spec, file.parent))
            errors = schema.validate_named("spec", spec)
            if errors:
                raise CSError("E_SCHEMA", "%s %s" % (errors[0]["path"], errors[0]["message"]))
            if file.read_bytes() != original:
                raise CSError("E_CONFLICT", "the post changed while the drawing was being set")
            paths.write_json(file, spec)
        return dict(result, rev=spec["rev"])


def brand_of(args, spec):
    slug = str((spec.get("brand") or {}).get("slug") or "")
    file = args.brand or paths.post_workspace(args.spec) / "brands" / slug / "brand.json"
    return paths.read_json(file) if (args.brand or slug) and Path(file).is_file() else None


def run(args):
    file = args.spec.resolve()
    spec = paths.read_json(file, strict_keys=True)
    inner = next((s for s in spec.get("slides") or [] if s["id"] == args.slide and s.get("type") != "cover"), None)
    if args.slide and not inner:
        raise CSError("E_USAGE", "--slide needs an inner slide of the post, not " + args.slide)
    look, why = setting(spec, args.slide)
    files = [file.parent / "free" / (args.slide + kind) for kind in (".html", ".css")] if inner else []
    if args.cmd == "drop":
        def off(s):
            dropped = take_off(s, args.slide)
            if dropped and inner:       # its page shows a picture that is gone
                slide = next(x for x in s["slides"] if x["id"] == args.slide)
                if SCENE % args.slide in (slide.get("free") or {}).get("html", ""):
                    del slide["free"]
            return {"dropped": dropped}

        result = edit(file, brand_of(args, spec), off)
        if result["dropped"] and files and files[0].is_file() and "draw-" + args.slide in files[0].read_text(encoding="utf-8"):
            for f in files:
                f.unlink(missing_ok=True)
        return 0, result
    if args.cmd == "brief":
        if not look:
            return 0, {"needed": False, "why": why}
        if inner:
            return 0, dict(needed=True, post=spec["id"], slide=args.slide, title=inner.get("title"), body=inner.get("body"),
                           **{k: v for k, v in look.items() if k != "ratio"}, cover=(drawing_of(spec) or {}).get("alt"), use=SCENE % args.slide)
        slide = cover_slide(spec)
        return 0, dict(needed=True, post=spec["id"], headline=slide.get("headline"), sub=slide.get("sub"), topic=(spec.get("brief") or {}).get("topic"),
                       **{k: v for k, v in look.items() if k != "ratio"}, drawn=drawn_before(file, spec))
    if not look:
        raise CSError("E_USAGE", "no drawing here: " + why)
    alt = " ".join(args.alt.split())
    if not 1 <= len(alt) <= 120:
        raise CSError("E_USAGE", "--alt names what is drawn in one short line (120 letters at most)")
    svg, view, problems = check(args.file.read_bytes(), look)
    if problems:
        return 1, {"error": "drawing", "problems": problems}

    fresh = page(spec, inner) if inner and not identity.by_hand(inner) and not any(f.is_file() for f in files) else None

    def change(s):
        asset = put_on(s, svg, alt, args.slide)
        if fresh:
            next(x for x in s["slides"] if x["id"] == args.slide)["free"] = {k: fresh[k] for k in ("html", "css")}
        return {"asset": asset["id"], "width": asset["width"], "height": asset["height"]}

    result = edit(file, brand_of(args, spec), change)
    if fresh:
        files[0].parent.mkdir(exist_ok=True)
        for f, kind in zip(files, ("html", "css")):
            f.write_text(fresh[kind] + "\n", encoding="utf-8", newline="\n")
        result["page"] = [str(f) for f in files]
    return 0, result


def parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--spec", type=Path, required=True, help="the post's spec.json")
    common.add_argument("--slide", metavar="sNN", help="a slide made by hand (default: the cover)")
    common.add_argument("--format", choices=("json", "text"), default="text")
    root = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = root.add_subparsers(dest="cmd", required=True)
    commands.add_parser("brief", parents=[common], help="what to draw with")
    put = commands.add_parser("put", parents=[common], help="check a drawing and set it on the cover or the slide")
    put.add_argument("--file", type=Path, required=True, help="the SVG")
    put.add_argument("--alt", required=True, help="what is drawn, in a few words of the post's language")
    drop = commands.add_parser("drop", parents=[common], help="take the drawing off")
    for p in (put, drop):
        p.add_argument("--brand", type=Path, help="brand.json (default: the post's own brand)")
    return root


def main(argv=None):
    paths.ensure_utf8_stdio()
    args = parser().parse_args(argv)
    try:
        code, result = run(args)
        result = dict(ok=code == 0, **result)
    except (CSError, OSError, ValueError, KeyError, TypeError) as e:
        name = getattr(e, "code", None) or ("E_READ" if isinstance(e, OSError) else "E_SCHEMA")
        code = {"E_USAGE": 64, "E_CONFLICT": 75, "E_SCHEMA": 65}.get(name, 66 if isinstance(e, FileNotFoundError) else 65)
        print("cs-error: %s: %s" % (name, str(e).replace("\n", " ")), file=sys.stderr)
        result = {"ok": False, "error": name, "message": str(e)}
    if args.format == "json":
        print(json.dumps(result, ensure_ascii=False))
    elif result.get("problems"):
        print("\n".join("- " + p for p in result["problems"]))
    else:
        print("\n".join("%s: %s" % (k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v) for k, v in result.items() if v is not None))
    return code


if __name__ == "__main__":
    sys.exit(usage.run(main))
