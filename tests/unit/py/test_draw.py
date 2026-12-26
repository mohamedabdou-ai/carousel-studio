"""A drawing or a photo for the cover: what Claude is told to draw with, what is refused, and what lands on the post.

Run: python -m unittest discover -s tests/unit/py -p "test_draw.py"
"""

import base64
import contextlib
import copy
import io
import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

import b7_support as support

ROOT = Path(__file__).resolve().parents[3]
FONT = {"family": "ibm-plex-sans-arabic", "wght": 600, "lh": 1.4}
TYPE = {"display": FONT, "heading": FONT, "body": FONT, "latin": dict(FONT, family="ibm-plex-sans"), "scale": {"hero": [118, 160], "title": [76, 102], "body": [44, 56]}}
ROLES = {"bg": "#FDF7F8", "surface": "#FFFFFF", "ink": "#2C101B", "inkMuted": "#5C454E", "accent": "#D7263D", "accent2": "#F4AE6B"}


def setUpModule():
    global tool, schema, approval  # noqa: PLW0603
    support.prepare("carousel-design")
    from _cs import approval, schema

    tool = support.load_script("carousel-design", "draw.py")


def tearDownModule():
    support.cleanup()


def post(variant="id-stage", kind=None, radius=4, outline=4, **cover):
    spec = json.loads((ROOT / "tests/fixtures/spec.eg.8slides.json").read_bytes())
    spec["style"] = {"presetId": "identity@1.0", "identity": {
        "id": "sample", "rev": 1, "hash": "0" * 16,
        "tokens": {"roles": dict(ROLES), "type": copy.deepcopy(TYPE), "art": {"radius": radius, "outline": outline, "shadow": "none", "fill": "solid"}},
        "chrome": {"arrangement": "bar", "ground": "bg", "own": "name"},
        "cover": dict({"variant": variant}, **({"photo": "im-1", "photoKind": kind} if kind else {}))}}
    spec["slides"][0].pop("media", None)
    spec["slides"][0].update(cover)
    spec["assets"] = [a for a in spec.get("assets") or [] if a["id"] not in ("im-1",)]
    return spec


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.file = self.root / "posts" / "sample" / "post-20260101-0002" / "spec.json"

    def write(self, spec):
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        return spec

    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = tool.main([*map(str, args), "--format", "json"])
        return code, json.loads(out.getvalue()), err.getvalue()

    def brief(self, spec=None):
        self.write(spec or post())
        code, res, err = self.call("brief", "--spec", self.file)
        self.assertEqual(code, 0, err)
        return res

    def svg(self, body, box="0 0 900 540"):
        """The body with @names of the brief's colours, as a file."""
        colors = self.brief()["colors"]
        for name in sorted(colors, key=len, reverse=True):
            body = body.replace("@" + name, colors[name])
        art = self.root / "d.svg"
        art.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%s">%s</svg>' % (box, body), encoding="utf-8")
        return art

    def cups(self):
        """Two mugs side by side: a drawing with nothing wrong in it."""
        mug = ('<g transform="translate(%d 60)"><path d="M20 40 H300 V340 Q300 420 220 420 H100 Q20 420 20 340 Z" fill="@%s" stroke="@line" stroke-width="12"/>'
               '<path d="M300 110 h40 a60 60 0 0 1 0 150 h-40" fill="none" stroke="@line" stroke-width="12"/>'
               '<rect x="20" y="40" width="280" height="70" fill="@paper" stroke="@line" stroke-width="12"/></g>')
        return self.svg(mug % (40, "main") + mug % (470, "mainDark"))


class Drawing(Case):
    # -- the brief ------------------------------------------------------

    def test_brief_names_the_creators_colours_and_the_room(self):
        res = self.brief()
        self.assertTrue(res["needed"])
        self.assertEqual(res["viewBox"], "0 0 900 540")
        self.assertEqual((res["colors"]["line"], res["colors"]["paper"], res["colors"]["main"], res["colors"]["touch"]), ("#2C101B", "#FFFFFF", "#F4AE6B", "#D7263D"))
        self.assertEqual((res["ground"], res["line"], res["corners"]), ("#D7263D", 12, "straight"))
        self.assertEqual(self.brief(post(radius=60))["corners"], "round")
        self.assertEqual(self.brief(post(outline=0))["line"], 0)

    def test_a_dark_look_keeps_a_dark_line_and_a_light_paper(self):
        spec = post()
        spec["style"]["identity"]["tokens"]["roles"].update(bg="#101820", surface="#1B2530", ink="#F6F1E7")
        colors = self.brief(spec)["colors"]
        self.assertEqual((colors["line"], colors["paper"]), ("#101820", "#F6F1E7"))

    def test_beside_a_person_the_drawing_is_a_square(self):
        self.assertEqual(self.brief(post("id-band", "person"))["viewBox"], "0 0 600 600")
        self.assertEqual(self.brief(post("id-band", "object"))["viewBox"], "0 0 900 540")

    def test_a_post_with_its_own_picture_or_another_look_needs_none(self):
        spec = post(media={"slot": "photo", "assetId": "shot-1"})
        spec["assets"].append({"id": "shot-1", "kind": "image", "ref": "asset:shot", "aiGenerated": False})
        self.assertFalse(self.brief(spec)["needed"])
        spec = post()
        spec["style"] = {"presetId": "creator@1.0"}
        self.assertFalse(self.brief(spec)["needed"])

    def test_the_brief_tells_what_the_last_posts_drew(self):
        self.write(post())
        self.assertEqual(self.call("put", "--spec", self.file, "--file", self.cups(), "--alt", "كوبايتين قهوة")[0], 0)
        first = self.file
        self.file = first.parent.parent / "post-20260101-0003" / "spec.json"
        self.assertEqual(self.brief(dict(post(), id="post-20260101-0003"))["drawn"], ["كوبايتين قهوة"])

    # -- put ------------------------------------------------------------

    def test_a_good_drawing_lands_on_the_cover_cropped_to_what_is_drawn(self):
        spec = self.write(post())
        art = self.cups()
        code, res, err = self.call("put", "--spec", self.file, "--file", art, "--alt", "كوبايتين قهوة")
        self.assertEqual((code, err), (0, ""), res)
        after = json.loads(self.file.read_bytes())
        self.assertEqual(schema.validate_named("spec", after), [])
        self.assertEqual(after["rev"], spec["rev"] + 1)
        media = after["slides"][0]["media"]
        asset = next(a for a in after["assets"] if a["id"] == media["assetId"])
        self.assertEqual((media["slot"], asset["kind"], asset["tool"], asset["aiGenerated"], asset["alt"]), ("photo", "svg", "drawing", True, "كوبايتين قهوة"))
        made = base64.b64decode(asset["ref"].split(",")[1]).decode()
        x, y, w, h = map(float, made.split('viewBox="')[1].split('"')[0].split())
        self.assertAlmostEqual(x, 52, delta=4)     # 40 + 20, less half of the line and a hair
        self.assertAlmostEqual(y, 92, delta=4)
        self.assertGreater(w / h, 1.7)
        self.assertEqual((asset["width"], asset["height"]), (round(w * 2), round(h * 2)))
        check = after["ext"]["assetChecks"][asset["id"]]
        self.assertTrue(check["textChecked"])
        self.assertEqual(check["bytesHash"], approval.image_hash(asset))

    def test_a_new_drawing_replaces_the_old_one_and_drop_takes_it_off(self):
        self.write(post())
        self.call("put", "--spec", self.file, "--file", self.cups(), "--alt", "واحد")
        art = self.root / "second.svg"
        art.write_text(self.cups().read_text(encoding="utf-8").replace("translate(40 60)", "translate(30 60)"), encoding="utf-8")
        self.write(post())
        self.call("put", "--spec", self.file, "--file", self.cups(), "--alt", "واحد")
        self.assertEqual(self.call("put", "--spec", self.file, "--file", art, "--alt", "اتنين")[0], 0)
        after = json.loads(self.file.read_bytes())
        self.assertEqual([a["alt"] for a in after["assets"] if a.get("tool") == "drawing"], ["اتنين"])
        self.assertEqual(len(after["ext"]["assetChecks"]), 1)
        self.assertEqual(self.call("drop", "--spec", self.file)[0], 0)
        after = json.loads(self.file.read_bytes())
        self.assertNotIn("media", after["slides"][0])
        self.assertFalse([a for a in after["assets"] if a.get("tool") == "drawing"])
        self.assertFalse((after.get("ext") or {}).get("assetChecks"))

    def test_a_free_line_needs_no_outline_when_it_reads_on_the_ground(self):
        pot = ('<path d="M100 200 H500 V500 H100 Z" fill="@main" stroke="@line" stroke-width="12"/><rect x="60" y="170" width="480" height="50" fill="@paper" stroke="@line" stroke-width="12"/>'
               '<path d="M500 260 h120 v140 h-120" fill="none" stroke="@line" stroke-width="12"/>')
        steam = '<path d="M250 140 q30 -40 0 -70" fill="none" stroke="@%s" stroke-width="14"/><path d="M350 140 q30 -40 0 -70" fill="none" stroke="@%s" stroke-width="14"/>'
        code, res, _ = self.call("put", "--spec", self.file, "--file", self.svg(pot + steam % ("paper", "paper")), "--alt", "حلة بتغلي")
        self.assertEqual((code, res.get("problems")), (0, None))
        code, res, _ = self.call("put", "--spec", self.file, "--file", self.svg(pot + steam % ("second", "second")), "--alt", "حلة بتغلي")     # dark red on red
        self.assertEqual(code, 1)
        self.assertRegex(res["problems"][0], r"^outer shape 4, 5 .*stroke #2C101B, stroke-width 12")

    # -- a drawing on an inner slide ------------------------------------

    def test_a_slide_made_by_hand_gets_its_own_room_on_the_page(self):
        self.write(post())
        code, res, err = self.call("brief", "--spec", self.file, "--slide", "s04")
        self.assertEqual(code, 0, err)
        self.assertEqual((res["needed"], res["place"], res["ground"]), (True, "slide", "#FDF7F8"))      # it stands on the page, so the accent may be big
        self.assertEqual(res["use"], '<div class="f-scene" data-picture="draw-s04" data-fit="contain"></div>')
        self.assertEqual(res["colors"], self.brief()["colors"])
        self.assertEqual(res["title"], post()["slides"][3]["title"])
        self.assertNotIn("drawn", res)

    def test_a_creators_own_cover_does_not_stop_a_drawing_inside(self):
        self.write(post(media={"slot": "photo", "assetId": "shot-1"}))
        self.assertTrue(self.call("brief", "--spec", self.file, "--slide", "s04")[1]["needed"])
        spec = post()
        del spec["style"]["identity"]
        self.write(spec)
        self.assertFalse(self.call("brief", "--spec", self.file, "--slide", "s04")[1]["needed"])

    def test_the_drawings_of_the_cover_and_a_slide_live_side_by_side(self):
        art = self.cups()
        self.assertEqual(self.call("put", "--spec", self.file, "--file", art, "--alt", "كوبايتين")[0], 0)
        code, res, err = self.call("put", "--spec", self.file, "--slide", "s04", "--file", art, "--alt", "كوبايتين جنب بعض")
        self.assertEqual((code, res.get("asset")), (0, "draw-s04"), err)
        self.assertEqual(self.call("put", "--spec", self.file, "--slide", "s04", "--file", art, "--alt", "كوباية فاضية وكوباية مليانة")[0], 0)
        spec = json.loads(self.file.read_text(encoding="utf-8"))
        drawn = {a["id"]: a["alt"] for a in spec["assets"] if a.get("tool") == "drawing"}
        cover = spec["slides"][0]["media"]["assetId"]
        self.assertEqual(drawn, {cover: "كوبايتين", "draw-s04": "كوباية فاضية وكوباية مليانة"})
        self.assertEqual(set(spec["ext"]["assetChecks"]) & set(drawn), set(drawn))
        self.assertEqual(schema.validate_named("spec", spec), [])
        self.assertEqual(self.call("brief", "--spec", self.file, "--slide", "s04")[1]["cover"], "كوبايتين")
        self.assertTrue(self.call("drop", "--spec", self.file, "--slide", "s04")[1]["dropped"])
        spec = json.loads(self.file.read_text(encoding="utf-8"))
        self.assertEqual([a["id"] for a in spec["assets"] if a.get("tool") == "drawing"], [cover])
        self.assertNotIn("draw-s04", spec["ext"]["assetChecks"])

    def slide(self, sid="s04"):
        return next(s for s in json.loads(self.file.read_text(encoding="utf-8"))["slides"] if s["id"] == sid)

    def test_the_first_drawing_of_a_slide_brings_its_page_in_the_look(self):
        art = self.cups()
        code, res, err = self.call("put", "--spec", self.file, "--slide", "s04", "--file", art, "--alt", "كوبايتين")
        self.assertEqual((code, [Path(f).name for f in res["page"]]), (0, ["s04.html", "s04.css"]), err)
        slide, folder = self.slide(), self.file.parent / "free"
        self.assertIn('data-picture="draw-s04"', slide["free"]["html"])
        self.assertIn('data-field="title"', slide["free"]["html"])
        self.assertIn("--cs-id-title", slide["free"]["css"], "the type of the look, not a size of its own")
        self.assertNotIn("from", slide["free"], "a page made by hand: the look never replaces it")
        flat = lambda v: "".join(v.split())
        self.assertEqual(flat((folder / "s04.html").read_text(encoding="utf-8")), flat(slide["free"]["html"]))
        self.assertEqual(flat((folder / "s04.css").read_text(encoding="utf-8")), flat(slide["free"]["css"]))
        (folder / "s04.html").write_text("<div>mine</div>", encoding="utf-8")
        self.assertNotIn("page", self.call("put", "--spec", self.file, "--slide", "s04", "--file", art, "--alt", "كوبايتين تاني")[1])
        self.assertEqual((folder / "s04.html").read_text(encoding="utf-8"), "<div>mine</div>", "a page somebody changed stays")
        self.assertEqual(self.slide()["free"], slide["free"])

    def test_the_page_of_a_drawing_holds_every_word_of_its_slide(self):
        from _cs import identity
        kinds = {
            "step": {"type": "step", "title": "عنوان", "body": "كلام", "ord": 2, "bridge": "وبعدين؟"},
            "rows": {"type": "point", "title": "عنوان", "bullets": ["واحد", "اتنين", "تلاتة"]},
            "items": {"type": "grid", "title": "عنوان", "items": [{"title": "أ", "text": "ب"}, {"title": "ج", "value": "٣٠"}]},
            "sides": {"type": "compare", "title": "عنوان", "sides": [{"label": "قبل", "text": "كده"}, {"label": "بعد", "text": "كده"}]},
            "lines": {"type": "step", "title": "عنوان", "demo": {"lines": [{"who": "me", "text": "سؤال"}, {"who": "them", "text": "رد"}]}},
            "number": {"type": "stat", "title": "عنوان", "number": {"value": "30", "unit": "ثانية"}, "body": "كلام"},
        }
        spec = post()
        for name, words in kinds.items():
            with self.subTest(name):
                slide = dict(words, id="s04")
                made = tool.page(spec, slide)
                self.assertEqual(set(made["fields"]), identity.shown(slide))
                self.assertEqual(len(made["fields"]), len(set(made["fields"])))
                self.assertEqual(made["html"].count("draw-s04"), 1)

    def test_taking_a_slides_drawing_off_takes_its_page_off(self):
        art = self.cups()
        self.assertEqual(self.call("put", "--spec", self.file, "--slide", "s04", "--file", art, "--alt", "كوبايتين")[0], 0)
        self.assertTrue(self.call("drop", "--spec", self.file, "--slide", "s04")[1]["dropped"])
        self.assertNotIn("free", self.slide(), "no page that shows a picture nobody has")
        self.assertFalse(list((self.file.parent / "free").glob("s04.*")), "and the next drawing brings a new page")

    def test_only_an_inner_slide_of_the_post_takes_one(self):
        self.write(post())
        for wrong in ("s01", "s99"):
            code, res, err = self.call("brief", "--spec", self.file, "--slide", wrong)
            self.assertEqual((code, res["error"]), (64, "E_USAGE"))
            self.assertIn(wrong, err)

    def refused(self, art, *words):
        before = self.write(post())
        code, res, _ = self.call("put", "--spec", self.file, "--file", art, "--alt", "x")
        self.assertEqual((code, res["ok"]), (1, False), res)
        self.assertEqual(json.loads(self.file.read_bytes()), before)
        for word in words:
            self.assertIn(word, " | ".join(res["problems"]))

    def test_what_is_refused_and_why(self):
        good = self.cups().read_text(encoding="utf-8")

        def with_(extra="", old="", new=""):
            art = self.root / "bad.svg"
            art.write_text((good.replace(old, new) if old else good).replace("</svg>", extra + "</svg>"), encoding="utf-8")
            return art

        line = self.brief()["colors"]["line"]
        self.refused(with_('<rect x="1" y="1" width="50" height="50" fill="#00FF00"/>'), "#00FF00")
        self.refused(with_('<rect x="1" y="1" width="50" height="50" fill="red"/>'), "red")
        self.refused(with_('<rect x="1" y="1" width="50" height="50"/>'), "no fill")
        self.refused(with_('<text x="1" y="50">قهوة</text>'), "text")
        self.refused(with_('<g opacity="0.5"></g>'), "opacity")
        self.refused(with_('<rect style="fill:#fff" x="1" y="1" width="50" height="50" fill="none"/>'), "style")
        self.refused(with_('<path d="M1 1 L300 300" fill="none" stroke="%s" stroke-width="2"/>' % line), "thin")
        self.refused(with_('<rect x="0" y="0" width="890" height="530" fill="#D7263D" stroke="%s" stroke-width="12"/>' % line), "ground")
        self.refused(with_('<circle cx="880" cy="20" r="60" fill="#F4AE6B"/>'), "has no outline")
        self.refused(with_("".join('<circle cx="%d" cy="300" r="4" fill="%s"/>' % (100 + 40 * i, line) for i in range(6))), "too small")
        self.refused(with_('<image href="data:image/png;base64,AA"/>'))

    def test_a_tall_drawing_has_no_room_under_the_headline(self):
        tall = "".join('<rect x="300" y="%d" width="200" height="90" fill="@main" stroke="@line" stroke-width="12"/>' % (10 + 105 * i) for i in range(5))
        self.refused(self.svg(tall), "wide")

    def test_curves_arcs_and_turned_shapes_are_measured(self):
        shape = tool.points("M10 10 a40 40 0 1 1 0.1 0z")
        self.assertAlmostEqual(min(y for _, y in shape), -70, delta=1)
        self.assertAlmostEqual(max(x for x, _ in tool.points("M0 0C0 100 100 100 100 0")), 100, delta=0.1)
        self.assertAlmostEqual(max(y for _, y in tool.points("M0 0C0 100 100 100 100 0")), 75, delta=1)
        self.assertEqual(tool.points("M0,0h10v10H0z")[2], (10, 10))
        self.assertEqual(tool.points("M0 0a5 5 0 0110 10")[-1], (10, 10))     # both flags run into the next number
        turned = tool.matrix("translate(100 0) rotate(90)")
        x, y = tool.at(turned, 10, 0)
        self.assertAlmostEqual(x, 100)
        self.assertAlmostEqual(y, 10)


def part(marker, body):
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(body) + 2) + body


def jpeg(w=1200, h=800, turned=1, fill=2000):
    """A photo as a phone saves it: its file says where and with what it was taken, and which side is up."""
    exif = b"Exif\0\0MM\0*\0\0\0\x08\0\x02" + struct.pack(">HHIHH", 0x0112, 3, 1, turned, 0) + struct.pack(">HHII", 0x8825, 4, 1, 26) + b"\0\0\0\0GPS 30.04N 31.23E"
    return (b"\xff\xd8" + part(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0") + part(0xE1, exif) + part(0xE2, b"ICC_PROFILE\0\1\1colours") + part(0xED, b"Photoshop 3.0\0a name") + part(0xFE, b"a remark")
            + part(0xC0, struct.pack(">BHHB", 8, h, w, 3) + b"\1\x22\0\2\x11\1\3\x11\1") + part(0xDA, b"\3\1\0\2\x11\3\x11\0\x3f\0") + b"\x55" * fill + b"\xff\xd9")


def png(w=900, h=600, kind=0):
    chunk = lambda kind, body: struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, kind, 0, 0, 0)) + chunk(b"tEXt", b"Author\0a name") + chunk(b"eXIf", b"MM GPS")
            + chunk(b"IDAT", zlib.compress(bytes(w * (4 if kind else 1) + 1) * h)) + chunk(b"IEND", b""))


class Photo(Case):
    """The creator's own photo on a cover or a slide. A browser makes it smaller; here one that only answers, or none."""

    def setUp(self):
        super().setUp()
        self.asked, self.browser = [], lambda how: {"ref": "data:image/webp;base64,UklGRg==", "mime": "image/webp", "width": 1600, "height": 1000, "bytes": 4, "cut": False}
        old, tool.shrink = tool.shrink, lambda file, how: (self.asked.append(how), self.browser and self.browser(how))[1]
        self.addCleanup(setattr, tool, "shrink", old)

    def picture(self, data=None, name="shop.jpg"):
        file = self.root / name
        file.write_bytes(data or jpeg())
        return file

    def photo(self, *args, data=None, name="shop.jpg", alt="ورشة وفيها ترابيزة"):
        return self.call("photo", "--spec", self.file, "--file", self.picture(data, name), "--alt", alt, *args)

    def tall(self, how):
        return {"ref": "data:image/webp;base64,UklGRg==", "mime": "image/webp", "width": 1200, "height": 1600, "bytes": 4, "cut": False}

    def now(self, sid="s01"):
        spec = json.loads(self.file.read_text(encoding="utf-8"))
        return spec, next(s for s in spec["slides"] if s["id"] == sid)

    def test_without_a_file_it_lists_the_places(self):
        self.write(post())
        code, res, err = self.call("photo", "--spec", self.file)
        self.assertEqual(code, 0, err)
        places = {p["slide"]: p for p in res["places"]}
        self.assertEqual(places["s01"]["shape"], "wide")
        self.assertIn("بتموّت", places["s01"]["title"])
        self.assertEqual({p["shape"] for k, p in places.items() if k != "s01"}, {"any"})
        self.assertTrue({"s03", "s05", "s06", "s07"} <= set(places), places)
        self.assertEqual([r["slide"] for r in res["rest"]], ["s08"])
        self.assertIn("closing", res["rest"][0]["why"])
        # Beside a person it is the small thing in a square; points keep their page.
        spec = self.write(post(kind="person"))
        spec["slides"][3].update(body="", items=[{"title": "أ"}, {"title": "ب"}])
        spec["slides"][4]["title"] = "عنوان طويل جدًا " * 5
        res = (self.write(spec), self.call("photo", "--spec", self.file))[1][1]
        self.assertEqual(res["places"][0]["shape"], "square")
        why = {r["slide"]: r["why"] for r in res["rest"]}
        self.assertIn("points", why["s04"])
        self.assertIn("title", why["s05"])

    def test_a_photo_on_the_cover_takes_the_place_of_the_drawing(self):
        spec = self.write(post())
        self.call("put", "--spec", self.file, "--file", self.cups(), "--alt", "كوبايتين")
        spec, cover = self.now()
        self.assertIn("draw-", cover["media"]["assetId"])
        cover.setdefault("visual", {})["place"] = {"media": {"y": 48}, "headline": {"y": 10}}
        self.write(spec)
        code, res, err = self.photo()
        self.assertEqual(code, 0, err)
        spec, cover = self.now()
        (asset,) = spec["assets"]
        self.assertRegex(asset["id"], "^photo-[0-9a-f]{16}$")
        self.assertEqual((res["slide"], res["asset"], cover["media"]["assetId"]), ("s01", asset["id"], asset["id"]))
        self.assertEqual((asset["tool"], asset["aiGenerated"], asset["mirror"], asset["alt"], asset["width"]), ("photo", False, "never", "ورشة وفيها ترابيزة", 1600))
        self.assertEqual(cover["visual"]["place"], {"headline": {"y": 10}})
        self.assertNotIn("assetChecks", spec.get("ext") or {})
        self.assertEqual(self.asked, [{"crop": None, "room": [1.25, 2.2, 1.6]}])
        # The post has a picture now: no drawing. Taken off, the drawing is back where it stood, and may be drawn again.
        self.assertFalse(self.call("brief", "--spec", self.file)[1]["needed"])
        self.assertTrue(self.call("drop", "--spec", self.file)[1]["dropped"])
        spec, cover = self.now()
        self.assertEqual([a["id"] for a in spec["assets"]], [cover["media"]["assetId"]])
        self.assertEqual((spec["assets"][0]["tool"], cover["visual"]["place"]), ("drawing", {"media": {"y": 48}, "headline": {"y": 10}}))
        self.assertTrue(self.call("brief", "--spec", self.file)[1]["needed"])

    def test_the_part_that_is_shown(self):
        for variant, kind, room in (("id-stage", None, [1.25, 2.2, 1.6]), ("id-frame", None, None), ("id-stage", "person", [0.75, 1.35, 1]), ("id-band", "person", [0.75, 1.35, 1])):
            self.write(post(variant, kind))
            self.photo()
            self.assertEqual(self.asked.pop()["room"], room, (variant, kind))
        self.photo("--crop", "10,0,80,50")
        self.assertEqual(self.asked.pop()["crop"], [0.1, 0, 0.8, 0.5])
        for wrong in ("10,0,95,50", "0,0,0,50", "a,b,c,d", "1,2,3"):
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit, msg=wrong):
                self.photo("--crop", wrong)
        self.assertEqual(self.asked, [])

    def test_a_picture_of_the_creator_on_the_cover(self):
        """Cut out, they leave room beside them; with its ground their picture fills the frame, and another one would hide their face."""
        for variant, data, takes in (("id-frame", png(kind=6), True), ("id-frame", png(), False), ("id-frame", jpeg(), False), ("id-band", jpeg(), True)):
            spec = post(variant, "person")
            spec["assets"] = [{"id": "im-1", "kind": "image", "aiGenerated": False, "ref": "data:image/x;base64," + base64.b64encode(data).decode()}]
            self.write(spec)
            res = self.call("photo", "--spec", self.file)[1]
            self.assertEqual(("s01" in {p["slide"] for p in res["places"]}, self.photo()[0]), (takes, 0 if takes else 1), (variant, data[:4], res))

    def test_a_photo_inside_brings_its_page_in_the_look(self):
        for browser, page in ((self.browser, "photo-a"), (self.tall, "photo-b")):
            art, spec = self.cups(), post()
            spec["slides"][2].update(body="كبّر الخط واقطع الجملة.", visual={"signature": True, "place": {"title": {"y": 9}}})
            self.write(spec)
            self.call("put", "--spec", self.file, "--slide", "s03", "--file", art, "--alt", "كوبايتين")
            files = [self.file.parent / "free" / ("s03" + kind) for kind in (".html", ".css")]
            self.assertTrue(files[0].is_file())
            self.browser = browser
            code, res, err = self.photo("--slide", "s03")
            self.assertEqual((code, res.get("page")), (0, page), (res, err))
            spec, slide = self.now("s03")
            self.assertEqual([a["id"] for a in spec["assets"]], [res["asset"]])
            self.assertIn('data-picture="%s"' % res["asset"], slide["free"]["html"])
            self.assertTrue(slide["free"]["from"].startswith(page))
            self.assertFalse({"signature", "place"} & set(slide.get("visual") or {}), slide)
            self.assertFalse(any(f.exists() for f in files))
            self.assertEqual(self.asked.pop()["room"], None)
            self.assertFalse(self.call("brief", "--spec", self.file, "--slide", "s03")[1]["needed"])
            again = tool.identity.compile_post(spec, spec["style"]["identity"])[0]
            self.assertTrue(next(s for s in again["slides"] if s["id"] == "s03")["free"]["from"].startswith(page), "the whole post laid again, after other words, shows it the same way")
            # Taken off after its words changed, the slide gets a page of the look without a picture.
            slide["body"] = "كبّر الخط."
            self.write(spec)
            self.assertTrue(self.call("drop", "--spec", self.file, "--slide", "s03")[1]["dropped"])
            spec, slide = self.now("s03")
            self.assertEqual((spec["assets"], slide.get("media")), ([], None))
            self.assertNotIn("data-picture", slide["free"]["html"])

    def test_a_photo_taken_off_brings_back_what_stood_there(self):
        """A photo is often only tried. It took the place of a drawing or of a page somebody designed, and taken off it left a plain page of the look."""
        art, spec, free = self.cups(), post(), self.file.parent / "free"
        spec["slides"][3]["free"] = {"html": '<div class="f-mine"><h2 data-field="title"></h2><p data-field="body"></p></div>', "css": ".f-mine{display:grid;gap:40px}"}
        self.write(spec)
        places = ((), ("--slide", "s03"), ("--slide", "s04"))
        for where in places[:2]:
            self.assertEqual(self.call("put", "--spec", self.file, "--file", art, "--alt", "كوبايتين", *where)[0], 0)
        (free / "s04.html").write_text(spec["slides"][3]["free"]["html"], encoding="utf-8")
        (free / "s04.css").write_text(spec["slides"][3]["free"]["css"], encoding="utf-8")

        def state():
            spec = self.now()[0]
            return spec["slides"], sorted(spec["assets"], key=lambda a: a["id"]), sorted(spec["ext"]["assetChecks"]), {f.name: f.read_bytes() for f in free.iterdir()}

        def tried(*between):
            for where in places:
                self.assertEqual(self.photo(*where)[0], 0)
                self.browser, old = lambda how: dict(old(how), ref="data:image/webp;base64,UklGRgA="), self.browser
                self.assertEqual(self.photo(*where)[0], 0, "a second photo is no design to come back to")
                self.browser = old
            for change in between:
                spec = self.now()[0]
                change(spec)
                self.write(spec)
            return [self.call("drop", "--spec", self.file, *where)[1] for where in places]

        before = state()
        self.assertEqual([r["dropped"] for r in tried()], [True] * 3)
        self.assertEqual(state(), before)
        # Other words, or another look: what was made for the old ones does not come back by itself.
        told = tried(lambda spec: spec["slides"][3].update(title="تعريف بنفسك"), lambda spec: spec["slides"][0].update(sub="قبل السحب"))
        spec, slide = self.now("s04")
        self.assertEqual([("note" in r) for r in told], [True, False, True])
        self.assertIn("title", slide["free"]["html"])
        self.assertNotIn("f-mine", slide["free"]["html"])
        self.assertNotIn("media", spec["slides"][0])
        self.assertEqual(sorted(f.name for f in free.iterdir()), ["s03.css", "s03.html"])
        tried(lambda spec: spec["style"].update(overrides={"roles.accent": "#123456"}))
        self.assertNotIn("draw-", json.dumps(self.now()[0]["slides"]))
        self.assertFalse(list(free.iterdir()))

    def test_a_slide_whose_words_leave_no_room_stays_as_it_is(self):
        spec = post()
        spec["slides"][3].update(body="", items=[{"title": "أ"}, {"title": "ب"}])
        self.write(spec)
        before = self.file.read_bytes()
        for sid in ("s04", "s08"):
            code, res, _ = self.photo("--slide", sid)
            self.assertEqual(code, 1, res)
            self.assertIn(sid, res["problems"][0])
        self.assertEqual(self.photo("--slide", "s11")[0], 64)
        self.assertEqual((self.file.read_bytes(), self.asked), (before, []))

    def test_one_photo_on_two_slides_stays_until_it_leaves_both(self):
        self.write(post())
        for more in ((), ("--slide", "s03")):
            self.assertEqual(self.photo(*more)[0], 0)
        self.assertEqual(len(self.now()[0]["assets"]), 1)
        self.call("drop", "--spec", self.file)
        self.assertEqual(len(self.now()[0]["assets"]), 1)
        self.call("drop", "--spec", self.file, "--slide", "s03")
        self.assertEqual(self.now()[0]["assets"], [])

    def test_without_a_browser_a_small_upright_photo_goes_in_and_tells_nothing(self):
        import base64

        self.browser = None
        for name, data in (("a.jpg", jpeg()), ("a.png", png())):
            self.write(post())
            code, res, err = self.photo(name=name, data=data)
            self.assertEqual(code, 0, (res, err))
            kept = base64.b64decode(self.now()[0]["assets"][0]["ref"].partition(",")[2])
            for word in (b"GPS", b"a name", b"a remark"):
                self.assertIn(word, data + b"a remark")
                self.assertNotIn(word, kept, name)
            self.assertEqual(kept[-2:], data[-2:])
            self.assertEqual(tool.publish.jpeg_info(kept) and b"ICC_PROFILE" in kept, name == "a.jpg" or None)
        self.write(post())
        before = self.file.read_bytes()
        for name, data, more, word in (("a.jpg", jpeg(turned=6), (), "side"), ("a.jpg", jpeg(fill=700_000), (), "KB"), ("a.jpg", jpeg(800, 1200), (), "1.6"),
                                       ("a.jpg", jpeg(), ("--crop", "0,0,50,50"), "cut"), ("a.heic", b"ftypheic", (), "heic"), ("a.jpg", b"\xff\xd8 broken", (), "picture")):
            code, res, _ = self.photo(*more, name=name, data=data)
            self.assertEqual((code, len(res["problems"])), (1, 1), (name, res))
            self.assertIn(word, res["problems"][0])
            self.assertIn("1600 px", res["problems"][0])
        self.assertEqual(self.file.read_bytes(), before)
        self.assertEqual(self.photo("--slide", "s03", data=jpeg(800, 1200))[0], 0)      # inside there is room for every shape

    def test_a_photo_brings_nothing_but_its_picture(self):
        """What tells of the creator can stand anywhere in the file: between two scans, in a small copy, or after the end, where a phone keeps a second
        picture with a place of its own, a short film, or what was cut off a screenshot."""
        gps, tiff = b"http://ns.adobe.com/xap/1.0/\0 GPS", lambda turned: b"II*\0\x08\0\0\0\1\0" + struct.pack("<HHIHHI", 0x0112, 3, 1, turned, 0, 0)
        riff = lambda *parts: b"RIFF" + struct.pack("<I", 4 + sum(len(p) for p in parts)) + b"WEBP" + b"".join(parts)
        chunk = lambda kind, body: kind + struct.pack("<I", len(body)) + body + b"\0" * (len(body) % 2)
        still, look = chunk(b"VP8 ", b"\1\2\3\4"), b"\x10" + bytes(9)
        scans = part(0xDA, b"\3\1\0\2\x11\3\x11\0\x3f\0") + b"\x55\xff\0\xff\xd0\x55" * 9 + part(0xC4, b"\xff\xd9 tables") + part(0xDA, b"\1\1\0\1\5\0") + b"\x33" * 9 + b"\xff\xd9"
        adobe = b"Adobe\0d" + bytes(4) + b"\1"
        head = b"\xff\xd8" + part(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0") + part(0xEE, adobe) + part(0xC0, struct.pack(">BHHB", 8, 800, 1200, 1) + b"\1\x22\0")
        plain, between = head + scans, scans.replace(part(0xC4, b"\xff\xd9 tables"), part(0xE1, gps) + part(0xC4, b"\xff\xd9 tables"))
        told = {"between two scans": head + between, "after padding": head[:2] + b"\xff" + part(0xE1, gps) + head[2:] + scans, "in a small copy": head[:2] + part(0xE0, b"JFXX\0\x10" + gps) + head[2:] + scans,
                "in the small copy it always had": head.replace(part(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0"), part(0xE0, b"JFIF\0\1\1\0\0\1\0\1\1\1GPS")) + scans,
                "after the end": plain + jpeg() + b"ftypmp42 GPS", "credentials": head + part(0xEB, b"JP GPS") + scans, "of a program": head.replace(part(0xEE, adobe), part(0xEE, adobe + b"GPS")) + scans,
                "under a name that is kept elsewhere": head + part(0xED, b"Adobe_CM GPS") + part(0xE5, b"ICC_PROFILE\0GPS") + scans}
        self.assertEqual(tool.bare(plain, "image/jpeg"), plain)
        for where, data in told.items():
            self.assertIn(b"GPS", data)
            self.assertEqual(tool.bare(data, "image/jpeg"), plain, where)
        for cut in (b"", b"\xff\xdb", b"\xff\xdb\0"):
            self.assertEqual(tool.bare(plain[:-2] + cut, "image/jpeg"), plain[:-2], "a file that was cut short is still a picture")
        self.assertEqual(tool.bare(riff(chunk(b"VP8X", b"\x1c" + bytes(9)), still, chunk(b"EXIF", tiff(1) + b"GPS"), chunk(b"XMP ", gps)) + b"GPS", "image/webp"), riff(chunk(b"VP8X", look), still))
        got = tool.bare(png().replace(b"tEXt", b"caBX") + b"GPS", "image/png")
        self.assertEqual((b"a name" in got, b"GPS" in got, got[:8], got[-8:-4]), (False, False, b"\x89PNG\r\n\x1a\n", b"IEND"))
        for data, mime in ((head + part(0xE1, b"Exif\0\0" + tiff(6)) + scans, "image/jpeg"), (riff(chunk(b"VP8X", bytes(10)), still, chunk(b"EXIF", tiff(8))), "image/webp"),
                           (png().replace(b"MM GPS", tiff(6)).replace(struct.pack(">I", 6) + b"eXIf", struct.pack(">I", len(tiff(6))) + b"eXIf"), "image/png")):
            self.assertIsNone(tool.bare(data, mime), "one that lies on its side: " + mime)

    def test_a_ready_look_shows_it_big_over_short_words(self):
        spec = post()
        spec["style"] = {"presetId": "creator@1.0"}
        spec["slides"][2].update(type="step")
        self.write(spec)
        spec["slides"][3].update(body="", items=[{"title": "أ"}, {"title": "ب"}])
        spec["slides"][4]["type"] = "setup"
        self.write(spec)
        res = self.call("photo", "--spec", self.file)[1]
        self.assertEqual({p["slide"]: p["shape"] for p in res["places"]}, dict.fromkeys(("s01", "s02", "s03", "s06", "s07"), "wide"))
        self.assertEqual(self.photo("--slide", "s03")[0], 0)
        self.assertEqual(self.photo()[0], 0)
        self.assertEqual([how["room"] for how in self.asked], [None, None])
        slide = self.now("s03")[1]
        self.assertEqual((slide["variant"], "free" in slide), ("media", False))
        self.call("drop", "--spec", self.file, "--slide", "s03")
        self.assertFalse({"variant", "media"} & set(self.now("s03")[1]))
        self.assertEqual(self.photo("--slide", "s04")[0], 1)
        self.photo("--slide", "s06")
        self.assertEqual(self.now("s06")[1]["variant"], "base")
        # The cover of one look has only a small window for it: there it stands across. With the creator on that cover there is no room.
        spec["style"]["presetId"] = "presence@1.0"
        self.write(spec)
        self.photo()
        self.assertEqual(self.now()[1]["variant"], "split")
        self.call("drop", "--spec", self.file)
        self.assertNotIn("variant", self.now()[1])
        spec["cover"]["presenter"] = {"assetId": "im-1"}
        self.write(spec)
        code, res, _ = self.photo()
        self.assertEqual((code, "fills the cover" in res["problems"][0]), (1, True), res)

    def test_a_small_one_is_said_and_a_made_one_asks_for_the_label(self):
        self.write(post())
        self.assertNotIn("note", self.photo()[1])
        self.browser = lambda how: {"ref": "data:image/webp;base64,UklGRg==", "mime": "image/webp", "width": 480, "height": 300, "bytes": 4, "cut": True}
        res = self.photo("--ai")[1]
        self.assertIn("480", res["note"])
        self.assertTrue(res["cut"])
        spec, cover = self.now()
        self.assertTrue(spec["assets"][0]["aiGenerated"] and cover["media"]["ai"])
        self.assertTrue(spec["ext"]["assetChecks"][res["asset"]]["textChecked"])
        self.assertTrue(tool.publish.needs_ai_label(spec))


class Label(unittest.TestCase):
    def test_a_flat_drawing_asks_for_no_ai_label_and_a_made_photo_does(self):
        from _cs import publish

        spec = post()
        spec["assets"] = [{"id": "draw-1", "kind": "svg", "ref": "data:image/svg+xml;base64,AA", "aiGenerated": True, "tool": "drawing"}]
        self.assertFalse(publish.needs_ai_label(spec))
        spec["assets"].append({"id": "plate-s02", "kind": "image", "ref": "asset:x", "aiGenerated": True, "tool": "image tool"})
        self.assertTrue(publish.needs_ai_label(copy.deepcopy(spec)))


if __name__ == "__main__":
    unittest.main()
