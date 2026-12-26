"""One-message handoff against actual lint programs, local kit fingerprints and sealed slide files."""
import contextlib
import io
import json
import re
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest

import b7_support as support
from test_publish_kit import png, jpeg, ok_gate


def setUpModule():
    global board, publish, qa
    board = support.load_script("carousel-create", "board_check.py")
    from _cs import publish, qa


def tearDownModule():
    support.cleanup()


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def invoke(func, args):
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        rc = func([str(a) for a in args])
    return rc, output.getvalue()


class RecipeTests(unittest.TestCase):
    def recipe(self):
        recipe = support.SKILLS / "carousel-create/references/one-message.md"
        self.assertLessEqual(recipe.stat().st_size, 8000)
        return recipe.read_text(encoding="utf8")

    def test_run_documented_delivery_in_order(self):
        recipe = self.recipe()
        section = recipe.split("## 7")[1]
        commands = re.findall(r"`(python [^\x60]+)`", section)
        steps = ("publish_kit.py handoff", "publish_kit.py card --for-approval", "delivery.py")
        order = [next(i for i, cmd in enumerate(commands) if step in cmd) for step in steps]
        self.assertEqual(order, sorted(order))
        self.assertIn("--format json", commands[order[1]])
        self.assertRegex(recipe, r"(?i)exit 1[^.]*expected")

    def test_one_recipe_list_and_review_instructions(self):
        recipe = self.recipe()
        self.assertRegex(recipe, r"team_budget.py --post W --lane one report")
        self.assertIn("--not s03=hand", recipe)
        self.assertRegex(recipe, r"42 ?px")
        row = next(line for line in recipe.splitlines() if line.startswith("| List"))
        self.assertIn('type:"step"', row)
        # Run the described fill against a parsed item. The List page comes from title + items.
        builder = support.load_module(support.SKILLS / "carousel-create/scripts/script_to_spec.py", "recipe_builder")
        section = builder.parse_section(["Slide 3 — أدوات المكتب"], "western", [], False)
        slide = dict(builder.content_slide(section), id="s03")
        self.assertEqual(slide["type"], "item")
        spec = {"slides": [slide]}
        validator = support.load_module(support.SKILLS / "carousel-create/scripts/validate.py", "recipe_validator")
        self.assertIn("/slides/0/body", [f["path"] for f in validator.structure_checks(spec, "script")])
        items = [{"title": "قلم", "text": "اكتب الفكرة"}, {"title": "دفتر", "text": "سجّل الموعد"}]
        builder.apply_fill(spec, {"edits": {"s03": {"type": "step", "body": None, "items": items}}})
        self.assertFalse([f for f in validator.structure_checks(spec, "script") if f["path"].startswith("/slides/0/")])
        self.assertEqual((slide["title"], slide["items"]), ("أدوات المكتب", items))


class Post(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.post = Path(tmp.name)
        self.file = self.post / "spec.json"
        self.brand = {"slug": "paper-tray", "locale": {"uiDialect": "eg"}}
        self.brand_file = self.post / "brand.json"
        save(self.brand_file, self.brand)
        self.spec = {
            "id": "post-20261223-0001", "mode": "fast", "format": "carousel", "rev": 1, "brand": {"slug": "paper-tray"},
            "locale": {"dialect": "eg", "digits": "western"}, "slides": [
                {"id": "s01", "type": "cover", "headline": "فين ورقك؟"},
                {"id": "s02", "type": "rehook", "headline": "ابدأ بالدرج"},
                {"id": "s03", "type": "item", "title": "خصص ملف", "body": "حط فيه ورق البنك"},
                {"id": "s04", "type": "item", "title": "رتب الفواتير"},
                {"id": "s05", "type": "closing", "title": "احفظ الخطوات"}],
            "hook": {"alternates": [{"cover": "مين أخد ورقك؟"}, {"cover": "السر في الدرج"}]},
            "captionPack": {"firstLine": "جرب الفكرة دي", "body": "افصل ورقك حسب استخدامه", "hashtags": ["#ترتيب"],
                            "perSlide": ["ورق"] * 5},
            "ext": {"teamLog": [{"k": "director", "t": "بدأنا بسؤال عشان القارئ يفتكر آخر فاتورة"},
                                {"k": "editor", "t": "PASS"}, {"k": "design", "t": "كبرنا الصورة عشان التفاصيل تبان"}]},
        }
        self.ext = self.spec["ext"]
        self.names = ["01-cover.png", "02.png", "03.png", "04.png", "05.png"]
        self.review = self.post / "review-one.md"
        self.kit = self.post / "kit"
        self.budget = self.post / "team-budget.json"
        save(self.budget, {"lane": "one", "rounds": [{"name": "post"}], "dispatches": []})
        self.report = {"specId": self.spec["id"], "checkpoint": "exported", "status": "pass", "results": [],
                       "counts": {"fix": 0, "block": 0}, "stats": {"gates": dict.fromkeys(
                           "C1 C2 C3 C4 C5 C6 C7 C8 C9 C10 O1 N1 B1 B2 SRC1 SEN1 SS1 D1 D2 D3 D4 D5 D6 D7 D8 T1 A1 V1 X1".split(), 1)}}

    def export(self, video=False):
        stage = self.post / ".kit-staging"
        save(stage / "qa-report.json", self.report)
        pic = png()
        for row in publish.expected_names(self.spec, ["3x4", "4x5"], video):
            path = stage / row["path"]
            path.parent.mkdir(exist_ok=True)
            path.write_bytes({"png": pic, "jpeg": jpeg(), "mp4": b"\x00\x00\x00\x18ftypisom" + bytes(85)}[row["kind"]])
        (stage / "contact-sheet.png").write_bytes(pic)
        (stage / "caption.txt").write_text(qa.assemble_caption(self.spec), encoding="utf-8")
        (stage / "slide-captions.txt").write_text("".join("%02d: %s\n" % item for item in enumerate(self.spec["captionPack"]["perSlide"], 1)), encoding="utf-8")
        written = [p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()]
        manifest = publish.seal(self.post, self.spec, self.brand, stage, written, formats=("png", "jpeg", "qa"),
                                video=video, video_gate=ok_gate)
        self.assertFalse([c for c in manifest["checks"] if c["state"] == "red" and c["id"] != "qa-block"], manifest["checks"])
        self.opened(self.names)

    def opened(self, names, sealed=True):
        self.review.write_text("فتحت: " + "، ".join(names), encoding="utf-8")
        if sealed:
            board.seal_verdict(self.review)


class BoardTests(Post):
    def setUp(self):
        super().setUp()
        self.brand["ext"] = {"coverKind": "still"}
        save(self.brand_file, self.brand)

    def test_moving_cover_is_the_default_and_a_still_is_a_real_opt_out(self):
        self.brand.pop("ext")
        save(self.brand_file, self.brand)
        self.export()
        self.check("moving cover")
        self.export(video=True)
        self.check()
        self.brand["ext"] = {"coverKind": "still"}
        save(self.brand_file, self.brand)
        self.check("still cover")

    def check(self, expected=None, *more):
        save(self.file, self.spec)
        self.assertIn("one", board.STAGES)
        rc, msg = invoke(board.main, ["--spec", self.file, "--stage", "one", *more])
        if expected:
            self.assertNotEqual(rc, 0, msg)
            self.assertIn(expected, msg)
        else:
            self.assertEqual(rc, 0, msg)

    def test_accepts_without_qa_panel_or_reviewer_and_ignores_revision_only_changes(self):
        self.export()
        self.spec.update(rev=4, approvals={"script": {"via": "chat"}, "design": {"via": "chat"}})
        self.check()

    def test_current_script_brand_and_files_required(self):
        self.check("export")
        self.export()
        self.spec["slides"][1]["headline"] += " الأول"
        self.check("export")
        self.spec["slides"][1]["headline"] = "ابدأ بالدرج"
        save(self.brand_file, dict(self.brand, name="Another brand"))
        self.check("export")
        save(self.brand_file, self.brand)
        (self.kit / "3x4/03.png").write_bytes(b"changed")
        self.opened(self.names)
        self.check("export")

    def test_full_export_only_and_no_block_even_with_a_note(self):
        self.report["stats"]["gates"].pop("D2")
        self.export()
        self.check("export")
        self.report["stats"]["gates"]["D2"] = 1
        self.report["results"] = [{"sev": "BLOCK", "rule": "D2.crop", "slide": "s03"}]
        self.ext["openNotes"] = ["عنوان سلايد 3 طويل شوية"]
        self.export()
        self.check("BLOCK")

    def test_only_actual_fixes_in_report_order_up_to_three_in_plain_language(self):
        self.report.update(status="fix", results=[{"sev": "FIX", "rule": "D3.title", "slide": "s03"}])
        self.report["counts"]["fix"] = 1
        self.export()
        self.check("openNotes")
        for invalid in (["D3.title@s03"], [" "], ["عنوان سلايد 2 طويل شوية"], ["عنوان طويل"] * 4):
            self.ext["openNotes"] = invalid
            self.check("openNotes")
        self.ext["openNotes"] = ["عنوان سلايد 3 طويل شوية"]
        self.check()
        self.report["results"].append({"sev": "FIX", "rule": "D4.width", "slide": "s03"})
        self.report["counts"]["fix"] = 2
        self.export()
        self.check("openNotes")

    def test_one_note_per_slide_and_rule_keeps_raw_count_integrity(self):
        row = {"sev": "FIX", "rule": "D2.text-padding", "slide": "s03"}
        self.report.update(status="fix", results=[row, dict(row), dict(row, slide="s04")])
        self.report["counts"]["fix"] = 3
        self.ext["openNotes"] = ["راجع مسافة الشريحة 3", "راجع مسافة الشريحة 4"]
        self.export()
        self.check()
        self.ext["openNotes"].reverse()
        self.check("T16")
        self.report["counts"]["fix"] = 2
        self.ext["openNotes"].reverse()
        self.export()
        self.check("T16")

    def test_director_must_open_and_seal_all_current_slides(self):
        self.export()
        self.review.unlink()
        self.check("فتحت")
        self.opened(self.names[:-1])
        self.check("T10")
        self.opened(self.names, False)
        self.check("T11")
        self.opened(self.names)
        self.review.write_text(self.review.read_text(encoding="utf-8").replace("03.png:", "03.png:abcd"), encoding="utf-8")
        self.check("T10")

    def test_a_seal_forgets_the_picture_of_a_slide_that_left(self):
        self.export()
        self.opened([*self.names, "09.png"], False)
        self.check("T10")
        board.seal_verdict(self.review)
        self.check(None)
        line = self.review.read_text(encoding="utf-8")
        self.assertNotIn("09.png", line)
        self.assertEqual([n for n, h in board.LISTED.findall(line) if h], self.names)

    def test_where_no_browser_can_export_everything_else_is_still_checked(self):
        self.check("export")
        self.check(None, "--no-export")
        self.spec["slides"][2]["body"] = "الربح زاد 45%"
        self.check("45", "--no-export")
        self.spec["slides"][2]["body"] = "جملة  فيها مسافتين"
        self.check("ortho_lint", "--no-export")
        self.spec["slides"][2]["body"] = "حط فيه ورق البنك"
        self.ext["teamLog"][1]["t"] = "VETO"
        self.check("PASS", "--no-export")

    def test_unrelated_number_cannot_clear_a_figure(self):
        self.spec["slides"][2]["body"] = "الربح زاد 45%"
        self.spec["claims"] = [{"where": "s03.body", "text": "الربح زاد 45%", "kind": "number", "status": "official",
                                "source": {"title": "مبيعات", "url": "https://paper.example", "quote": "الربح زاد 15%"}}]
        self.export()
        self.check("45")

    def test_only_three_decisions_and_editor_pass(self):
        self.export()
        self.ext["teamLog"][1]["t"] = "VETO"
        self.check("PASS")
        self.ext["teamLog"][1]["t"] = "PASS"
        self.ext["teamLog"].append({"k": "pitch", "t": "unused"})
        self.check("T99")
        self.ext["teamLog"] = self.ext["teamLog"][1:3]
        self.check("T97")

    def test_two_real_proofreaders(self):
        for body, tool in [("جملة  فيها مسافتين", "ortho_lint"), ("النص ٧", "bidi_lint")]:
            self.spec["slides"][2]["body"] = body
            self.export()
            self.check(tool)

    def test_numeric_claim_needs_matching_evidence_or_actual_creator_words(self):
        body = "التكلفة نزلت 37%"
        self.spec["slides"][2]["body"] = body
        self.export()
        self.check("37")
        self.spec["claims"] = [{"where": "s03.body", "text": body, "kind": "number", "status": "creator-word",
                                "review": "confirmed", "decidedBy": "creator", "creatorWords": ""}]
        self.check("37")
        self.spec["claims"][0]["creatorWords"] = body
        self.check()
        self.spec.pop("claims")
        self.spec["sources"] = [{"id": "src-a", "kind": "url", "ref": "https://paper.example", "verified": True,
                                 "location": "تقرير الورق", "excerpt": "7%"}]
        self.spec["slides"][2]["sourceIds"] = ["src-a"]
        self.check("37")
        self.spec["sources"][0]["excerpt"] = body
        self.check()

    def test_wrong_or_missing_lane_record(self):
        self.export()
        self.budget.unlink()
        self.check("team-budget")
        save(self.budget, {"lane": "fast", "rounds": [], "dispatches": []})
        self.check("team-budget")


class DayWords(unittest.TestCase):
    """The words that lean on a day. The list is read by the model, so a line too many costs little and a missed one goes out wrong."""
    FOUND = {
        "eg": [("تعالى النهارده وبكره كمان", ["النهارده", "وبكره"]), ("استناه لبكرة", ["لبكرة"]), ("إنهاردة آخر يوم", ["إنهاردة", "آخر يوم"]),
               ("كان معانا امبارح", ["امبارح"]), ("العرض الأسبوع ده بس", ["الأسبوع ده"]), ("نتقابل الأسبوع اللي جاي", ["الأسبوع اللي جاي"]),
               ("نفتح يوم الحد", ["يوم الحد"]), ("الاتنين الجاي عندنا مفاجأة", ["الاتنين الجاي"]), ("الخميس بالليل", ["الخميس"]),
               ("من 28 ديسمبر لـ ٣ يناير", ["28 ديسمبر", "٣ يناير"]), ("لحد 5/1", ["لحد 5/1"]), ("فاضل ٣ أيام", ["فاضل ٣ أيام"]),
               ("فاضلك يومين وتقفل", ["فاضلك يومين"]), ("جهّز بيتك لرمضان", ["لرمضان"]), ("السنة الجديدة تبدأ وكله قاعد", ["السنة الجديدة"]),
               ("صلّحُه اللّيلة", ["اللّيلة"]), ("الشركة أعلنت من يومين", ["من يومين"]), ("الليلادي", ["الليلادي"])],
        "gulf": [("تعال اليوم", ["اليوم"]), ("عرض هاليوم بس", ["هاليوم"]), ("باجر نفتح، وباكر نسكر", ["باجر", "وباكر"]), ("هالأسبوع غير", ["هالأسبوع"]),
                 ("الأسبوع القادم", ["الأسبوع القادم"]), ("نشوفك هالليلة", ["هالليلة"]), ("أمس وصلت", ["أمس"]), ("اليوم الوطني", ["اليوم الوطني"])],
        "levant": [("بكرا منفتح", ["بكرا"]), ("مبارح وصلت", ["مبارح"]), ("ضايل يومين", ["ضايل يومين"]), ("لحد 3 كانون الثاني", ["3 كانون الثاني"]),
                   ("الجمعة الجاية", ["الجمعة الجاية"])],
        "msa-white": [("ابدأ اليوم وليس غدًا", ["اليوم", "غدًا"]), ("هذا الأسبوع فقط", ["هذا الأسبوع"]), ("ينتهي في نهاية الشهر", ["نهاية الشهر"]),
                      ("يوم الثلاثاء المقبل", ["يوم الثلاثاء المقبل"]), ("بقي ٤٨ ساعة", ["بقي ٤٨ ساعة"])],
        "en": [("Do it tonight, not tomorrow", ["tonight", "tomorrow"]), ("Next week we open", ["Next week"]), ("See you Sunday", ["Sunday"]),
               ("Until 5 January", ["5 January"]), ("Dec 28 is the last day", ["Dec 28", "last day"]), ("2 days left", ["2 days left"])],
    }
    CALM = {
        "eg": ["اغسلها كل يوم", "كل جمعة وكل خميس", "حط الاتنين جنب بعض", "ده الحد المسموح", "مرتين في اليوم", "اليوم كله قدامك", "بعد يومين الغرا ينشف",
               "35 جنيه و1/2 كيلو", "بكرات خيط", "عيد ميلاد ابنك", "غدا سريع في ربع ساعة", "رف 28 سم", "ما تفضلش واقف", "مارس الرياضة", "الأيام دي زحمة"],
        "gulf": ["مرتين في اليوم", "نرسلها في نفس اليوم", "نحمص ونرسل بنفس اليوم", "طول اليوم", "كل يوم", "آخر اليوم", "اليوم الأول من الرجيم"],
        "levant": ["كل يوم", "نص اليوم"], "msa-white": ["في اليوم الواحد", "كل يوم", "تناول الغداء مبكرًا"],
        "en": ["Every day counts", "You may march on", "A daily habit", "Monthly plan"],
    }

    def test_the_usual_words_in_every_dialect(self):
        delivery = support.load_module(support.SKILLS / "carousel-create/scripts/delivery.py", "day_words")
        for dialect, rows in self.FOUND.items():
            for text, words in rows:
                with self.subTest(dialect=dialect, text=text):
                    self.assertEqual(delivery.day_words(text, dialect), words)
        for dialect, rows in self.CALM.items():
            for text in rows:
                with self.subTest(dialect=dialect, text=text):
                    self.assertEqual(delivery.day_words(text, dialect), [])


class DeliveryTests(Post):
    def setUp(self):
        super().setUp()
        script = support.SKILLS / "carousel-create/scripts/delivery.py"
        self.assertTrue(script.exists())
        self.delivery = support.load_module(script, "one_delivery")
        self.args = ["--post", self.post, "--brand", self.brand_file, "--studio", "https://studio.example/tray"]
        self.card = self.post / "publish/card.json"

    def prepare_card(self):
        issuer = support.load_module(support.SKILLS / "carousel-design/scripts/_cs/publish_card.py", "_cs.delivery_issuer")
        save(self.file, self.spec)
        save(self.brand_file, self.brand)
        publish.record_alt(self.post, self.spec, self.brand, {"slides": ["ورق"] * 5, "whole": "ترتيب الورق"})
        publish.build_handoff(self.post, self.spec, self.brand)
        card = issuer.card(self.post, self.spec, self.brand, publish.dialect_of(self.spec, self.brand), for_approval=True)
        self.assertTrue(card["ok"], card)
        return card

    def test_english_setup_and_one_message_commands_print_no_arabic(self):
        scripts = {p.stem: p for skill in ("brand-setup", "carousel-create", "carousel-design")
                   for p in (support.SKILLS / skill / "scripts").glob("*.py")}
        leaks = {}
        def run(script, *args, ok=(0,)):
            cmd = [sys.executable, str(scripts[script]), *map(str, args)]
            env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", CS_WORKSPACE=str(self.post))
            r = subprocess.run(cmd, capture_output=True, encoding="utf-8", env=env)
            text = r.stdout + r.stderr
            self.assertIn(r.returncode, ok, (cmd, text[:1000]))
            if re.search("[ء-ي]", text):
                leaks[script + " " + str(args[0])] = next(line for line in text.splitlines() if re.search("[ء-ي]", line))[:150]
            return text
        def brand(cmd, *args):
            return run("brand_io", cmd, "--slug", "paper-tray", *args)
        brand("new", "--name", "Paper Tray", "--dialect", "en")
        section = self.post / "identity.json"
        save(section, {"identity": {"who": "Organiser", "niche": "Stationery"}})
        brand("save-section", "--section", "identity", "--file", section)
        brand("set", "--path", "voice.ctaStyle", "--value", "save")
        brand("whats-new")
        brand("questions")
        brand("answer", "--id", "cover-kind", "--value", "still")
        brand("questions", "--defaults")
        brand("memory")
        brand("remember", "--json", json.dumps({"postId": self.spec["id"], "idea": "Filing papers"}))
        for cmd in ("memory", "resume", "approve", "validate", "use", "capsule", "get", "migrate", "look-show", "look-clear"):
            brand(cmd)
        run("brand_io", "list")
        samples = self.post / "samples.txt"
        samples.write_text("One clean desk.\n---\nOne shelf at a time.\n---\nKeep a tray nearby.", encoding="utf-8")
        run("fingerprint", "--file", samples, "--dialect", "en")
        run("palette", "--seed", "#123456", "--dialect", "en")
        run("icon_search", "--query", "Baking bread")
        run("icon_search", "--query", "qqqqqqqqqq")
        run("hook_features", "--text", "A", "--dialect", "en", "--format", "text", ok=(0,2))
        self.brand_file = self.post / "brands/paper-tray/brand.json"
        self.brand = json.loads(self.brand_file.read_bytes())
        run("build_studio", "--brand-home", "--brand", self.brand_file, "--out", self.post / "book.html")
        run("hook_features", "--catalog", "--brand", self.brand_file, "--dialect", "en")
        run("validate", "brand", self.brand_file)
        run("identity", "propose", "--slug", "paper-tray", "--out", self.post / "looks")
        run("identity", "demo", "--file", self.post / "looks/1.identity.json", "--brand", self.brand_file, "--out", self.post / "looks")
        run("build_studio", "--view", "design", "--spec", self.post / "looks/demo.json", "--brand", self.brand_file, "--out", self.post / "look.html")
        self.spec["locale"] = {"dialect": "en", "digits": "western"}
        self.spec["hook"]["alternates"] = [{"cover": "Lost a bill?"}, {"cover": "Where did that receipt go?"}]
        for slide in self.spec["slides"]:
            for key in ("title", "body", "headline"):
                if key in slide:
                    slide[key] = "A place for paper"
        self.spec["captionPack"] = {"firstLine": "A desk that works", "body": "Give every bill a folder.",
                                    "hashtags": ["#desk"], "perSlide": ["Paper"] * 5}
        self.spec["ext"]["teamLog"] = [{"k": k, "t": t} for k, t in (
            ("director", "Lead with a bill"), ("editor", "PASS"), ("design", "A large folder"))]
        save(self.file, self.spec)
        self.export()
        self.review.write_text("Opened: " + ", ".join(self.names), encoding="utf-8")
        run("board_check", "--seal", self.review)
        check = run("board_check", "--stage", "one", "--spec", self.file, "--brand", self.brand_file, ok=(0,1,2))
        for step in (["dispatch", "cs-arabic-editor"], ["brief"], ["report"]):
            run("team_budget", "--post", self.post, "--lane", "one", *step)
        run("publish_kit", "route-question", "--dialect", "en")
        args = ["--post", self.post, "--brand", self.brand_file]
        alt = self.post / "alt.json"
        save(alt, {"slides": ["Paper in a tray."] * 5, "whole": "Five filing tips."})
        for cmd, more in (("alt-brief", []), ("alt", ["--file", alt]), ("status", []), ("handoff", []), ("card", ["--for-approval"])):
            run("publish_kit", cmd, *args, *more)
        message = run("delivery", *args, "--studio", "https://studio.example/tray")
        self.assertFalse(leaks, leaks)
        self.assertNotRegex(check, "ERROR|FIX")
        self.assertEqual(message.count("Publish”"), 1)

    def test_delivery_is_compact_and_the_cover_counts_as_one_slide(self):
        self.export(video=True)
        self.prepare_card()
        rc, msg = invoke(self.delivery.main, self.args)
        self.assertEqual(rc, 0, msg)
        self.assertNotIn("وغلاف", msg.splitlines()[0])
        self.assertIn("متحرك", msg.splitlines()[0])
        self.assertEqual(msg.splitlines()[1], self.args[-1])
        self.assertEqual(msg.count("انشر"), 1)
        self.assertNotIn("ترتيب الورق", msg)
        self.assertNotRegex(msg, "شوف|قولي|تقدر|انتبه|خد بالك|قول «")
        self.assertIn("#ترتيب", msg)

    def test_missing_card_names_both_commands_and_only_explicit_no_card_uses_caption(self):
        save(self.file, self.spec)
        rc, why = invoke(self.delivery.main, self.args)
        self.assertEqual(rc, 65)
        for command in ("publish_kit.py handoff", "publish_kit.py card --for-approval"):
            self.assertIn(command, why)
        rc, msg = invoke(self.delivery.main, self.args + ["--no-card"])
        self.assertEqual(rc, 0, msg)
        self.assertIn(qa.assemble_caption(self.spec), msg)

    def test_stale_post_handoff_or_card_never_invites_approval(self):
        self.export()
        self.prepare_card()
        for file, key in [(self.card, "text"), (self.card.with_name("handoff.json"), "builtAt"), (self.file, "captionPack")]:
            before = json.loads(file.read_text(encoding="utf8"))
            data = dict(before)
            data[key] = "changed" if key != "captionPack" else dict(data[key], body="تغيّر النص")
            save(file, data)
            rc, why = invoke(self.delivery.main, self.args)
            self.assertEqual(rc, 65, why)
            self.assertIn("new card", why)
            self.assertNotIn("انشر", why)
            save(file, before)

    def test_studio_file_uri_and_local_path_are_one_absolute_line(self):
        save(self.file, self.spec)
        local = self.post / "عرض خاص.html"
        local.write_text("Studio", encoding="utf8")
        for name in (local, local.as_uri()):
            rc, msg = invoke(self.delivery.main, self.args[:-1] + [name, "--no-card"])
            self.assertEqual(rc, 0, msg)
            self.assertIn(str(local.resolve()), msg.splitlines())
        for name in [self.file, self.post / "missing.html", "https://host/\nother", "file://remote/share/a.html"]:
            self.assertEqual(invoke(self.delivery.main, self.args[:-1] + [name, "--no-card"])[0], 65)

    def test_alternate_titles_keep_creator_words_reject_controls(self):
        for words in ("قبل / بعد", "GPT4.5 غيّر شغلي", "موبايل s24 ولا آيفون؟", "FIX your hook first", "حمّل guide.pdf"):
            self.spec["hook"]["alternates"][0]["cover"] = words
            save(self.file, self.spec)
            rc, msg = invoke(self.delivery.main, self.args + ["--no-card"])
            self.assertEqual(rc, 0, msg)
            self.assertIn(words, msg)
            self.assertEqual(msg.count("عنوانين تانيين"), 1)
            self.assertNotIn("عنوان بديل", msg)
        for c in "\n\r\u2028\u2029\u200f\u202e\u2069\u061c":
            self.spec["hook"]["alternates"][0]["cover"] = "يمين" + c + "شمال"
            save(self.file, self.spec)
            self.assertEqual(invoke(self.delivery.main, self.args + ["--no-card"])[0], 65)

    def test_msa_notes_use_the_same_slide_noun_without_rewriting_headlines(self):
        self.brand["locale"]["uiDialect"] = "msa-white"
        self.ext.update(openNotes=["عنوان السلايد 3 طويل"], leftOut=["تفاصيل من السلايدات الأولى"])
        self.spec["hook"]["alternates"][0]["cover"] = "كيف تكتب سلايد واضحًا؟"
        save(self.file, self.spec)
        save(self.brand_file, self.brand)
        rc, msg = invoke(self.delivery.main, self.args + ["--no-card"])
        self.assertEqual(rc, 0, msg)
        self.assertIn("الشريحة 3", msg)
        self.assertIn("الشرائح الأولى", msg)
        self.assertIn("كيف تكتب سلايد واضحًا؟", msg)

    def test_a_slide_is_renamed_only_where_the_note_names_one(self):
        for text, want in (("عنوان الشريحة 3 طويل", "عنوان السلايد 3 طويل"), ("شريحة رقم ٤ فيها فراغ", "سلايد رقم ٤ فيها فراغ"), ("تفاصيل من الشرائح الأولى", "تفاصيل من السلايدات الأولى"),
                           ("وشريحة الغلاف هادية", "وسلايد الغلاف هادية"), ("شلت جزء شريحة الموبايل والباقة", None), ("الشريحة المستهدفة أصحاب المحلات", None)):
            for dialect in ("eg", "gulf", "levant"):
                self.assertEqual(self.delivery.note_words(text, dialect), want or text)

    def test_ui_dialect_with_card_and_studio_only_caption(self):
        self.ext.update(lookDraft=True, openNotes=["عنوان سلايد 3 طويل شوية"], leftOut=["حذفنا 70% عشان ملقيناش مصدر"])
        self.spec["slides"][2]["body"] = "التكلفة نزلت 37%"
        self.spec["claims"] = [{"kind": "number", "where": "s03.body", "text": "التكلفة نزلت 37%", "status": "official",
                                "source": {"type": "official", "url": "https://paper.example/data", "title": "تقرير الورق"}}]
        self.export(video=True)
        save(self.file, self.spec)
        for dialect, voice, save_word in [("eg", "عاجبك", "للحفظ"), ("gulf", "عجبك", "للحفظ"), ("levant", "عجبك", "للتنزيل"),
                                          ("msa-white", "أعجبك", "للحفظ"), ("en", "Like", "Save")]:
            with self.subTest(dialect=dialect):
                self.brand["locale"]["uiDialect"] = dialect
                card = self.prepare_card()
                rc, msg = invoke(self.delivery.main, self.args)
                self.assertEqual(rc, 0, msg)
                for token in (voice, "37%", "تقرير الورق", "70%", "طويل شوية", "مين أخد ورقك؟", "السر في الدرج",
                              "\nhttps://studio.example/tray\n", card["text"], "Publish" if dialect == "en" else "انشر"):
                    self.assertIn(token, msg)
                self.assertNotIn(card["code"], msg)
                self.assertNotRegex(msg, "ألوانك|your colors")
                self.assertRegex(msg.splitlines()[-1], "Publish|انشر")
                self.assertLessEqual(len(msg.split(card["text"])[0].splitlines()), 12)
                self.assertNotRegex(msg, r"ABCDEF|s03|\.png|\.mp4|teamLog|cs-|FIX|BLOCK|paper\.example")
                rc, raw = invoke(self.delivery.main, self.args + ["--format", "json"])
                data = json.loads(raw)
                self.assertEqual(data["message"], msg.strip())
                self.assertEqual([Path(f).name for f in data["attachments"]], ["contact-sheet.png", "01-cover.mp4"])
                rc, raw = invoke(self.delivery.main, self.args + ["--format", "json", "--no-card"])
                data = json.loads(raw)
                self.assertEqual(data["attachments"], [])
                self.assertNotIn(card["text"], data["message"])
                self.assertIn(qa.assemble_caption(self.spec), data["message"])
                self.assertIn(save_word, data["message"].splitlines()[-1])

    def test_creator_sheet_when_fresh(self):
        self.export(video=True)
        save(self.file, self.spec)
        self.prepare_card()
        sheet = self.post / "slides.png"
        sheet.write_bytes((self.kit / "contact-sheet.png").read_bytes())
        rc, raw = invoke(self.delivery.main, self.args + ["--format", "json"])
        self.assertEqual(rc, 0, raw)
        self.assertEqual(Path(json.loads(raw)["attachments"][0]), sheet)

    def test_still_card_gets_no_video_and_an_extra_old_file_invalidates_the_kit(self):
        self.brand["ext"] = {"coverKind": "still"}
        self.export(video=False)
        self.prepare_card()
        rc, raw = invoke(self.delivery.main, self.args + ["--format", "json"])
        self.assertEqual(rc, 0, raw)
        self.assertEqual(len(json.loads(raw)["attachments"]), 1)
        self.assertNotIn("متحرك", raw)
        (self.kit / "3x4/01-cover.mp4").write_bytes(b"old")
        self.assertEqual(invoke(self.delivery.main, self.args)[0], 65)

    def test_no_technical_notes_or_leaked_paths_in_chat(self):
        for value in ["FIX D3.width", "cs-art-director", "kit/3x4/02.png", "/tmp/a.jpeg", "s02", "qa-report.json"]:
            self.ext["openNotes"] = [value]
            save(self.file, self.spec)
            rc, raw = invoke(self.delivery.main, self.args + ["--no-card"])
            self.assertEqual(rc, 65, value)
            self.assertIn(value.split()[0], raw)
        self.ext.update(openNotes=[], leftOut=["كلام FIX عن s02"])
        save(self.file, self.spec)
        self.assertRegex(invoke(self.delivery.main, self.args + ["--no-card"])[1], r"FIX.*s02")

    def test_figures_are_bound_to_current_sentences_and_evidence(self):
        slide = self.spec["slides"][2]
        slide["body"] = "انخفض السعر 37% وارتفع الطلب 40%"
        self.spec["claims"] = [{"where": "s03.body", "text": "37%", "kind": "number", "review": "confirmed",
                                "status": "creator-word", "decidedBy": "creator", "creatorWords": "37%"}]
        self.assertEqual([v[-1] for v in self.delivery.figures(self.spec)], ["", None])
        slide["body"] = "انخفض السعر 137%"
        self.assertEqual([v[-1] for v in self.delivery.figures(self.spec)], [None])
        slide["body"] = "انخفض السعر 37%"
        self.spec["claims"][0].update(text="انخفض السعر 37%", creatorWords="عندي خصم 7%")
        self.assertIsNone(list(self.delivery.figures(self.spec))[0][-1])

    def test_a_page_of_a_week_gets_the_sources_alone(self):
        """Where each figure and claim comes from, and the warning that came with a source. What the publishing card says is said there."""
        slides = self.spec["slides"]
        slides[2]["body"] = "التكلفة نزلت 37% بعد الترتيب"
        slides[3]["body"] = "الدرج أسرع من الرف"
        slides[4]["body"] = "رجع لي 52% من الزباين. الخطة 365 لسه شغالة. ووفرت 90% من الوقت"
        def row(n, text, **more):
            return {"id": "clm-%d" % n, "where": "s0%d.body" % n, "text": text, "kind": "number", "review": "confirmed", "decidedBy": "team", **more}
        def source(title, quote):
            return {"type": "third-party", "url": "https://paper.example/data", "title": title, "quote": quote}
        self.spec["claims"] = [
            row(3, "التكلفة نزلت 37% بعد الترتيب", status="third-party", source=source("تقرير الورق", "down 37%"), caveat="العينة 40 مكتب بس"),
            row(4, "الدرج أسرع من الرف", kind="comparison", status="third-party", source=source("مجلة المكتب", "A drawer is faster")),
            row(5, "رجع لي 52% من الزباين.", status="creator-word", decidedBy="creator", creatorWords="رجع لي 52% من الزباين"),
            row(5, "الخطة 365 لسه شغالة.", status="not-checked", review="dismissed", reason="name"),
            row(4, "كلام اتشال من البوست 80%", status="third-party", source=source("مصدر قديم", "80%"), caveat="قديم")]
        save(self.file, self.spec)
        sources = ["مصدر «37%»: تقرير الورق", "مصدر «الدرج أسرع من الرف»: مجلة المكتب"]
        for more, want in (([], sources), (["--no-card"], [sources[0], "مصدر «52%»: كلامك", sources[1], "اعتبرت «الخطة 365 لسه شغالة» وصف عادي مش محتاج مصدر."])):
            rc, raw = invoke(self.delivery.main, self.args[:4] + ["--sources", "--format", "json", *more])
            self.assertEqual(rc, 0, raw)
            self.assertEqual(json.loads(raw), {"sources": want, "notes": ["تقرير الورق: العينة 40 مكتب بس"]})
        self.spec["claims"][0]["source"]["quote"] = "a third less"
        save(self.file, self.spec)
        self.assertIn("«التكلفة نزلت 37% بعد الترتيب»: تقرير الورق", invoke(self.delivery.main, self.args[:4] + ["--sources"])[1], "its sentence does not give the figure: the whole claim is named")
        self.brand["locale"]["uiDialect"] = "en"
        save(self.brand_file, self.brand)
        self.assertIn("Source for “الدرج أسرع من الرف”: مجلة المكتب", invoke(self.delivery.main, self.args[:4] + ["--sources"])[1])
        self.spec.pop("claims")
        save(self.file, self.spec)
        self.assertEqual(json.loads(invoke(self.delivery.main, self.args[:4] + ["--sources", "--format", "json"])[1]), {"sources": [], "notes": []})

    def test_a_post_that_goes_out_on_another_day_lists_its_words_about_a_day(self):
        """What a reader meets on the day it goes out: today's words of a post written for another one. Made for that day, it lists nothing."""
        self.spec["slides"][0]["headline"] = "كرسيك بيتهز؟\n==صلّحه الليلة=="
        self.spec["slides"][3]["body"] = "العرض لحد يوم الجمعة"
        self.spec["slides"][2]["title"] = "أحسن ملف في 2026"
        self.spec["captionPack"]["cta"] = "فاضل يومين على رأس السنة"
        save(self.file, self.spec)
        def dated(*more):
            rc, raw = invoke(self.delivery.main, self.args[:4] + ["--dated", "--format", "json", *more])
            self.assertEqual(rc, 0, raw)
            return json.loads(raw)
        self.assertEqual(dated("--on", "2026-12-23"), {"made": "2026-12-23", "goes": "2026-12-23", "lines": []})
        got = dated("--on", "2026-12-26")
        self.assertEqual((got["made"], got["goes"]), ("2026-12-23", "2026-12-26"))
        self.assertEqual([(r["field"], r["words"]) for r in got["lines"]],
                         [("s01.headline", ["الليلة"]), ("s04.body", ["يوم الجمعة"]), ("caption.cta", ["فاضل يومين", "رأس السنة"])])
        self.assertEqual(got["lines"][1]["text"], "العرض لحد يوم الجمعة")
        save(self.post / "publish/handoff.json", {"schedule": {"mode": "scheduled", "at": "2026-12-28T20:30:00+02:00", "timezone": "Africa/Cairo"}})
        self.assertEqual(dated("--on", "2026-12-26")["goes"], "2026-12-28", "a time they chose counts")
        self.assertEqual(dated("--on", "2026-12-30")["goes"], "2026-12-30", "one that is over does not")
        self.assertEqual([r["words"] for r in dated("--on", "2027-01-02")["lines"] if r["field"] == "s03.title"], [["2026"]], "a year counts once it has turned")
        self.assertIn("s04.body: العرض لحد يوم الجمعة", invoke(self.delivery.main, self.args[:4] + ["--dated", "--on", "2026-12-30"])[1])
        self.spec["id"] = "autumn"
        save(self.file, self.spec)
        got = dated("--on", "2026-12-26")
        self.assertEqual((got["made"], [r["field"] for r in got["lines"]]), (None, ["s01.headline", "s03.title", "s04.body", "caption.cta"]), "its day is not known: read all")

    def test_no_card_file_no_draft_no_motion_and_mixed_names(self):
        self.spec["locale"]["digits"] = "arabic-indic"
        self.spec["hook"]["alternates"][0]["cover"] = "Canva ولا Notion"
        self.spec["meta"] = {"studioUrl": "https://studio.example/book"}
        self.export()
        save(self.file, self.spec)
        rc, raw = invoke(self.delivery.main, self.args[:4] + ["--format", "json", "--no-card"])
        self.assertEqual(rc, 0, raw)
        data = json.loads(raw)
        self.assertEqual(len(data["attachments"]), 0)
        msg = data["message"]
        self.assertIn("٥", msg)
        self.assertIn("جرب الفكرة دي", msg)
        self.assertIn("\nhttps://studio.example/book\n", msg)
        self.assertNotRegex(msg, "متحرك|ثبّت|انشر|[\u200e\u200f]")
        for line in msg.splitlines():
            if line and "https:" not in line:
                self.assertNotRegex(line, "^[a-zA-Z]|[a-zA-Z]$")
                self.assertLessEqual(len(re.findall("[A-Za-z]+", line)), 1)
        self.assertIn("Canva", msg)
        self.assertIn("Notion", msg)
