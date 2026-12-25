"""The page a week of posts is reviewed on: what build_studio.py --week puts on it and what it leaves out, and the page's own words.

Run: python -m unittest discover -s tests/unit/py -p "test_week_page.py"
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import re
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest.mock import patch

import b7_support as support

REPO = Path(__file__).resolve().parents[3]
SKILL = REPO / "plugins" / "carousel-studio" / "skills" / "carousel-design"
STRINGS = SKILL / "runtime" / "ui-strings-week.json"
DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")
OWNER_STRINGS = ("محمد عبده", "Mohamed Abdou", "mohamed.abdou90", "mohamedabdou", "pyraai")
PNG = b"\x89PNG\r\n\x1a\n"
BRAND = {"schemaVersion": 1, "id": "brand-raihan-0001", "slug": "raihan", "name": "محمصة ريحان", "locale": {"dialect": "eg", "digits": "western"},
         "strategy": {"goal": "SECRET-GOAL"}, "audience": {"persona": "SECRET-PERSONA"}}


def setUpModule():
    global BUILDER, page_, lint  # noqa: PLW0603
    BUILDER = support.load_script("carousel-design", "build_studio.py", "build_studio_week_under_test")
    from _cs import lint, week_page as page_  # noqa: PLC0415


def tearDownModule():
    support.cleanup()


class PageCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.brand = self.put("brands/raihan/brand.json", BRAND)
        self.asked, self.film = [], b"small film"

        def helper(task, data):
            self.asked.append((task, sorted(data)))
            return {name: base64.b64encode(b"webp of " + (Path(value).read_bytes() if task == "pages" else b"logo")).decode() for name, value in data.items()}

        def run(command, **_):
            if self.film is None:
                raise FileNotFoundError("ffmpeg")
            Path(command[-1]).write_bytes(self.film)

        self.enterContext(patch.object(page_.studio_page, "helper", helper))
        self.enterContext(patch.object(page_.subprocess, "run", run))

    def put(self, name, data):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data) if isinstance(data, bytes) else file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return file

    def picture(self, name, words=""):
        return str(self.put(f"kit/{name}.png", PNG + (words or name).encode()))

    def week(self, *posts, **more):
        return self.put("week/week.json", {"week": "2026-12-26", "round": 1, "dates": "27 إلى 31 ديسمبر", "posts": list(posts), **more})

    def post(self, **more):
        return {"slot": "w5-1", "v": "v1", "day": "الأحد 27", "when": "8:30 بالليل", "title": "ليه قهوتك بتطلع مرة؟", "caption": {"text": "كلام"},
                "slides": [{"id": "s01", "alt": "الغلاف", "file": self.picture("one")}, {"id": "s02", "alt": "التانية", "file": self.picture("two")}], **more}

    def build(self, file, *args):
        out, err = io.StringIO(), io.StringIO()
        target = self.root / "week.html"
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = BUILDER.main(["--week", str(file), "--brand", str(self.brand), "--no-validate", "--out", str(target), "--format", "json", *args])
        return code, target.read_text(encoding="utf-8") if target.is_file() else "", err.getvalue()

    def data(self, page, block):
        return json.loads(re.search(r'<script type="application/json" id="' + block + r'">(.*?)</script>', page, re.S)[1])

    def built(self, *posts, **more):
        code, page, err = self.build(self.week(*posts, **more))
        self.assertEqual((code, err), (0, ""))
        return page


class Page(PageCase):
    def test_the_page_carries_what_was_listed_and_nothing_else(self):
        post = self.post(code="SECRET-CODE", post="SECRET-FOLDER", check=["راجع الرقم", 7], caption={"before": "الحساب", "text": "كلام", "route": "SECRET-ROUTE"})
        post["slides"][0]["words"] = "SECRET-WORDS"
        page = self.built(post, notes="SECRET-NOTES")
        self.assertNotIn("SECRET", page)
        self.assertNotIn(self.root.name, page, "no path of this computer")
        week = self.data(page, "cs-week")
        self.assertEqual(sorted(week), ["dates", "posts", "round", "week"])
        self.assertEqual(week["posts"][0]["check"], ["راجع الرقم"])
        self.assertEqual(week["posts"][0]["caption"], {"before": "الحساب", "text": "كلام"})
        self.assertEqual(self.data(page, "cs-brand"), {"name": "محمصة ريحان", "logo": ""})
        shown = self.data(page, "cs-week-pictures")
        self.assertEqual([shown[s["pic"]] for s in week["posts"][0]["slides"]], ["data:image/webp;base64," + base64.b64encode(b"webp of " + PNG + n).decode() for n in (b"one", b"two")])

    def test_it_is_a_page_that_can_be_published(self):
        page = self.built(self.post())
        self.assertNotRegex(page, r"<!--CS:|\{\{(t|js|dir|lang)")
        self.assertNotRegex(page, r"(?i)<!doctype|<html|<body")
        self.assertNotRegex(page, r"(?i)(src|href)=[\"']https?:")
        self.assertRegex(page, r'</title>\s*<meta name="claude:search" content="[^"]{20,}">')
        self.assertIn("محمصة ريحان", re.search(r"<title>(.*?)</title>", page)[1])
        whole = self.build(self.week(self.post()), "--standalone")[1]
        self.assertTrue(whole.startswith('<!doctype html>\n<html lang="ar" dir="rtl">'))

    def test_a_change_is_shown_beside_what_was_there(self):
        first = self.data(self.built(self.post()), "cs-week")["posts"][0]["slides"]
        post = self.post()
        post["slides"][0].update(file=self.picture("new one"), was=first[0]["pic"], note="كبّر الرقم")
        post["slides"][1].update(file=self.picture("new two"), was="0123456789abcdef")
        self.asked.clear()
        page = self.built(post, round=2)
        one, two = self.data(page, "cs-week")["posts"][0]["slides"]
        self.assertEqual((one["was"], one["note"], one["was"] in self.data(page, "cs-week-pictures")), (first[0]["pic"], "كبّر الرقم", True))
        self.assertEqual(("was" in two, two["changed"]), (False, True), "the picture they saw is not on this computer any more")
        self.assertEqual(len(self.asked[0][1]), 2, "only the new pictures are prepared again")

    def test_a_slide_that_left_is_shown_as_it_was(self):
        first = self.data(self.built(self.post()), "cs-week")["posts"][0]["slides"][1]["pic"]
        post = self.post(gone=[{"id": "s02", "n": 2, "was": first, "note": "احذفه", "secret": "x"}, {"id": "s03", "n": 3, "was": "0123456789abcdef"}])
        post["slides"].pop()
        page = self.built(post)
        self.assertEqual(self.data(page, "cs-week")["posts"][0]["gone"], [{"id": "s02", "n": 2, "was": first, "note": "احذفه"}, {"id": "s03", "n": 3}])
        self.assertIn(first, self.data(page, "cs-week-pictures"))

    def test_the_page_knows_what_the_chat_did_with_the_last_answer(self):
        row = {"v": "v0", "at": 1766685600000, "notes": {"s01": "أقصر", "s02": 5}, "secret": "x"}
        shown = lambda row: self.data(self.built(self.post(**{"from": row})), "cs-week")["posts"][0].get("from")
        self.assertEqual(shown(row), {"v": "v0", "at": 1766685600000, "notes": {"s01": "أقصر"}})
        self.assertEqual(shown({"v": "v0", "at": 0}), {"v": "v0", "at": 0, "notes": {}}, "it heard nothing: all that was done there goes on")
        self.assertEqual([shown(bad) for bad in ("v0", {"v": 5, "at": 1}, {"v": "v0", "at": "1"}, {"v": "v0", "at": True}, {"at": 1})], [None] * 5)

    def test_a_slide_that_did_not_change_is_not_called_new(self):
        first = self.data(self.built(self.post()), "cs-week")["posts"][0]["slides"][0]["pic"]
        post = self.post()
        post["slides"][0]["was"] = first
        self.assertEqual({"was", "changed"} & set(self.data(self.built(post), "cs-week")["posts"][0]["slides"][0]), set())

    def test_the_cover_moves_and_stands_still_without_ffmpeg(self):
        post = self.post()
        post["slides"][0]["clip"] = str(self.put("kit/01-cover.mp4", b"a film"))
        self.film = None
        page = self.built(post)
        self.assertNotIn("clip", self.data(page, "cs-week")["posts"][0]["slides"][0])
        self.film = b"small film"
        page = self.built(post)
        clip = self.data(page, "cs-week")["posts"][0]["slides"][0]["clip"]
        self.assertEqual(self.data(page, "cs-week-pictures")[clip], "data:video/mp4;base64," + base64.b64encode(b"small film").decode())

    def test_the_logo_is_the_one_of_the_saved_look(self):
        logo = "data:image/png;base64,AAAA"
        self.put("brands/raihan/brand.json", dict(BRAND, visual={"logo": {"dataUri": logo}}))
        small = "data:image/webp;base64," + base64.b64encode(b"webp of logo").decode()
        self.assertEqual(self.data(self.built(self.post()), "cs-brand")["logo"], small)
        self.put("brands/raihan/brand.json", dict(BRAND, ext={"identity": {"rev": 1}}))
        self.put("brands/raihan/identity/logo.svg", b"<svg/>")
        self.put("brands/raihan/identity/identity.json", {"chrome": {"logo": "a1"}, "assets": [{"id": "a1", "file": "logo.svg", "mime": "image/svg+xml"}]})
        self.assertEqual(self.data(self.built(self.post()), "cs-brand")["logo"], small)
        self.put("brands/raihan/identity/identity.json", {"chrome": {"logo": "a1"}, "assets": [{"id": "a1", "file": "../../../week/week.json", "mime": "image/svg+xml"}]})
        self.assertNotEqual(self.build(self.week(self.post()))[0], 0, "a look only names files of its own folder")

    def test_what_cannot_be_shown_is_refused(self):
        none = self.post()
        none["slides"][1]["file"] = str(self.root / "kit" / "gone.png")
        for name, posts in (("no picture", [none]), ("no slides", [self.post(slides=[])]), ("no day", [self.post(day="")]), ("no posts", [])):
            with self.subTest(name):
                code, _, err = self.build(self.week(*posts))
                self.assertEqual((code, "cs-error: E_SCHEMA" in err), (2, True), err)
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            self.assertEqual(BUILDER.main(["--week", str(self.week(self.post()))]), 64, "it needs the brand")
            self.assertEqual(BUILDER.main(["--week", "x", "--view", "design"]), 64)


class Live(PageCase):
    """A post made where no browser can export it: the page carries what the engine needs, and draws the slides itself."""

    DRAWING = "data:image/png;base64," + base64.b64encode(PNG + b"a drawing").decode()

    def setUp(self):
        super().setUp()
        example = lambda name: json.loads((REPO / "docs" / "examples" / name).read_text(encoding="utf-8"))
        self.put("brands/raihan/brand.json", dict(example("brand.example.json"), name="محمصة ريحان", strategy={"goal": "SECRET-GOAL"}, audience={"persona": "SECRET-PERSONA"}))
        self.spec = example("spec.example.json")
        self.spec["assets"] = [{"id": "draw-1", "kind": "image", "mime": "image/png", "ref": self.DRAWING}]
        self.spec["slides"][0]["media"] = {"slot": "photo", "assetId": "draw-1"}

    def live(self, slot="w5-1", spec=None, **more):
        file = self.put(f"posts/{slot}/spec.json", spec or self.spec)
        return {"slot": slot, "v": "v1", "day": "الأحد 27", "title": "6 أدوات ببلاش", "caption": {"text": "كلام"}, "spec": str(file),
                "slides": [{"id": s["id"], "alt": f"وصف {s['id']}"} for s in self.spec["slides"]], **more}

    def chunks(self, page):
        return re.findall(r'<script id="cs-chunk-([a-z-]+)">', page)

    def test_the_page_carries_the_post_and_the_engine_that_draws_it(self):
        page = self.built(self.live())
        self.assertEqual(self.chunks(page), ["core", "qa", "art", "visual", "week"])
        self.assertEqual((self.asked, self.data(page, "cs-week-pictures")), ([], {}), "no picture was made")
        live = self.data(page, "cs-week-live")
        self.assertEqual([s["id"] for s in live["posts"]["w5-1"]["spec"]["slides"]], [s["id"] for s in self.spec["slides"]])
        self.assertEqual([p["id"] for p in self.data(page, "cs-presets")], ["swiss"], "only the look it wears")
        self.assertNotIn("SECRET", page, "the brand as a Studio page carries it")
        self.assertNotIn(self.root.name, page, "no path of this computer")
        week = self.data(page, "cs-week")["posts"][0]
        self.assertEqual((week["slides"][0], "spec" in week), ({"id": "s01", "alt": "وصف s01"}, False))
        self.assertNotRegex(page, r"(?i)(src|href)=[\"']https?:")

    def test_a_page_of_pictures_alone_carries_no_engine(self):
        page = self.built(self.post())
        self.assertEqual((self.chunks(page), [b for b in ("cs-week-live", "cs-presets", "cs-rules") if f'id="{b}"' in page]), (["week"], []))

    def test_a_post_with_pictures_can_be_changed_on_the_page(self):
        first = self.data(self.built(self.post()), "cs-week")["posts"][0]["slides"][0]["pic"]
        post = self.post(source=self.live()["spec"])
        post["slides"][0].update(file=self.picture("new one"), was=first)
        page = self.built(post, round=2)
        self.assertEqual(self.chunks(page), ["core", "qa", "art", "visual", "week"])
        slides, live = self.data(page, "cs-week")["posts"][0]["slides"], self.data(page, "cs-week-live")
        self.assertEqual([slides[0]["was"], {s["pic"] for s in slides} | {first}], [first, set(self.data(page, "cs-week-pictures"))], "it shows its pictures until something changes")
        self.assertEqual((sorted(live["posts"]["w5-1"]), live["posts"]["w5-1"]["spec"]["slides"][1]["id"]), (["brand", "spec"], "s02"))
        self.assertNotIn("SECRET", page)
        self.assertNotIn(self.root.name, page)

    def test_what_the_page_asks_the_host_for(self):
        file = self.week(self.post(source=self.live()["spec"]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(BUILDER.main(["--week", str(file), "--brand", str(self.brand), "--no-validate", "--out", str(self.root / "week.html"), "--format", "json"]), 0)
        asks = json.loads(out.getvalue())["capabilities"]
        self.assertEqual(sorted(asks), ["comments", "db", "sample"], "to write in the chat, to keep the answers and to understand a note")
        self.assertEqual({(r["read"], r["write"]) for r in asks["db"]["rules"]}, {("admin", "admin")}, "whoever only opens the page never reads the answers")

    def test_a_week_may_have_both(self):
        page = self.built(self.live(), self.post(slot="w5-2"))
        self.assertEqual(list(self.data(page, "cs-week-live")["posts"]), ["w5-1"])
        self.assertEqual(len(self.data(page, "cs-week-pictures")), 2)

    def test_what_was_there_is_drawn_too_and_a_picture_is_kept_once(self):
        old = self.put("week/pages/w5-1-v1.json", self.spec)
        now = json.loads(json.dumps(self.spec))
        now["slides"][3]["body"] = "كلام أقصر"
        post = self.live(spec=now, old=str(old))
        post["slides"][3].update(was="0123456789abcdef", note="أقصر")
        page = self.built(post, self.live("w5-2"), round=2)
        live, row = self.data(page, "cs-week-live"), self.data(page, "cs-week")["posts"][0]["slides"][3]
        self.assertEqual((row["was"], row["note"]), ("old", "أقصر"))
        self.assertEqual([live["posts"]["w5-1"][k]["slides"][3]["body"] for k in ("old", "spec")], [self.spec["slides"][3]["body"], "كلام أقصر"])
        self.assertEqual((list(live["pictures"].values()), len(live["brands"]), page.count(self.DRAWING)), ([self.DRAWING], 1, 1))
        self.assertEqual({a["ref"] for p in live["posts"].values() for s in (p["spec"], p.get("old")) if s for a in s["assets"]}, set(live["pictures"]))
        old.unlink()
        self.assertEqual(self.data(self.built(post, round=2), "cs-week")["posts"][0]["slides"][3].get("changed"), True, "what they saw is not on this computer any more")

    def test_a_post_that_cannot_be_drawn_is_refused(self):
        gone = self.live()
        Path(gone["spec"]).unlink()
        self.assertNotEqual(self.build(self.week(gone))[0], 0)
        code, _, err = self.build(self.week(self.live(spec=dict(self.spec, style={"presetId": "nolook@1.0"}))))
        self.assertEqual((code == 0, "nolook" in err), (False, True), err)


class Words(unittest.TestCase):
    """The page speaks the creator's dialect, under the rules of every other word of the Studio."""

    @classmethod
    def setUpClass(cls):
        cls.raw = STRINGS.read_text(encoding="utf-8")
        cls.doc = json.loads(cls.raw)
        cls.rows = [(key, dialect, text) for key, entry in cls.doc["strings"].items() for dialect, value in entry.items()
                    for text in (value.values() if isinstance(value, dict) else [value])]

    def test_shape(self):
        strings = self.doc["strings"]
        self.assertEqual(self.raw, json.dumps({"schemaVersion": 1, "dataVersion": "1.0.0", "strings": {k: strings[k] for k in sorted(strings)}}, ensure_ascii=False, indent=1) + "\n")
        for key, entry in strings.items():
            self.assertTrue(key.startswith("week."), key)
            self.assertEqual(sorted(entry), sorted(DIALECTS), key)
        for other in SKILL.glob("runtime/ui-strings*.json"):
            if other != STRINGS:
                self.assertEqual(set(strings) & set(json.loads(other.read_text(encoding="utf-8"))["strings"]), set(), other.name)

    def test_every_word_is_used_and_every_word_used_exists(self):
        code = "".join(f.read_text(encoding="utf-8") for f in (REPO / "src" / "week").glob("*.js")) + (SKILL / "templates" / "week.html").read_text(encoding="utf-8")
        used = set(re.findall(r"""["':](week\.[a-z.-]*[a-z])["'}]""", code)) | {"week.reply." + said for said in ("ok", "edit", "open")}
        self.assertEqual(set(self.doc["strings"]) - used, set(), "nobody shows these")
        self.assertEqual(used - set(self.doc["strings"]), set())

    def test_placeholders_agree(self):
        for key, entry in self.doc["strings"].items():
            names = {d: {m for text in (v.values() if isinstance(v, dict) else [v]) for m in re.findall(r"\{(\w+)\}", text)} for d, v in entry.items()}
            self.assertEqual(len({tuple(sorted(n)) for n in names.values()}), 1, f"{key}: {names}")

    def test_the_proofreading_rules_hold(self):
        for key, dialect, text in self.rows:
            with self.subTest(f"{key}/{dialect}"):
                filled = re.sub(r"\{(\w+)\}", lambda m: {"day": "الأحد 27", "days": "الأحد 27", "what": "تمام", "dates": "27 ديسمبر", "a": "تمام", "b": "تعديل"}.get(m[1], "3"), text) if dialect != "en" else text
                self.assertEqual([i["rule"] for i in lint.lint_text(filled, dialect=dialect, digits="western") if i["sev"] in ("BLOCK", "FIX")], [])
                self.assertEqual((text, "  " in text, "\n" in text), (text.strip(), False, False))
                self.assertNotRegex(text, "[<>&٠-٩]|https?:")
                self.assertFalse([o for o in OWNER_STRINGS if o in text])
                if dialect == "en":
                    self.assertNotRegex(text, "[؀-ۿ]")
                else:
                    self.assertNotRegex(text, "[?;]|ـ(?![A-Za-z])")
                    self.assertLessEqual({c for c in text if unicodedata.category(c) == "Mn"}, {"ّ", "ً"})


if __name__ == "__main__":
    unittest.main()
