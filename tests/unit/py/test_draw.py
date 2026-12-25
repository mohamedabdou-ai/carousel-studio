"""A drawing for the cover: what Claude is told to draw with, what is refused, and what lands on the post.

Run: python -m unittest discover -s tests/unit/py -p "test_draw.py"
"""

import base64
import contextlib
import copy
import io
import json
import tempfile
import unittest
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


class Drawing(unittest.TestCase):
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
        self.refused(with_('<circle cx="880" cy="20" r="60" fill="#F4AE6B"/>'), "no outline")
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
