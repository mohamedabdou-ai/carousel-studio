"""The identity tool, from local pictures to an approved look and a portable post."""

import contextlib
import io
import copy
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

import b7_support as support

ROOT = Path(__file__).resolve().parents[3]
SK = ROOT / "plugins/carousel-studio/skills/carousel-design"
SCRIPT = SK / "scripts/identity.py"
# A few tests measure a real page. The CI's Python job has no browser library, so its browser job runs this file too, with
# CS_REQUIRE_BROWSER=1: there a missing library is a failure and never a silent skip.
NEEDS_BROWSER = unittest.skipUnless(
    (ROOT / "node_modules/playwright-core").is_dir() or os.environ.get("CS_REQUIRE_BROWSER"),
    "needs playwright-core (npm ci) and a browser; the CI's browser job runs it",
)


def setUpModule():
    global I, canon, schema, art, studio_page, tool  # noqa: E741
    support.prepare("carousel-design")
    from _cs import identity as I, identity_art as art, canon, schema, studio_page

    tool = support.load_module(SCRIPT, "identity_tool")


def tearDownModule():
    support.cleanup()


def read(p):
    return json.loads(p.read_bytes())


def put(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf8")


def png(clear=False):
    def chunk(kind, b):
        return struct.pack(">I", len(b)) + kind + b + struct.pack(">I", zlib.crc32(kind + b))

    line = b"".join(b"\xff\xf2\x03" + (b"\0" if clear and i < 5 else b"\xff") for i in range(10))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 10, 10, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress((b"\0" + line) * 10))
        + chunk(b"IEND", b"")
    )


class Identity(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.brand = read(ROOT / "tests/fixtures/brand.eg.creator.json")
        self.slug = self.brand["slug"]
        self.profile = self.root / "brands" / self.slug / "brand.json"
        put(self.profile, self.brand)
        self.out = self.root / "drafts"
        self.draft = self.out / "1.identity.json"
        self.saved = self.profile.parent / "identity/identity.json"
        self.logo = self.root / "lemon.png"
        self.logo.write_bytes(png())
        self.post = self.root / "post-4/spec.json"
        spec = read(SK / "data/look-sample.spec.json")
        spec["brand"] = {"slug": self.slug, "snapshotHash": canon.hash16(canon.brand_snapshot(self.brand))}
        put(self.post, spec)

    def cli(self, *args, ok=True, script=SCRIPT):
        if script == SCRIPT:
            output = io.StringIO()
            with patch.dict(os.environ, CS_WORKSPACE=str(self.root)), contextlib.redirect_stdout(output):
                status = tool.main([*map(str, args), "--format", "json"])
            self.assertIn(status, (0,) if ok else (64, 65, 66), (args, output.getvalue()[:900]))
            data = json.loads(output.getvalue())
            self.assertEqual(data["ok"], ok)
            return data
        r = subprocess.run(
            [sys.executable, str(script), *map(str, args), "--format", "json"],
            capture_output=True,
            encoding="utf8",
            env=dict(os.environ, CS_WORKSPACE=str(self.root), PYTHONUTF8="1"),
        )
        if ok:
            self.assertEqual(r.returncode, 0, (args, r.stdout, r.stderr))
            return json.loads(r.stdout)
        self.assertNotEqual(r.returncode, 0, args)
        self.assertNotIn("Traceback", r.stderr)
        return r

    def propose(self, *args):
        self.cli("propose", "--slug", self.slug, "--out", self.out, *args)
        return read(self.draft)

    def save(self, *args, ok=True):
        return self.cli("save", "--slug", self.slug, "--file", self.draft, "--approved", I.look_hash(read(self.draft)), *args, ok=ok)

    def preview_and_save(self):
        self.cli("demo", "--file", self.draft, "--brand", self.profile, "--out", self.draft.parent)
        self.save("--via", "page")

    def test_preview_is_a_dialect_specific_six_page_post_on_both_hosts(self):
        seen = set()
        self.propose("--pair", "crisp,soft")
        for lang in ("eg", "gulf", "levant", "msa-white", "en"):
            self.brand["locale"].update(dialect=lang, uiDialect=lang)
            put(self.profile, self.brand)
            words = []
            for draft in [self.draft, self.out / "2.identity.json"]:
                result = self.cli("demo", "--file", draft, "--brand", self.profile, "--out", self.out)
                demo = read(self.out / "demo.json")
                self.assertTrue(demo["ext"]["identityDemo"])
                self.assertEqual(result["left"], [])
                slides = demo["slides"]
                self.assertEqual(len(slides), 6)
                self.assertEqual([s["type"] for s in (slides[0], slides[-1])], ["cover", "cta"])
                self.assertTrue(any(s.get("sides") or s.get("items") for s in slides))
                self.assertLessEqual(len((slides[1]["title"] + " " + slides[1]["body"]).split()), 12)
                for s in slides:
                    self.assertTrue(s.get("sides") or s.get("items") or s.get("visual", {}).get("anchor"), s["id"])
                words.append([(s.get("headline"), s.get("title"), s.get("body"), s.get("cta")) for s in slides])
            self.assertEqual(*words)
            seen.add(str(words[0]))
            if lang == "en":
                self.assertNotRegex(json.dumps(demo.get("captionPack"), ensure_ascii=False), "[ء-ي]")
        self.assertEqual(len(seen), 5)

    def test_page_requires_demo_for_this_draft_and_brand(self):
        self.propose()
        self.save("--via", "page", ok=False)
        demo = self.root / "preview"
        self.cli("demo", "--file", self.draft, "--brand", self.profile, "--out", demo)
        self.draft = self.out / "2.identity.json"
        self.save("--via", "page", "--demo", demo, ok=False)
        self.draft = self.out / "1.identity.json"
        put(self.profile, dict(self.brand, name="New Name"))
        self.save("--via", "page", "--demo", demo, ok=False)
        put(self.profile, self.brand)
        self.assertFalse(self.saved.exists())
        self.save("--via", "page", "--demo", demo)
        self.assertTrue(self.saved.is_file())

    def test_identity_errors_keep_creator_message_and_identify_file_and_cause(self):
        self.propose()
        bad = self.root / "broken.json"
        bad.write_text("{", encoding="utf8")
        self.logo.write_bytes(b"no picture")
        for args, code, file, cause in [
            (["compile"], 64, "identity.py", "--spec"),
            (["compile", "--file", self.draft, "--spec", self.root / "missing.json"], 66, "missing.json", "No such"),
            (["check", "--file", bad], 65, bad.name, "line 1"),
            (["save", "--slug", self.slug, "--file", self.draft, "--approved", "wrong", "--via", "page"],
             65, self.draft.name, "does not match"),
            (["save", "--slug", self.slug, "--file", self.draft, "--approved", I.look_hash(read(self.draft)), "--via", "post"],
             64, self.draft.name, "--post"),
            (["propose", "--slug", self.slug, "--out", self.out, "--logo", self.logo], 65, self.logo.name, "PNG"),
            (["propose", "--slug", self.slug, "--out", self.out, "--logo", self.root / "gone.png"], 66, "gone.png", "missing"),
        ]:
            with self.subTest(file=file):
                out, err = io.StringIO(), io.StringIO()
                with patch.dict(os.environ, CS_WORKSPACE=str(self.root)), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    result = tool.main(list(map(str, args)))
                self.assertEqual(result, code)
                self.assertRegex(out.getvalue(), "[ء-ي]")
                self.assertNotIn(file, out.getvalue())
                self.assertEqual(len(err.getvalue().splitlines()), 1)
                self.assertIn(file, err.getvalue())
                self.assertIn(cause, err.getvalue())

    def test_drop_hand_replaces_only_named_signature_with_a_template(self):
        self.propose()
        spec = read(self.post)
        for slide in spec["slides"][2:4]:
            slide["free"] = {"html": '<div class="f-root"></div>'}
        spec["slides"][2].setdefault("visual", {})["signature"] = True
        put(self.post, spec)
        report = self.cli("compile", "--file", self.draft, "--spec", self.post, "--not", "s03=hand")
        result = read(self.post)["slides"]
        self.assertEqual(report["pages"][2]["status"], "template")
        self.assertIn("from", result[2]["free"])
        self.assertFalse(result[2].get("visual", {}).get("signature"))
        self.assertEqual(result[3]["free"], spec["slides"][3]["free"])

    def test_a_page_dropped_by_hand_takes_its_drawing_along(self):
        self.propose()
        spec = read(self.post)
        drawn = dict(kind="svg", ref="data:image/svg+xml;base64,PHN2Zy8+", mime="image/svg+xml", tool="drawing", aiGenerated=True, mirror="never", alt="x")
        spec.setdefault("assets", []).extend([dict(drawn, id="draw-s03"), dict(drawn, id="draw-s04")])
        spec.setdefault("ext", {})["assetChecks"] = {k: {"textChecked": True, "at": "2026-01-01T00:00:00Z", "bytesHash": "0" * 16} for k in ("draw-s03", "draw-s04")}
        put(self.post, spec)
        self.cli("compile", "--file", self.draft, "--spec", self.post, "--not", "s03=hand")
        result = read(self.post)
        self.assertEqual([a["id"] for a in result["assets"] if a.get("tool") == "drawing"], ["draw-s04"])
        self.assertEqual(list(result["ext"]["assetChecks"]), ["draw-s04"])

    def finished(self, *slides):
        """A post in the look, with these slides after its cover."""
        self.propose()
        spec = read(self.post)
        spec["slides"][1:-1] = [dict(s, id="s%02d" % n, n=n) for n, s in enumerate(slides, 2)]
        spec["slides"][-1].update(id="s%02d" % (len(slides) + 2), n=len(slides) + 2)
        put(self.post, spec)
        self.cli("compile", "--file", self.draft, "--spec", self.post)
        return read(self.post)

    def refit(self, spec, *words):
        put(self.post, spec)
        report = self.cli("compile", "--file", self.draft, "--spec", self.post, "--refit", *words)
        return read(self.post), {p["id"]: p for p in report["pages"]}

    def test_a_point_more_or_less_gets_a_page_that_holds_it_and_nothing_else_changes(self):
        points = lambda *words: [{"title": w} for w in words]
        done = self.finished(dict(type="step", title="حضّر دول الأول", items=points("لوح خشب", "زاويتين حديد", "ميزان ميّة", "فيشر ومسامير")),
                             dict(type="step", title="وبعدها على اللوح", items=points("قيس العرض", "قص اللوح", "صنفر الوش")))
        for tokens in (done["style"]["identity"]["tokens"],):       # the creator changed the colours of this one post since
            next(v for v in tokens.values() if isinstance(v, dict))["ink"] = "#123456"
        for items in (points("لوح خشب", "زاويتين حديد", "شنيور وريشة", "ميزان ميّة", "فيشر ومسامير"), points("لوح خشب", "زاويتين حديد")):
            spec = json.loads(json.dumps(done))
            spec["slides"][1]["items"] = items
            result, pages = self.refit(spec)
            fields = re.findall('data-field="items.([0-9]).title"', result["slides"][1]["free"]["html"])
            self.assertEqual(fields, [str(n) for n in range(len(items))])
            self.assertEqual(list(pages), ["s02"])
            self.assertEqual(result["style"], spec["style"])
            self.assertEqual([s for s in result["slides"] if s["id"] != "s02"], [s for s in spec["slides"] if s["id"] != "s02"])
        before = self.post.read_bytes()
        self.assertEqual(self.refit(result)[1], {})
        self.assertEqual(read(self.post), json.loads(before), "a page that holds its words is left as it is")

    def test_a_bar_follows_its_figure(self):
        done = self.finished(dict(type="grid", title="بتشرب إيه الصبح؟", items=[{"title": "قهوة", "value": "40"}, {"title": "شاي", "value": "80"}, {"title": "عصير", "value": "20"}]))
        self.assertTrue(done["slides"][1]["free"]["from"].startswith("bars-"))
        done["slides"][1]["items"][0]["value"] = "60"
        page = self.refit(done)[0]["slides"][1]["free"]
        self.assertNotEqual(page["css"], done["slides"][1]["free"]["css"])
        self.assertEqual(page["html"], done["slides"][1]["free"]["html"])

    def test_a_named_slide_draws_its_new_words_and_can_refuse_a_page(self):
        cells = [{"title": w} for w in ("قهوة", "كتاب", "ساعة")]
        done = self.finished(dict(type="grid", title="على مكتبك", items=cells), dict(type="grid", title="في شنطتك", items=cells),
                             dict(type="step", title="اكتب فكرة واحدة", body="كل سلايد له فكرة"))
        self.assertIn('data-icon="coffee"', done["slides"][1]["free"]["html"])
        for slide in done["slides"][1:3]:
            slide["items"] = [{"title": "كاميرا"}] + cells[1:]
        result, pages = self.refit(done, "s03")
        self.assertIn('data-icon="camera"', result["slides"][2]["free"]["html"])
        self.assertEqual(result["slides"][2]["free"]["from"].split(":")[0], done["slides"][2]["free"]["from"].split(":")[0], "the page stays while it fits")
        self.assertEqual(result["slides"][1], done["slides"][1])
        page = result["slides"][3]["free"]["from"].split(":")[0]
        other, pages = self.refit(result, "--not", "s04=" + page)
        self.assertNotEqual(pages["s04"]["template"], page)
        self.assertEqual(other["slides"][:3], result["slides"][:3])
        self.cli("compile", "--file", self.draft, "--spec", self.post, "--refit", "s09", ok=False)

    def test_a_drawing_named_after_the_page_was_made_comes_onto_it(self):
        """Somebody looks at the drawing the words chose and names a better one: the page still showed the one before."""
        side = lambda label, text: {"label": label, "text": text}
        done = self.finished(dict(type="step", title="قهوة الصبح", body="كل يوم في ميعادها"), dict(type="step", title="كتاب قبل النوم", body="صفحتين كفاية"),
                             dict(type="compare", title="تختار إيه؟", sides=[side("قهوة", "تصحّيك"), side("كتاب", "ينيّمك")]))
        icons = lambda slide: [i for i in re.findall(r'data-icon="([^"]+)"', slide["free"]["html"]) if not i.startswith("arrow")]
        first = [icons(s) for s in done["slides"][1:4]]
        self.assertEqual(first[:2], [["coffee"], ["book-open"]])
        self.assertEqual(self.refit(done)[1], {}, "nobody named anything")
        for n, anchor, want in ((1, {"kind": "icon", "icon": "camera"}, ["camera"]), (1, {"kind": "none"}, []), (3, {"kind": "icon", "icons": ["camera", "sun"]}, ["camera", "sun"]),
                                (3, {"kind": "icon", "icons": ["sun", "camera"]}, ["sun", "camera"])):
            with self.subTest(anchor=anchor):
                spec = json.loads(json.dumps(done))
                spec["slides"][n].setdefault("visual", {})["anchor"] = anchor
                result, pages = self.refit(spec)
                self.assertEqual((list(pages), icons(result["slides"][n])), ([spec["slides"][n]["id"]], want))
                self.assertEqual([s for i, s in enumerate(result["slides"]) if i != n], [s for i, s in enumerate(done["slides"]) if i != n])
                self.assertEqual(self.refit(result)[1], {}, "and it stays")

    def test_a_page_made_by_hand_is_not_made_again(self):
        done = self.finished(dict(type="step", title="خطوة", body="كلام"), dict(type="step", title="خطوة تانية", body="كلام"))
        done["slides"][1]["free"] = {"html": '<div class="f-root"><h2 data-field="title"></h2><p data-field="body"></p></div>'}
        self.assertEqual(self.refit(done, "s02")[0]["slides"], done["slides"])
        result, pages = self.refit(done, "--not", "s02=hand")
        self.assertEqual((pages["s02"]["status"], result["slides"][2:]), ("template", done["slides"][2:]))

    def test_schema_and_copies(self):
        schema_id = schema.load_schema("identity")
        spec = schema.load_schema("spec")
        self.assertEqual(schema.unsupported_keywords(schema_id), [])
        for key in ("tokens", "chrome", "cover"):
            self.assertEqual(schema_id["properties"][key], spec["$defs"]["identity"]["properties"][key])
        for key in ("identityFont", "shortId", "hash16"):
            self.assertEqual(schema_id["$defs"][key], spec["$defs"][key])
        self.assertEqual(
            (SK / "schemas/identity.schema.json").read_bytes(),
            (SK.parent / "brand-setup/data/schemas/identity.schema.json").read_bytes(),
        )
        self.assertEqual(len(I.shipped()["templates"]), 35)

    def test_characters_and_images(self):
        self.assertEqual(art.png_pixels(png())[0][0], "#FFF203")
        self.assertFalse(art.png_pixels(png())[1])
        self.assertTrue(art.png_pixels(png(True))[1])
        svg = self.root / "ink.svg"
        svg.write_text('<svg viewBox="0 0 80 60"><path fill="#2c8" d="M0 0h40v40H0z"/></svg>')
        self.brand["visual"].pop("palette", None)
        put(self.profile, self.brand)
        for source, expected in [(svg, "#22CC88"), (self.logo, "#FFF203")]:
            a = self.propose("--logo", source, "--photo", self.logo, "--photo-kind", "object")
            b = read(self.out / "2.identity.json")
            self.assertIn(expected, a["tokens"]["roles"].values())
            self.assertEqual(a["closing"], "closing-a")
            self.assertEqual([t["cover"]["variant"] for t in [a, b] if t["cover"].get("photo")], ["id-frame"])
        seen = set()
        for i, field in enumerate("restaurant teacher clinic shop developer travel مطعم تعليم طبيب ملابس".split()):
            self.brand["slug"] = "sample-%d" % i
            self.brand["identity"]["niche"] = field
            a, b = art.proposals(self.brand)
            self.assertEqual(a, art.proposals(self.brand, count=1)[0])
            self.assertEqual(35, len(a["templates"]))
            self.assertEqual(a["chrome"]["own"], "name")
            for path in ("cover.variant", "chrome.arrangement", "tokens.art.radius", "tokens.type.display.family"):

                def value(obj):
                    for k in path.split("."):
                        obj = obj[k]
                    return obj

                self.assertNotEqual(value(a), value(b), path)
            seen.add(I.look_hash(a))
            # «غيّر هويتي» offers neither the saved look again nor the one it was chosen over.
            for saved in (a, b):
                again = art.proposals(self.brand, current=saved)
                self.assertEqual(len(again), 2)
                self.assertFalse({a["name"], b["name"]} & {d["name"] for d in again})
        self.assertGreaterEqual(len(seen), 6)

    def test_middle_values_need_one_text_color_for_both_panel_grounds(self):
        from _cs import color

        for primary in ("#FF0000", "#808080", "#DF4207", "#F5FF00"):
            palette = art.roles([primary])
            self.assertIn(primary, palette.values())
            paint = palette["accent"]
            label = color.on_color(paint)
            for ground in [paint, color.mix(paint, palette["ink"], 0.22)]:
                self.assertGreaterEqual(color.contrast(label, ground), 4.5)
        self.assertEqual(art.roles(["#F5FF00"])["accent"], "#F5FF00")

    def test_a_dark_brand_keeps_its_ground_and_its_own_paint(self):
        from _cs import color

        for palette in (
            {"bg": "#180D0E", "ink": "#FFEAEC", "inkMuted": "#B7A6A7", "accent": "#6D1F2F", "accent2": "#D8B260"},
            {"bg": "#10141A", "ink": "#F4F6F8", "accent": "#333399"},
            {"bg": "#0F1B16", "ink": "#EAF6EF", "accent": "#2FBF71", "accent2": "#F2A65A"},
        ):
            with self.subTest(palette=palette):
                self.brand["visual"]["palette"] = palette
                dark, light = [d["tokens"]["roles"] for d in art.proposals(self.brand)]
                self.assertEqual(dark["bg"], palette["bg"])
                self.assertGreater(color.luminance(light["bg"]), 0.6)
                for ground in (dark["bg"], dark["surface"]):
                    self.assertGreaterEqual(color.contrast(dark["ink"], ground), 7)
                    self.assertGreaterEqual(color.contrast(dark["inkMuted"], ground), 4.5)
                self.assertGreaterEqual(color.contrast(dark["accent"], dark["bg"]), 3)
                self.assertGreaterEqual(color.contrast(color.on_color(dark["accent"]), dark["accent"]), 4.5)
        self.brand["visual"]["palette"] = {"bg": "#180D0E", "ink": "#FFEAEC", "accent": "#6D1F2F", "accent2": "#D8B260"}
        dark = art.proposals(self.brand, count=1)[0]["tokens"]["roles"]
        self.assertEqual([dark["accent"], dark["accent2"]], ["#D8B260", "#6D1F2F"])  # the maroon is lost on its own ground, so the gold leads
        self.assertGreater(color.luminance(art.proposals(self.brand, colors=["#6D1F2F"])[0]["tokens"]["roles"]["bg"]), 0.6)

    def test_a_comparison_is_judged_only_when_its_words_judge(self):
        def marks(first, second, kind="compare"):
            return I.side_marks({"type": kind, "sides": [{"label": first, "text": "طرحة سادة"}, {"label": second, "text": "طرحة ملونة"}]}, "gulf")

        for pair in (("قبل", "بعد"), ("خطأ", "صح"), ("الخرافة", "الحقيقة"), ("Before", "After")):
            self.assertEqual(marks(*pair), ["x", "check"], pair)
        self.assertEqual(marks("أول", "ثاني", "myth-fact"), ["x", "check"])
        for pair in (("للدوام", "للطلعة"), ("قبل الأكل", "بعد الأكل"), ("", "بعد")):
            got = marks(*pair)
            self.assertFalse({"x", "check"} & set(got), pair)
            self.assertNotEqual(got[0], got[1])
        lone = {"type": "compare", "sides": [{"label": "حيطة طوب", "text": "محتاجة شنيور"}, {"label": "بخرم", "text": "المسمار داخل واللوح سليم"}]}
        self.assertEqual(I.side_marks(lone, "eg"), [None, None], "one side with a drawing and one without look like a mistake")
        self.assertEqual(I.side_marks(lone, "eg", ["brick-wall"])[0], "brick-wall", "what somebody named stays")
        self.assertEqual(I.side_marks({"type": "compare", "sides": [{"label": "أول", "text": "الرجل بتلف"}, {"label": "ثاني", "text": "الكرسي بيميل لناحية"}]}, "eg"),
                         [None, None], "a chair that leans is not mail")

    def test_every_drawing_the_words_chose_is_named_so_that_somebody_checks_it(self):
        self.propose()
        doc, spec = read(self.draft), read(self.post)
        page = next(s for s in spec["slides"] if s["type"] == "compare")
        page["sides"] = [{"label": "حيطة طوب", "text": "فيشر عادي"}, {"label": "الصبح بدري", "text": "القهوة على الرف"}]

        def guesses():
            out, report = I.compile_post(spec, doc, avoid={page["id"]: [t["id"] for t in I.shipped()["templates"] if t["kind"] == "versus" and "@sideA" not in t["html"]]})
            html = next(s for s in out["slides"] if s["id"] == page["id"])["free"]["html"]
            rows = [g for g in report["guessed"] if g["id"] == page["id"]]
            self.assertTrue(all('data-icon="%s"' % g["icon"] in html for g in rows))
            return [(g["at"], g["icon"]) for g in rows], html

        self.assertEqual(guesses()[0], [("sides.0", "brick-wall"), ("sides.1", "coffee")])
        page["visual"] = {"anchor": {"kind": "icon", "icons": ["brick-wall", "coffee"]}}
        self.assertEqual(guesses()[0], [], "somebody chose these")
        page["visual"] = {"anchor": {"kind": "none"}}
        found, html = guesses()
        self.assertEqual((found, "brick-wall" in html, "coffee" in html), ([], False, False), "no drawing is an answer too")

    def test_a_drawing_that_only_fills_a_row_is_named_at_that_row(self):
        slide = {"id": "s05", "type": "timeline", "title": "ساعة المطبخ", "items": [{"title": "نشّفه", "text": "بالفرن"}, {"title": "اطحنه", "text": "دقّه ناعم"}]}
        asked = I._Slide(slide, {"dialect": "levant"})
        rows = [asked.drawing("@row", row)["data-icon"] for row in asked.rows]
        self.assertEqual(rows[1], asked.art["data-icon"], "its own words name nothing: the slide's drawing stands there")
        self.assertEqual([g.get("at") for g in asked.guessed], ["items.0", "items.1"])

    def test_a_box_that_only_held_a_drawing_goes_with_it(self):
        ctx = {"dialect": "eg", "digits": "western", "base": ""}
        for t in I.shipped()["templates"]:
            if t["kind"] == "statement":
                page = {"id": "s02", "type": "rehook", "headline": "الغلطة مش في إيدك", "bridge": "شوف ليه"}
                self.assertIn("f-tile", I.expand(t, dict(page, visual={"anchor": {"kind": "icon", "icon": "coffee"}}), ctx)["html"])
                for slide in (page, {k: v for k, v in page.items() if k != "bridge"}):
                    html = I.expand(t, dict(slide, visual={"anchor": {"kind": "none"}}), ctx)["html"]
                    self.assertNotIn("f-tile", html, t["id"])
                    self.assertNotRegex(html, r'<div class="[^"]*"[^>]*></div>', "nothing empty is left standing")
                    self.assertEqual("f-foot" in html, "bridge" in slide)

    def test_a_page_that_becomes_the_hand_made_one_leaves_its_template(self):
        self.propose()
        self.cli("compile", "--file", self.draft, "--spec", self.post, "--signature", "s02")
        self.assertIn("free", read(self.post)["slides"][2])
        self.cli("compile", "--file", self.draft, "--spec", self.post, "--signature", "s03")
        slides = read(self.post)["slides"]
        self.assertEqual(["free" in s for s in slides[1:3]], [True, False])
        slides[2]["free"] = {"html": '<div class="f-root"><h2 data-field="title"></h2><p data-field="body"></p></div>'}
        put(self.post, dict(read(self.post), slides=slides))
        self.cli("compile", "--file", self.draft, "--spec", self.post, "--signature", "s03")
        self.assertEqual(read(self.post)["slides"][2]["free"], slides[2]["free"], "what a hand made is never thrown away")

    def test_refusals(self):
        a = self.propose("--logo", self.logo)
        code = self.cli("check", "--file", self.draft)["look"]
        self.assertEqual(code, I.look_hash(a))
        self.cli("save", "--slug", self.slug, "--file", self.draft, "--approved", "0" * 16, "--via", "page", ok=False)
        for path, bad in [
            ("recent", []),
            ("chrome.extra", True),
            ("tokens.type.body.family", "made-up"),
            ("tokens.type.latin.lh", 1.3),
            ("tokens.type.scale.hero", [145, 120]),
            ("tokens.roles.ink", a["tokens"]["roles"]["bg"]),
            ("chrome.logo", "missing"),
            ("cover.photo", "unknown"),
            ("closing", "step-a"),
            ("templates.0.css", "a{position:fixed}"),
            ("templates.0.html", '<div class="f-root">سطر قديم</div>'),
            ("templates.0.html", '<div class="f-root">&#65;</div>'),
            ("templates.0.css", '.f-root::before{content:"words"}'),
            ("templates.0.id", a["templates"][1]["id"]),
            ("name", "@another.handle"),
            ("name", "https://example.org"),
            ("assets.0.file", "../lemon.png"),
            ("templates", [t for t in a["templates"] if t["kind"] != "number"]),
            ("products", [{"name": "X", "aliases": [], "assetId": "gone", "show": "logo", "ground": "light"}]),
        ]:
            with self.subTest(path=path):
                x = copy.deepcopy(a)
                parent = x
                for k in path.split(".")[:-1]:
                    parent = parent[int(k)] if isinstance(parent, list) else parent[k]
                parent[path.split(".")[-1]] = bad
                put(self.draft, x)
                self.cli("check", "--file", self.draft, ok=False)
        put(self.draft, a)
        self.draft.write_bytes(self.draft.read_bytes() + b" " * 150001)
        self.cli("check", "--file", self.draft, ok=False)
        put(self.draft, a)
        pic = self.out / a["assets"][0]["file"]
        pic.write_bytes(b"x" * 2000001)
        self.cli("check", "--file", self.draft, ok=False)
        pic.unlink()
        self.cli("check", "--file", self.draft, ok=False)

    def test_limits_and_hidden_branches(self):
        doc = art.proposals(self.brand, count=1)[0]
        row = {"id": "px", "file": "logo.png", "mime": "image/png", "width": 10, "height": 10}
        doc["assets"] = [row]
        doc["products"] = [dict(name="product-%d" % i, aliases=[], assetId="px", ground="dark", show="logo") for i in range(12)]
        tool.check_shape(doc)
        with self.assertRaises(art.Refusal):
            tool.check_shape(dict(doc, products=doc["products"] + [dict(doc["products"][0], name="new")]))
        for text in (
            '<span data-if="bogus" onclick="bad"></span>',
            '<span data-field="secret"></span>',
            '<span data-if="absent"><script></script></span>',
            "<span>@index</span>",
            "<span>ح</span>",
        ):
            sub = copy.deepcopy(doc)
            sub["templates"][0]["html"] = sub["templates"][0]["html"].replace("</div>", text + "</div>", 1)
            with self.subTest(text=text), self.assertRaises(art.Refusal):
                list(tool.proofs(sub["templates"][0], sub, {}))
        bad = copy.deepcopy(doc)
        bad["templates"][0]["needs"] = ["@unavailable"]
        with self.assertRaises(art.Refusal):
            list(tool.proofs(bad["templates"][0], bad, {}))
        with self.assertRaises(art.Refusal):
            tool.check_shape(dict(doc, products=[], assets=[], chrome=dict(doc["chrome"], own="logo")))
        split = copy.deepcopy(doc)
        split["templates"] = [t for t in doc["templates"] if t["id"] != "list-a"]
        self.assertEqual(
            I.compile_post(
                dict(slides=[dict(id="s02", type="summary", title="List", items=[{"title": "One"}, {"title": "Two"}])]),
                split,
                avoid={"s02": ["list-b"]},
            )[1]["templates"].count("list-a"),
            0,
        )

    def test_limits_count_letters_and_tighten_with_the_points(self):
        pages = {t["id"]: t for t in tool.I.shipped()["templates"]}
        self.assertEqual([tool.I.limits_at(pages["list-a"], n)["row"] for n in (3, 4, 5)], [56, 43, 24])
        ctx = {"base": "", "digits": "western", "dialect": "eg", "dir": "rtl"}

        def fits(row, count, title="عنوان قصير"):
            page = {"id": "s02", "n": 2, "type": "summary", "title": title, "items": [{"title": row}] * count}
            return not tool.I.misfit(pages["list-a"], page, ctx)

        self.assertTrue(fits("كلام طوله تلاتين حرف بالظبط اه", 3))
        self.assertFalse(fits("كلام طوله تلاتين حرف بالظبط اه", 5))
        self.assertTrue(fits("نقطة قصيرة", 5))
        self.assertFalse(fits("نقطة قصيرة", 5, "عنوان طويل جدًا فيه حروف أكتر من اللي الصفحة دي تقدر تشيله"))

    def test_a_request_that_cannot_break_leaves_the_narrow_card(self):
        for words, size in (("قولي في الكومنتات", 12), ("اكتبهالي في التعليقات تحت", 16), ("احفظها لأول مشروع", 6), ("Save it for later", 5), (None, 0)):
            self.assertEqual(tool.I._piece(words), size, words)
        pages = {t["id"]: t for t in tool.I.shipped()["templates"]}
        ctx = {"base": "", "digits": "western", "dialect": "eg", "dir": "rtl", "photo": "me", "photoKind": "person"}

        def page(words):
            return {"id": "s07", "n": 7, "type": "cta", "title": "مين عنده كرسي بيتهز؟", "cta": {"kind": "question", "text": words}}

        self.assertIsNone(tool.I.misfit(pages["closing-b"], page("قولي في الكومنتات"), ctx))
        self.assertIn("line", tool.I.misfit(pages["closing-b"], page("اكتبهالي في التعليقات تحت"), ctx))
        self.assertIsNone(tool.I.misfit(pages["closing-a"], page("اكتبهالي في التعليقات تحت"), ctx))

    def test_product_changes_survive_a_new_look_and_edited_photo_is_rejected(self):
        self.propose("--logo", self.logo)
        original = read(self.draft)
        file = self.out / original["assets"][0]["file"]
        file.write_bytes(png(True))
        self.save("--via", "page", ok=False)
        file.write_bytes(png())
        self.preview_and_save()
        self.cli("product", "add", "--slug", self.slug, "--name", "Coffee", "--logo", self.logo)
        self.draft = self.out / "2.identity.json"
        self.preview_and_save()
        self.assertEqual([p["name"] for p in read(self.saved)["products"]], ["Coffee"])
        self.assertEqual(read(self.saved)["approved"]["look"], I.look_hash(read(self.draft)))

    def test_save_product_clear_and_brand_guards(self):
        a = self.propose()
        self.preview_and_save()
        look = I.look_hash(a)
        self.assertEqual(read(self.profile)["ext"]["identity"], {"id": a["id"], "rev": 1, "hash": look})
        self.assertEqual(canon.brand_snapshot(self.brand), canon.brand_snapshot(read(self.profile)))
        self.cli("show", "--slug", self.slug)
        self.cli("product", "add", "--slug", self.slug, "--name", "Python", "--alias", "بايثون", "--logo", self.logo)
        self.assertEqual(look, I.look_hash(read(self.saved)))
        self.assertEqual(self.cli("product", "list", "--slug", self.slug)["products"][0]["name"], "Python")
        self.cli("product", "remove", "--slug", self.slug, "--name", "Python")
        self.assertEqual(read(self.saved)["products"], [])
        self.cli(
            "draft",
            "--slug",
            self.slug,
            "--out",
            self.out,
            "--set",
            "tokens.art.radius=23",
            "--closing",
            "closing-a",
            "--drop-template",
            "step-c",
        )
        self.draft = self.out / "draft.identity.json"
        self.assertEqual(read(self.draft)["tokens"]["art"]["radius"], 23)
        self.preview_and_save()
        self.assertEqual(read(self.saved)["rev"], 2)
        self.assertEqual(read(self.saved.with_name("identity.prev.json"))["rev"], 1)
        io = SK.parent / "brand-setup/scripts/brand_io.py"
        self.cli("set", "--slug", self.slug, "--path", "ext", "--json", "{}", ok=False, script=io)
        self.cli("set", "--slug", self.slug, "--path", "ext.identity.rev", "--json", "5", ok=False, script=io)
        backup = self.root / "backup.json"
        put(backup, read(self.profile))
        self.cli("save-section", "--slug", self.slug, "--section", "visual", "--file", backup, ok=False, script=io)
        self.cli("import", "--file", backup, "--overwrite", script=io)
        self.cli("clear", "--slug", self.slug)
        self.assertNotIn("identity", read(self.profile).get("ext", {}))
        self.assertTrue(list(self.profile.parent.glob("identity.removed-*/*.png")))
        self.cli("import", "--file", backup, "--overwrite", script=io, ok=False)
        self.cli("set", "--slug", self.slug, "--path", "ext", "--json", '{"identity":{"rev":1}}', ok=False, script=io)

    def test_drawings_match_the_topic_and_dont_leave_empty_covers(self):
        from _cs import icons
        from _cs.identity_words import DIALECTS, sample

        for lang in DIALECTS:
            self.assertTrue(icons.has(sample(lang)[0]["visual"]["anchor"]["icon"]))
        doc = art.proposals(self.brand, count=1)[0]
        spec = read(self.post)
        cover = spec["slides"][0]
        cover.update(headline="قبل موعدك الأول", visual={"anchor": {"kind": "icon", "icon": "missing-icon"}})
        once, rep = I.compile_post(spec, doc)
        self.assertEqual(once["slides"][0]["visual"]["anchor"]["icon"], "calendar-check")
        self.assertIn("s01", [r["id"] for r in rep["guessed"]])
        self.assertEqual(I.compile_post(once, doc)[0], once)
        cover.update(headline="XYZ", visual={})
        spec["brief"]["topic"] = "بايثون"
        self.assertEqual(I.compile_post(spec, doc)[0]["slides"][0]["visual"]["anchor"]["icon"], "code-xml")

    def test_a_slide_draws_what_it_is_about(self):
        from _cs import drawing, icons

        def drawn(title, body="", topic=(), lang="eg"):
            return I.topic_art({"type": "item", "title": title, "body": body}, lang, topic).get("data-icon")

        self.assertEqual(drawn("Why your bread stays flat", "A weak starter cannot lift dough", lang="en"), "wheat")
        self.assertEqual(drawn("إزاي تختاري العباية المناسبة؟"), "tb-hanger", "a question mark says nothing about an abaya")
        self.assertEqual(drawn("ليه ابني مش بينام؟", "الروتين قبل النوم أهم من الساعة"), "baby", "the first of two equal words wins")
        self.assertEqual(drawn("خبزك المنزلي مسطّح مجددًا؟", lang="msa-white"), "croissant", "«again» says nothing about bread")
        for title, icon in (("3 أخطاء بتعملها في العجين", "croissant"), ("أسرع طريقة لعمل القهوة", "coffee"), ("بلاش تعيد نفس التمرين", "dumbbell"),
                            ("خطة المذاكرة لشهر كامل", "book-open"), ("اتعلم التصوير في أسبوع", "camera"), ("المذاكرة قبل النوم", "book-open"), ("3 أخطاء شائعة", "triangle-alert")):
            self.assertEqual(drawn(title), icon, "a mistake, a plan and the fastest way are drawn only when nothing else is named")
        for title, icon in (("Try coffee this way", "coffee"), ("How to choose a camera", "camera"), ("Try this instead", None)):
            self.assertEqual(drawn(title, lang="en"), icon)
        cover = {"type": "cover", "headline": "3 أخطاء بتكررها كل يوم", "sub": "والقهوة بتطلع مرّة"}
        self.assertEqual(drawing.cover_art({"slides": [cover]}), {"icon": "coffee"}, "the line under a headline names the subject the headline leaves out")
        self.assertEqual(drawing.cover_art({"slides": [dict(cover, sub="")]}), {"icon": "triangle-alert"})
        self.assertEqual(drawing.art({"title": "المسمار مش بيقطع الخشب"}), {}, "what a slide says does not happen is not its subject")
        for topic, name in ((["food", "productivity"], "utensils"), (["productivity", "food"], "clock"), (["food", "arrows-ui"], "utensils"), ("food", "utensils")):
            self.assertEqual(drawing.art({"title": "بقسماط من إيدك"}, "eg", topic), {"icon": name}, f"{topic}: no word names a thing, so what the post is about first")
        self.assertEqual(drawing.art({"title": "بقسماط من إيدك"}, "eg", ["arrows-ui"]), {}, "an arrow is no subject")
        self.assertEqual([drawn(t) for t in ("الكرسي بيميل", "امسك المقص", "وصلة مفكوكة", "القهوة")], [None, "scissors", "link", "coffee"], "an icon's own word counts in a noun, not inside a verb")
        self.assertIsNone(I.topic_art({"title": "القهوة", "visual": {"anchor": {"kind": "none"}}}).get("data-icon"))
        self.assertIsNone(drawn("الرف"))
        spec = read(self.post)
        for slide, title in zip(spec["slides"], ("إزاي تختاري الفستان؟", "القصة أهم من اللون", "القماش والمقاس")):
            slide.pop("visual", None)
            slide["headline" if slide["type"] == "cover" else "title"] = title
        topic = icons.topic([part for slide in spec["slides"] for part in drawing.said(slide)], "eg")
        self.assertEqual([drawn("القصة", topic=t) for t in ((), topic)], ["book-open", "scissors"], "the post settles a word with two meanings")
        self.assertNotIn(drawn("الرف", topic=topic), drawing.SIGNS | {None})

    def test_products(self):
        prods = [{"name": "Python", "aliases": ["بايثون"]}, {"name": "Python Pro", "aliases": ["المحترف"]}]

        def choose(topic, cover="", product=None):
            spec = {"brief": {"topic": topic}, "slides": [{"type": "cover", "headline": cover}]}
            return (tool.match_product(spec, prods, product) or {}).get("name")

        for word in ["بالـبايثون", "لـبايثون", "لـPython", "بالـPython", "PYTHON!"]:
            self.assertEqual(choose(word), "Python")
        self.assertEqual(choose("Python Pro", "Python"), "Python")
        self.assertEqual(choose("Python Pro"), "Python Pro")
        self.assertIsNone(choose("pythonic وسوبرPython"))
        self.assertIsNone(choose("Python", product="none"))
        self.assertEqual(choose("Python", product="Rust"), "Rust")

    def test_compile_stability_copy_and_history(self):
        a = self.propose()
        spec = read(self.post)
        spec["slides"][2]["visual"] = {"signature": True}
        spec["slides"][3]["free"] = {"html": '<div class="f-root"><h2 data-field="title"></h2></div>'}
        compiled, report = I.compile_post(spec, a, recent=[])
        self.assertEqual(I.compile_post(compiled, a)[0], compiled)
        self.assertEqual(report["signature"], "s03")
        self.assertEqual(report["kept"], ["s04"])
        self.assertEqual(compiled["slides"][2:4], spec["slides"][2:4])
        page = compiled["slides"][1]
        first = page["free"]["from"].split(":")[0]
        self.assertFalse(I.by_hand(page))
        page["free"]["css"] += " "
        self.assertTrue(I.by_hand(page))
        self.assertEqual(I.compile_post(compiled, a)[0]["slides"][1], page)
        for old, new in zip(spec["slides"], compiled["slides"]):
            self.assertEqual(
                {k: v for k, v in old.items() if k not in ["free", "visual"]},
                {k: v for k, v in new.items() if k not in ["free", "visual"]},
            )
        put(self.post, spec)
        self.cli("compile", "--file", self.draft, "--spec", self.post, "--not", "s02=" + first, "--product", "Other")
        result = read(self.post)
        self.assertTrue(result["ext"]["lookDraft"])
        self.assertEqual(result["rev"], spec["rev"] + 1)
        self.assertNotEqual(result["slides"][1].get("free", {}).get("from", "").split(":")[0], first)
        self.assertEqual(result["style"]["identity"]["product"], {"name": "Other", "show": "name"})
        self.assertEqual(schema.validate_named("spec", result), [])
        self.save("--via", "post", "--post", self.post.parent, ok=False)
        self.preview_and_save()
        self.assertEqual(read(self.post), result)
        for folder in [self.root, self.profile.parent / "posts"]:
            for i in (1, 2, 3, 5, 6):
                prev = dict(spec, id="post-20260101-%04d" % i, slides=[{"free": {"from": "step-%d:0123456789abcdef" % i}}])
                if i == 5:
                    prev["brand"] = {"slug": "other"}
                put(folder / ("post-%d" % i) / "spec.json", prev)
            self.assertEqual(tool.recent(folder / "post-4/spec.json", dict(spec, id="post-20260101-0006")), [["step-2"], ["step-3"]])

    def test_post_gate_uses_current_kit_and_leaves_its_design_unchanged(self):
        import test_publish_kit as kits
        from _cs import publish, approval, qa

        self.propose("--logo", self.logo)
        with patch.multiple(kits, create=True, approval=approval, publish=publish, qa=qa):
            kit = kits.Post(self)
            self.post = kit.dir / "spec.json"
            put(self.post, kit.spec)
            self.cli("compile", "--file", self.draft, "--spec", self.post)
            kit.spec = read(self.post)
            kit.sign()
            put(self.post, kit.spec)
            kit.seal()
            self.save("--via", "post", "--post", kit.dir, ok=False)
            kit.alt()
            self.assertEqual(publish.kit_state(kit.dir, kit.spec, self.brand)["state"], "current")
            original = self.post.read_bytes()
            # «الشكل ده شكلي»: the look read out of the post puts its pages first, so its code differs from the proposal's.
            taken = self.cli("from-post", "--spec", self.post, "--out", self.out / "taken")
            self.assertNotEqual(taken["look"], kit.spec["style"]["identity"]["hash"])
            unseen = read(Path(taken["file"]))
            unseen["tokens"]["art"]["radius"] = 34
            put(self.root / "unseen.json", unseen)
            for file, code, ok in ((self.root / "unseen.json", I.look_hash(unseen), False), (taken["file"], taken["look"], True)):
                self.cli("save", "--slug", self.slug, "--file", file, "--approved", code, "--via", "post", "--post", kit.dir, ok=ok)
            self.assertEqual(read(self.profile)["ext"]["identity"]["hash"], taken["look"])
            self.assertEqual(self.post.read_bytes(), original)
            self.save("--via", "post", "--post", kit.dir)
            self.assertEqual(self.post.read_bytes(), original)
            self.assertEqual(read(self.profile)["ext"]["identity"]["hash"], kit.spec["style"]["identity"]["hash"])
            self.assertEqual(publish.kit_state(kit.dir, kit.spec, read(self.profile))["state"], "current")
            (kit.dir / "kit" / "caption.txt").write_text("changed")
            self.save("--via", "post", "--post", kit.dir, ok=False)
            bad = copy.deepcopy(kit.spec)
            bad["style"]["identity"]["tokens"]["art"]["radius"] = 34
            put(self.post, bad)
            self.assertEqual(self.save("--via", "post", "--post", kit.dir, ok=False)["error"], "kit")

    def test_real_product_and_only_its_logo_follow_the_post(self):
        self.propose()
        self.preview_and_save()
        svg = self.root / "rust.svg"
        svg.write_text('<svg viewBox="0 0 10 10"><circle r="4" fill="#fa4"/></svg>')
        for name, logo in [("Python", self.logo), ("Rust", svg)]:
            self.cli("product", "add", "--slug", self.slug, "--name", name, "--logo", logo)
        spec = read(self.post)
        spec["brief"]["topic"] = "Python"
        put(self.post, spec)
        self.cli("compile", "--spec", self.post, "--brand", self.profile)
        after = read(self.post)
        self.assertEqual(len(after["assets"]), 1)
        self.assertEqual(after["assets"][0]["mime"], "image/png")
        self.assertNotIn("Rust", json.dumps(after))
        self.assertEqual(after["style"]["identity"]["product"]["name"], "Python")
        self.cli("compile", "--spec", self.post, "--slug", self.slug)
        self.assertEqual(read(self.post), after)
        self.cli("compile", "--spec", self.post, "--slug", self.slug, "--product", "Rust")
        self.assertEqual([v["mime"] for v in read(self.post)["assets"]], ["image/svg+xml"])
        self.cli("compile", "--spec", self.post, "--slug", self.slug, "--product", "none")
        self.assertEqual(read(self.post)["assets"], [])
        self.assertNotIn("product", read(self.post)["style"]["identity"])

    def test_prior_usage_and_earlier_design_ties(self):
        doc = art.proposals(self.brand, count=1, pair="crisp,bold")[0]
        sl = {"id": "s02", "type": "summary", "title": "Plan", "bullets": ["One", "Two", "Three"]}
        first, rep = I.compile_post({"slides": [sl]}, doc)
        self.assertEqual(rep["templates"], ["list-a"])
        alternate, rep = I.compile_post({"slides": [sl]}, doc, recent=[["list-b"] * 10, ["list-a"], ["list-a"]])
        self.assertEqual(rep["templates"], ["list-b"])
        self.assertIn('data-field="bullets.2"', alternate["slides"][0]["free"]["html"])
        self.assertEqual(first["slides"][0]["bullets"], sl["bullets"])
        self.assertEqual(I.look_hash(doc), I.snapshot(doc, {"name": "External", "aliases": ["private"]})["hash"])

    def test_a_neighbour_does_not_repeat_the_shape_of_the_same_slide(self):
        """The grid shows both posts side by side, so an even count is not enough: the place matters."""
        doc = art.proposals(self.brand, count=1, pair="crisp,bold")[0]
        cover = {"id": "s01", "type": "cover", "headline": "Plan"}
        sl = {"id": "s02", "type": "summary", "title": "Plan", "bullets": ["One", "Two", "Three"]}

        def second(*rows):
            return tool.shapes(I.compile_post({"slides": [cover, sl]}, doc, recent=rows)[0])

        self.assertEqual(second(), [None, "list-a"])
        self.assertEqual(second([None, "list-b"], [None, "list-a"]), [None, "list-b"])
        self.assertEqual(second([None, "list-b"], [None, None, "list-a"]), [None, "list-a"])

    def test_explicit_colors_brand_logo_and_extraction_without_a_browser(self):
        from base64 import b64encode

        self.brand["visual"].pop("palette", None)
        self.brand["visual"]["logo"] = {"mirror": "never", "dataUri": "data:image/png;base64," + b64encode(png()).decode()}
        with patch.object(art, "inspect_browser", side_effect=AssertionError("unexpected browser")):
            doc = art.proposals(self.brand, count=1, out=self.out)[0]
            self.assertEqual(doc["tokens"]["roles"]["accent"], "#FFF203")
            self.assertEqual(doc["chrome"]["logo"], doc["assets"][0]["id"])
            alt = art.proposals(self.brand, count=1, out=self.out, colors=["#402149"])[0]
            self.assertEqual(alt["tokens"]["roles"]["accent"], "#402149")

    def test_a_photo_from_a_phone_needs_no_browser(self):
        """A JPEG has no transparency to measure and a WebP says whether it has any, and nobody asks a photo for its colours."""
        size = struct.pack("<I", 899)[:3] + struct.pack("<I", 1199)[:3]
        files = {"me.jpg": b"\xff\xd8\xff\xc0\x00\x0b\x08" + struct.pack(">HH", 1200, 900) + b"\x01\x01\x11\x00\xff\xd9",
                 "me.webp": b"RIFF\x1e\x00\x00\x00WEBPVP8X\x0a\x00\x00\x00\x00\x00\x00\x00" + size}
        with patch.object(art, "inspect_browser", side_effect=AssertionError("unexpected browser")):
            for name, data in files.items():
                (self.root / name).write_bytes(data)
                doc = art.proposals(self.brand, count=1, out=self.out, colors=["#0F4C5C"], photo=self.root / name, photo_kind="person")[0]
                self.assertEqual((doc["cover"]["variant"], doc["cover"]["photo"]), ("id-frame", doc["assets"][0]["id"]))
                self.assertEqual((doc["assets"][0]["width"], doc["assets"][0]["height"]), (900, 1200))

    def test_without_a_browser_the_colours_of_a_logo_are_asked_of_the_one_who_sees_it(self):
        logo = self.root / "logo.jpg"
        logo.write_bytes(b"\xff\xd8\xff\xc0\x00\x0b\x08" + struct.pack(">HH", 600, 600) + b"\x01\x01\x11\x00\xff\xd9")
        self.brand["visual"].pop("palette", None)
        for failed, said in ((FileNotFoundError("node"), "--colors"), (subprocess.CalledProcessError(70, "node"), "--colors"),
                             (subprocess.CalledProcessError(65, "node"), "invalid")):
            with patch.object(art.subprocess, "run", side_effect=failed), self.assertRaises(art.Refusal) as no:
                art.proposals(self.brand, count=1, out=self.out, logo=logo)
            self.assertEqual(no.exception.key, "colors")
            self.assertIn(said, no.exception.detail)
        with patch.object(art.subprocess, "run", side_effect=FileNotFoundError("node")):
            doc = art.proposals(self.brand, count=1, out=self.out, logo=logo, colors=["#E36414"])[0]
            self.assertEqual(doc["tokens"]["roles"]["accent"], "#E36414")
            with self.assertRaises(art.Refusal) as no:
                art.embedded({"mime": "image/jpeg", "width": 9, "height": 9}, logo, bytes(1_600_000))
        self.assertIn("1.4 MB", no.exception.detail)

    def test_a_computer_without_node_is_told_in_words(self):
        """The system says «cannot find the file specified» about no file at all. Which program is missing is what helps."""
        doc = art.proposals(self.brand, count=1)[0]
        with patch.object(tool.subprocess, "run", side_effect=FileNotFoundError(2, "The system cannot find the file specified")):
            with self.assertRaises(art.Refusal) as no:
                tool.inspect(doc, self.out, self.brand)
            self.assertEqual((no.exception.key, no.exception.detail), ("node", "node is not on this computer"))
            with self.assertRaisesRegex(OSError, "node is not on this computer"):
                studio_page.helper("poses", {})

    def test_changed_photo_does_not_leave_the_previous_one_in_an_auto_closing(self):
        doc = art.proposals(self.brand, count=1)[0]
        doc["closing"] = "closing-b"
        spec = read(self.post)
        for i in (1, 2):
            f = self.root / ("picture%d.png" % i)
            f.write_bytes(png(i == 1))
            row, raw, _, _ = art.picture(f)
            doc["assets"] = [row]
            doc["cover"].update(photoKind="object", photo=row["id"])
            spec, report = tool.compile_design(spec, doc, {row["id"]: (row, f, raw)})
            self.assertIn("closing-b", report["templates"])
            self.assertEqual([a["id"] for a in spec["assets"]], [row["id"]])

    def test_modified_shipped_layout_does_not_revert_on_recovery(self):
        doc = art.proposals(self.brand, pair="crisp,bold", count=1)[0]
        template = next(t for t in doc["templates"] if t["id"] == "step-a")
        template["css"] += ".f-title{margin-block-start:2px}"
        spec = read(self.post)
        spec["slides"][1]["visual"] = {"anchor": {"kind": "icon", "icon": "target"}}
        spec, report = I.compile_post(spec, doc)
        self.assertEqual(report["slides"][0]["template"], "step-a")
        recovered, skipped = tool.recover(spec)
        self.assertNotIn("s02", skipped)
        self.assertIn("margin-block-start:2px", recovered["templates"][0]["css"])
        self.assertTrue(tool.own_templates(recovered))

    @NEEDS_BROWSER
    def test_from_post_and_proofs(self):
        self.cli("from-post", "--spec", self.post, "--out", self.out)
        self.propose()
        self.cli("compile", "--file", self.draft, "--spec", self.post)
        spec = read(self.post)
        spec["slides"][1] = {
            "id": "s02",
            "n": 2,
            "type": "summary",
            "title": "قائمة",
            "items": [{"title": "أول"}, {"title": "آخر"}],
            "free": {
                "html": '<div class="f-root"><h2 data-field="title"></h2><div class="f-row"><p data-field="items.0.title"></p></div><div class="f-row"><p data-field="items.1.title"></p></div></div>',
                "css": "",
            },
        }
        spec["slides"][2]["free"] = {"html": '<div class="f-root">كلام مكتوب</div>'}
        put(self.post, spec)
        r = self.cli("from-post", "--spec", self.post, "--out", self.out)
        self.assertIn("s03", [v["id"] for v in r["skipped"]])
        self.draft = self.out / "draft.identity.json"
        a = read(self.draft)
        own = a["templates"][0]
        self.assertIn('data-each="rows"', own["html"])
        self.assertIn('data-field="@row.title"', own["html"])
        demo = self.cli("demo", "--file", self.draft, "--out", self.root / "demo")
        self.assertEqual({p["size"] for p in demo["pages"] if p.get("template") == own["id"]}, {"min", "max"})
        self.save("--via", "page", ok=False)
        self.save("--via", "post", "--post", self.post.parent, ok=False)

    def test_seven_looks_only_the_saved_settings_and_pages(self):
        from _cs import approval
        for base in ("creator", "poster", "interface", "presence", "swiss", "heritage", "notebook"):
            with self.subTest(base=base):
                spec = read(SK / "data/look-sample.spec.json")
                spec["brand"] = {"slug": self.slug}
                spec["style"] = {"presetId": base + "@1.0", "overrides": {"roles.accent": "#664433"}}
                sl = spec["slides"]
                sl[0].update(variant="split", visual={"tone": "field", "recipe": "under", "idea": "Old idea",
                    "anchor": {"kind": "icon", "icon": "apple", "size": "xl"}}, overrides={"layout.align": "center"})
                sl[1] = {"id": "s02", "n": 2, "type": "step", "title": "Invented plan", "body": "Start with one idea",
                    "free": {"html": '<div class="f-root"><div data-icon="book-open"></div><h2 data-field="title"></h2>'
                                     '<p data-field="body"></p><div data-icon="bookmark"></div></div>', "css": ""}}
                sl[2]["free"] = {"html": '<div class="f-root">Private words</div>'}
                put(self.post, spec)
                doc, skipped = tool.recover(spec)
                self.assertEqual(list(skipped), ["s03"])
                self.assertEqual(doc["base"], spec["style"]["presetId"])
                self.assertNotIn("chrome", doc)
                self.assertNotIn("tokens", doc)
                self.assertEqual(len(doc["templates"]), 1)
                for word in ("book-open", "apple", "Invented", "Private words", "Old idea"):
                    self.assertNotIn(word, json.dumps(doc))
                tool.check_shape(doc)
                self.assertTrue(schema.validate_named("identity", dict(doc, chrome={"own": "name"})))
                self.assertTrue(schema.validate_named("identity", dict(doc, look=dict(doc["look"], extra=True))))
                self.assertNotEqual(I.look_hash(doc), I.look_hash(dict(doc, base="identity@1.0")))
                next_post = copy.deepcopy(spec)
                pages = next_post["slides"]
                pages[0].update(headline="A new garden", visual={"anchor": {"kind": "icon", "icon": "flower"}})
                pages[0].pop("variant")
                pages[1].pop("free")
                pages[1].update(title="Soil", body="Try this", visual={"anchor": {"kind": "icon", "icon": "target"}})
                pages[2].pop("free")
                pages[3]["visual"] = {"signature": True}
                next_post["style"] = {"presetId": "identity@1.0", "overrides": {"layout.align": "start"}}
                result, report = I.compile_post(next_post, doc)
                self.assertEqual(result["style"], spec["style"])
                self.assertEqual(result["ext"]["look"]["hash"], I.look_hash(doc))
                self.assertEqual(report["templates"], ["own-s02"])
                self.assertEqual(report["signature"], "s04")
                self.assertIn("closing", [i["kind"] for i in report["left"]])
                cover, inner = result["slides"][:2]
                self.assertEqual(cover["visual"]["anchor"], {"kind": "icon", "icon": "flower", "size": "xl"})
                self.assertEqual((cover["variant"], cover["visual"]["tone"]), ("split", "field"))
                self.assertIn('data-icon="target"', inner["free"]["html"])
                self.assertIn('data-icon="bookmark"', inner["free"]["html"])
                self.assertFalse(I.by_hand(inner))
                for before, after in zip(pages, result["slides"]):
                    self.assertEqual([before.get(k) for k in I.COPY], [after.get(k) for k in I.COPY])
                self.assertEqual(I.compile_post(result, doc)[0], result)
                self.assertEqual(schema.validate_named("spec", result), [])
                mark = approval.stamp(result, "design", "2026-01-01T00:00:00Z", "chat", self.brand)
                result["ext"].pop("look")
                self.assertEqual(mark, approval.stamp(result, "design", "2026-01-01T00:00:00Z", "chat", self.brand))

    def test_preset_cli_and_empty_pool(self):
        result = self.cli("from-post", "--spec", self.post, "--out", self.out)
        self.draft = Path(result["file"])
        self.assertEqual(result["skipped"], [])
        self.assertEqual(read(self.draft)["templates"], [])
        bad = self.cli("draft", "--file", self.draft, "--out", self.out, "--set", 'look.overrides={"imaginary":"1"}', ok=False)
        self.assertEqual(bad["error"], "overrides")
        self.cli("draft", "--file", self.draft, "--out", self.out, "--set", "look.cover.variant=center")
        self.cli("demo", "--file", self.draft, "--out", self.out)
        report = self.cli("compile", "--spec", self.post, "--file", self.draft, "--product", "Lemon")
        self.assertTrue(report["productNotice"])
        self.assertEqual(len(report["left"]), len(read(self.post)["slides"])-1)
        self.assertTrue(read(self.post)["ext"]["lookDraft"])
        self.preview_and_save()
        self.assertEqual(self.cli("show", "--slug", self.slug)["cover"], "center")
        self.cli("compile", "--spec", self.post, "--brand", self.profile)
        self.assertNotIn("lookDraft", read(self.post)["ext"])
        self.cli("clear", "--slug", self.slug)

    def test_repeating_and_fixed_bindings(self):
        from _cs.identity_templates import extract, proofs
        doc, _ = tool.recover(read(self.post))
        for key, fields, values, family in [
            ("items", ["title", "text"], [{"title": "Seed", "text": "New life"}]*3, "rows"),
            ("bullets", [""], ["Seed", "Roots", "Plant"], "bullets"),
            ("sides", ["label", "text"], [{"label": "First", "text": "Seed"}]*2, "sides"),
            ("demo.lines", ["text"], [{"who": "me", "text": "Seed"}]*3, "lines"),
        ]:
            for same in (True, False):
                sl = dict(id="s02", n=2, type="compare" if key == "sides" else "step", title="Garden")
                if family == "lines":
                    sl["demo"] = {"lines": values}
                else:
                    sl[key] = values
                rows = ""
                for i, _ in enumerate(values):
                    cls = "f-plain" if same or i else "f-special"
                    rows += '<div class="%s"><div data-icon="%s"></div>' % (cls, ("apple", "book-open", "target")[i])
                    rows += "".join('<p data-field="%s"></p>' % (f"{key}.{i}" + ("."+f if f else "")) for f in fields) + "</div>"
                sl["free"] = {"html": '<div class="f-root"><h2 data-field="title"></h2>' + rows + "</div>"}
                t = extract(sl, doc, {})
                self.assertEqual(t["repeat"], dict(field=family, min=len(values)-int(same), max=len(values)))
                self.assertEqual('data-each=' in t["html"], same)
                self.assertNotIn("apple", t["html"])
                self.assertLess(t["limits"]["title"], 12)
                self.assertIsNone(I.misfit(t, sl, {}))
                for _, proof, _ in proofs(t, doc, {}):
                    self.assertIsNone(I.misfit(t, proof, {}))

    def test_no_browser_proposals_to_private_home_and_back(self):
        import base64
        import re
        build = support.load_module(SK / "scripts/build_studio.py", "look_builder")
        extract = support.load_module(SK / "scripts/extract_spec.py", "look_extractor")
        with patch.dict(os.environ, CS_CHROME=str(self.root / "no-browser")), patch.object(
            art, "inspect_browser", side_effect=AssertionError("unexpected browser")
        ):
            pair = self.cli("propose", "--slug", self.slug, "--out", self.out, "--logo", self.logo)
            for n, proposal in enumerate(pair["drafts"]):
                preview = self.cli("demo", "--file", proposal["file"], "--spec", self.post,
                                   "--brand", self.profile, "--out", self.out / str(n))
                self.assertEqual(preview["look"], proposal["look"])
                page = self.root / f"page{n}.html"
                self.cli("--view", "design", "--spec", preview["posts"][0]["file"], "--brand", self.profile,
                         "--out", page, script=SK / "scripts/build_studio.py")
                self.assertNotIn('id="cs-identity"', page.read_text(encoding="utf8"))
            self.save("--via", "page", "--demo", self.out / "0")
            again = self.cli("propose", "--slug", self.slug, "--out", self.out / "again", "--logo", self.logo)
            self.assertFalse({d["name"] for d in pair["drafts"]} & {d["name"] for d in again["drafts"]})
            self.cli("product", "add", "--slug", self.slug, "--name", "Fruit", "--logo", self.logo)
            args = build.make_parser().parse_args(["--brand-home", "--brand", str(self.profile)])
            html, info = build.build_page(args)
        self.assertIn("identity", info["presets"])
        payload = json.loads(re.search(r'id="cs-identity">(.*?)</script>', html, re.S).group(1))
        self.assertEqual(len(payload["preview"]["slides"]), 3)
        self.assertEqual(payload["identity"], read(self.saved))
        self.assertIn(base64.b64encode(self.logo.read_bytes()).decode(), json.dumps(payload["pictures"]))
        home = self.root / "home.html"
        home.write_text(html, encoding="utf8")
        target = self.root / "restored/brand.json"
        self.assertEqual(extract.main([str(home), "--kind", "brand", "--out", str(target)]), 0)
        for f in self.saved.parent.iterdir():
            self.assertEqual(f.read_bytes(), (target.parent / "identity" / f.name).read_bytes())
        self.assertEqual(read(target), read(self.profile))
        bad = self.root / "bad/brand.json"
        home.write_text(html.replace(read(self.profile)["ext"]["identity"]["hash"], "0000000000000000", 1), encoding="utf8")
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(extract.main([str(home), "--kind", "brand", "--out", str(bad)]), 2)
        self.assertFalse(bad.exists())
        self.assertEqual(len(err.getvalue().strip().splitlines()), 1)
        with patch.object(tool, "HOME_CAP", 100):
            with self.assertRaises(tool.Refusal):
                tool.home_block(self.profile, read(self.profile))
        self.saved.write_bytes(b" " * 150001)
        with self.assertRaises(build.BuildError):
            build.build_page(args)

    @NEEDS_BROWSER
    def test_large_product_is_made_portable_before_save(self):
        self.propose()
        self.preview_and_save()
        self.logo.write_text('<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="40" fill="#274"/></svg>' + " " * 50000)
        svg = self.logo.with_suffix(".svg")
        self.logo.rename(svg)
        self.cli("product", "add", "--slug", self.slug, "--name", "Lime", "--logo", svg)
        row = read(self.saved)["assets"][0]
        self.assertLessEqual((self.saved.parent / row["file"]).stat().st_size, 40000)
        self.assertEqual(row["mime"], "image/webp")

    def test_post_approval_and_reusable_step_number(self):
        import test_publish_kit as kits
        from _cs import publish, approval, qa
        with patch.multiple(kits, create=True, approval=approval, publish=publish, qa=qa):
            kit = kits.Post(self)
            kit.spec["style"] = {"presetId": "notebook@1.0", "overrides": {"layout.align": "center"}}
            kit.spec["slides"][1] = {"id": "s02", "n": 2, "type": "step", "title": "Seed",
                "free": {"html": '<div class="f-root"><div class="f-num" data-edit="step">1</div>'
                                 '<h2 data-field="title"></h2></div>', "css": ""}}
            kit.sign()
            put(kit.dir / "spec.json", kit.spec)
            kit.seal()
            kit.alt()
            doc, skipped = tool.recover(kit.spec)
            self.assertNotIn("s02", skipped)
            self.assertIn("@step", doc["templates"][0]["html"])
            self.assertNotIn(">1<", doc["templates"][0]["html"])
            put(self.draft, doc)
            self.save("--via", "post", "--post", kit.dir)
            doc["look"]["cover"]["variant"] = "photo"
            put(self.draft, doc)
            self.assertEqual(self.save("--via", "post", "--post", kit.dir, ok=False)["error"], "kit")

    def test_drawings_and_pictures_follow_the_new_subject(self):
        from _cs.identity_templates import extract
        doc, _ = tool.recover(read(self.post))
        sl = {"id": "s02", "n": 2, "type": "step", "title": "Drawings", "free": {
            "html": '<div class="f-root"><h2 data-field="title"></h2><div data-icon="music"></div>'
                    '<div data-icon="arrow-left"></div><div data-icon="book-open"></div></div>'}}
        template = extract(sl, doc, {})
        self.assertEqual(template["html"].count("@topic"), 2)
        sl["visual"] = {"anchor": {"kind": "scene", "icons": ["camera", "folder"]}}
        html = I.expand(template, sl, {})["html"]
        for icon in ("camera", "folder", "arrow-left"):
            self.assertIn(f'data-icon="{icon}"', html)
        sl["free"]["html"] = '<div class="f-root"><h2 data-field="title"></h2><div data-picture="old"></div></div>'
        template = extract(sl, doc, {})
        self.assertIn('data-picture="@media"', template["html"])
        self.assertEqual(template["kind"], "photo")
        sl["media"] = {"slot": "photo", "assetId": "new"}
        self.assertIn('data-picture="new"', I.expand(template, sl, {})["html"])

    @NEEDS_BROWSER
    def test_extracted_proof_fails_closed_for_one_page_only(self):
        spec = read(self.post)
        spec["slides"][1] = {"type": "step", "id": "s02", "n": 2, "title": "Mint", "free": {
            "html": '<div class="f-root"><h2 data-field="title"></h2></div>',
            "css": ".f-root{padding-block-start:2000px}"}}
        spec["slides"][2] = {"type": "step", "id": "s03", "n": 3, "title": "Warm soil", "free": {
            "html": '<div class="f-root"><h2 data-field="title"></h2></div>',
            "css": ".f-root{display:flex;flex-direction:column;justify-content:center}"}}
        put(self.post, spec)
        run = self.cli("from-post", "--spec", self.post, "--out", self.out)
        self.assertEqual([p["id"] for p in run["skipped"]], ["s02"])
        self.assertNotIn("s02", run["skipped"][0]["reason"])
        self.assertEqual([t["id"] for t in read(Path(run["file"]))["templates"]], ["own-s03"])

    def test_without_a_browser_a_post_still_becomes_the_look_and_its_hand_pages_wait(self):
        block = self.root / "no-browser.cjs"
        block.write_text(
            "const cp = require('node:child_process'), real = cp.spawn;\n"
            "cp.spawn = (cmd, ...rest) => { if (/chrom|msedge|headless/i.test(cmd)) throw new Error('no browser here'); return real(cmd, ...rest); };\n"
            "require('node:module').syncBuiltinESMExports();\n", encoding="utf8")
        for preset in ("creator@1.0", "identity@1.0"):
            spec = read(self.post)
            if preset == "identity@1.0":
                self.propose()
                spec, _ = I.compile_post(spec, read(self.draft))
            else:
                spec["style"] = {"presetId": preset, "overrides": {"roles.accent": "#385745"}}
            spec["slides"][2] = {"type": "step", "id": "s03", "n": 3, "title": "Warm soil", "free": {
                "html": '<div class="f-root"><h2 data-field="title"></h2></div>', "css": ".f-root{display:flex}"}}
            put(self.post, spec)
            with patch.dict(os.environ, NODE_OPTIONS='--require "%s"' % block.as_posix()):
                run = self.cli("from-post", "--spec", self.post, "--out", self.out / preset[:4])
            self.assertEqual([p["id"] for p in run["skipped"]], ["s03"], preset)
            self.assertIn("Claude Code", run["skipped"][0]["reason"])
            doc = read(Path(run["file"]))
            self.assertEqual(doc["base"], preset)
            self.assertFalse([t for t in doc["templates"] if t["id"].startswith("own-")])
            self.cli("demo", "--file", run["file"], "--brand", self.profile, "--out", Path(run["file"]).parent)
            self.cli("save", "--slug", self.slug, "--file", run["file"], "--approved", run["look"], "--via", "page")

    def test_long_bound_title_and_numbered_page_recovery(self):
        spec = read(self.post)
        for index, key in enumerate(("title", "headline"), 1):
            spec["slides"][index] = dict(id=f"s0{index+1}", n=index+1, type="step" if key == "title" else "rehook",
                free={"html": '<div class="f-root"><h2 data-field="%s"></h2></div>' % key})
            spec["slides"][index][key] = "x" * (155 if key == "title" else 180)
        doc, skipped = tool.recover(spec)
        self.assertFalse(skipped)
        self.assertEqual(doc["templates"][0]["limits"]["title"], 160)
        self.assertGreaterEqual(doc["templates"][1]["limits"]["title"], 180)
        tool.demo(tool.argparse.Namespace(spec=None, out=self.out), doc, {}, self.brand, {})

    def test_recover_a_compiled_numbered_template(self):
        spec = read(self.post)
        sl = {"id": "s02", "n": 2, "type": "summary", "bullets": ["Water", "Soil"],
              "free": {"html": '<div class="f-root">' + "".join(
                  f'<div class="f-row"><span class="f-index">{i+1}</span><p data-field="bullets.{i}"></p></div>'
                  for i in range(2)) + '</div>'}}
        spec["slides"][1] = sl
        doc, skipped = tool.recover(spec)
        self.assertFalse(skipped)
        del sl["free"]
        compiled, _ = I.compile_post(spec, doc)
        self.assertIn('::before', compiled["slides"][1]["free"]["css"])
        again, rejected = tool.recover(compiled)
        self.assertFalse(rejected)
        self.assertEqual(again["templates"], doc["templates"])
        compiled["slides"][1]["free"]["css"] += '.f-index::before{content:"not bound"}'
        self.assertIn("s02", tool.recover(compiled)[1])

    def test_home_preserves_original_newlines_and_checks_custom_asset_bytes(self):
        from base64 import b64encode
        doc = self.propose("--logo", self.logo)
        doc["chrome"]["logo"] = doc["assets"][0]["id"] = "custom-mark"
        put(self.draft, doc)
        self.preview_and_save()
        self.saved.write_bytes(self.saved.read_bytes().replace(b"\n", b"\r\n"))
        brand = read(self.profile)
        payload = tool.home_block(self.profile, brand)
        target = self.root / "new" / "brand.json"
        tool.restore_home(payload, target, brand)
        with self.subTest("original bytes"):
            self.assertEqual(self.saved.read_bytes(), tool.identity_path(target).read_bytes())
        payload["pictures"]["custom-mark"] = "data:image/png;base64," + b64encode(png(True)).decode()
        with self.subTest("tamper"), self.assertRaises(art.Refusal):
            tool.restore_home(payload, self.root / "other" / "brand.json", brand)

    def test_preset_preview_uses_the_saved_page(self):
        spec = read(self.post)
        spec["slides"][1] = {"id": "s02", "n": 2, "type": "step", "title": "Plan for the morning",
            "body": "One step at a time, beginning with your most important task of the day",
            "free": {"html": '<div class="f-root"><h2 data-field="title"></h2><p data-field="body"></p></div>'}}
        doc, _ = tool.recover(spec)
        preview = tool.home_preview(doc, self.brand, {})
        self.assertTrue(preview["slides"][1].get("free", {}).get("from", "").startswith("own-s02:"))
        self.assertEqual(len(preview["slides"]), 3)
