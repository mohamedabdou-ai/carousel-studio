#!/usr/bin/env python3
"""A drawing or a photo for a post's cover or one of its slides. A drawing is plain shapes in the creator's own colours (references/drawings.md).

  draw.py brief --spec F                       what to draw with: colours, line, corners, room, and what the last posts drew
  draw.py put   --spec F --file D.svg --alt T  check the drawing and set it on the cover (exit 1 and a list when something needs fixing)
  draw.py photo --spec F                       the slides a photo of the creator's can stand on
  draw.py photo --spec F --file P.jpg --alt T  set it on the cover, in place of what stood there (exit 1 says what to change in the file)
                [--crop 10,0,80,50]            only this part of it: left, top, width and height in percent
  draw.py drop  --spec F                       take it off: the cover goes back to the creator's own picture or the pack's icon, and a photo leaves
                                               the place to what stood there before it
  ... --slide s04                              the same for an inner slide. Its first drawing brings a page in the creator's look, as two files to
                                               change: free/s04.html and free/s04.css. A photo brings the look's page for a photo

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
import struct
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

sys.dont_write_bytecode = True
# ruff: noqa: E402  # Disable bytecode before loading the bundled helpers.
from _cs import usage  # first: it also sees a failure to load the rest
from _cs import CSError, approval, canon, color, free, identity, identity_art, paths, publish, schema, studio_page

TOOL = "drawing"            # assets[].tool of a drawing: how the other tools know one
PHOTO = "photo"             # and of a picture the creator took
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


def on_slide(spec, sid=None):
    return next((s for s in spec.get("slides") or [] if s["id"] == sid), None) if sid else cover_slide(spec)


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
    if ((on_slide(spec, sid) or {}).get("media") or {}).get("assetId") and not drawing_of(spec, sid):
        return None, "the slide has a picture of the creator's" if sid else "the post has its own cover picture"
    roles, art = look["tokens"]["roles"], look["tokens"]["art"]
    # Dark lines and light fills read on every ground, so a look whose own ground is dark swaps the two.
    line = min((roles["ink"], roles["bg"]), key=color.luminance)
    paper = max((roles["surface"], roles["ink"]), key=color.luminance)
    main, accent = roles.get("accent2") or roles["accent"], roles["accent"]
    colors = {"line": line, "paper": paper, "main": main, "mainDark": color.mix(main, line, 0.55), "mainLight": color.mix(main, paper, 0.5),
              "second": color.mix(accent, line, 0.6), "secondLight": color.mix(accent, paper, 0.5), "touch": accent}
    place = "slide" if sid else "beside" if person_on(spec) else "main"
    room = ROOMS[place]
    return {"place": place, "viewBox": room["viewBox"], "ratio": room["ratio"], "ground": color.to_hex(color.parse(roles["bg"])) if sid else accent,
            "colors": {k: color.to_hex(color.parse(v)) for k, v in colors.items()}, "line": room["line"] if art["outline"] else 0,
            "corners": "round" if art["radius"] >= 24 else "soft" if art["radius"] > 8 else "straight"}, None


def person_on(spec):
    """The picture of the creator on the cover, by its id: whatever else stands there is the small thing beside them."""
    cover = ((spec.get("style") or {}).get("identity") or {}).get("cover") or {}
    return ((spec.get("cover") or {}).get("presenter") or {}).get("assetId") or cover.get("photoKind") == "person" and cover.get("photo") or None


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


# ---------------------------------------------------------------------------
# A photo of the creator's
# ---------------------------------------------------------------------------

AS_IT_IS = 600_000          # bytes of a photo no browser here can make smaller: a week of them still fits one page
SOFT = 700                  # pixels across; a slide is 1080
COPY = "make an upright JPG copy, 1600 px on its long side and under 600 KB, with any image program here (Pillow, sips, ImageMagick), and give that"
READY = {"step": "media", "item": "base", "rehook": "base", "story-beat": "base"}      # slides of a ready look that show a photo, and in which variant
HELD = ("items", "bullets", "sides", "demo", "number", "attribution")


def photo_of(spec, sid=None):
    """The creator's photo on the cover, or on one inner slide, or None."""
    used = ((on_slide(spec, sid) or {}).get("media") or {}).get("assetId")
    return next((a for a in spec.get("assets") or [] if a.get("id") == used and a.get("tool") == PHOTO), None)


def look_of(spec, file):
    """What lays the pages of this post: the saved look while the post wears it, else the post's own copy, with the pages the plugin ships. None: a ready look."""
    worn = (spec.get("style") or {}).get("identity")
    saved = file and Path(file).parent / "identity" / "identity.json"
    if worn and saved and saved.is_file():
        doc = paths.read_json(saved)
        return doc if identity.look_hash(doc) == worn.get("hash") else worn
    return worn


def room(spec, sid=None):
    """``[least, most, cut to]`` of width over height, where the look shows a photo whole. None: its page cuts it by itself."""
    cover = ((spec.get("style") or {}).get("identity") or {}).get("cover") or {}
    if sid or not str(cover.get("variant") or "").startswith("id-"):
        return None
    return [0.75, 1.35, 1] if person_on(spec) else None if cover["variant"] == "id-frame" else [1.25, 2.2, 1.6]


def lay(spec, doc, sid, asset):
    """The slide with this picture, or without one, on a page that holds its words: ``(post, page, why not)``. Nothing on the slide but its words and the place of
    the photo outlives the page that was there."""
    out = copy.deepcopy(spec)
    slide, hold = on_slide(out, sid), {"slot": "photo", "assetId": asset["id"]} if asset else None
    visual = {k: v for k, v in (slide.get("visual") or {}).items() if k not in ("signature", "place")}
    for key, value in (("free", None), ("visual", visual), ("media", hold)):
        slide.pop(key, None)
        if value:
            slide[key] = value
    closing = "the closing slide holds the ask alone"
    if doc is None:
        slide.pop("variant", None)
        if asset:
            slide["variant"] = READY.get(slide["type"])
            if not slide["variant"] or any(slide.get(k) for k in HELD):
                return None, None, closing if slide["type"] == "cta" else "its page in this look has no room for a photo"
        return out, None, None
    out["assets"] = [a for a in out.get("assets") or [] if not asset or a["id"] != asset["id"]] + ([asset] if asset else [])
    made, report = identity.refit(out, doc, {sid})
    page = next((row["template"] for row in report["slides"] if row["id"] == sid), None)
    if page or not asset:
        return made, page, None
    if slide["type"] == "cta":
        return None, None, closing
    if any(slide.get(k) for k in HELD):
        return None, None, "its points, sides or figure need the whole page"
    return None, None, "its words leave no room for a photo: " + next(iter(report["left"][0]["why"].values()), "no page of the look holds one")


def cut_out(asset):
    """A picture of somebody without its ground, by what the head of the file says."""
    head = base64.b64decode(str((asset or {}).get("ref") or "").partition(",")[2][:4000])
    if head[1:4] == b"PNG":
        return head[25] in (4, 6) or b"tRNS" in head
    return head[8:12] == b"WEBP" and (head[12:16] == b"VP8X" and bool(head[20] & 16) or head[12:16] == b"VP8L" and bool(head[24] & 16))


def place(spec, doc, slide):
    """``(shape, why)``: the shape of photo this slide shows well (wide, tall, square or any), or why it takes none."""
    if slide.get("type") == "cover":
        if (spec.get("cover") or {}).get("clip"):
            return None, "the cover plays a clip"
        person = person_on(spec)
        if person and (not doc or doc["cover"]["variant"] == "id-frame" and not cut_out(next((a for a in spec.get("assets") or [] if a["id"] == person), None))):
            return None, "the creator's own picture fills the cover"
        return "square" if person else "wide", None
    wide, tall = (lay(spec, doc, slide["id"], {"id": "photo-try", "tool": PHOTO, "width": w, "height": h}) for w, h in ((1200, 800), (800, 1200)))
    return (("any" if doc and tall[0] else "wide") if wide[0] else "tall" if tall[0] else None), wide[2]


def places(spec, doc):
    """Every slide a photo can stand on, with its words, and why the others take none."""
    found, rest = [], []
    for slide in spec.get("slides") or []:
        sid = None if slide.get("type") == "cover" else slide["id"]
        shape, why = place(spec, doc, slide)
        if not shape:
            rest.append({"slide": slide["id"], "why": why})
            continue
        old = photo_of(spec, sid) or drawing_of(spec, sid)
        row = {"slide": slide["id"], "title": slide.get("title") or slide.get("headline"), "body": slide.get("body") or slide.get("sub"), "shape": shape,
               "now": old and "%s: %s" % (old["tool"], old.get("alt"))}
        found.append({k: v for k, v in row.items() if v})
    return {"places": found, "rest": rest}


def shrink(file, how):
    """The photo as a browser here makes it: upright, no bigger than a slide needs, and with nothing in it about where it was taken. None without a browser."""
    try:
        done = subprocess.run(["node", str(Path(__file__).with_name("pose_image.mjs")), "photo", str(file), json.dumps(how)],
                              capture_output=True, encoding="utf-8", timeout=90)
        if done.returncode == 65:
            raise CSError("E_IMAGE", "no picture a browser can open")
        return json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


PART = re.compile(rb"\xff+([^\0\1\xd0-\xd7\xff])")        # where a part of a JPEG begins; what comes before it are the pixels of the last one
SHOWN = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND", b"gAMA", b"cHRM", b"sRGB", b"iCCP", b"sBIT", b"cICP", b"VP8 ", b"VP8L", b"VP8X", b"ALPH", b"ICCP", b"ANIM", b"ANMF"}


def on_its_side(note):
    """Whether what the camera wrote says that the picture has to be turned."""
    order = "<" if note[:2] == b"II" else ">"
    try:
        first = struct.unpack_from(order + "I", note, 4)[0]
        rows = [struct.unpack_from(order + "HHIH", note, first + 2 + 12 * n) for n in range(struct.unpack_from(order + "H", note, first)[0])]
    except struct.error:
        return False
    return any(tag == 0x0112 and value > 1 for tag, _, _, value in rows)


def bare(data, mime):
    """The picture of a file and its colours, and nothing else: no place, day, camera or name, no small copy, and not what a phone keeps behind it.
    None when the file says it lies on its side."""
    if mime == "image/jpeg":
        out, pos, pixels = bytearray(data[:2]), 2, False
        while True:
            found = PART.search(data, pos)
            out += data[pos:found.start() if found else None] if pixels else b""
            if not found or found[1] == b"\xd9" or found.end() + 2 > len(data):
                return bytes(out) + (b"\xff\xd9" if found and found[1] == b"\xd9" else b"")
            kind, begin = found[1][0], found.end()
            pos, pixels = begin + struct.unpack_from(">H", data, begin)[0], kind == 0xDA
            body = data[begin + 2:pos]
            if kind == 0xE1 and body[:6] == b"Exif\0\0" and on_its_side(body[6:]):
                return None
            if kind == 0xE0 and body[:5] == b"JFIF\0":
                body = body[:12] + b"\0\0"
            elif (kind, body[:5]) == (0xEE, b"Adobe"):
                body = body[:12]        # which colours the pixels are written in
            elif 0xE0 <= kind <= 0xFE and (kind, body[:12]) != (0xE2, b"ICC_PROFILE\0"):
                continue
            out += bytes([0xFF, kind]) + struct.pack(">H", len(body) + 2) + body
    png = mime == "image/png"
    out, pos = bytearray(data[:8 if png else 12]), 8 if png else 12
    data = data if png else data[:8 + struct.unpack_from("<I", data, 4)[0]]
    while pos + 8 <= len(data):
        size, kind = struct.unpack_from(">I4s", data, pos) if png else struct.unpack_from("<4sI", data, pos)[::-1]
        end = pos + 8 + (size + 4 if png else size + size % 2)
        if kind in (b"eXIf", b"EXIF") and on_its_side(data[pos + 8:pos + 8 + size].removeprefix(b"Exif\0\0")):
            return None
        if kind in SHOWN:
            out += data[pos:end]
        pos = len(data) if kind == b"IEND" else end
    if not png:
        out[4:8] = struct.pack("<I", len(out) - 8)
        if out[12:16] == b"VP8X":
            out[20] &= ~0x0C        # no longer says that a place and a day follow
    return bytes(out)


def ready(file, crop, space):
    """The photo as an asset of the post, or what to change in the file first."""
    ext, how = file.suffix.lower(), {"crop": crop, "room": space}
    if not file.is_file():
        raise FileNotFoundError("no photo here: %s" % file)
    if ext[1:] not in identity_art.MIME or ext == ".svg":
        raise CSError("E_IMAGE", "a %s cannot go on a slide" % (ext or "file without a name ending"))
    made = shrink(file, how)
    if made is None:
        try:
            row, data, _, _ = identity_art.picture(file)
            data = bare(data, row["mime"]) if file.stat().st_size <= identity_art.CAP else b""
        except (identity_art.Refusal, struct.error, IndexError) as e:
            big = file.stat().st_size > identity_art.CAP
            raise CSError("E_IMAGE", "it is too big: %d KB" % (file.stat().st_size // 1024) if big else "it is no picture a slide can show") from e
        wide = row["width"] / row["height"]
        why = ("it lies on its side" if data is None else "it is too big: %d KB" % (len(data) // 1024) if len(data) > AS_IT_IS
               else "nothing here can cut it: cut the copy" if crop else "the cover has room for one about %s times as wide as it is tall: cut the copy" % space[2]
               if space and not space[0] <= wide <= space[1] else None)
        if why:
            raise CSError("E_IMAGE", why)
        made = {"ref": "data:%s;base64,%s" % (row["mime"], base64.b64encode(data).decode("ascii")), "mime": row["mime"], "width": row["width"], "height": row["height"],
                "bytes": len(data), "cut": False}
    cut = made.pop("cut", False)
    name = "photo-" + hashlib.sha256(made["ref"].encode()).hexdigest()[:16]
    return {"id": name, "kind": "image", **made, "aiGenerated": False, "tool": PHOTO, "mirror": "never"}, cut


def photo_on(spec, doc, sid, asset):
    """The photo on the cover or the slide; what stood there leaves. ``(post, page of the look)``."""
    take_off(spec, sid)
    page = None
    if sid:
        spec, page, why = lay(spec, doc, sid, asset)
        if why:
            raise CSError("E_ROOM", "%s: %s" % (sid, why))
    elif asset:
        slide = cover_slide(spec)
        slide["media"] = {"slot": "photo", "assetId": asset["id"], "calmZone": "bottom"}
        if spec["style"]["presetId"].split("@")[0] == "presence":
            slide.setdefault("variant", "split")        # its own cover has a small window, and the words beside it no longer fit
        place = (slide.get("visual") or {}).get("place") or {}
        place.pop("media", None)        # it was moved for the picture before
        if not place and slide.get("visual"):
            slide["visual"].pop("place", None)
            if not slide["visual"]:
                del slide["visual"]
    else:
        slide = cover_slide(spec)
        del slide["media"]
        if slide.get("variant") == "split":
            del slide["variant"]
    if asset:
        spec["assets"] = [a for a in spec.get("assets") or [] if a["id"] != asset["id"]] + [asset]
        if asset["aiGenerated"]:
            on_slide(spec, sid)["media"].update(ai=True, calmZone="bottom")
            spec.setdefault("ext", {}).setdefault("assetChecks", {})[asset["id"]] = {
                "textChecked": True, "at": publish.now_iso(), "bytesHash": approval.image_hash(asset)}
    shown = studio_page.asset_ids(spec)
    for a in [a for a in spec.get("assets") or [] if a.get("tool") == PHOTO and a["id"] not in shown]:
        spec["assets"].remove(a)
        ((spec.get("ext") or {}).get("assetChecks") or {}).pop(a["id"], None)
    return spec, page


DESIGN = ("free", "visual", "variant", "media")     # of a slide: how it is shown. The rest, but its place in the post, are its words


def made_for(spec, sid):
    """What the design of a slide was made for: the look of the post and the words."""
    return canon.hash16([spec["style"], {k: v for k, v in on_slide(spec, sid).items() if k not in (*DESIGN, "n")}])


def keep(file, spec, made, sid, files):
    """Put aside what the first photo of a slide takes the place of: a photo is often only tried."""
    left, checks = {a["id"] for a in made.get("assets") or []}, (spec.get("ext") or {}).get("assetChecks") or {}
    gone = [a for a in spec.get("assets") or [] if a["id"] not in left]
    file.parent.mkdir(exist_ok=True)
    paths.write_json(file, {"for": made_for(spec, sid), "design": {k: v for k, v in on_slide(spec, sid).items() if k in DESIGN}, "assets": gone,
                            "assetChecks": {a["id"]: checks[a["id"]] for a in gone if a["id"] in checks},
                            "files": {f.name: f.read_text(encoding="utf-8") for f in files if f.is_file()}})


def put_back(file, spec, sid):
    """What was put aside, on the slide again: the files of its page by name. None when it was made for other words or another look."""
    was, slide = paths.read_json(file), on_slide(spec, sid)
    if was["for"] != made_for(spec, sid):
        return None
    for key in DESIGN:
        slide.pop(key, None)
    slide.update(was["design"])
    there = {a["id"] for a in spec.get("assets") or []}
    spec["assets"] = (spec.get("assets") or []) + [a for a in was["assets"] if a["id"] not in there]
    if was["assetChecks"]:
        spec.setdefault("ext", {}).setdefault("assetChecks", {}).update(was["assetChecks"])
    return was["files"]


def put_photo(args, spec, inner, files, aside):
    """``draw.py photo``: the list of places, or the photo set on one of them."""
    doc = look_of(spec, brand_file(args, spec))
    if not args.file:
        return 0, places(spec, doc)
    alt = " ".join((args.alt or "").split())
    if not 1 <= len(alt) <= 120:
        raise CSError("E_USAGE", "--alt names what the photo shows in one short line (120 letters at most)")
    sid = inner and inner["id"]
    try:
        slide = on_slide(spec, sid)
        shape, why = place(spec, doc, slide)        # its words first: they decide before anybody cuts a photo
        if not shape:
            raise CSError("E_ROOM", "%s: %s" % (slide["id"], why))
        asset, cut = ready(args.file.resolve(), args.crop, room(spec, sid))
        asset.update(alt=alt, aiGenerated=bool(args.ai))

        def change(s):
            before = None if photo_of(s, sid) else copy.deepcopy(s)
            made, page = photo_on(s, doc, sid, asset)
            if before:
                keep(aside, before, made, sid, files)
            if made is not s:
                s.clear()
                s.update(made)
            soft = "it is only %d px wide and will look soft: ask for a bigger one" % asset["width"] if asset["width"] < SOFT else None
            return {k: v for k, v in {"slide": slide["id"], "asset": asset["id"], "width": asset["width"], "height": asset["height"], "page": page,
                                      "cut": cut, "note": soft}.items() if v is not None}

        result = edit(args.spec.resolve(), brand_of(args, spec), change)
    except CSError as e:
        if e.code not in ("E_IMAGE", "E_ROOM"):
            raise
        return 1, {"error": "photo", "problems": [str(e.message if hasattr(e, "message") else e) + (". " + COPY[0].upper() + COPY[1:] if e.code == "E_IMAGE" else "")]}
    for f in files:
        f.unlink(missing_ok=True)
    return 0, result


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


def brand_file(args, spec):
    slug = str((spec.get("brand") or {}).get("slug") or "")
    file = args.brand or paths.post_workspace(args.spec) / "brands" / slug / "brand.json"
    return Path(file) if (args.brand or slug) and Path(file).is_file() else None


def brand_of(args, spec):
    file = brand_file(args, spec)
    return paths.read_json(file) if file else None


def run(args):
    file = args.spec.resolve()
    spec = paths.read_json(file, strict_keys=True)
    inner = next((s for s in spec.get("slides") or [] if s["id"] == args.slide and s.get("type") != "cover"), None)
    if args.slide and not inner:
        raise CSError("E_USAGE", "--slide needs an inner slide of the post, not " + args.slide)
    look, why = setting(spec, args.slide)
    files = [file.parent / "free" / (args.slide + kind) for kind in (".html", ".css")] if inner else []
    aside = file.parent / "free" / (on_slide(spec, args.slide)["id"] + ".before.json")
    if args.cmd == "photo":
        return put_photo(args, spec, inner, files, aside)
    if args.cmd == "drop":
        doc, back = look_of(spec, brand_file(args, spec)) if photo_of(spec, args.slide) else None, {}

        def off(s):
            if photo_of(s, args.slide):
                made, _ = photo_on(s, doc, args.slide, None)
                if made is not s:
                    s.clear()
                    s.update(made)
                pages = put_back(aside, s, args.slide) if aside.is_file() else {}
                back.update(pages or {})
                return {"dropped": True, **({"note": "what stood there before the photo was made for other words or another look, and did not come back"} if pages is None else {})}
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
        for name, text in back.items():
            (aside.parent / name).write_text(text, encoding="utf-8", newline="")
        aside.unlink(missing_ok=True)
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


def percent(value):
    left, top, width, height = part = [float(v) / 100 for v in value.split(",")]
    if min(left, top) < 0 or min(width, height) < 0.1 or left + width > 1.001 or top + height > 1.001:
        raise ValueError(value)
    return part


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
    photo = commands.add_parser("photo", parents=[common], help="set a photo of the creator's on the cover or a slide; without --file, the slides that can take one")
    photo.add_argument("--file", type=Path, help="the photo: a JPG, PNG or WebP")
    photo.add_argument("--alt", help="what it shows, in a few words of the post's language")
    photo.add_argument("--crop", type=percent, metavar="L,T,W,H", help="only this part of it: left, top, width and height in percent of the picture")
    photo.add_argument("--ai", action="store_true", help="an image tool made it, and there is no writing in it")
    drop = commands.add_parser("drop", parents=[common], help="take the drawing or the photo off")
    for p in (put, photo, drop):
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
