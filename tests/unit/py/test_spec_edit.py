"""Fresh ready-script fixtures, durable edits, conflicts, refusals and legacy Windows output."""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

try:
    import b7_support as support
except ImportError:
    from . import b7_support as support

SCRIPT = support.SKILLS / "carousel-create" / "scripts" / "script_to_spec.py"
EDITOR = SCRIPT.with_name("spec_edit.py")
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
PASTE = """**سلايد ١ — الغلاف**
**موعد واضح**
خطوة صغيرة
**سلايد ٢ — نتيجة الورشة**
الزيادة 48.5% مقابل 32.1%.
**سلايد ٣ — نتيجة ثانية**
التغيير 19%. [تقرير](https://workshop.example/report?utm_source=chat)
**سلايد ٤ — القفلة**
احفظ القائمة.
"""


def setUpModule():
    global lane
    lane = support.load_script("carousel-create", "script_to_spec.py", "script_to_spec")


def tearDownModule():
    support.cleanup()


class EditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.post = self.root / "post-20261111-0042"
        self.script = self.root / "script.md"
        self.script.write_text(PASTE, encoding="utf-8", newline="\n")
        self.spec = self.post / "spec.json"
        self.record = self.post / "spec.edits.json"
        self.parse()
        self.fill = self.root / "fill.json"
        self.fill.write_text(json.dumps({
            "bridges": ["التفاصيل التالية", "وبعد القياس"],
            "caption": {"firstLine": "عنوان «موعد واضح»", "keywordLine": "تنظيم مواعيد الورشة",
                        "body": "نتيجة الورشة وطريقة مراجعة الجدول قبل الموعد.", "cta": "احفظ القائمة.", "hashtags": ["#تنظيم"]},
            "perSlide": ["موعد واضح", "نتيجة", "تقرير", "احفظ القائمة"],
            "alt": ["غلاف: موعد واضح، خطوة صغيرة", "نتيجة الورشة", "تقرير الورشة", "حفظ القائمة"],
        }, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))

    def parse(self, *args):
        args = args or ("--script", str(self.script), "--out", str(self.post), "--no-split", "--architecture", "news")
        res = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=60)
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(res.stderr, res.stderr)
        return res

    def edit(self, *args, status=None):
        res = subprocess.run([sys.executable, str(EDITOR), "--spec", str(self.spec), *args], capture_output=True, text=True,
                             encoding="utf-8", env=ENV, timeout=60)
        if status is None:
            self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
            self.assertFalse(res.stderr, res.stderr)
        else:
            self.assertEqual(res.returncode, status, res.stdout + res.stderr)
        return res

    def read(self):
        return json.loads(self.spec.read_text(encoding="utf-8"))

    def test_ready_import_records_the_whole_creator_opening_and_keeps_it_on_rebuild(self):
        spec = self.read()
        self.assertEqual(spec["hook"]["source"], "creator")
        for closing in ("Comment shelf for the drawer chart", 'Comment "shelf" and we will send you the drawer chart',
                        "اكتب كلمة رف عشان يوصلك جدول المقاسات"):
            self.assertEqual(lane.cta_kinds(closing)[0], "keyword-dm")
        self.assertEqual(lane.hook_history.cover_key(spec["hook"]["cover"]),
                         lane.hook_history.cover_key(lane.hook_history.cover_text(spec["slides"][0])))
        self.edit("cover", "--headline", "موعد الورشة", "--sub", "اختار الوقت")
        self.parse("--script", str(self.script), "--out", str(self.post), "--no-split")
        saved = self.read()
        self.assertEqual(saved["hook"]["source"], "creator")
        self.assertEqual(lane.hook_history.cover_key(saved["hook"]["cover"]), "موعد الورشة اختار الوقت")

    def cite(self):
        for slide in ("s02", "s03"):
            self.edit("source", "add", "--url", "https://workshop.example/report", "--slide", slide)
        self.edit("claim", "present")  # the creator has been shown what the team added

    def test_an_approval_covers_only_what_was_seen(self):
        imported = self.read()
        self.assertEqual(imported["approvals"], {}, "an import is not the creator's approval")
        self.assertRegex(imported["ext"]["scriptImport"]["fingerprint"], r"^[0-9a-f]{16}$")
        self.cite()
        self.edit("approve", "script")
        self.edit("approve", "design", "--brand", str(support.REPO / "tests/fixtures/brand.eg.creator.json"))
        approved = self.read()["approvals"]
        for kind in ("script", "design"):
            self.assertEqual(approved[kind]["via"], "chat")
            self.assertRegex(approved[kind]["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            self.assertRegex(approved[kind]["fingerprint"], r"^[0-9a-f]{16}$")
        self.assertNotEqual(approved["script"]["fingerprint"], approved["design"]["fingerprint"])
        self.edit("caption", "--field", "body", "A different caption body.")
        after_words = self.read()["approvals"]
        self.assertNotIn("script", after_words, "new words clear the script approval")
        self.assertIn("design", after_words, "and leave the design approval alone")
        self.edit("claim", "present")
        self.edit("approve", "script")
        self.edit("style", "notebook")
        after_look = self.read()["approvals"]
        self.assertNotIn("design", after_look, "a new look clears the design approval")
        self.assertIn("script", after_look, "and leaves the script approval alone")
        self.assertEqual(self.read()["ext"].get("reviewPending"), ["design"])

    def test_a_design_approval_needs_the_brand_and_a_brand_change_clears_it(self):
        self.cite()
        refused = self.edit("approve", "design", status=64)
        self.assertIn("--brand", refused.stderr)
        brand = json.loads((support.REPO / "tests/fixtures/brand.eg.creator.json").read_text(encoding="utf-8"))
        path = self.root / "brand.json"
        path.write_text(json.dumps(brand), encoding="utf-8")
        self.edit("approve", "design", "--brand", str(path))
        self.assertIn("brandFingerprint", self.read()["approvals"]["design"])
        brand["visual"] = {**brand.get("visual", {}), "palette": {**brand.get("visual", {}).get("palette", {}), "accent": "#123456"}}
        path.write_text(json.dumps(brand), encoding="utf-8")
        self.edit("caption", "--field", "hashtags", "#تنظيم", "--brand", str(path))
        self.assertNotIn("design", self.read()["approvals"], "a changed brand look clears the design approval")

    def test_a_tool_that_rewrites_a_design_moves_the_revision_and_the_approval(self):
        self.cite()
        self.edit("approve", "script")
        self.edit("approve", "design", "--brand", str(support.REPO / "tests/fixtures/brand.eg.creator.json"))
        before = self.read()
        free = self.post / "free"
        free.mkdir()
        (free / "s02.html").write_text('<div class="f-root"><h2 class="f-title" data-field="title"></h2></div>', encoding="utf-8")
        (free / "s02.css").write_text(".f-title{color:red}", encoding="utf-8")
        merge = subprocess.run(["node", str(SCRIPT.parents[2] / "carousel-design/scripts/merge-free.mjs"), "--spec", str(self.spec),
                                "--slides", "s02"], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(merge.returncode, 0, merge.stderr)
        after = self.read()
        self.assertEqual(after["rev"], before["rev"] + 1)
        self.assertNotIn("design", after["approvals"])
        self.assertIn("script", after["approvals"], "the words did not change")
        self.assertNotIn("frozen", after)

    def test_apply_blocks_clip_end_points_before_export(self):
        patch = self.root / "clip.json"
        for start, end in ((1, 1), (2, 1)):
            with self.subTest(start=start, end=end):
                clip = {"file": "clip.mp4", "in": start, "out": end, "fit": "cover",
                        "focus": {"x": 0.5, "y": 0.5}, "ending": "auto"}
                patch.write_text(json.dumps({"post": {"cover": {"motion": {"clip": clip}}}}), encoding="utf-8")
                res = self.edit("apply", "--file", str(patch), status=2)
                self.assertIn("The clip out point must be after its non-negative in point.", res.stdout + res.stderr)
                shown = json.loads(self.edit("show", "--format", "json", status=2).stdout)
                self.assertIn("The clip out point must be after its non-negative in point.",
                              [e["message"] for e in shown.get("structure", [])])

    def test_single_post_cannot_keep_a_clip_cover(self):
        spec = self.read()
        spec["format"] = "single"
        spec["slides"] = [{"id": "s01", "n": 1, "type": "poster", "headline": "موعد واضح"}]
        spec["captionPack"]["alt"] = spec["captionPack"]["alt"][:1]
        spec["captionPack"]["perSlide"] = spec["captionPack"]["perSlide"][:1]
        spec["cover"]["motion"]["clip"] = {"file": "clip.mp4", "in": 0, "out": 6, "fit": "cover",
                                                "focus": {"x": 0.5, "y": 0.5}, "ending": "auto"}
        rep = lane.check_spec(spec)
        self.assertTrue(any(e["path"] == "/cover/motion/clip" and "single" in e["message"].lower()
                            for e in rep["structure"]), rep["structure"])

    def test_carousel_clip_accepts_zero_and_fractional_nonnegative_in_points(self):
        for start, end in ((0, 6), (0.25, 0.5)):
            spec = self.read()
            spec["cover"]["motion"]["clip"] = {"file": "clip.mp4", "in": start, "out": end, "fit": "cover",
                                                    "focus": {"x": 0.5, "y": 0.5}, "ending": "auto"}
            self.assertFalse(any(e["path"].startswith("/cover/motion/clip") for e in lane.check_spec(spec)["structure"]))

    def test_shared_options_work_before_and_after_the_command(self):
        """`spec_edit.py show --spec F` is what people type first; an option given before the command must not be reset by it."""
        def run(*args):
            return subprocess.run([sys.executable, str(EDITOR), *args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=60)
        after = run("show", "--spec", str(self.spec), "--format", "json")
        before = run("--format", "json", "--spec", str(self.spec), "show")
        self.assertIn(after.returncode, (0, 1, 2), after.stderr)
        self.assertEqual(json.loads(after.stdout)["slides"], json.loads(before.stdout)["slides"])
        missing = run("show")
        self.assertEqual(missing.returncode, 64, missing.stdout + missing.stderr)
        self.assertIn("--spec", missing.stderr)

    def test_team_guided_pipeline_keeps_the_approved_angle_and_waits_for_script_approval(self):
        spec = self.read()
        spec.update(mode="guided", checkpoint="angle", slides=[])
        spec["angle"]["id"] = "a7"
        spec["hook"]["id"] = "h07"
        spec["approvals"] = {"angle": {"at": "2026-11-12T10:00:00Z"}}
        spec["ext"] = {"source": "team-script"}
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        self.record.unlink()
        self.parse("--script", str(self.script), "--out", str(self.post), "--no-split", "--team-mode", "guided")
        for action in (lambda: None,
                       lambda: self.parse("--spec", str(self.spec), "--fill", str(self.fill)),
                       lambda: self.edit("text", "s02", "--field", "body", "تفصيل واضح"),
                       lambda: self.parse("--script", str(self.script), "--out", str(self.post), "--no-split")):
            action()
            current = self.read()
            self.assertEqual((current["mode"], current["checkpoint"]), ("guided", "script"))
            self.assertEqual(current["angle"]["id"], "a7")
            self.assertEqual(current["hook"]["id"], "h07")
            self.assertEqual(current["ext"]["source"], "team-script")
            self.assertEqual(current["approvals"]["angle"], spec["approvals"]["angle"])
            self.assertNotIn("script", current["approvals"])
            rep = lane.check_spec(copy.deepcopy(current))
            self.assertFalse(any(e["path"] == "/approvals/script" for e in rep["structure"]))

    def test_team_fast_draft_is_not_marked_as_creator_copy(self):
        post = self.root / "post-20261112-0001"
        self.parse("--script", str(self.script), "--out", str(post), "--no-split", "--team-mode", "fast")
        spec = json.loads((post / "spec.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["mode"], "fast")
        self.assertEqual(spec["ext"]["source"], "team-script")
        self.assertNotEqual(spec["hook"]["id"], "creator-script")

    def team_provisional(self):
        self.post = self.root / "post-20261112-0002"
        self.spec = self.post / "spec.json"
        self.record = self.post / "spec.edits.json"
        self.script.write_text("1. غلاف أولي\n2. نقطة مفيدة\nخطوة صغيرة", encoding="utf-8")
        self.parse("--script", str(self.script), "--out", str(self.post), "--no-split", "--team-mode", "fast")
        self.assertEqual(len(self.read()["slides"]), 2)

    def test_every_look_of_the_style_sheet_can_be_chosen(self):
        self.team_provisional()
        for look in ("swiss", "interface", "heritage", "presence"):
            self.edit("style", look)
            self.assertEqual(self.read()["style"]["presetId"], look + "@1.0")

    def test_fast_completion_preserves_cover_and_style_locks_when_two_slides_grow_to_four(self):
        self.team_provisional()
        self.edit("style", "notebook")
        self.edit("cover", "--headline", "غلاف معتمد")
        self.script.write_text(PASTE, encoding="utf-8")
        self.parse("--script", str(self.script), "--out", str(self.post), "--no-split", "--team-mode", "fast")
        spec = self.read()
        self.assertEqual(len(spec["slides"]), 4)
        self.assertEqual(spec["style"]["presetId"], "notebook@1.0")
        self.assertEqual(spec["slides"][0]["headline"], "غلاف معتمد")
        self.assertEqual(spec["hook"]["cover"], "غلاف معتمد")
        self.assertNotIn("sub", spec["slides"][0])
        self.assertEqual(spec["slides"][1]["title"], "نتيجة الورشة")
        self.assertNotEqual(spec["slides"][1]["type"], "cta")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(len(self.read()["captionPack"]["alt"]), 4)

    def test_fast_completion_does_not_replay_a_provisional_ending_edit_on_slide_two(self):
        self.team_provisional()
        self.edit("text", "s02", "--field", "title", "خاتمة مؤقتة")
        before, record_before = self.spec.read_bytes(), self.record.read_bytes()
        self.script.write_text(PASTE, encoding="utf-8")
        res = subprocess.run([sys.executable, str(SCRIPT), "--script", str(self.script), "--out", str(self.post),
                              "--no-split", "--team-mode", "fast"], capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(res.returncode, 75, res.stdout + res.stderr)
        self.assertEqual(self.spec.read_bytes(), before)
        self.assertEqual(self.record.read_bytes(), record_before)

    def test_legacy_oversize_spec_can_be_shown_and_edited_with_c5_still_blocking(self):
        spec = self.read()
        spec.pop("captionPack", None)
        while len(spec["slides"]) < 11:
            n = len(spec["slides"]) + 1
            spec["slides"].append({"id": "s%02d" % n, "n": n, "type": "story-beat", "body": "تفصيل إضافي"})
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        shown = json.loads(self.edit("show", "--format", "json").stdout)
        self.assertEqual(len(shown["slides"]), 11)
        self.edit("text", "s02", "--field", "body", "تفصيل أقصر")
        self.assertEqual(self.read()["slides"][1]["body"], "تفصيل أقصر")
        self.assertTrue(any(r["rule"] == "C5.slide-count" and r["sev"] == "BLOCK" for r in self.read()["qa"]["results"]))

    def test_show_is_compact_read_only_and_json_has_fresh_counts(self):
        before = self.spec.read_bytes()
        shown = json.loads(self.edit("show", "--format", "json").stdout)
        self.assertEqual(shown["slides"][0]["id"], "s01")
        self.assertEqual(shown["style"], "creator@1.0")
        self.assertIn("words", shown["slides"][1])
        self.assertIn("block", shown["qa"]["counts"])
        self.assertEqual(shown["qa"]["counts"]["block"], 0, "the creator's own figures are his claims and never block")
        self.assertEqual(before, self.spec.read_bytes())
        reordered = self.read()
        reordered["slides"][1], reordered["slides"][2] = reordered["slides"][2], reordered["slides"][1]
        self.assertEqual(lane.find_slide(reordered, "2")["id"], "s03")
        self.assertEqual(lane.find_slide(reordered, "s02")["id"], "s02")

    def test_each_edit_survives_both_reruns_with_revisions_and_cover_quotes(self):
        rev = self.read()["rev"]
        calls = [
            ("style", "notebook"),
            ("cover", "--headline", "وقت منظم", "--sub", "خطوة واضحة", "--kicker", "دليل الورشة"),
            ("text", "2", "--field", "body", "القيمة 48.5% مقابل 32.1%."),
            ("text", "s02", "--field", "bridge", "قارن النتيجتين"),
            ("text", "s03", "--field", "title", "قراءة القياس"),
            ("source", "add", "--url", "https://workshop.example/data?utm_medium=chat", "--label", "بيانات الورشة", "--slide", "s02"),
            ("alt", "s02", "وصف مستقل للقياس"),
            ("caption", "--field", "perSlide", "--slide", "s02", "تعليق القياس"),
            ("caption", "--field", "body", "ملخص المراجعة وموعد الورشة."),
            ("caption", "--field", "hashtags", "#تنظيم", "#موعد"),
            ("cta", "--kind", "question", "--text", "ما الموعد المناسب؟", "--title", "موعدك القادم"),
            ("override", "post", "roles.accent=#2468AC"),
            ("override", "s02", "type.scale.body=48"),
        ]
        for command in calls:
            with self.subTest(command=command):
                res = self.edit(*command)
                rev += 1
                self.assertEqual(self.read()["rev"], rev)
                self.assertIn("BLOCK", res.stdout)
                self.assertTrue(self.record.is_file())
        changed = self.read()
        self.assertEqual(changed["captionPack"]["firstLine"], "عنوان «وقت منظم»")
        self.assertEqual(changed["captionPack"]["alt"][0], "غلاف: وقت منظم، خطوة واضحة")
        self.assertEqual(lane.hook_history.cover_key(changed["hook"]["cover"]), "وقت منظم خطوة واضحة")
        self.parse()
        again = self.read()
        for field in ("slides", "style", "sources", "captionPack", "hook"):
            self.assertEqual(changed[field], again[field], field)
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"], again["captionPack"])

    def test_attest_is_explicit_idempotent_and_leaves_url_sources_alone(self):
        self.assertFalse(any(s["kind"] == "user" for s in self.read().get("sources", [])))
        self.edit("source", "attest")
        s = self.read()
        user = next(x for x in s["sources"] if x["kind"] == "user")
        self.assertTrue(user["verified"])
        self.assertIn(user["id"], s["slides"][1]["sourceIds"])
        self.assertNotIn(user["id"], s["slides"][2]["sourceIds"])
        self.assertFalse([r for r in s["qa"]["results"] if r["rule"] == "SRC1.missing"])
        self.edit("source", "attest")
        self.parse()
        self.assertEqual(len([x for x in self.read()["sources"] if x["kind"] == "user"]), 1)

    def test_parser_attest_flag_is_durable_and_does_not_attest_changed_figures(self):
        self.parse("--spec", str(self.spec), "--fill", str(self.fill), "--attest-numbers")
        self.parse()
        self.assertTrue(any(s["kind"] == "user" for s in self.read()["sources"]))
        self.script.write_text(PASTE.replace("48.5%", "49.7%"), encoding="utf-8", newline="\n")
        self.parse()
        self.assertFalse(self.read()["slides"][1].get("sourceIds"))
        # The creator's changed figure is a new claim of his: unchecked, listed, never a block.
        changed = [c for c in self.read()["claims"] if "49.7%" in c["text"]]
        self.assertEqual([(c["introducedBy"], c["status"]) for c in changed], [("creator-script", "not-checked")])
        self.assertFalse([r for r in self.read()["qa"]["results"] if r["gate"] == "SRC1" and r["sev"] == "BLOCK"])

    def test_legacy_sources_assets_and_media_survive_first_rebuild(self):
        self.record.unlink()
        spec = self.read()
        spec["assets"] = [{"id": "supplied-a", "kind": "image", "ref": "asset:supplied-a", "aiGenerated": False}]
        spec["slides"][1]["media"] = {"assetId": "supplied-a", "slot": "photo"}
        spec["slides"][0]["headline"] = "جدول واضح"
        spec["hook"]["cover"] = "جدول واضح"
        spec["meta"]["studioUrl"] = "saved-studio"
        spec["ext"]["reviewed"] = True
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse()
        self.assertEqual(self.read()["assets"], spec["assets"])
        self.assertEqual(self.read()["slides"][1]["media"], spec["slides"][1]["media"])
        self.assertEqual(self.read()["slides"][0]["headline"], "جدول واضح")
        self.assertEqual(self.read()["hook"]["cover"], "جدول واضح")
        self.assertEqual(self.read()["meta"]["studioUrl"], "saved-studio")
        self.assertTrue(self.read()["ext"]["reviewed"])

    def test_missing_cta_kept_explicitly_is_the_creators_override(self):
        """«زي ما هو» on a script that ends without a call to action: the gate stays in the report, marked as the creator's
        override, so the Studio and the export honour it. Nothing is invented and nothing is waived without the explicit command."""
        self.script.write_text(PASTE.replace("احفظ القائمة.", "هنا تنتهي النتيجة."), encoding="utf-8", newline="\n")
        # Start a fresh post; saved deliberate edits belong to their own structure.
        self.spec.unlink()
        self.record.unlink()
        self.parse()
        before = self.read()
        self.assertTrue(any(r["rule"] == "C4.count" and not r.get("overridden") for r in before["qa"]["results"]))
        self.edit("cta", "--keep", "--reason", "المنشئ اختار النص كما هو")
        self.edit("cta", "--keep", "--reason", "المنشئ اختار النص كما هو")  # a repeat replaces the record, it does not stack
        s = self.read()
        self.assertFalse(any(sl.get("cta") for sl in s["slides"]))
        self.assertIn("keepWithoutCta", s["ext"]["readyScript"])
        kept = {r["rule"]: r.get("overridden") for r in s["qa"]["results"] if r["rule"] in ("C4.count", "C5.skeleton")}
        self.assertTrue(kept.get("C4.count"), kept)
        self.assertTrue(all(kept.values()), kept)
        record = json.loads(self.record.read_text(encoding="utf-8"))
        self.assertEqual(sum(1 for e in record["edits"] if e.get("kind") == "keep-cta"), 1)
        self.parse()  # the decision survives a rebuild
        again = {r["rule"]: bool(r.get("overridden")) for r in self.read()["qa"]["results"] if r["rule"] == "C4.count"}
        self.assertEqual(again, {"C4.count": True})

    def test_schema_usage_unknown_keys_and_stale_writers_are_refused_without_changes(self):
        commands = [
            (("text", "s99", "--field", "body", "نص"), 64),
            (("text", "s02", "--field", "body", "x" * 401), 2),
            (("cover", "--headline", "x" * 241), 2),
            (("caption", "--field", "sourceIds", "src-bad"), 64),
            (("cta", "--kind", "comment", "--text", "نص"), 64),
            (("override", "post", "roles.accent=[]"), 64),
            (("override", "post", "layout.align=sideways"), 64),
            (("override", "post", "unknown.key=1"), 64),
            (("source", "add", "--url", "javascript:bad", "--slide", "s02"), 64),
            (("style", "not-a-preset"), 64),
            (("keep", "C4.bait"), 64),  # a rule that stays non-overridable: bait is never the creator's call
            (("style", "poster", "--expect-rev", "1"), 75),
        ]
        for command, code in commands:
            with self.subTest(command=command):
                before = (self.spec.read_bytes(), self.record.read_bytes())
                res = self.edit(*command, status=code)
                self.assertIn("cs-error:", res.stderr)
                self.assertEqual(before, (self.spec.read_bytes(), self.record.read_bytes()))
                if command[-1] == "unknown.key=1":
                    self.assertIn("roles.accent", res.stderr)
        with lane.post_lock(self.spec):
            self.edit("style", "poster", status=75)

    def test_invalid_json_missing_inputs_and_foreign_records_are_refused(self):
        bad_brand = self.root / "bad-brand.json"
        for value in ("{", "[]"):
            before = self.spec.read_bytes()
            bad_brand.write_text(value, encoding="utf-8", newline="\n")
            self.edit("show", "--brand", str(bad_brand), status=65)
            self.assertEqual(before, self.spec.read_bytes())
        self.edit("show", "--brand", str(self.root / "missing.json"), status=66)
        before = self.spec.read_bytes()
        record = json.loads(self.record.read_text(encoding="utf-8"))
        record["specId"] = "different-post"
        self.record.write_text(json.dumps(record), encoding="utf-8", newline="\n")
        self.edit("style", "poster", status=75)
        self.assertEqual(before, self.spec.read_bytes())

    def test_override_reason_is_schema_checked_after_qa_marks_are_added(self):
        self.edit("cover", "--headline", "موعد واضح للورشة يناسب كل من يرغب في الحضور")
        before = (self.spec.read_bytes(), self.record.read_bytes())
        self.edit("keep", "C1.hero-words", "--reason", "x" * 301, status=2)
        self.assertEqual(before, (self.spec.read_bytes(), self.record.read_bytes()))

    def test_setting_a_cta_clears_the_kept_ending_and_its_waivers(self):
        spec = self.read()
        spec["slides"][-1] = {"id": "s04", "n": 4, "type": "story-beat", "body": "انتهى الشرح."}
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.edit("cta", "--keep")
        result = self.edit("cta", "--kind", "save", "--title", "الخلاصة", "--text", "احفظ المنشور")
        self.assertNotIn("the creator kept the ending", result.stdout)
        self.assertNotIn("keepWithoutCta", self.read().get("ext", {}).get("readyScript", {}))
        record = json.loads(self.record.read_text(encoding="utf-8"))
        self.assertFalse(any(e.get("kind") == "keep-cta" for e in record["edits"]))
        self.assertNotIn(("C4.count", ""), lane.recorded_keeps(record, self.read()))
        self.parse()
        self.assertNotIn("keepWithoutCta", self.read().get("ext", {}).get("readyScript", {}))

    def test_partial_fill_keeps_caption_and_bridge_changes_saved_by_studio(self):
        spec = self.read()
        spec["captionPack"]["firstLine"] = "عنوان جديد من الاستوديو"
        spec["captionPack"]["alt"][0] = "وصف جديد للغلاف"
        spec["slides"][1]["bridge"] = "جسر جديد من الاستوديو"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.fill.write_text(json.dumps({"bridges": {"s03": "جسر مقصود من الملف"}}), encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        for _ in range(2):
            self.assertEqual(self.read()["captionPack"]["firstLine"], spec["captionPack"]["firstLine"])
            self.assertEqual(self.read()["captionPack"]["alt"][0], spec["captionPack"]["alt"][0])
            self.assertEqual(self.read()["slides"][1]["bridge"], spec["slides"][1]["bridge"])
            self.assertEqual(self.read()["slides"][2]["bridge"], "جسر مقصود من الملف")
            self.parse()

    def test_rebuild_captures_unrecorded_design_with_an_existing_record(self):
        spec = self.read()
        spec["style"]["presetId"] = "notebook@1.0"
        spec["cover"]["motion"]["recipe"] = "reorder"
        spec["slides"][1]["overrides"] = {"roles.accent": "#2468AC"}
        spec["assets"] = [{"id": "supplied-art", "kind": "image", "ref": "asset:supplied-art", "aiGenerated": False}]
        spec["ext"]["assetChecks"] = {"supplied-art": {"textChecked": True, "at": "2026-11-11T08:00:00Z"}}
        spec["slides"][1]["media"] = {"slot": "photo", "assetId": "supplied-art", "frame": "tape"}
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse()
        for field in ("style", "cover", "assets"):
            self.assertEqual(self.read()[field], spec[field])
        for field in ("overrides", "media"):
            self.assertEqual(self.read()["slides"][1][field], spec["slides"][1][field])
        self.assertEqual(self.read()["ext"]["assetChecks"], spec["ext"]["assetChecks"])

    def test_the_second_look_a_tool_puts_on_a_post_is_the_one_that_stays(self):
        """A look compiled again, or changed in the Studio, writes the post itself. A word corrected after it brought the first look back."""
        def put(accent, recipe):
            spec = self.read()
            spec["style"]["overrides"] = {"roles.accent": accent}
            spec["cover"]["motion"]["recipe"] = recipe
            self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        for accent, recipe, word in (("#2468AC", "reorder", "النتيجة"), ("#0B6E4F", "stamp", "الخلاصة"), ("#7A1FA2", "calm", "الفكرة")):
            put(accent, recipe)
            self.edit("text", "s02", "--field", "title", word)
            self.assertEqual((self.read()["style"]["overrides"], self.read()["cover"]["motion"]["recipe"]), ({"roles.accent": accent}, recipe))
        spec = self.read()
        spec["style"]["overrides"] = {}
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.edit("text", "s02", "--field", "title", "النهاية")
        self.assertEqual(self.read()["style"]["overrides"], {}, "a colour taken off stays off")
        self.parse()
        self.assertEqual((self.read()["style"]["overrides"], self.read()["cover"]["motion"]["recipe"]), ({}, "calm"), "and a rebuild keeps both")

    def test_words_changed_in_the_studio_after_an_edit_are_not_taken_back(self):
        """The Studio saves the post itself, not the record. The next command replayed the older edit over the creator's newer words."""
        file = self.root / "change.json"
        file.write_text(json.dumps({"post": {"captionPack": {"body": "نص من الشات."}}, "slides": {"s02": {"title": "من الشات", "items": [{"title": "أول"}, {"title": "تاني"}]}}},
                                   ensure_ascii=False), encoding="utf-8")
        self.edit("apply", "--file", str(file))
        self.edit("cover", "--headline", "غلاف من الشات")
        self.edit("caption", "--field", "firstLine", "«غلاف من الشات» أول سطر")
        self.edit("caption", "--field", "perSlide", "--slide", "s02", "تعليق من الشات")
        self.edit("text", "s03", "--field", "body", "جملة من الشات")
        spec = self.read()
        spec["rev"] += 1
        spec["captionPack"].update(body="نص من الاستوديو.", firstLine="«غلاف من الاستوديو» أول سطر")
        spec["captionPack"]["perSlide"][1] = "تعليق من الاستوديو"
        spec["slides"][0]["headline"] = "غلاف من الاستوديو"
        spec["slides"][1].update(title="من الاستوديو", items=[{"title": "تاني"}])
        del spec["slides"][2]["body"]
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        words = lambda post: (post["captionPack"], [{k: s.get(k) for k in ("headline", "sub", "title", "body", "items", "bridge")} for s in post["slides"]])
        self.edit("log", "design", "سطر في السجل")
        for field in ("perSlide", "alt"):       # what quotes the cover follows it
            spec["captionPack"][field][0] = spec["captionPack"][field][0].replace("غلاف من الشات", "غلاف من الاستوديو")
        self.assertEqual(words(self.read()), words(spec))
        self.parse()
        self.assertEqual(words(self.read()), words(spec), "and a rebuild keeps them")
        edits = len(json.loads(self.record.read_text(encoding="utf-8"))["edits"])
        self.edit("log", "design", "سطر تاني")
        self.assertEqual(len(json.loads(self.record.read_text(encoding="utf-8"))["edits"]), edits + 1, "nothing changed since: nothing more to record")

    def test_a_restyled_post_written_again_keeps_the_way_its_cover_moves(self):
        again = ("--script", str(self.script), "--out", str(self.post), "--no-split", "--architecture", "news")
        made = self.read()["cover"]["motion"]
        for look in ("notebook", "swiss", "interface", "presence"):  # each of them would pick another motion for these words
            with self.subTest(look):
                self.edit("style", look)
                self.parse()
                self.assertEqual((self.read()["style"]["presetId"], self.read()["cover"]["motion"]), (look + "@1.0", made))
        brand = self.root / "brand.json"
        brand.write_text(json.dumps({"ext": {"coverKind": "still"}}), encoding="utf-8")
        self.parse(*again, "--brand", str(brand))
        self.assertEqual(self.read()["cover"]["motion"]["recipe"], "calm", "a new standing answer about the cover counts")
        self.parse(*again)
        self.assertEqual(self.read()["cover"]["motion"]["recipe"], "reorder", "without it the look chooses again")
        self.script.write_text(PASTE.replace("**موعد واضح**", "**3 مواعيد واضحة**"), encoding="utf-8", newline="\n")
        self.parse()
        self.assertEqual(self.read()["cover"]["motion"]["recipe"], "counter", "other words choose again")

    def test_studio_fill_changes_survive_a_later_editor_command_and_legacy_records(self):
        record = json.loads(self.record.read_text(encoding="utf-8"))
        record.pop("fillState", None)
        self.record.write_text(json.dumps(record), encoding="utf-8", newline="\n")
        spec = self.read()
        spec["captionPack"]["firstLine"] = "عنوان من النسخة المحفوظة"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.edit("text", "s02", "--field", "title", "النتيجة")
        self.fill.write_text("{}", encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"]["firstLine"], spec["captionPack"]["firstLine"])
        self.parse()
        self.assertEqual(self.read()["captionPack"]["firstLine"], spec["captionPack"]["firstLine"])

    def test_an_explicit_new_fill_overrides_the_saved_studio_value(self):
        spec = self.read()
        spec["captionPack"]["firstLine"] = "عنوان من الاستوديو"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.fill.write_text(json.dumps({"caption": {"firstLine": "عنوان مقصود من الملف"}}, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"]["firstLine"], "عنوان مقصود من الملف")

    def test_reusing_an_unchanged_fill_does_not_revert_studio_changes(self):
        spec = self.read()
        spec["captionPack"]["firstLine"] = "عنوان أحدث من الاستوديو"
        spec["slides"][1]["bridge"] = "جسر أحدث من الاستوديو"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"]["firstLine"], spec["captionPack"]["firstLine"])
        self.assertEqual(self.read()["slides"][1]["bridge"], spec["slides"][1]["bridge"])

    def test_fill_only_records_follow_a_changed_slide_structure(self):
        self.script.write_text(PASTE.replace("**سلايد ٤ — القفلة**", "**سلايد ٤ — مراجعة**\nراجع النتيجة.\n**سلايد ٥ — القفلة**"), encoding="utf-8", newline="\n")
        self.parse()
        self.assertEqual(len(self.read()["slides"]), 5)
        self.edit("text", "s05", "--field", "title", "الخلاصة")

    def test_conflicting_edits_have_explicit_backup_and_reset_commands(self):
        self.edit("style", "notebook")
        old_record = self.record.read_bytes()
        self.script.write_text(PASTE.replace("**سلايد ٤ — القفلة**", "**سلايد ٤ — مراجعة**\nراجع النتيجة.\n**سلايد ٥ — القفلة**"), encoding="utf-8", newline="\n")
        args = ["--script", str(self.script), "--out", str(self.post), "--no-split"]
        blocked = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(blocked.returncode, 75)
        self.assertIn("--discard-edits", blocked.stderr)
        self.assertIn("slide structure", blocked.stderr, "week.py starts a post over by these words")
        self.parse(*args, "--discard-edits")
        self.assertEqual(self.record.with_name("spec.edits.json.bak").read_bytes(), old_record)
        self.assertEqual(len(self.read()["slides"]), 5)
        self.record.with_name("spec.edits.json.bak").unlink()
        record = json.loads(self.record.read_text(encoding="utf-8"))
        record["specId"] = "foreign-post"
        self.record.write_text(json.dumps(record), encoding="utf-8", newline="\n")
        before = self.spec.read_bytes()
        self.edit("reset-record")
        self.assertEqual(self.spec.read_bytes(), before)
        self.edit("style", "poster")
        saved = (self.spec.read_bytes(), self.record.read_bytes(), self.record.with_name("spec.edits.json.bak").read_bytes())
        self.edit("reset-record", status=75)
        self.assertEqual(saved, (self.spec.read_bytes(), self.record.read_bytes(), self.record.with_name("spec.edits.json.bak").read_bytes()))

    def test_picture_replay_keeps_the_live_layout_with_or_without_design_snapshots(self):
        image = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        old_free = {"html": '<p data-field="body"></p>', "css": "p{font-size:32px}"}
        live_free = {"html": '<section><p data-field="body"></p></section>', "css": "p{font-size:46px}"}
        initial = self.read()
        original_record = json.loads(self.record.read_text(encoding="utf-8"))
        for storage in ("snapshots", "edits-only", "fill-only", "no-record"):
            with self.subTest(storage=storage):
                spec, record = copy.deepcopy(initial), copy.deepcopy(original_record)
                spec["slides"][1].update(type="proof", variant="screenshot", media={
                    "slot": "screenshot", "assetId": "plate-s02", "frame": "tape", "calmZone": "bottom"})
                spec["slides"][2]["free"] = live_free
                spec["assets"] = [{"id": "plate-s02", "kind": "image", "ref": image, "aiGenerated": False}]
                spec["ext"]["assetChecks"] = {"plate-s02": {"textChecked": True, "at": "2026-11-17T14:00:00Z"}}
                if storage == "no-record":
                    self.record.unlink(missing_ok=True)
                else:
                    fields = {"s02": {"free": old_free}, "s03": {"free": old_free}}
                    if storage == "fill-only":
                        record["fill"]["edits"] = fields
                    else:
                        record["edits"].append({"kind": "fields", "slides": fields})
                    if storage == "snapshots":
                        record["designState"]["slides"].update(fields)
                    else:
                        record.pop("designState", None)
                        record.pop("fillState", None)
                    self.record.write_text(json.dumps(record), encoding="utf-8")
                self.spec.write_text(json.dumps(spec), encoding="utf-8")
                self.edit("caption", "--field", "body", "A new caption")
                for run in (lambda: None, self.parse, lambda: self.parse("--spec", str(self.spec), "--fill", str(self.fill))):
                    run()
                    result = self.read()
                    self.assertEqual(result["captionPack"]["body"], "A new caption")
                    self.assertEqual(result["slides"], spec["slides"])
                    self.assertEqual(result["assets"], spec["assets"])
                    self.assertEqual(result["ext"]["assetChecks"], spec["ext"]["assetChecks"])

    def test_legacy_capture_does_not_freeze_manifest_managed_plate_bytes(self):
        spec = self.read()
        spec["assets"] = [{"id": "plate-s02", "kind": "image", "ref": "data:image/jpeg;base64,OLD", "aiGenerated": False},
                          {"id": "supplied-art", "kind": "image", "ref": "asset:supplied", "aiGenerated": False}]
        spec["ext"]["assetChecks"] = {"plate-s02": {"textChecked": True}, "supplied-art": {"textChecked": True}}
        spec["slides"][1]["media"] = {"slot": "photo", "assetId": "plate-s02"}
        managed = {"plate-s02"}
        edit = lane.legacy_edit(spec, managed)
        self.assertEqual([a["id"] for a in edit["post"]["assets"]], ["supplied-art"])
        self.assertNotIn("plate-s02", edit["post"]["ext"]["assetChecks"])
        self.assertNotIn("media", edit["slides"].get("s02", {}))
        # Previously recorded migrations must not overwrite a newer manifest encoding either.
        old = {"kind": "fields", "post": {"assets": spec["assets"], "ext": {"assetChecks": spec["ext"]["assetChecks"]}},
               "slides": {"s02": {"media": spec["slides"][1]["media"]}}}
        spec["assets"][0] = {**spec["assets"][0], "ref": "data:image/jpeg;base64,NEW"}
        lane.replay_edits(spec, {"edits": [old]}, managed)
        self.assertTrue(spec["assets"][0]["ref"].endswith("NEW"))

    def test_stdout_that_cannot_encode_arabic_does_not_crash(self):
        class LegacyStream:
            encoding = "cp1252"
            def __init__(self):
                self.parts = []
            def write(self, value):
                value.encode(self.encoding)
                self.parts.append(value)
            def flush(self):
                pass
        editor = support.load_module(EDITOR, "spec_edit_console")
        stream = LegacyStream()
        with mock.patch.object(sys, "stdout", stream):
            status = editor.main(["--spec", str(self.spec), "show"])
        self.assertIn(status, (0, 1, 2))
        self.assertTrue(stream.parts)
        self.edit("source", "add", "--url", "https://workshop.example/unicode", "--label", "تقرير 🔔", "--slide", "s02")
        stream = LegacyStream()
        with mock.patch.object(sys, "stdout", stream):
            editor.main(["--spec", str(self.spec), "show", "--format", "json"])
        parsed = json.loads("".join(stream.parts))
        self.assertTrue(any(s.get("location") == "تقرير 🔔" for s in parsed["sources"]))
        stream = LegacyStream()
        with mock.patch.object(sys, "stdout", stream):
            lane.main(["--spec", str(self.spec), "--fill", str(self.fill), "--format", "json"])
        self.assertIn("qa", json.loads("".join(stream.parts)))

    def test_cta_keeps_the_writers_caption_on_edit_and_rebuild(self):
        self.edit("cta", "--kind", "save", "--title", "احفظ القايمة دي", "--text", "وارجعلها قبل كل بوست جديد.")
        self.assertEqual(self.read()["captionPack"]["cta"], "احفظ القائمة.")
        self.parse()
        self.assertEqual(self.read()["captionPack"]["cta"], "احفظ القائمة.")

    def test_cta_joins_the_split_call_until_a_writer_supplies_a_caption(self):
        self.parse("--script", str(self.script), "--out", str(self.post), "--no-split", "--discard-edits")
        self.edit("cta", "--kind", "save", "--title", "احفظ القايمة دي", "--text", "وارجعلها قبل كل بوست جديد.")
        self.assertEqual(self.read()["captionPack"]["cta"], "احفظ القايمة دي وارجعلها قبل كل بوست جديد.")
        self.parse()
        self.assertEqual(self.read()["captionPack"]["cta"], "احفظ القايمة دي وارجعلها قبل كل بوست جديد.")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"]["cta"], "احفظ القائمة.")

    def test_a_second_cta_updates_generated_copy_and_keeps_an_explicit_caption_edit(self):
        self.parse("--script", str(self.script), "--out", str(self.post), "--no-split", "--discard-edits")
        self.edit("cta", "--kind", "save", "--title", "احفظ القايمة دي", "--text", "وارجعلها قبل كل بوست جديد.")
        self.edit("cta", "--kind", "save", "--title", "احفظ الجدول", "--text", "وارجع له بكرة.")
        call = "احفظ الجدول وارجع له بكرة."
        self.assertEqual(self.read()["captionPack"]["cta"], call)
        self.parse()
        self.assertEqual(self.read()["captionPack"]["cta"], call)
        self.edit("caption", "--field", "cta", call)
        self.edit("cta", "--kind", "question", "--title", "إيه رأيك", "--text", "في الشكل الجديد؟")
        self.parse()
        self.assertEqual(self.read()["captionPack"]["cta"], call)

    def test_legacy_cta_edit_replays_the_matching_complete_call_from_its_fill(self):
        title, tail = "احفظ القايمة دي", "وارجعلها قبل كل بوست جديد."
        full = "احفظ القايمة دي وارجعلها قبل كل بوست جديد."
        spec = self.read()
        record = json.loads(self.record.read_text(encoding="utf-8"))
        closing = {"type": "cta", "title": title, "cta": {"kind": "save", "text": tail}}
        spec["slides"][-1].update(closing)
        spec["captionPack"]["cta"] = tail
        record["fill"]["caption"]["cta"] = full
        record["fillState"]["captionPack"]["cta"] = tail
        record["edits"].append({"kind": "fields", "slides": {spec["slides"][-1]["id"]: closing},
                                "post": {"captionPack": {"cta": tail}}})
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.record.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse()
        self.assertEqual(self.read()["captionPack"]["cta"], full)
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"]["cta"], "احفظ القائمة.")
        # An explicit apply can deliberately set both fields even when the original full call is in the fill.
        fill = json.loads(self.fill.read_text(encoding="utf-8"))
        fill["caption"]["cta"] = full
        self.fill.write_text(json.dumps(fill, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        patch = self.root / "patch.json"
        patch.write_text(json.dumps({"slides": {spec["slides"][-1]["id"]: closing}, "post": {"captionPack": {"cta": tail}}},
                                    ensure_ascii=False), encoding="utf-8", newline="\n")
        self.edit("apply", "--file", str(patch))
        self.parse()
        self.assertEqual(self.read()["captionPack"]["cta"], tail)

    def test_discard_edits_names_the_backup_and_gives_the_recovery_in_arabic(self):
        backup = self.record.with_suffix(".json.bak")
        backup.write_bytes(b"previous edits")
        before = self.spec.read_bytes(), self.record.read_bytes()
        result = subprocess.run([sys.executable, str(SCRIPT), "--script", str(self.script), "--out", str(self.post),
                                 "--no-split", "--discard-edits"], capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(result.returncode, 75, result.stderr)
        self.assertIn(backup.name, result.stderr)
        self.assertIn("انقل", result.stderr)
        self.assertEqual((self.spec.read_bytes(), self.record.read_bytes()), before)
        self.assertEqual(backup.read_bytes(), b"previous edits")

    def test_all_cta_kinds_keyword_delivery_and_caption_asset(self):
        for kind in ("save", "send", "follow", "question"):
            self.edit("cta", "--kind", kind, "--title", "خطوتك القادمة", "--text", "اختر الخطوة المناسبة.")
            self.assertEqual(self.read()["slides"][-1]["cta"]["kind"], kind)
        self.edit("cta", "--kind", "keyword-dm", "--text", "اكتب «جدول».", status=64)
        self.edit("caption", "--field", "asset", "--keyword", "جدول", "--delivery", "instant", "--description", "جدول العمل")
        self.edit("cta", "--kind", "keyword-dm", "--text", "اكتب «جدول».")
        self.assertEqual(self.read()["captionPack"]["asset"]["keyword"], "جدول")

    def test_cover_quote_replacement_is_simultaneous_and_idempotent(self):
        self.edit("cover", "--headline", "موعد واضح ومناسب")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))
        self.assertEqual(self.read()["captionPack"]["firstLine"], "عنوان «موعد واضح ومناسب»")

    def test_approved_design_import_and_refused_system_fields(self):
        patch = self.root / "approved-design.json"
        data = {"post": {"assets": [{"id": "supplied-one", "kind": "image", "ref": "asset:supplied-one", "aiGenerated": False}]},
                "slides": {"s02": {"media": {"slot": "plate", "assetId": "supplied-one"}}}}
        patch.write_text(json.dumps(data), encoding="utf-8", newline="\n")
        self.edit("apply", "--file", str(patch))
        self.parse()
        self.assertEqual(self.read()["slides"][1]["media"], data["slides"]["s02"]["media"])
        for bad in ({"post": {"rev": 999}}, {"slides": {"s02": {"id": "s99"}}}, {"post": {"qa": {"status": "pass"}}}):
            before = self.spec.read_bytes()
            patch.write_text(json.dumps(bad), encoding="utf-8", newline="\n")
            self.edit("apply", "--file", str(patch), status=64)
            self.assertEqual(before, self.spec.read_bytes())

    def test_schema_validation_precedes_writes_and_partial_write_is_replayable(self):
        editor = support.load_module(EDITOR, "spec_edit_atomic")
        before = self.spec.read_bytes()
        real_write = lane.paths.write_json
        def fail_spec(path, value, **kwargs):
            # Compare real paths: a Windows runner hands out the temp folder in its short 8.3 form (RUNNER~1), and the two spellings differ.
            if os.path.normcase(os.path.realpath(path)) == os.path.normcase(os.path.realpath(self.spec)):
                raise OSError("simulated interrupted spec replacement")
            return real_write(path, value, **kwargs)
        with mock.patch.object(lane.paths, "write_json", side_effect=fail_spec), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(editor.main(["--spec", str(self.spec), "style", "poster"]), 73)
        self.assertEqual(before, self.spec.read_bytes())
        self.parse()
        self.assertEqual(self.read()["style"]["presetId"], "poster@1.0")


class TeamEditTests(unittest.TestCase):
    """Item 5 and 7: the creator's mid-work words reach the board; every by-hand edit of the sessions has a command."""
    setUp = EditorTests.setUp
    parse = EditorTests.parse
    edit = EditorTests.edit
    read = EditorTests.read

    def board(self):
        return (self.post / "board.md").read_text(encoding="utf-8")

    def change(self, data):
        file = self.root / f"change-{len(list(self.root.glob('change-*')))}.json"
        file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8", newline="\n")
        return str(file)

    def fill_for(self, count):
        file = self.root / "again.json"
        file.write_text(json.dumps({"caption": {"keywordLine": "تنظيم مواعيد الورشة كلها"}}, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.assertEqual(len(self.read()["slides"]), count)
        return file

    def test_a_creator_note_is_saved_word_for_word_and_read_back(self):
        words = "خلّي الألوان أهدى والعنوان أكبر شوية\nوارجع للنسخة الأولى من السلايد الثالث"
        before_spec = self.spec.read_bytes()
        res = self.edit("note", words, status=0)
        self.assertIn("board.md", res.stdout)
        self.assertEqual(self.spec.read_bytes(), before_spec, "a chat message is not an edit of the post: no new revision, no cleared approval")
        self.assertIn("## كلام المبدع {#creator}", self.board())
        self.edit("note", "ولا تدخل الغلاف في العنوان", status=0)
        out = self.edit("notes", status=0).stdout
        self.assertIn(words, out)
        self.assertLess(out.index(words), out.index("ولا تدخل"), "oldest first")
        as_json = json.loads(self.edit("notes", "--format", "json", status=0).stdout)
        self.assertEqual([n["text"] for n in as_json["notes"]], [words, "ولا تدخل الغلاف في العنوان"])
        self.assertFalse((self.post / "spec.json.lock").exists(), "the lock is released")

    def test_a_note_keeps_an_existing_guided_board_and_works_before_the_spec_exists(self):
        self.board_file = self.post / "board.md"
        self.board_file.write_text("# لوحة\n<!-- cs-board v1 -->\nmode: guided\n\n## البريف {#brief}\nالفكرة\n\n## السجل {#log}\n- director: قرار\n", encoding="utf-8", newline="\n")
        self.edit("note", "غيّرت رأيي: أبيض وأسود", status=0)
        text = self.board()
        self.assertIn("## البريف {#brief}\nالفكرة", text)
        self.assertIn("- director: قرار", text)
        self.assertEqual(text.count("{#creator}"), 1)
        fresh = self.root / "post-20261111-0099"
        res = subprocess.run([sys.executable, str(EDITOR), "--spec", str(fresh / "spec.json"), "note", "قبل ما يبدأ الفريق"],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=60)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("قبل ما يبدأ الفريق", (fresh / "board.md").read_text(encoding="utf-8"))

    def test_the_board_checker_accepts_the_creator_section(self):
        board_check = support.load_script("carousel-create", "board_check.py")
        self.assertIn("creator", board_check.SECTIONS)

    def test_a_busy_post_refuses_a_note(self):
        (self.post / "spec.json.lock").write_text(str(os.getpid()), encoding="utf-8")
        self.edit("note", "كلام", status=75)

    def test_item_rows_bullets_the_log_and_the_studio_link_have_commands(self):
        spec = self.read()
        slide = next(s for s in spec["slides"] if s["id"] == "s02")
        self.edit("items", "s02", "--add", "صف أول")
        self.edit("items", "s02", "--add", "صف جديد", "--text", "تفصيله")
        rows = next(s for s in self.read()["slides"] if s["id"] == "s02").get("items") or []
        self.assertEqual(rows[-1], {"title": "صف جديد", "text": "تفصيله"})
        self.edit("items", "s02", "--set", str(len(rows)), "--title", "صف معدّل")
        self.assertEqual(next(s for s in self.read()["slides"] if s["id"] == "s02")["items"][-1]["title"], "صف معدّل")
        self.edit("items", "s02", "--remove", str(len(rows)))
        self.assertEqual(len(next(s for s in self.read()["slides"] if s["id"] == "s02").get("items") or []), len(rows) - 1)
        self.edit("items", "s02", "--remove", "99", status=64)
        self.edit("bullets", "s03", "نقطة أولى", "نقطة ثانية")
        self.assertEqual(next(s for s in self.read()["slides"] if s["id"] == "s03")["bullets"], ["نقطة أولى", "نقطة ثانية"])
        self.edit("log", "design", "بوستر والرقم البطل؛ المراجعة النهائية SHIP")
        self.assertEqual(self.read()["ext"]["teamLog"][-1], {"k": "design", "t": "بوستر والرقم البطل؛ المراجعة النهائية SHIP"})
        self.edit("log", "design", "x" * 161, status=64)
        self.edit("studio-url", "https://claude.ai/artifact/example-one", "--brand-home", "https://claude.ai/artifact/example-two")
        self.assertEqual(self.read()["meta"]["studioUrl"], "https://claude.ai/artifact/example-one")
        self.assertEqual(self.read()["meta"]["brandHomeUrl"], "https://claude.ai/artifact/example-two")
        self.edit("studio-url", "http://plain.example/x", status=64)
        self.parse()  # a rebuild replays the edits
        self.assertEqual(self.read()["meta"]["studioUrl"], "https://claude.ai/artifact/example-one")
        self.assertEqual(next(s for s in self.read()["slides"] if s["id"] == "s03")["bullets"], ["نقطة أولى", "نقطة ثانية"])

    def test_a_cta_the_creator_asked_for_is_marked_so_the_variety_checks_leave_it_alone(self):
        self.edit("cta", "--kind", "question", "--title", "سؤال", "--text", "إيه رأيك؟", "--creator-words", "خلّي الختام سؤال")
        self.assertEqual(self.read()["ext"]["ctaChoice"], {"by": "creator", "kind": "question", "words": "خلّي الختام سؤال"})
        self.edit("cta", "--kind", "save", "--title", "احفظ", "--text", "احفظ القائمة.")
        self.assertEqual(self.read()["ext"]["ctaChoice"]["kind"], "question", "an unmarked edit does not erase the mark; the gate compares the kind")

    def test_the_hook_cover_that_becomes_a_title_carries_no_emphasis_marks(self):
        editor = support.load_module(EDITOR, "spec_edit_titles")
        self.assertEqual(editor.plain_title("==الجدول== جاهز"), "الجدول جاهز")
        self.assertEqual(editor.plain_title("خطوة  أولى…\nثم ==الثانية=="), "خطوة أولى… ثم الثانية")
        self.assertEqual(editor.plain_title(None), "")

    def test_a_refused_change_prints_no_json_and_a_blocked_one_does(self):
        """Both end with 2, and week.py tells them apart by this: what was refused is not in the post."""
        before = self.spec.read_bytes()
        res = self.edit("apply", "--file", self.change({"slides": {"s01": {"visual": {"place": {"media": {"y": 9000}}}}}}), "--format", "json", status=2)
        self.assertEqual((res.stdout.strip(), "E_SCHEMA" in res.stderr, self.spec.read_bytes() == before), ("", True, True))
        clip = {"file": "clip.mp4", "in": 2, "out": 1, "fit": "cover", "focus": {"x": 0.5, "y": 0.5}, "ending": "auto"}
        res = self.edit("apply", "--file", self.change({"post": {"cover": {"motion": {"clip": clip}}}}), "--format", "json", status=2)
        self.assertEqual((json.loads(res.stdout)["id"], self.read()["cover"]["motion"]["clip"]), (self.read()["id"], clip))

    def test_a_known_note_is_accepted_once_and_replaced_not_repeated(self):
        self.edit("accept-note", "V1.still-hold", "--reason", "the loop is short on purpose")
        self.edit("accept-note", "D6.orphan-connector@s03", "--reason", "seen on the phone")
        self.edit("accept-note", "V1.still-hold", "--reason", "same note, new words")
        notes = self.read()["ext"]["knownNotes"]
        self.assertEqual(sorted((n["rule"], n.get("slide")) for n in notes), [("D6.orphan-connector", "s03"), ("V1.still-hold", None)])
        self.assertEqual(next(n for n in notes if n["rule"] == "V1.still-hold")["reason"], "same note, new words")
        self.edit("accept-note", "not a rule", "--reason", "x", status=64)
        self.edit("accept-note", "D6.orphan-connector@s99", "--reason", "x", status=64)

    def test_an_editor_reads_the_words_by_field_and_corrects_them_in_one_go(self):
        rows = json.loads(self.edit("proof", "--format", "json").stdout)["fields"]
        names = [r["field"] for r in rows]
        self.assertEqual(names[:4], ["s01.headline", "s01.sub", "s02.title", "s02.body"])
        self.assertLess(names.index("s02.body"), names.index("s02.bridge"), "in the order they are read")
        self.assertEqual({n for n in names if n.startswith("caption.")}, {"caption.firstLine", "caption.keywordLine", "caption.body", "caption.cta",
                                                                          "caption.hashtags.0"}, "a slide's caption that repeats the slide is not read twice")
        self.assertFalse([n for n in names if "alt" in n or "hook" in n], "descriptions are written from the final pictures")
        text = {r["field"]: r["text"] for r in rows}
        fixes = [{"field": "s01.headline", "from": text["s01.headline"], "to": "موعدٌ واضح", "why": "x"},
                 {"field": "s02.title", "from": text["s02.title"], "to": "نتيجة الورش"},
                 {"field": "s03.title", "from": text["s03.title"], "to": "نتيجة تانية"}]
        file = self.root / "fixes.json"
        file.write_text(json.dumps(fixes, ensure_ascii=False), encoding="utf-8")
        out = json.loads(self.edit("proof", "--file", str(file), "--format", "json").stdout)
        spec = self.read()
        self.assertEqual(out["changed"], [f["field"] for f in fixes])
        self.assertEqual((spec["slides"][0]["headline"], spec["slides"][2]["title"]), ("موعدٌ واضح", "نتيجة تانية"))
        self.assertIn("موعدٌ واضح", spec["captionPack"]["firstLine"], "the caption quotes the cover as it is now")
        self.assertEqual(spec["captionPack"]["alt"][1], "نتيجة الورش", "and a description quotes its slide")
        spec["captionPack"]["perSlide"][1] = "تفاصيل أكتر عن الورش"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        self.assertIn("caption.perSlide.1: تفاصيل أكتر", self.edit("proof").stdout)
        again = json.loads(self.edit("proof", "--file", str(file), "--format", "json").stdout)
        self.assertEqual((again["changed"], again["rev"]), ([], spec["rev"]), "the same list twice changes nothing")
        self.parse()    # a rebuild replays the edits
        self.assertEqual(self.read()["slides"][2]["title"], "نتيجة تانية")

    def test_a_line_break_the_editor_adds_is_no_slash_on_the_slide(self):
        """The copy file shows a line break as " / ". One the editor added where the slide had none stood on it as a slash."""
        file = self.root / "fixes.json"

        def correct(field, words):
            now = {r["field"]: r["text"] for r in json.loads(self.edit("proof", "--format", "json").stdout)["fields"]}[field]
            file.write_text(json.dumps([{"field": field, "from": now, "to": words}], ensure_ascii=False), encoding="utf-8")
            self.edit("proof", "--file", str(file))
            return next(s for s in self.read()["slides"] if s["id"] == field[:3])["body"].replace("\u00a0", " ")

        self.assertEqual(correct("s02.body", "الكيك: يتقطع ويتوزع / الكوكيز: خفيفة"), "الكيك: يتقطع ويتوزع\nالكوكيز: خفيفة")
        self.assertEqual(correct("s02.body", "الكيك: يتقطع / الكوكيز: خفيفة جدًا"), "الكيك: يتقطع\nالكوكيز: خفيفة جدًا")
        self.assertEqual(correct("s02.body", "الكيك: يتقطع الكوكيز: خفيفة جدًا"), "الكيك: يتقطع\nالكوكيز: خفيفة جدًا", "one the editor lost stays")
        self.assertEqual(correct("s02.body", "كيك وكوكيز، ولكل واحد وقته"), "كيك وكوكيز، ولكل واحد وقته")
        self.assertEqual(correct("s02.body", "كيك وكوكيز، / ولكل واحد وقته"), "كيك وكوكيز،\nولكل واحد وقته", "nothing but a break")
        patch = self.root / "patch.json"
        patch.write_text(json.dumps({"slides": {"s03": {"body": "السرعة 3 متر / ثانية"}}}, ensure_ascii=False), encoding="utf-8")
        self.edit("apply", "--file", str(patch))
        self.assertEqual(correct("s03.body", "السرعة 4 متر / ثانية"), "السرعة 4 متر / ثانية", "a slash that was there is a slash")

    def test_only_a_whole_figure_or_a_whole_word_quotes_the_cover(self):
        """A price on the cover that changed made «135 جنيه» of the caption 150, and a short word of it was found inside longer ones."""
        spec = self.read()
        spec["slides"][0].update(sub="35 جنيه", kicker="سر")
        spec["captionPack"]["body"] = "الطقم 135 جنيه، والكبير 1,35 جنيه والصغير 35\u00a0جنيه.\nكسر سريع؟ ده سر الصنعة، وأسرارها كتير."
        spec["captionPack"]["perSlide"][1] = "الربع بـ1,350 جنيه"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        self.edit("cover", "--headline", "موعد واضح", "--sub", "50 جنيه", "--kicker", "سبب")
        self.assertEqual(self.read()["captionPack"]["body"].replace("\u00a0", " "),
                         "الطقم 135 جنيه، والكبير 1,35 جنيه والصغير 50 جنيه.\nكسر سريع؟ ده سبب الصنعة، وأسرارها كتير.")
        change = lambda number: self.edit("apply", "--file", self.change({"slides": {"s02": {"type": "stat", "title": "السعر", "body": None, "number": {"value": number, "unit": "جنيه"}}}}))
        change("350")
        self.edit("caption", "--field", "perSlide", "--slide", "s02", "كان 1,350 جنيه وبقى 350 جنيه، يعني أقل من 350.5")
        change("500")
        self.assertEqual(self.read()["captionPack"]["perSlide"][1].replace("\u00a0", " "), "كان 1,350 جنيه وبقى 500 جنيه، يعني أقل من 350.5")

    def test_a_list_of_places_can_be_all_that_changes(self):
        """``--only``: the creator said yes to these places after they saw which ones stay."""
        spec, file = self.read(), self.root / "fixes.json"
        spec["slides"][0]["sub"] = "35 جنيه"
        spec["captionPack"].update(body="الكيس الصغير 35 جنيه.", perSlide=["موعد واضح 35 جنيه", "نتيجة 35 جنيه", "تقرير", "احفظ القائمة"])
        spec["captionPack"]["alt"][:2] = ["غلاف: موعد واضح، 35 جنيه", "الكيس الصغير 35 جنيه"]
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        file.write_text(json.dumps([{"field": "s01.sub", "from": "35 جنيه", "to": "50 جنيه"}], ensure_ascii=False), encoding="utf-8")
        flat = lambda words: words.replace("\u00a0", " ")

        def pack():
            now = self.read()["captionPack"]
            return [flat(now["body"]), *map(flat, now["perSlide"][:2]), *map(flat, now["alt"][:2])]

        self.edit("proof", "--file", str(file), "--only")
        self.assertEqual(flat(self.read()["slides"][0]["sub"]), "50 جنيه")
        only = ["الكيس الصغير 35 جنيه.", "موعد واضح 50 جنيه", "نتيجة 35 جنيه", "غلاف: موعد واضح، 50 جنيه", "الكيس الصغير 35 جنيه"]
        self.assertEqual(pack(), only, "what describes the cover itself follows it")
        self.edit("log", "design", "سطر في السجل")
        self.assertEqual(pack(), only, "and the edits after it keep that")

    def test_a_corrected_line_outlives_a_new_one_beside_it(self):
        """A correction is recorded with the whole list it stands in. When the fill then changed another line of that list, the mistake came back."""
        fill, fixes = self.root / "again.json", self.root / "fixes.json"
        side = lambda label, text: {"label": label, "text": text}

        def build(*sides, bullets=("سطر أول", "سطر تاني")):
            fill.write_text(json.dumps({"edits": {"s02": {"type": "compare", "title": "الفرق", "body": None, "sides": list(sides)}, "s03": {"bullets": bullets}}}, ensure_ascii=False), encoding="utf-8")
            self.parse("--spec", str(self.spec), "--fill", str(fill))
            slides = self.read()["slides"]
            return [s["text"] for s in slides[1]["sides"]] + slides[2].get("bullets", [])

        before = side("قبل", "الشغل بيتاخر كل اسبوع")
        build(before, side("بعد", "الشغل في معاده"))
        fixes.write_text(json.dumps([{"field": "s02.sides.0.text", "from": before["text"], "to": "الشغل بيتأخر كل أسبوع"},
                                     {"field": "s03.bullets.1", "from": "سطر تاني", "to": "سطر ثاني"}], ensure_ascii=False), encoding="utf-8")
        self.edit("proof", "--file", str(fixes))
        self.assertEqual(build(before, side("بعد", "كل حاجة في وقتها"), bullets=("سطر جديد", "سطر تاني")),
                         ["الشغل بيتأخر كل أسبوع", "كل حاجة في وقتها", "سطر جديد", "سطر ثاني"])
        self.assertEqual(build(before, side("بعد", "كل حاجة في وقتها"), bullets=None), ["الشغل بيتأخر كل أسبوع", "كل حاجة في وقتها"])
        build(before, side("بعد", "كل حاجة في وقتها"), bullets=("سطر جديد", "سطر تاني"))
        self.assertEqual(build(side("قبل", "كلام تاني خالص"), side("بعد", "كل حاجة في وقتها"), bullets=("سطر جديد", "سطر تاني", "سطر أخير")),
                         ["كلام تاني خالص", "كل حاجة في وقتها", "سطر جديد", "سطر تاني", "سطر أخير"], "a new line, or a list of another length, is what the fill says")

    def test_a_big_number_is_kept_the_way_its_field_holds_it(self):
        """A brand that writes ٣٥ had the figure of a slide refused: the field takes 35, and the page draws it in their digits."""
        spec, file = self.read(), self.root / "fixes.json"
        spec["locale"]["digits"] = "arabic-indic"
        spec["slides"][1].update(type="stat", title="السعر", number={"value": "35", "unit": "جنيه"})
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        for old, new, kept in (("35", "50", "50"), ("50", "٧٥", "75"), ("75", "1,250", "1250"), ("1250", "٣٥٫٥", "35.5")):
            file.write_text(json.dumps([{"field": "s02.number.value", "from": old, "to": new}], ensure_ascii=False), encoding="utf-8")
            self.edit("proof", "--file", str(file))
            self.assertEqual(self.read()["slides"][1]["number"]["value"], kept)

    def test_the_number_of_a_drawing_or_a_chart_is_a_place_too(self):
        """A price can stand on a slide as a big drawn number or a bar, which are no words: a list of the words alone left them saying the old one."""
        spec, file = self.read(), self.root / "fixes.json"
        spec["slides"][1]["visual"] = {"anchor": {"kind": "numeral", "value": "35", "unit": "جنيه"}}
        spec["slides"][2]["visual"] = {"anchor": {"kind": "chart", "chart": {"kind": "bars-h", "unit": "جنيه", "values": [{"label": "القاهرة", "value": 35}, {"label": "طنطا", "value": 60.5}]}}}
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        drawn, bar = "s02.visual.anchor.value", "s03.visual.anchor.chart.values.%d.value"
        send = lambda *rows, **kw: file.write_text(json.dumps([dict(zip(("field", "from", "to"), r)) for r in rows], ensure_ascii=False), encoding="utf-8") and self.edit("proof", "--file", str(file), **kw)
        listed = json.loads(self.edit("proof", "--format", "json", status=0).stdout)
        self.assertEqual([(f["field"], f["text"]) for f in listed["figures"]], [(drawn, "35"), (bar % 0, "35"), (bar % 1, "60.5")])
        self.assertNotIn(drawn, [f["field"] for f in listed["fields"]], "whoever reads the words is not asked about them")
        self.assertIn("a number", send((drawn, "35", "50"), (bar % 0, "35", "خمسين"), status=65).stderr)
        send((drawn, "35", "50"), (bar % 0, "35", "50"))
        slides = self.read()["slides"]
        self.assertEqual(slides[1]["visual"]["anchor"]["value"], "50")
        self.assertEqual([v["value"] for v in slides[2]["visual"]["anchor"]["chart"]["values"]], [50, 60.5])

    def test_a_slides_own_caption_follows_its_words(self):
        file, spec = self.root / "change.json", self.read()
        send = lambda slides: file.write_text(json.dumps({"slides": slides}, ensure_ascii=False), encoding="utf-8") and \
            json.loads(self.edit("apply", "--file", str(file), "--format", "json").stdout)["notes"]
        tools = [{"title": "لوح خشب"}, {"title": "زاويتين حديد"}]
        send({"s02": {"title": "حضّر دول الأول", "body": None, "items": tools}})
        spec = self.read()
        spec["captionPack"]["perSlide"][1:3] = ["حضّر دول الأول. لوح خشب. زاويتين حديد", "اللي بيستعجل بيدفع مرتين"]
        spec["captionPack"]["alt"][1] = "صفحة 2: حضّر دول الأول. لوح خشب. زاويتين حديد"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        notes = send({"s02": {"title": "حضّر دول", "items": tools + [{"title": "شنيور وريشة"}]}, "s03": {"title": "جاهز؟"}})
        pack = self.read()["captionPack"]
        self.assertEqual(pack["perSlide"][1], "حضّر دول. لوح خشب. زاويتين حديد. شنيور وريشة")
        self.assertEqual(pack["alt"][1].replace("\u00a0", " "), "صفحة 2: حضّر دول. لوح خشب. زاويتين حديد. شنيور وريشة")
        self.assertEqual(pack["perSlide"][2], "اللي بيستعجل بيدفع مرتين", "one that says something else is the writer's")
        self.assertEqual([n[:3] for n in notes if "own caption" in n], ["s03"], notes)
        self.parse()    # a rebuild replays the edits
        self.assertEqual(self.read()["captionPack"]["perSlide"][1], pack["perSlide"][1])
        long = [{"title": "حاجة طويلة جدًا رقمها %d" % n} for n in range(1, 7)]
        send({"s02": {"items": long}})
        line = self.read()["captionPack"]["perSlide"][1]
        self.assertTrue(line.startswith("حضّر دول. حاجة طويلة") and len(line) <= 100, line)
        stat = lambda value: {"type": "stat", "title": "توصيل الطقم", "body": None, "items": None, "number": {"unit": "جنيه", "value": value}}
        send({"s02": stat("35")})
        for told, says in (("توصيل الطقم. 35 جنيه", "توصيل الطقم. 50 جنيه"), ("عربية ماشية وعليها 35 جنيه، مش 350", "عربية ماشية وعليها 50 جنيه، مش 350")):
            spec = self.read()
            spec["captionPack"]["perSlide"][1], spec["captionPack"]["alt"][1] = told, "صفحة 2: " + told.replace(" جنيه", "\u00a0جنيه")
            self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            left = [n for n in send({"s02": stat("50")}) if "own caption" in n]
            pack = self.read()["captionPack"]
            self.assertEqual([pack["perSlide"][1].replace("\u00a0", " "), pack["alt"][1].replace("\u00a0", " "), left], [says, "صفحة 2: " + says, []], "a number and its unit are one")
            send({"s02": stat("35")})

    def slides(self):
        return [(s["id"], s["n"], s.get("bridge")) for s in self.read()["slides"]]

    def test_a_slide_that_leaves_takes_only_what_was_its_own(self):
        self.edit("text", "s03", "--field", "title", "النتيجة الثانية")
        self.edit("text", "s02", "--field", "title", "نتيجة الورشة الأولى")
        self.edit("apply", "--file", self.change({"post": {"captionPack": {"perSlide": ["موعد واضح", "نتيجة", "تقرير", "احفظ القائمة"]}}}))
        self.edit("alt", "s04", "صفحة 4: احفظ القائمة")
        self.edit("apply", "--file", self.change({"post": {"assets": [{"id": "draw-s02", "kind": "svg", "ref": "data:image/svg+xml;base64,PHN2Zy8+", "alt": "رسم", "aiGenerated": False}]},
                                                  "slides": {"s02": {"media": {"slot": "icon", "assetId": "draw-s02"}}}}))
        self.assertEqual(self.slides(), [("s01", 1, None), ("s02", 2, "التفاصيل التالية"), ("s03", 3, "وبعد القياس"), ("s04", 4, None)])
        self.edit("slide", "drop", "s02")
        self.assertEqual(self.slides(), [("s01", 1, None), ("s03", 2, "وبعد القياس"), ("s04", 3, None)])
        spec, descriptions = self.read(), ["غلاف: موعد واضح، خطوة صغيرة", "تقرير الورشة", "صفحة\u00a03: احفظ القائمة"]
        self.assertEqual(spec["captionPack"]["alt"], descriptions)
        self.assertEqual(spec["captionPack"]["perSlide"], ["موعد واضح", "تقرير", "احفظ القائمة"])
        self.assertEqual([a["id"] for a in spec.get("assets") or []], [])
        self.assertFalse([c for c in spec["claims"] if c["where"].startswith("s02.")])
        for again in (("text", "s03", "--field", "body", "التغيير 19% فقط."), ("caption", "--field", "firstLine", "عنوان «موعد واضح» للورشة")):
            self.edit(*again)       # the record speaks of three slides now
        self.parse("--spec", str(self.spec), "--fill", str(self.fill_for(3)))
        self.assertEqual(self.slides(), [("s01", 1, None), ("s03", 2, "وبعد القياس"), ("s04", 3, None)])
        self.assertEqual((self.read()["slides"][1]["title"], self.read()["captionPack"]["alt"]), ("النتيجة الثانية", descriptions))

    def test_the_line_that_leads_to_a_slide_stays_in_front_of_it(self):
        put = self.change({"title": "قبل القياس", "body": "راجع الجدول أول الأسبوع.", "bridge": "وبعد المراجعة؟"})
        note = self.edit("slide", "add", "--after", "s02", "--file", put).stdout
        self.assertEqual(self.slides(), [("s01", 1, None), ("s02", 2, "التفاصيل التالية"), ("s05", 3, "وبعد المراجعة؟"), ("s03", 4, "وبعد القياس"), ("s04", 5, None)])
        self.assertIn("s02 leads on with «التفاصيل التالية» now", note, "the new slide brought its own line, so the one before it is only read again")
        self.assertEqual(self.read()["slides"][2]["type"], "item")
        self.assertEqual(self.read()["captionPack"]["perSlide"], ["موعد واضح", "نتيجة", "قبل القياس", "تقرير", "احفظ القائمة"])
        self.edit("text", "s02", "--field", "bridge", "إزاي تراجعه؟")
        self.assertIn("s03 has no line to the next slide", self.edit("slide", "move", "s03", "--after", "1").stdout)
        self.assertEqual(self.slides(), [("s01", 1, None), ("s03", 2, None), ("s02", 3, "إزاي تراجعه؟"), ("s05", 4, "وبعد القياس"), ("s04", 5, None)])
        self.edit("slide", "drop", "s05")
        self.edit("slide", "add", "--after", "s02", "--file", self.change({"title": "من غير جملة بعده"}))
        self.assertEqual(self.slides()[2:], [("s02", 3, None), ("s06", 4, "وبعد القياس"), ("s04", 5, None)], "an id is never given twice")

    def test_the_cover_and_the_closing_slide_keep_their_places(self):
        before, put = self.spec.read_bytes(), self.change({"title": "قبل القياس"})
        for words in (("drop", "s01"), ("move", "s04", "--after", "s01"), ("move", "s02", "--after", "s04"), ("move", "s02", "--after", "s02"), ("add", "--after", "s04", "--file", put),
                      ("add", "--file", put), ("drop",), ("drop", "s09"), ("move", "s02"), ("add", "--after", "s02", "--file", self.change({"id": "s09"}))):
            self.assertIn("cs-error: E_USAGE", self.edit("slide", *words, status=64).stderr, words)
        self.assertEqual(self.spec.read_bytes(), before)

    def test_a_correction_keeps_the_empty_line_between_two_paragraphs(self):
        spec = self.read()
        spec["captionPack"]["body"] = "أول فقرة هنا\nوسطرها التاني\n\nوالفقرة التانية"
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        file = self.root / "fixes.json"
        file.write_text(json.dumps([{"field": "caption.body", "from": "أول فقرة هنا / وسطرها التاني / والفقرة التانية",
                                     "to": "أول فقرة هنا / وسطرها الثاني / والفقرة الثانية"}], ensure_ascii=False), encoding="utf-8")
        self.edit("proof", "--file", str(file))
        self.assertEqual(self.read()["captionPack"]["body"], "أول فقرة هنا\nوسطرها الثاني\n\nوالفقرة الثانية")

    def test_a_correction_of_words_that_are_not_there_is_refused(self):
        before, file = self.spec.read_bytes(), self.root / "fixes.json"
        for rows, status in (([{"field": "s02.title", "from": "نتيجة الورشة", "to": "نتيجة"}, {"field": "s03.title", "from": "كلام تاني", "to": "نتيجة"}], 65),
                             ([{"field": "s09.title", "from": "a", "to": "b"}], 65), ([{"field": "s02.title", "to": "b"}], 64), ({"s02.title": "b"}, 64)):
            file.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            err = self.edit("proof", "--file", str(file), status=status).stderr
            self.assertEqual(self.spec.read_bytes(), before, err)
        file.write_text(json.dumps([{"field": "s03.title", "from": "كلام تاني", "to": "نتيجة"}], ensure_ascii=False), encoding="utf-8")
        self.assertIn("نتيجة ثانية", self.edit("proof", "--file", str(file), status=65).stderr, "it says what stands there")

    def test_apply_accepts_the_hook_record_so_no_script_patches_it(self):
        patch = self.root / "hook.json"
        patch.write_text(json.dumps({"post": {"hook": {"freeReason": "الغلاف كتبه المبدع"}}}, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.edit("apply", "--file", str(patch))
        self.assertEqual(self.read()["hook"]["freeReason"], "الغلاف كتبه المبدع")


if __name__ == "__main__":
    unittest.main()
