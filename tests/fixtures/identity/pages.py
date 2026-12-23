"""Every shipped page template with its shortest and its longest words, in nine looks. Prints ``[{"name", "brand", "spec", "ids"}]`` as JSON.

Three invented looks are the corners of what an identity may ask for: a bar with outlines and square corners, a capsule with round cards and hard shadows, and a
split header with soft cards. The other six are the looks people are offered, as the proposals draw them for a brand without a picture, two of them on the brand's own
dark ground. Nothing here is a real brand. Used by tests/unit/js/qav/identity.test.mjs."""
import base64
import copy
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "plugins/carousel-studio/skills/carousel-design/scripts"))

from _cs import free, identity, identity_art, text  # noqa: E402

TITLES = ["القهوة", "قهوتك المظبوطة", "تظبط قهوتك بنفسك", "إزاي تظبط طعم قهوتك", "إزاي تظبط قهوتك في البيت", "إزاي تظبط طعم القهوة المختصة", "إزاي تظبط طعم القهوة في مطبخك",
          "إزاي تظبط طعم القهوة المختصة في مطبخك", "إزاي تظبط طعم القهوة المختصة في مطبخك بنفسك", "إزاي تظبط طعم القهوة المختصة في مطبخك كل يوم",
          "إزاي تظبط طعم القهوة المختصة في مطبخك كل يوم بسهولة", "إزاي تظبط طعم القهوة المختصة في مطبخك كل يوم بأقل مجهود",
          "إزاي تظبط طعم القهوة المختصة في مطبخك كل يوم من غير مجهود"]
BODY = ("سيب المية نص دقيقة بعد الغليان قبل ما تصب، لأن المية المغلية بتحرق البن وتطلّع مرارة واضحة في كل فنجان. "
        "وبعدها جرّب درجة طحن أخشن شوية وشوف الفرق بنفسك")
ROW = "المتابعة اليومية المنتظمة مع العملاء الجداد بعد الاستلام مباشرة"
PNG = {}


def cut(line: str, most: int) -> str:
    """The words of a line that fit in ``most`` letters, without a comma or a full stop left at the end."""
    words = line.split()
    while len(words) > 1 and len(" ".join(words).rstrip("،.")) > most:
        words.pop()
    return " ".join(words).rstrip("،.")


def png(w: int, h: int, cutout: bool = False) -> str:
    """A small picture: a filled one, or a cut-out with clear sides. Written with the standard library only."""
    if (w, h, cutout) not in PNG:
        rows = b""
        for y in range(h):
            rows += b"\0" + b"".join(b"\0\0\0\0" if cutout and (abs(2 * x - w) > w * 0.6 or y < h * 0.12) else bytes((60 + 120 * x // w, 90, 60 + 120 * y // h, 255)) for x in range(w))
        part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
        raw = b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows, 9)) + part(b"IEND", b"")
        PNG[w, h, cutout] = "data:image/png;base64," + base64.b64encode(raw).decode()
    return PNG[w, h, cutout]


def asset(i: str, w: int, h: int, cutout: bool = False) -> dict:
    return {"id": i, "kind": "image", "ref": png(w, h, cutout), "mime": "image/png", "width": w, "height": h, "aiGenerated": False}


ASSETS = [asset("mark", 48, 48, True), asset("cut", 90, 120, True), asset("wide", 160, 90), asset("tall", 90, 160), asset("scene", 120, 150)]


def font(family: str, wght: int, lh: float) -> dict:
    return {"family": family, "wght": wght, "lh": lh}


def look(i, roles, display, heading, body, hero, title, words, art, chrome, cover, **kw) -> dict:
    return dict({"id": i, "rev": 1, "hash": "0" * 14 + "a1", "tokens": {"roles": roles, "type": {"display": display, "heading": heading, "body": body, "latin": font("ibm-plex-sans", 600, 1.4),
                 "scale": {"hero": hero, "title": title, "body": words}}, "art": art}, "chrome": dict({"logo": "mark", "handle": "footer"}, **chrome), "cover": cover}, **kw)


LOOKS = [
    look("bar", {"bg": "#FBF4F4", "surface": "#FFFFFF", "ink": "#2A1218", "accent": "#D7263D", "accent2": "#F2B8B5"},
         font("el-messiri", 700, 1.18), font("el-messiri", 700, 1.25), font("ibm-plex-sans-arabic", 500, 1.5), [128, 176], [80, 108], [46, 60],
         {"radius": 0, "outline": 5, "shadow": "none", "fill": "solid"}, {"arrangement": "bar", "ground": "bg", "own": "logo+name", "name": "محمصة ريحان", "counter": "fraction"},
         {"variant": "id-stage", "photo": "cut", "photoKind": "object"}),
    look("pill", {"bg": "#ECEBFF", "surface": "#FFFFFF", "ink": "#17114F", "accent": "#3527C9", "accent2": "#C8F031"},
         font("alexandria", 900, 1.24), font("alexandria", 800, 1.35), font("alexandria", 500, 1.6), [116, 156], [72, 96], [44, 56],
         {"radius": 52, "outline": 0, "shadow": "hard", "fill": "solid"}, {"arrangement": "pill", "ground": "surface", "own": "logo+name", "name": "كود مع نور", "counter": "dots"},
         {"variant": "id-band", "photo": "cut", "photoKind": "person", "face": {"x": 0.32, "y": 0.14, "w": 0.36, "h": 0.3}},
         product={"name": "Python", "assetId": "mark", "show": "logo+name", "ground": "light"}),
    look("split", {"bg": "#0F1C1A", "surface": "#1B2E2B", "ink": "#F4F1E6", "accent": "#F2B441", "accent2": "#5FC6A8"},
         font("noto-kufi-arabic", 800, 1.45), font("noto-kufi-arabic", 700, 1.5), font("noto-sans-arabic", 500, 1.6), [104, 140], [64, 88], [44, 54],
         {"radius": 24, "outline": 0, "shadow": "soft", "fill": "tint"}, {"arrangement": "split", "ground": "bg", "own": "name", "name": "مكتب الواحة", "counter": "fraction"},
         {"variant": "id-frame", "photo": "scene", "photoKind": "object"}),
]


NIGHT = {"bg": "#180D0E", "ink": "#FFEAEC", "accent": "#6D1F2F", "accent2": "#D8B260"}
OFFERED = {"crisp": ["#D7263D", "#F2B8B5"], "soft": NIGHT, "bold": ["#3527C9", "#C8F031"], "calm": NIGHT, "editorial": ["#8C3B2A", "#E7C9A9"], "playful": ["#F26419", "#33658A"]}


def offered(key: str) -> dict:
    """The look a proposal gives a brand with these colours and no logo or photo."""
    mine = OFFERED[key]
    brand = {"slug": "warda", "name": "ورشة وردة", "handle": "@example.page", "locale": {"dialect": "eg", "digits": "western"}, "voice": {}, "visual": {"palette": mine if mine is NIGHT else {}}}
    draft = identity_art.proposals(brand, count=2, pair=key + ("," + ("crisp" if key != "crisp" else "soft")), colors=None if mine is NIGHT else mine)[0]
    snap = {k: copy.deepcopy(draft[k]) for k in ("tokens", "chrome", "cover")}
    return dict(snap, id=key, rev=1, hash="0" * 14 + "a1")


LOOKS += [offered(key) for key in OFFERED]


def slide(template: dict, most: bool, size: dict | None = None) -> dict:
    """A slide of the template's kind with as few words as somebody would write, or with as many as the template takes. ``size`` names other lengths, in letters."""
    rep, kind, size = template.get("repeat") or {}, template["kind"], size or {}
    count = size.get("rows", rep.get("max" if most else "min", 0))
    limit = identity.limits_at(template, count)
    room = lambda ref, few: size.get(ref, limit.get(ref, 40) if most else few)
    title, body = [t for t in TITLES if len(t) <= room("title", 14)][-1], cut(BODY, room("body", 12))
    point = cut(ROW, room("row", 8))
    half = max(1, len(point.split()) // 2)
    rows = [{"title": " ".join(point.split()[:half])} for _ in range(count)]
    if len(point.split()) > 1:
        for r in rows:
            r["text"] = " ".join(point.split()[half:])
    icons, bridge = ["scale", "clock", "globe", "coffee", "check", "star"], {"bridge": "وبعدها نعمل إيه؟"} if most else {}
    topic = {"visual": {"anchor": {"kind": "icon", "icon": "coffee"}}}
    media = lambda slot, i: {"media": {"slot": slot, "assetId": i}}
    marked = lambda line: " ".join(line.split()[:-1] + ["==" + line.split()[-1] + "=="])
    if kind == "step":
        return dict({"type": "step", "ord": 3, "title": title, "body": body}, **bridge, **topic)
    if kind == "number":
        return {"type": "stat", "number": {"value": "1,250" if most else "7", "unit": "جنيه"}, "title": title, "body": body}
    if kind == "versus":
        side = cut(BODY, room("side", 9))
        return dict({"type": "compare", "title": title, "sides": [{"label": "قبل", "text": side}, {"label": "بعد", "text": side}]}, **bridge)
    if kind == "list":
        return dict({"type": "summary", "title": title, "items": rows}, **bridge)
    if kind == "check":
        return dict({"type": "checklist", "title": title, "bullets": [point] * count}, **bridge, **topic)
    if kind == "tiles":
        return dict({"type": "grid", "title": title, "items": [dict(r, icon=icons[n]) for n, r in enumerate(rows)]}, **bridge)
    if kind == "timeline":
        return dict({"type": "timeline", "title": title, "items": rows}, **bridge)
    if kind == "bars":
        values = ["60%", "25%", "15%", "9%", "4%"] if most else ["6", "2"]
        return dict({"type": "grid", "title": title, "body": body, "items": [{"title": point, "value": values[n]} for n in range(count)]}, **bridge)
    if kind == "menu":
        return dict({"type": "grid", "title": title, "items": [dict(r, value="1,250 ج" if most else "85 ج") for r in rows]}, **bridge)
    if kind == "prices":
        return {"type": "offer", "title": title, "number": {"value": "1,250" if most else "90", "unit": "جنيه"}, "bullets": [point] * count,
                "cta": {"kind": "question", "text": "اطلبها النهارده" if most else "اطلبها"}}
    if kind in ("shot", "photo"):
        which = "scene" if kind == "photo" else "wide" if "@wide" in template["needs"] else "tall"
        return dict({"type": "item", "ord": 2, "title": title, "body": body}, **bridge, **media("photo" if kind == "photo" else "screenshot", which))
    if kind == "chat":
        lines = [{"who": who, "text": cut(BODY, room("line", 9))} for who in (("them", "me", "them") if most else ("them", "me"))]
        return dict({"type": "item", "title": title, "body": body, "demo": {"lines": lines}}, **bridge)
    if kind == "quote":
        return {"type": "quote", "body": marked(body), "attribution": "سلمى، محمصة ريحان" if most else "سلمى"}
    if kind == "statement":
        return dict({"type": "rehook", "headline": marked(title), "body": body} if most else {"type": "rehook", "headline": marked(title)}, **bridge, **topic)
    if kind == "poster":
        return dict({"type": "poster", "kicker": "جديد", "headline": marked(title), "sub": body, "bullets": [point] * count,
                     "cta": {"kind": "question", "text": "احجز مكانك"}}, **topic)
    return {"type": "cta", "title": marked(title), "body": body, "cta": {"kind": "question", "text": "اكتب «قهوة» في الكومنتات" if most else "اكتب «قهوة»"}}


def main() -> list:
    base = json.loads((ROOT / "tests/fixtures/free/sample.spec.json").read_text(encoding="utf-8"))
    lib, out, faults = identity.shipped(), [], []
    for snap in LOOKS:
        spec, ids = copy.deepcopy(base), []
        spec["style"], spec["assets"] = {"presetId": "identity@1.0", "identity": snap, "visualMode": "manual"}, ASSETS
        spec["slides"] = [{"id": "s01", "n": 1, "type": "cover", "kicker": "قهوة البيت", "headline": "3 غلطات\nبتبوّظ ==قهوتك==", "sub": "وتصليح كل واحدة في دقيقة"}]
        ctx = {"base": lib["base"], "digits": "western", "dialect": "eg", "dir": "rtl", "photo": snap["cover"].get("photo"), "photoKind": snap["cover"].get("photoKind"), "assets": {a["id"]: a for a in ASSETS}}
        for template in lib["templates"]:
            if "@photo" in (template.get("needs") or []) and not ctx["photo"]:
                continue
            rep = template.get("repeat") or {"min": 0, "max": 0}
            for size in ("least", "most", *range(rep["min"] + 1, rep["max"])):  # and with the most words at every number of points in between
                n, name = len(spec["slides"]) + 1, "%s:%s" % (template["id"], size)
                s = dict(slide(template, size != "least", {"rows": size} if isinstance(size, int) else None), id="s%02d" % (n + 18), n=n)  # the page that draws them has slides s01 to s04 of its own
                why = identity.misfit(template, s, ctx)
                if why:
                    faults.append("%s %s: %s" % (snap["id"], name, why))
                    continue
                made = identity.expand(template, s, ctx)
                s["free"] = {"html": made["html"], "css": made["css"]}
                faults += ["%s %s: %s" % (snap["id"], name, w) for w in free.check_slide(s)[0]]
                if template.get("tone"):
                    s["visual"] = dict(s.get("visual") or {}, tone=template["tone"])
                spec["slides"].append(s)
                ids.append(name)
        out.append({"name": snap["id"], "brand": {"name": snap["chrome"].get("name") or "ورشة وردة", "handle": "@example.page"}, "spec": spec, "ids": ids})
    if faults:
        raise SystemExit("\n".join(faults))
    return out


if __name__ == "__main__":
    sys.stdout.buffer.write(json.dumps(main(), ensure_ascii=False).encode("utf-8"))
