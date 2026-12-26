"""Tests for carousel-create/scripts/script_to_spec.py: the creator's finished script becomes a spec without the writers' room.

Run: python -m unittest discover -s tests/unit/py -p "test_script_to_spec.py"   (standard library only)
"""
from __future__ import annotations

import json
import argparse
import copy
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

try:
    import b7_support as support
except ImportError:
    from . import b7_support as support

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "plugins" / "carousel-studio" / "skills" / "carousel-create" / "scripts" / "script_to_spec.py"
BRAND = REPO / "docs" / "examples" / "brand.example.json"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}

def setUpModule():
    global _picker
    _picker = support.load_script("carousel-create", "script_to_spec.py", "script_to_spec_motion")


def tearDownModule():
    support.cleanup()


class OneBuilderTests(unittest.TestCase):
    def test_one_keeps_fast_mode_two_line_headline_and_its_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            post = Path(tmp)
            cover = "مكتبك صغير؟\n==جرب الفكرة دي=="
            script = post / "script.md"
            script.write_text(cover + "\n---\nجرب كده\n---\nلم الورق\n---\nرتب الكتب\n---\nاحفظ الخطوات", encoding="utf-8")
            cmd = [sys.executable, str(SCRIPT), "--script", str(script), "--out", tmp, "--brand", str(BRAND),
                   "--team-mode", "fast", "--lane", "one"]
            result = subprocess.run(cmd, capture_output=True, encoding="utf-8", env=ENV)
            self.assertIn(result.returncode, (0, 1, 2), result.stderr)
            spec = json.loads((post / "spec.json").read_text(encoding="utf-8"))
            self.assertEqual(spec["mode"], "fast")
            self.assertEqual(spec["approvals"], {})
            self.assertEqual(spec["slides"][0]["headline"], cover)
            record = post / "team-budget.json"
            self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["lane"], "one")
            validator = support.load_script("carousel-create", "validate.py")
            self.assertEqual(validator.team_checks(str(post / "spec.json"), spec, "design"), [])
            result = subprocess.run(cmd[:-3] + ["guided", "--lane", "one"], capture_output=True, encoding="utf-8", env=ENV)
            self.assertEqual(result.returncode, 64)

    def test_one_keeps_the_slides_that_were_planned_and_reports_a_long_slide_two(self):
        for text in ("""1. Why is your dough flat?
2. Your starter is not ready
A weak starter cannot lift the dough, so wait until it doubles before you mix.
3. Feed it early
The night before.
4. Save this for bake day
""", """1. عجينتك مش بتخمر؟
2. الخميرة لسه ضعيفة
الخميرة الضعيفة مش بترفع العجينة، فاستنى لحد ما حجمها يتضاعف قبل العجن.
3. غذيها بدري
من الليل.
4. احفظ الخطوات
"""):
            with self.subTest(text=text[3:15]), tempfile.TemporaryDirectory() as tmp:
                post = Path(tmp)
                (post / "script.md").write_text(text, encoding="utf-8")
                for lane, count in (("one", 4), (None, 5)):
                    out = post / ("post-%s" % lane)
                    cmd = [sys.executable, str(SCRIPT), "--script", str(post / "script.md"), "--out", str(out), "--brand", str(BRAND), "--dialect", "en" if "dough" in text else "eg"]
                    result = subprocess.run(cmd + (["--team-mode", "fast", "--lane", lane] if lane else []), capture_output=True, encoding="utf-8", env=ENV)
                    self.assertIn(result.returncode, (0, 1, 2), result.stderr)
                    slides = json.loads((out / "spec.json").read_text(encoding="utf-8"))["slides"]
                    self.assertEqual(len(slides), count, [x["type"] for x in slides])
                    if lane:
                        self.assertIn("C3.words", result.stdout)


class PastedFormatsTests(unittest.TestCase):
    def parse(self, text, digits="western", **options):
        args = argparse.Namespace(no_split2=False, no_split=False, style=None, architecture="news",
                                  out="post-20261111-0001", id=None, intent="save", awareness="problem", dialect=None)
        vars(args).update(options)
        with mock.patch.object(_picker.cs_rules, "platform", side_effect=lambda key, default=None: 10 if key == "plugin.slides.hardMax" else default):
            return _picker.make_spec(args, text, {"locale": {"digits": digits}})

    def test_pipe_headings_paste_wrapper_and_preamble(self):
        spec, _ = self.parse('''<pasted_content id="fresh">
كاروسيل عن تنظيم المكتب
١ | الغلاف
**مساحة صغيرة…\nوفكرة واضحة**
خطوة بسيطة
٢ | أهم المميزات
* ضع **الأوراق** في ملف.
* احفظ المرجع باسم `@المكتب`.
٣ | جرّب الفكرة
«رتّب سطح المكتب، واترك مساحة للكتابة.»
</pasted_content>''', no_split=True)
        self.assertEqual(len(spec["slides"]), 3)
        self.assertEqual(spec["slides"][0]["headline"], "مساحة صغيرة…\nوفكرة واضحة")
        self.assertEqual(spec["slides"][0]["sub"], "خطوة بسيطة")
        self.assertEqual(spec["slides"][1]["bullets"], ["ضع الأوراق في ملف.", "احفظ المرجع باسم @المكتب."])
        self.assertEqual(spec["slides"][2]["body"], "«رتّب سطح المكتب، واترك مساحة للكتابة.»")

    def test_numbered_cover_label_keeps_the_actual_headline_and_the_inner_copy(self):
        for heading in ("1. الغلاف: قبل ما تنشر", "١. الغلاف： قبل ما تنشر", "**Slide 1 — Cover: قبل ما تنشر**",
                        "سلايد ١ — 1. الغلاف: قبل ما تنشر"):
            with self.subTest(heading=heading):
                spec, _ = self.parse(heading + "\nمن غير مصمم\n---\n2. الغلاف الجيد: ليه بيفرق؟\n"
                                     "الغلاف: جزء من شكل المنشور.\n---\n3. احفظ المنشور.", no_split=True)
                cover, inner = spec["slides"][:2]
                self.assertEqual((cover["headline"], cover["sub"]), ("قبل ما تنشر", "من غير مصمم"))
                self.assertEqual((inner["title"], inner["body"]), ("الغلاف الجيد: ليه بيفرق؟", "الغلاف: جزء من شكل المنشور."))

    def test_generated_metadata_uses_the_current_package_version(self):
        spec, _ = self.parse("1. الغلاف\nفكرة واضحة\n2. احفظ الفكرة", no_split=True)
        package = json.loads((REPO / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["meta"]["generator"]["version"], package["version"])

    def test_mixed_headings_separators_and_inline_spans(self):
        for first in ("١ — الكافر", "**١ — الكافر**", "**سلايد ١ — الغلاف**", "1 | الغلاف"):
            with self.subTest(first=first):
                spec, _ = self.parse(first + '''
**موعد واحد واضح**
---
**٢ — نتيجة مفيدة في يوم!**
ظهر *التغيير* بنسبة **٢٧٪**.
**سلايد ٣**
**قائمة المراجعة**
• افتح الملف.
- اقرأ السطر.
سلايد ٤ — القفلة
احفظ القائمة.
''', no_split=True)
                self.assertEqual([s["type"] for s in spec["slides"]], ["cover", "item", "checklist", "cta"])
                self.assertEqual(spec["slides"][1]["title"], "نتيجة مفيدة في يوم!")
                self.assertIn("27%", spec["slides"][1]["body"])
                self.assertEqual(spec["slides"][2]["title"], "قائمة المراجعة")
                self.assertNotIn("*", json.dumps(spec["slides"], ensure_ascii=False))

    def test_links_are_deduplicated_sources_and_follow_split_slides(self):
        spec, _ = self.parse('''١ — الغلاف
تجربة الورشة
٢ — النتيجة
الزيادة 27%. [تقرير الورشة](https://reports.example/results?utm_source=chat&part=main)
٣ — القياس
المكسب 31%. https://reports.example/results?part=main&utm_medium=chat
٤ — بلا مصدر
الزيادة 43%.
٥ — القفلة
احفظ التقرير.
''', no_split=True)
        self.assertEqual(len(spec["sources"]), 1)
        source = spec["sources"][0]
        self.assertEqual((source["kind"], source["ref"], source["location"]), ("url", "https://reports.example/results?part=main", "تقرير الورشة"))
        self.assertEqual(spec["slides"][1]["sourceIds"], [source["id"]])
        self.assertEqual(spec["slides"][2]["sourceIds"], [source["id"]])
        self.assertNotIn("http", json.dumps(spec["slides"]))
        findings = _picker.csqa.run_text_gates(spec, gates=["SRC1"])
        # The unsourced figure is the creator's own: it never blocks, and it stays listed as his claim.
        self.assertEqual([r["rule"] for r in findings if r["sev"] == "BLOCK"], [])
        self.assertEqual([c["text"] for c in spec["claims"] if c["where"] == "s04.body"], ["الزيادة 43%."])
        legacy = {k: v for k, v in spec.items() if k != "claims"}
        self.assertEqual({r.get("slide") for r in _picker.csqa.run_text_gates(legacy, gates=["SRC1"]) if r["rule"] == "SRC1.missing"}, {"s04"},
                         "a post made before the claims record blocks as it always did")

    def test_source_mentions_are_not_copy_and_digits_follow_brand(self):
        spec, notes = self.parse('''١ — الغلاف
نتيجة واضحة
٢ — التفاصيل
القيمة **27%**.
المصدر: Atlas by Workshop
٣ — المرجع
خطوة أخيرة.
reports.example
٤ — القفلة
احفظ المرجع.
''', digits="arabic-indic", no_split=True)
        self.assertIn("٢٧٪", spec["slides"][1]["body"])
        self.assertNotIn("Atlas by Workshop", spec["slides"][1]["body"])
        self.assertNotIn("reports.example", spec["slides"][2]["body"])
        self.assertTrue(any("Atlas by Workshop" in n for n in notes))

    def test_an_english_sentence_with_by_is_copy(self):
        spec, _ = self.parse("1. Cover\nA clear schedule\n2. The result\nThis was made by Workshop.\n3. Save the schedule.", no_split=True)
        self.assertEqual(spec["slides"][1]["body"], "This was made by Workshop.")

    def test_source_shaped_names_inside_sentences_keep_their_words(self):
        for line in ("أنا أكتب بـ Node.js", "أنشر على Vercel.com", "ادخل على claude.ai", "This was Designed by Apple",
                     "جرّب أداة Node.js", "اقرا الدليل على react.dev", "النتيجة 45٪ — Nielsen Norman Group by Jakob Nielsen"):
            with self.subTest(line=line):
                refs, mentions = [], []
                self.assertEqual(_picker.extract_sources(line, refs, mentions), line)
                self.assertEqual(mentions, [])
                self.assertEqual(refs, [])
        for line in ("reports.example", "المصدر: reports.example", "source: Designed by Apple", "via: reports.example", "عن: reports.example"):
            mentions = []
            self.assertEqual(_picker.extract_sources(line, [], mentions), "")
            self.assertEqual(len(mentions), 1)

    def test_inline_link_labels_and_bare_url_punctuation_are_preserved(self):
        refs = []
        line = "التفاصيل في [التقرير](https://study.example/result?utm_source=ig&x=1)."
        self.assertEqual(_picker.extract_sources(line, refs, []), "التفاصيل في التقرير.")
        self.assertEqual(refs[0]["ref"], "https://study.example/result?x=1")
        self.assertEqual(_picker.extract_sources("راجع (https://study.example/result)  ثم جرّب.", [], []), "راجع ثم جرّب.")
        self.assertEqual(_picker.extract_sources("استدع دالة() هنا.", [], []), "استدع دالة() هنا.")

    def test_short_carousel_note_follows_the_platform_warning_threshold(self):
        for count in (3, 4, 5, 6):
            script = "\n---\n".join(["فكرة واضحة"] + ["تفصيل مفيد" for _ in range(count - 2)] + ["احفظ المنشور"])
            _, notes = self.parse(script, no_split=True)
            warnings = [n for n in notes if "slides:" in n]
            self.assertEqual(bool(warnings), count < 4, notes)
            self.assertFalse(any("under 6" in n for n in notes))

    def test_action_only_ending_keeps_the_verb_in_the_cta(self):
        spec, _ = self.parse("فكرة واضحة\n---\nتفصيل مفيد\n---\nاحفظ المنشور", no_split=True)
        self.assertEqual(spec["slides"][-1]["cta"], {"kind": "save", "text": "احفظ المنشور"})

    def test_prose_does_not_invent_grid_cards_or_timeline_nodes(self):
        spec, _ = self.parse("1. Cover\nPlan the workshop\n2. The sequence\nRead the note, then choose a date.\n3. Save the plan.", no_split=True)
        self.assertFalse({s["type"] for s in spec["slides"]} & {"grid", "timeline"})

    def test_no_closing_copy_is_invented_even_for_a_question(self):
        for ending in ("خطوة أخيرة", "أي موعد يناسبك؟"):
            spec, notes = self.parse("١ — الغلاف\nرتّب موعدك\n٢ — الفكرة\nاستخدم تقويمك.\n٣ — النهاية\n" + ending, no_split=True)
            dump = json.dumps(spec["slides"], ensure_ascii=False)
            self.assertNotIn("اكتب إجابتك", dump)
            self.assertIn(ending, dump)
            if "؟" not in ending:
                self.assertTrue(any("offer" in n and "save" in n and "question" in n for n in notes))

    def test_no_word_or_bullet_is_lost_or_reordered(self):
        spec, _ = self.parse("١ — الغلاف\nعنوان واحد\n\nسطر ثان\n\nسطر ثالث\n\nسطر رابع\n٢ — الترتيب\nقبل\n- وسط\nبعد\n- أخير\n٣ — القفلة\nاحفظ القائمة.", no_split=True)
        self.assertIn("سطر ثالث", spec["slides"][0]["sub"])
        self.assertIn("سطر رابع", spec["slides"][0]["sub"])
        self.assertEqual(spec["slides"][1]["body"], "قبل\nوسط\nبعد\nأخير")
        bullets = "\n".join("- عنصر %s" % chr(65 + i) for i in range(9))
        spec, _ = self.parse("1. غلاف\nنص\n2. القائمة\n" + bullets + "\n3. احفظ القائمة.", no_split=True)
        self.assertIn("عنصر I", json.dumps(spec["slides"], ensure_ascii=False))

    def test_ten_slide_budget_covers_rehook_and_cta_splitting(self):
        sections = ["1. غلاف\nعنوان"] + ["%d. بند\nجملة قصيرة.\n\nجملة تالية من كلمات كثيرة توضح الفكرة بشكل كاف لكل من يقرأها." % n for n in range(2, 10)] + ["10. ختام\nفكرة سابقة.\n\nاحفظ القائمة."]
        spec, notes = self.parse("\n".join(sections))
        self.assertEqual(len(spec["slides"]), 10)
        self.assertIn("احفظ القائمة.", json.dumps(spec["slides"], ensure_ascii=False))
        self.assertTrue(any("not split" in n for n in notes))

    def test_excess_slides_are_kept_with_shortest_neighbour_merge_advice(self):
        text = "\n".join("%d. بند\n%s" % (n, "قصير" if n in (5, 6) else "فكرة لها عدة كلمات مختلفة هنا") for n in range(1, 12))
        spec, notes = self.parse(text, no_split=True)
        self.assertEqual(len(spec["slides"]), 11)
        merges = [n for n in notes if "merge" in n]
        self.assertTrue(merges and "s05 + s06" in merges[0], merges)
        idx = copy.deepcopy(_picker.cs_rules.index())
        idx["checks"]["C5.slide-count"]["def"]["params"]["max"] = 10
        with mock.patch.object(_picker.cs_rules, "index", return_value=idx):
            findings = _picker.csqa.run_text_gates(spec, gates=["C5"])
        self.assertTrue(any(r["rule"] == "C5.slide-count" and r["sev"] == "BLOCK" for r in findings))

    def test_closing_actions_and_options_keep_their_rendered_order_without_duplicate_words(self):
        closing = "موعدك القادم؟\n\nصباحًا أم مساءً؟\n\nاكتب الموعد.\n\nوتابع جدول الورشة."
        spec, _ = self.parse("١ — الغلاف\nنرتب اليوم\n٢ — التفاصيل\nخطوة بسيطة.\n٣ — القفلة\n" + closing, no_split=True)
        last = spec["slides"][-1]
        rendered = " ".join(last.get(k, "") for k in ("title", "body")) + " " + last["cta"]["text"]
        self.assertEqual(" ".join(rendered.split()), " ".join(closing.split()))

    def test_the_name_of_the_last_slide_is_not_on_it_when_the_team_wrote_the_words(self):
        """A real week closed both its posts with «الخاتمة: …»: the writer named the slide the way «سلايد 1 — الغلاف» does, and followers read it."""
        text = "سلايد 1 — الغلاف\nنرتب اليوم\nسلايد 2 — التفاصيل\nخطوة بسيطة.\nسلايد 3 — %s\nاحفظ البوست."
        last = lambda heading, **options: self.parse(text % heading, **options)[0]["slides"][-1]["title"]
        for heading in ("الخاتمة: كيكتك توصلك بدون لخبطة", "القفلة: كيكتك توصلك بدون لخبطة", "CTA: كيكتك توصلك بدون لخبطة", "كيكتك توصلك بدون لخبطة"):
            self.assertEqual(last(heading, team_mode="fast"), "كيكتك توصلك بدون لخبطة", heading)
        self.assertEqual(last("الخاتمة: كيكتك توصلك"), "الخاتمة: كيكتك توصلك", "a creator's own script says what it says")
        self.assertEqual(last("الخطوة الأخيرة: كيكتك توصلك", team_mode="fast"), "الخطوة الأخيرة: كيكتك توصلك")

    def test_the_first_line_of_the_teams_last_slide_is_its_title(self):
        """A real post ended on a big «الخلاصة» that nobody wrote: the title above the ask began with «احفظ» too, and both went into the ask."""
        def last(ending, **mode):
            slide = self.parse("Slide 1 — الغلاف\nكيف تطلب كيكتك\n\nSlide 2 — اختار طلبك\nكيك أو كوكيز؟\n\nSlide 3 — اطلب بدري\nقبل بيومين.\n\nSlide 4 — " + ending, **mode)[0]["slides"][-1]
            return (slide["type"], slide["title"], slide["cta"]["kind"], slide["cta"]["text"], *([slide["body"]] if "body" in slide else []))
        ask = "احفظ البوست للمرة الجاية"
        for ending in ("الخاتمة\nاحفظ طريقة الطلب\n" + ask, "احفظ طريقة الطلب\n" + ask, "الخاتمة: احفظ طريقة الطلب\n" + ask):
            self.assertEqual(last(ending, team_mode="fast"), ("cta", "احفظ طريقة الطلب", "save", ask), ending)
        self.assertEqual(last("احفظها لعجنتك الجاية\nارجع لها قبل ما تعجن", team_mode="fast"), ("cta", "احفظها لعجنتك الجاية", "save", "ارجع لها قبل ما تعجن"))
        self.assertEqual(last("احفظ طريقة الطلب\nخطوة خطوة\n" + ask, team_mode="fast"), ("cta", "احفظ طريقة الطلب", "save", ask, "خطوة خطوة"), "and what is between them is the body")
        self.assertEqual(last("الخاتمة\n" + ask, team_mode="fast"), ("cta", "احفظ البوست", "save", "للمرة الجاية"), "one line stands on the slide in two parts")
        self.assertEqual(last("احفظ طريقة الطلب\n" + ask), ("cta", "احفظ طريقة الطلب", "save", ask), "a creator's own two lines too")

    def test_a_last_slide_of_one_line_shows_only_that_line(self):
        """A creator who pasted a finished script got a giant «الخلاصة» over the one line they wrote."""
        def last(line, **mode):
            spec, notes = self.parse("ليه زرعتك بتدبل؟\n---\nالمية الكتير\nبتخنق الجذر\n---\n" + line, **mode)
            slide = spec["slides"][-1]
            return slide["title"], slide["cta"]["text"], slide["cta"]["kind"], [n for n in notes if "neutral label" in n]
        for line, title, rest, kind in (
                ("احفظ البوست وارجعله قبل ما تسقي", "احفظ البوست", "وارجعله قبل ما تسقي", "save"),
                ("احفظ قايمة الأدوات عشان ترجعلها", "احفظ قايمة الأدوات", "عشان ترجعلها", "save"),
                ("احفظها لعجنتك الجاية", "احفظها", "لعجنتك الجاية", "save"),
                ("اكتب «جدول السقي» في التعليقات وهيوصلك الملف", "اكتب «جدول السقي»", "في التعليقات وهيوصلك الملف", "keyword-dm"),
                ("احفظ البوست وابعته لصاحبك", "احفظ البوست", "وابعته لصاحبك", "save"),
                ("ابعته لحد زرعته بتدبل كل شتا", "ابعته", "لحد زرعته بتدبل كل شتا", "send"),
                ("احفظ البوست. هترجعله كل أسبوع", "احفظ البوست.", "هترجعله كل أسبوع", "save"),
                ("سلايد 4 — send\nابعت البوست لمدير فريقك: فيه شغل مستني؟", "ابعت البوست", "لمدير فريقك: فيه شغل مستني؟", "send"),
                ("Save this for your next setup.", "Save this", "for your next setup.", "save")):
            self.assertEqual(last(line), (title, rest, kind, []), line)
            if "\n" not in line:
                self.assertEqual(last(line, team_mode="fast")[:2], (title, rest), line)
        for line in ("احفظ البوست.", "احفظ ورقة الحساب", "اكتب «اللي عندي في البيت»", "Follow for more"):
            label, text, _, said = last(line)
            self.assertEqual((label, text, len(said)), ("الخلاصة", line, 1), "%s: a word nobody wrote is said" % line)

    def test_a_caption_says_its_ask_once(self):
        """The ask is printed right under the body. A caption made from a finished script ended its body with it too, so readers got the line twice."""
        ask, more = "احفظ البوست وارجعله قبل ما تسقي.", "احفظ البوست وارجعله قبل ما تسقي في المرة الجاية"
        for body, creators, left in (("سقي أقل.\n" + ask, False, "سقي أقل."), ("سقي أقل.\n\n" + more, False, "سقي أقل."), ("سقي أقل. " + ask, False, "سقي أقل."),
                                     ("سقي أقل.\n" + ask, True, "سقي أقل."), ("سقي أقل.\n" + more, True, None), (ask + "\nسقي أقل.", False, None), (ask, False, None)):
            spec = {"slides": [{"id": "s01", "type": "cover", "headline": "ليه زرعتك بتدبل؟"}]}
            notes = _picker.apply_fill(spec, {"caption": {"body": body, "cta": ask}, "creatorCaption": creators})
            self.assertEqual((spec["captionPack"]["body"], spec["captionPack"]["cta"]), (left or body, ask))
            self.assertEqual(any("twice" in n for n in notes), left is not None, notes)

    def test_the_lines_of_a_creators_slide_do_not_run_into_one_sentence(self):
        """«اختبار الصباع دخّل صباعك في التربة»: the title and the line under it stood on the slide as one sentence."""
        def slide(text, **mode):
            row = self.parse("ليه زرعتك بتدبل؟\n---\nسقي أقل.\n---\n" + text + "\n---\nاحفظ البوست للمرة الجاية", **mode)[0]["slides"][2]
            return tuple(v.replace("\u00a0", " ") if isinstance(v, str) else v for v in (row.get(k) for k in ("type", "title", "body", "bullets")))
        first, second = "اختبار الصباع", "دخّل صباعك في التربة لحد أول عقلة. لو طلع ناشف، اسقي"
        for text in (first + "\n" + second, first + "\n\n" + second, "سلايد 3\n" + first + "\n" + second):
            self.assertEqual(slide(text), ("item", first, second, None), text)
        for first in ("ليه الورق بيصفر؟", "جرّبها النهارده:"):
            self.assertEqual(slide(first + "\n" + second)[:3], ("item", first, second))
        self.assertEqual(slide("3 حاجات قبل ما تسقي\n- لمس التربة\n- وزن الأصيص\n- لون الورق"),
                         ("checklist", "3 حاجات قبل ما تسقي", None, ["لمس التربة", "وزن الأصيص", "لون الورق"]))
        lines = "دخّل صباعك في التربة\nلو طلع ناشف اسقي\nلو طلع مبلول، استنى.\nوبكرة جرّب تاني"
        self.assertEqual(slide("اختبار الصباع:\n" + lines)[2], "دخّل صباعك في التربة\nلو طلع ناشف اسقي\nلو طلع مبلول، استنى. وبكرة جرّب تاني", "a line that no mark ends stays on its own")
        self.assertEqual(slide("أرقام الشتا:\nالورق نفسه بيقول.\n3.5\nلتر مية\n70%\nرطوبة\n2K\n4K")[2], "الورق نفسه بيقول. 3.5 لتر مية\n70% رطوبة\n2K\n4K", "a figure stays with its few words")
        for body in ("سقي أقل.\nنور أكتر.", "سقي أقل،\nونور أكتر"):
            self.assertEqual(slide(body), ("story-beat", None, body.replace("\n", " "), None), "sentences that are ended run on")
        long = "كنت بسقي الزرعة كل يوم الصبح بدري\nوكل يوم كانت بتدبل أكتر"
        self.assertEqual(slide(long), ("story-beat", None, long, None), "a long first line is no title")
        self.assertEqual(slide(first + "\n" + second, team_mode="fast"), ("story-beat", None, first + " " + second, None), "the team writes its headings")
        long = "الزرعة بتموت من حاجات كتير وإنت مش واخد بالك منها. " + "\n".join(["وده كله بيحصل كل يوم:", "مية زيادة عن اللزوم", "شمس قليلة في الأوضة", "تربة قديمة من سنين", "أصيص صغير على الجذر"])
        rows = [s.get("body") for s in self.parse("ليه زرعتك بتدبل؟\n---\nسقي أقل.\n---\n" + long + "\n---\nاحفظ البوست للمرة الجاية")[0]["slides"][2:-1]]
        self.assertEqual(rows, ["الزرعة بتموت من حاجات كتير وإنت مش واخد بالك منها.", "وده كله بيحصل كل يوم: " + "\n".join(long.split("\n")[1:])], "a slide that is too long is not cut inside its list")

    def test_a_linked_slide_keeps_its_source_on_every_continuation(self):
        spec, _ = self.parse("1. غلاف\nتقرير الورشة\n2. النتيجة\nالزيادة 27%.\n\n" + " ".join(["جملة بها تفاصيل كثيرة عن النتيجة." for _ in range(7)]) +
                             " [التقرير](https://notes.example/result?utm_campaign=chat)\n3. احفظ التقرير.")
        sourced = spec["slides"][1:-1]
        self.assertGreater(len(sourced), 1)
        self.assertTrue(all(s.get("sourceIds") == [spec["sources"][0]["id"]] for s in sourced))


class MotionPickerTests(unittest.TestCase):
    allowed = ["calm", "counter", "highlight-sweep", "stamp", "reorder", "story", "map-dots", "drop-clock", "split", "notify", "curtain", "zoom"]

    def pick(self, headline, arch="opinion", **kwargs):
        spec = {"architecture": arch, "slides": [{"type": "cover", "headline": headline}]}
        return _picker.pick_motion(spec, {"motion": {"allowed": self.allowed, "default": "highlight-sweep"}}, **kwargs)

    def test_new_rules_in_arabic_and_english(self):
        for headline, recipe in [("الأداة بقت استوديو", "split"), ("Before → after", "split"), ("Then vs now", "split"),
                                 ("رسميًا دخلت أداة جديدة", "curtain"), ("A new launch", "curtain"),
                                 ("Claude أعلنت تحديث", "notify"), ("ChatGPT update", "notify"),
                                 ("Photoshop update", "notify"),
                                 ("عندك فكرة؟", "notify"), ("إنت لسه مستني؟", "notify"), ("هل لديك حساب؟", "notify"), ("Are you ready?", "notify"),
                                 ("إنت ==غلطان!==", "zoom"), ("A ==different== perspective", "zoom")]:
            with self.subTest(headline=headline):
                result = self.pick(headline)
                self.assertEqual(result["recipe"], recipe)
                self.assertEqual(result["feel"], "story")

    def test_precedence_and_ordinary_words(self):
        for headline, arch, expected in [("آخر فرصة بقت ساعات", "news", "drop-clock"), ("انتشار في كل المدن", "news", "map-dots"),
                                          ("قرار الحقيقة", "opinion", "stamp"), ("5 أخطاء", "news", "story"),
                                          ("Now 12 tools", "news", "split"), ("5 new tools", "news", "counter"),
                                          ("How to launch Claude", "news", "reorder"), ("Claude launch", "news", "notify"),
                                          ("لا شبكة ولا ملف", "opinion", "highlight-sweep"), ("عندك مشكلة", "opinion", "highlight-sweep"),
                                          ("رأي ==مختلف==", "news", "story"), ("أفضل أدوات 2026", "opinion", "highlight-sweep"),
                                          ("عام٢٠٢٦", "opinion", "highlight-sweep"), ("عام2026", "opinion", "highlight-sweep")]:
            with self.subTest(headline=headline):
                self.assertEqual(self.pick(headline, arch)["recipe"], expected)

    def test_product_only_in_brief_or_caption_does_not_make_the_cover_a_notification(self):
        spec = {"architecture": "news", "brief": {"topic": "Claude update"}, "captionPack": {"firstLine": "Gemini update"},
                "slides": [{"type": "cover", "headline": "More possibilities for creators"}]}
        self.assertEqual(_picker.pick_motion(spec, {})["recipe"], "story")
        spec["hook"] = {"cover": "Claude update"}
        self.assertEqual(_picker.pick_motion(spec, {})["recipe"], "story")
        spec["hook"] = {"cover": "More possibilities for creators"}
        spec["slides"][0]["headline"] = "ChatGPT update"
        self.assertEqual(_picker.pick_motion(spec, {})["recipe"], "notify")

    def test_variety_uses_newest_earlier_sibling_and_next_matching_rule(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, recipe in [("post-20261101-0001", "curtain"), ("post-20261101-0002", "notify"), ("post-20261104-0001", "split")]:
                p = root / name
                p.mkdir()
                (p / "spec.json").write_text(json.dumps({"cover": {"motion": {"recipe": recipe}}}), encoding="utf-8")
            notes = []
            result = self.pick("Claude new launch", "news", post_dir=root / "post-20261102-0001", notes=notes)
            self.assertEqual(result["recipe"], "curtain")
            self.assertEqual(notes, ["motion: curtain (the last post used notify)"])

    def test_variety_falls_back_to_first_allowed_different_recipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "post-20261101-0001"
            p.mkdir()
            (p / "spec.json").write_text('{"cover":{"motion":{"recipe":"highlight-sweep"}}}', encoding="utf-8")
            notes = []
            result = self.pick("كلام عادي", post_dir=root / "post-20261102-0001", notes=notes)
            self.assertEqual(result["recipe"], "calm")
            self.assertEqual(notes, ["motion: calm (the last post used highlight-sweep)"])

    def test_missing_or_unreadable_siblings_are_silent_and_only_allowed_recipes_are_picked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "post-20261101-0001").mkdir()
            (root / "post-20261101-0001" / "spec.json").write_text("bad json", encoding="utf-8")
            notes = []
            self.assertEqual(self.pick("Claude launch", post_dir=root / "post-20261102-0001", notes=notes)["recipe"], "notify")
            self.assertEqual(notes, [])
        spec = {"slides": [{"type": "cover", "headline": "Claude launch"}]}
        self.assertEqual(_picker.pick_motion(spec, {"motion": {"allowed": ["zoom"], "default": "zoom"}})["recipe"], "zoom")

# The owner's real test post (2026-10-24): circled numbers in bold, sections split by ---, emoji, a request line first.
OWNER = """اعملي كاروسيل عن
**① الغلاف**

وكلاء AI اتواصلوا…
من غير إنترنت! 👀

إيه اللي حصل في اختبارات OpenAI؟

---

**② لا شبكة… ولا ملف مشترك**

بحسب OpenAI، وكلاء في بيئات افتراضية منفصلة تبادلوا بيانات اختبارية.

من غير اتصال شبكة…
ومن غير ملف مشترك يكتبوا فيه.

بس كانوا على نفس الجهاز الفعلي.

---

**③ السر كان في المعالج 🧠**

استخدموا فروق توقيت القراءة من ذاكرة المعالج المؤقتة «Cache».

---

**④ استنى… التجربة كانت موجّهة**

الفريق طلب منهم يختبروا إمكانية التواصل.

---

**⑤ OpenAI عملت إيه؟**

واستأنفت تدريب التعزيز والاستخدام الداخلي يوم ١ أكتوبر.

---

**⑥ قافل النت؟ راجع باقي الأبواب**

لو بتشغّل Agents لشغلك، راجع كمان الموارد اللي بيشاركوها.

إنت بتراجع صلاحيات الـAgent قبل تشغيله؟

احفظ البوست وشاركه، وتابعني للمزيد.
"""

NUMBERED = """1. 5 أدوات ببلاش… بتغنيك عن المصمم
2. Canva
تصميمات جاهزة لكل حاجة وبتتعدل في دقايق.
3. Remove.bg
بتشيل الخلفية في ثانية من غير فوتوشوب.
4. Coolors
بتطلعلك ألوان متناسقة لبراندك في ضغطة.
5. احفظ البوست عشان ترجعله
"""

BULLETS = """Slide 1: Three checks before you run an agent
---
Slide 2: The checklist
- Shared files
- Open ports
- Who can read the logs
---
Slide 3: Which one do you skip?
Save this for your next setup.
"""


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120)


class ScriptToSpecTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        brand = json.loads(BRAND.read_text(encoding="utf-8"))  # the example's stock handle and name are refused by gate B2
        brand.update({"name": "نورا للتصميم", "handle": "@noura.designs"})
        self.brand = self.dir / "brand.json"
        self.brand.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def step1(self, text: str, *extra: str) -> tuple[subprocess.CompletedProcess, dict]:
        script = self.dir / "script.md"
        script.write_text(text, encoding="utf-8", newline="\n")
        post = self.dir / "post-20261024-0007"
        res = run("--script", str(script), "--brand", str(self.brand), "--out", str(post), *extra)
        spec = json.loads((post / "spec.json").read_text(encoding="utf-8")) if (post / "spec.json").exists() else {}
        return res, spec

    def test_the_owners_script_keeps_his_words_and_gets_the_structure(self) -> None:
        res, spec = self.step1(OWNER, "--style", "notebook", "--architecture", "news")
        self.assertEqual(res.returncode, 2, res.stderr)  # fresh QA reports the missing caption pack even in step 1
        types = [s["type"] for s in spec["slides"]]
        self.assertEqual(types, ["cover", "rehook", "story-beat", "story-beat", "item", "item", "item", "item", "cta"])
        cover = spec["slides"][0]
        self.assertEqual(cover["headline"], "وكلاء AI اتواصلوا…\nمن غير إنترنت!")      # the label «الغلاف» and the emoji are gone
        self.assertEqual(cover["sub"], "إيه اللي حصل في اختبارات OpenAI؟")
        # the first line (9 words) does not fit beside the title, so the rehook keeps the title and the story-beat keeps his order
        self.assertEqual(spec["slides"][1], {"id": "s02", "n": 2, "type": "rehook", "headline": "لا شبكة… ولا ملف مشترك"})
        self.assertTrue(spec["slides"][2]["body"].startswith("بحسب OpenAI"))
        # its 26 words are more than a slide holds (25): they run on at his paragraph end, every word kept
        self.assertEqual(spec["slides"][2]["body"], "بحسب OpenAI، وكلاء في بيئات افتراضية منفصلة تبادلوا بيانات اختبارية.")
        self.assertTrue(spec["slides"][3]["body"].endswith("بس كانوا على نفس الجهاز الفعلي."))
        self.assertNotIn("🧠", json.dumps(spec, ensure_ascii=False))
        self.assertIn("يوم 1 أكتوبر", spec["slides"][6]["body"])                  # western digits; the date stays bound (B1)
        last = spec["slides"][-1]
        self.assertEqual(last["title"], "إنت بتراجع صلاحيات الـAgent قبل تشغيله؟")
        self.assertEqual(last["cta"]["kind"], "save")
        self.assertIn("save + send + follow", res.stdout)                               # one CTA works best: said, not rewritten
        self.assertEqual(spec["style"]["presetId"], "notebook@1.0")
        self.assertEqual(spec["cover"]["motion"]["recipe"], "notify")  # news naming OpenAI uses notebook's new message story
        self.assertEqual([s.get("variant") for s in spec["slides"][4:8]], ["base", "ghost-number", "base", "ghost-number"])
        self.assertEqual(spec["id"], "post-20261024-0007")
        self.assertEqual((spec["mode"], spec["checkpoint"]), ("fast", "design"))
        self.assertIn("bridges for s02, s03, s04, s05, s06, s07, s08", res.stdout)

    def test_a_post_written_again_keeps_its_look_and_the_version_it_was_made_in(self) -> None:
        dough = "ليه عجينتك مش بتخمر؟\n---\nالخميرة ضعيفة\nغذّيها قبل العجن بست ساعات.\n---\nالمية ساقعة\nدفّي المية قبل ما تعجن.\n---\nاحفظ البوست."
        one = ("--lane", "one", "--team-mode", "fast")
        brand = json.loads(self.brand.read_text(encoding="utf-8"))
        brand["visual"] = dict(brand.get("visual") or {}, presetId="swiss")
        brand["ext"] = {}
        self.brand.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
        first = self.step1(dough, *one, "--style", "poster")[1]
        self.assertEqual((first["style"]["presetId"], first["slides"][0]["visual"]["anchor"]["icon"]), ("poster@1.0", "croissant"))
        file = self.dir / "post-20261024-0007" / "spec.json"
        old = {"createdAt": "2026-12-08T09:00:00Z", "generator": {"skill": "carousel-create", "version": "2.0.0"}}
        first["meta"].update(old)
        file.write_text(json.dumps(first, ensure_ascii=False), encoding="utf-8")
        brand["ext"] = {"styleChoice": "notebook", "identity": {"id": "a", "rev": 1, "hash": "b"}}
        self.brand.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
        again = self.step1(dough.replace("ليه عجينتك مش بتخمر؟", "ليه قهوتك طعمها مر؟"))[1]
        self.assertEqual((again["style"]["presetId"], again["slides"][0]["visual"]["anchor"]["icon"]), ("poster@1.0", "coffee"))
        self.assertEqual({k: again["meta"][k] for k in old}, old, "its pages are drawn the way that version drew them")
        self.assertGreater(again["meta"]["updatedAt"], first["meta"]["updatedAt"][:10])
        self.assertEqual(self.step1(dough, "--style", "swiss")[1]["style"]["presetId"], "swiss@1.0", "a look named now wins")
        again["style"] = {"presetId": "identity@1.0"}
        again["rev"] += 5
        file.write_text(json.dumps(again, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(self.step1(dough)[1]["style"]["presetId"], "identity@1.0", "a look of the creator's own stays too")

    def test_a_post_written_again_takes_the_aim_that_is_named_now(self) -> None:
        """A real session gave its last slide another ask and named the intent to match. The post kept the old one, so the session deleted it and began again."""
        dough = "ليه عجينتك مش بتخمر؟\n---\nالخميرة ضعيفة\nغذّيها قبل العجن بست ساعات.\n---\nالمية ساقعة\nدفّي المية قبل ما تعجن.\n---\nابعته لصاحبك"
        aim = lambda *said: tuple(self.step1(dough, "--lane", "one", "--team-mode", "fast", *said)[1][k] for k in ("intent", "awareness", "architecture", "contentType"))
        self.assertEqual(aim("--architecture", "steps", "--awareness", "solution"), ("save", "solution", "steps", "value"))
        self.assertEqual(aim(), ("save", "solution", "steps", "value"), "what nobody names stays")
        self.assertEqual(aim("--intent", "send"), ("send", "solution", "steps", "value"))
        self.assertEqual(aim(), ("send", "solution", "steps", "value"))
        self.assertEqual(aim("--intent", "sell", "--architecture", "offer", "--awareness", "product"), ("sell", "product", "offer", "soft-sell"))

    def test_the_post_starts_in_the_look_the_brand_keeps(self) -> None:
        brand = json.loads(self.brand.read_text(encoding="utf-8"))
        for choice, extra, want in (("notebook", (), "notebook@1.0"), ("ask", (), "swiss@1.0"), (None, (), "swiss@1.0"), ("notebook", ("--style", "poster"), "poster@1.0")):
            with self.subTest(choice=choice, extra=extra):
                brand["visual"] = dict(brand.get("visual") or {}, presetId="swiss")
                brand["ext"] = {"styleChoice": choice} if choice else {}
                self.brand.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
                shutil.rmtree(self.dir / "post-20261024-0007", ignore_errors=True)
                self.assertEqual(self.step1(NUMBERED, *extra)[1]["style"]["presetId"], want)

    def test_one_message_in_a_ready_look_draws_the_topic_on_its_cover(self) -> None:
        dough = "ليه عجينتك مش بتخمر؟\n---\nالخميرة ضعيفة\nغذّيها قبل العجن بست ساعات.\n---\nالمية ساقعة\nدفّي المية قبل ما تعجن.\n---\nاحفظ البوست"
        kept, own, old = {"styleChoice": "notebook"}, {"id": "a", "rev": 1, "hash": "b"}, {"sections": {"visual": "done"}}

        def fresh(*args: str) -> dict:
            shutil.rmtree(self.dir / "post-20261024-0007", ignore_errors=True)
            return self.step1(*args)[1]["slides"][0]

        rows = [("named", {}, {}, ("--style", "poster"), True), ("kept", kept, {}, (), True), ("chosen before 2.1", {}, old, (), True),
                ("named beside an own look", {"identity": own}, {}, ("--style", "swiss"), True), ("own look", dict(kept, identity=own), old, (), False),
                ("nothing chosen", {}, {}, (), False), ("asked every time", {"styleChoice": "ask"}, {}, (), False)]
        for name, ext, onboarding, extra, want in rows:
            for lane in (("--lane", "one", "--team-mode", "fast"), ()):
                with self.subTest(name, lane=bool(lane)):
                    brand = json.loads(self.brand.read_text(encoding="utf-8"))
                    brand.update(ext=ext, onboarding=onboarding)
                    self.brand.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
                    cover = fresh(dough, *lane, *extra)
                    self.assertEqual(cover.get("visual"), {"anchor": {"kind": "field", "icon": "croissant"}} if want and lane else None)
        brand["visual"] = dict(brand.get("visual") or {}, presenter={"src": "me.png"})
        self.brand.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
        one = ("--lane", "one", "--team-mode", "fast", "--style")
        self.assertNotIn("visual", fresh(dough, *one, "presence"), "a portrait stands there")
        self.assertEqual(fresh(dough, *one, "poster")["visual"]["anchor"]["icon"], "croissant")
        coffee = self.step1(dough.replace("ليه عجينتك مش بتخمر؟", "ليه قهوتك طعمها مر؟"), *one, "poster")[1]["slides"][0]
        self.assertEqual(coffee["visual"]["anchor"]["icon"], "coffee", "the drawing follows a cover written again")
        post = self.dir / "post-20261024-0007" / "spec.json"
        spec = json.loads(post.read_text(encoding="utf-8"))
        spec["slides"][0]["visual"] = {"anchor": {"kind": "field", "icon": "star"}}
        spec["rev"] += 1
        post.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        for words in ("ليه عجينتك مش بتخمر؟", "ليه قهوتك طعمها مر؟"):
            with self.subTest("a drawing someone chose", words=words):
                again = self.step1(dough.replace("ليه عجينتك مش بتخمر؟", words), "--style", "poster")[1]["slides"][0]
                self.assertEqual(again["visual"]["anchor"]["icon"], "star")

    def test_no_split2_keeps_slide_2_as_written(self) -> None:
        _, spec = self.step1(OWNER, "--no-split2")
        self.assertEqual(spec["slides"][1]["type"], "item")
        self.assertEqual(len(spec["slides"]), 7)

    def test_numbered_lines_without_separators(self) -> None:
        res, spec = self.step1(NUMBERED)
        self.assertEqual(res.returncode, 2, res.stderr)
        self.assertEqual([s["type"] for s in spec["slides"]], ["cover", "item", "item", "item", "cta"])
        self.assertEqual(spec["slides"][0]["headline"], "5 أدوات ببلاش… بتغنيك عن المصمم")
        self.assertEqual(spec["slides"][1]["title"], "Canva")
        self.assertEqual(spec["slides"][-1]["cta"]["kind"], "save")
        self.assertEqual(spec["architecture"], "listicle")
        self.assertEqual(spec["cover"]["motion"]["recipe"], "counter")                   # a number on the cover counts up

    def test_bullets_become_a_checklist(self) -> None:
        _, spec = self.step1(BULLETS)
        s2 = spec["slides"][1]
        self.assertEqual(s2["type"], "checklist")
        self.assertEqual(s2["bullets"], ["Shared files", "Open ports", "Who can read the logs"])
        self.assertEqual(spec["slides"][-1]["type"], "cta")

    def test_one_section_is_an_input_error(self) -> None:
        res, _ = self.step1("بس سطر واحد من غير ترقيم")
        self.assertEqual(res.returncode, 65)
        self.assertIn("E_SCRIPT", res.stderr)

    def test_step_2_merges_the_fill_and_runs_the_check(self) -> None:
        res, spec = self.step1(OWNER, "--style", "notebook", "--architecture", "news")
        n = len(spec["slides"])
        fill = {
            "bridges": ["ودي حصلت إزاي؟", "والرسالة عدّت منين؟", "طب إزاي من غير شبكة؟", "بس في تفصيلة", "وبعد النتيجة دي؟", "ودلوقتي دورك", "سؤال واحد بس…"],
            "emphasis": {"s02": "شبكة", "s09": "nothing"},
            "edits": {"s09": {"cta": {"kind": "question", "text": "اكتب إجابتك في سطر واحد"}}},
            "caption": {"firstLine": "قبل ما تفتكر إن الوكلاء بقوا بيتكلموا لوحدهم… شوف التجربة اتعملت إزاي.",
                        "keywordLine": "اختبار من OpenAI على وكلاء الذكاء الاصطناعي من غير شبكة.",
                        "body": "وكلاء في بيئات منفصلة تبادلوا بيانات اختبارية عن طريق توقيت ذاكرة المعالج، والتجربة كانت موجّهة من الفريق.",
                        "cta": "إنت بتراجع صلاحيات الـAgent قبل تشغيله؟", "hashtags": ["#ذكاء_اصطناعي", "#AIAgents"]},
            "perSlide": ["سطر %d" % (i + 1) for i in range(n)],
            "alt": ["وصف الشريحة %d" % (i + 1) for i in range(n)],
        }
        f = self.dir / "fill.json"
        f.write_text(json.dumps(fill, ensure_ascii=False), encoding="utf-8")
        spec_path = self.dir / "post-20261024-0007" / "spec.json"
        res = run("--spec", str(spec_path), "--fill", str(f), "--brand", str(self.brand))
        self.assertIn(res.returncode, (0, 1), res.stdout + res.stderr)
        self.assertIn("check: 0 BLOCK", res.stdout)
        self.assertNotIn("MISSING", res.stdout)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        self.assertEqual(spec["rev"], 2)
        self.assertEqual(spec["slides"][1]["headline"], "لا ==شبكة==… ولا ملف مشترك")
        self.assertEqual(spec["slides"][1]["bridge"], "ودي حصلت إزاي؟")
        self.assertEqual(spec["slides"][-1]["cta"]["kind"], "question")
        self.assertNotIn("bridge", spec["slides"][-1])
        self.assertEqual(len(spec["captionPack"]["alt"]), n)

    def test_a_long_slide_2_is_split_in_the_creators_order_and_a_bold_title_over_two_lines_stays_whole(self) -> None:
        script = """**① الغلاف**

**جوجل بتجهّز للـAI كمبيوتر**

---

**② الموديل يفكّر… والتنفيذ فين؟**

جوجل أعلنت Agent Compute Engine.

خدمة بتوفّر لكل جلسة Agent بيئة كمبيوتر معزولة لتشغيل الكود والأدوات.

يعني بيئة ينفّذ فيها الشغل.

---

**③ مستنّي ردّك؟
بيئة التنفيذ تاخد استراحة.**

البيئة تتوقّف مؤقتًا.

---

**④ إمتى؟**

خلال الأشهر القادمة.

احفظ البوست.
"""
        _, spec = self.step1(script, "--architecture", "news")
        s2, s3, s4 = spec["slides"][1:4]
        self.assertEqual((s2["headline"], s2["sub"]), ("الموديل يفكّر… والتنفيذ فين؟", "جوجل أعلنت Agent Compute Engine."))
        self.assertTrue(s3["body"].endswith("يعني بيئة ينفّذ فيها الشغل."))  # the conclusion stays last
        self.assertEqual(s4["title"], "مستنّي ردّك؟\nبيئة التنفيذ تاخد استراحة.")
        self.assertEqual(s4["body"], "البيئة تتوقّف مؤقتًا.")
        _, kept = self.step1(script, "--architecture", "news", "--no-split2")  # «كما هو»: his slide count
        self.assertEqual([s["type"] for s in kept["slides"]][:3], ["cover", "item", "item"])

    # Shaped like the owner's Genie 4 post (2026-10-28), with a synthetic cover: long middle slides were left as warnings, and
    # «الـ CTA» was a label, not copy.
    LONG = """سلايد 1 — الهوك 🔥
العالم الافتراضي بقى بيتولّد قدامك!

سلايد 2 — الفكرة
العالم ده بيتولّد قدامك.

سلايد 3 — طب بيعمل ده إزاي؟ 🧠
السر اسمه World Model.
الذكاء الاصطناعي هنا مش بيولّد فيديو محفوظ وخلاص.
ده بيحاكي عالم بيتغيّر حسب حركتك وأوامرك، وبيستخدم تقنيات Gemini عشان يحافظ على ترابط الأحداث.

سلايد 4 — الـ CTA 💬
لو قدرت تدخل أي عالم بالذكاء الاصطناعي… هتختار عالم إيه؟ 🌍
👇 اكتب رأيك في الكومنتات!
✅ واتأكد إنك متابعني.
"""

    def test_a_slide_too_long_to_hold_runs_on_into_the_next_with_every_word_kept(self) -> None:
        res, spec = self.step1(self.LONG, "--architecture", "news")
        s3, s4 = spec["slides"][2:4]
        self.assertEqual((s3["type"], s3["title"]), ("item", "طب بيعمل ده إزاي؟"))
        self.assertEqual(s4["type"], "story-beat")
        joined = s3["body"] + " " + s4["body"]
        self.assertEqual(joined, "السر اسمه World Model. الذكاء الاصطناعي هنا مش بيولّد فيديو محفوظ وخلاص. "
                                 "ده بيحاكي عالم بيتغيّر حسب حركتك وأوامرك، وبيستخدم تقنيات Gemini عشان يحافظ على ترابط الأحداث.")
        self.assertTrue(all(len(s["body"].split()) <= 25 for s in (s3, s4)))
        self.assertIn("s03 had 27 words (a slide holds 25): its words now run over s03, s04", res.stdout)
        _, kept = self.step1(self.LONG, "--architecture", "news", "--no-split")  # «كما هو»: every slide as written
        self.assertEqual([s["type"] for s in kept["slides"]], ["cover", "item", "item", "cta"])

    def test_a_cta_label_is_not_copy_and_the_question_line_is_found_inside_a_paragraph(self) -> None:
        res, spec = self.step1(self.LONG, "--architecture", "news")
        last = spec["slides"][-1]
        self.assertEqual(last["type"], "cta")
        self.assertEqual(last["title"], "لو قدرت تدخل أي عالم بالذكاء الاصطناعي… هتختار عالم إيه؟")
        self.assertEqual(last["cta"], {"kind": "question", "text": "اكتب رأيك في الكومنتات! واتأكد إنك متابعني."})
        self.assertNotIn("body", last)  # body renders before CTA, so action lines stay together in order
        self.assertNotIn("CTA", json.dumps(spec["slides"], ensure_ascii=False))
        self.assertIn("offer a shorter last slide", res.stdout)

    # Shaped like the owner's own drafts (2026-10-27 to 11-02), synthetic words: «١ — الكافر» names the slide, a copy line opens
    # with a number, «**سلايد ٣**» stands alone over its bold title, emoji lines are the list, «*…*» is chat emphasis, and the
    # last slide asks first, then gives the options.
    DRAFT = """١ — الكافر

٣٠ ثانية… وتطلع لعبة! 🤯

فكرتك بتتحول للعبة
من غير كود 🎮
٢ — مين بيعمل كده؟

أداة جديدة بتاخد وصفك وتطلع لعبة كاملة.

**سلايد ٣**

**الفرق بين الخطتين 💡**

🎮 **الألعاب**
متاحة على كل الخطط.

📣 **الإعلانات**
للشركات بس.

*مثال للتوضيح.*

**سلايد ٤ — القفلة**

**هتعمل لعبة عن إيه؟ 🎮**

سباق عربيات …
ولا مغامرة في الصحرا؟

احفظ البوست، وتابعني للمزيد 🔥
"""

    def test_the_owners_draft_format_is_read_as_he_means_it(self) -> None:
        res, spec = self.step1(self.DRAFT, "--architecture", "news")
        slides = spec["slides"]
        self.assertEqual([s["type"] for s in slides], ["cover", "item", "item", "cta"], res.stdout)
        self.assertTrue(slides[0]["headline"].endswith("ثانية… وتطلع لعبة!"))      # «٣٠ ثانية…» is copy, not slide 30
        self.assertEqual(slides[0]["sub"], "فكرتك بتتحول للعبة من غير كود")
        self.assertEqual(slides[1]["title"], "مين بيعمل كده؟")
        self.assertEqual(slides[2]["title"], "الفرق بين الخطتين")                     # the bold line under «**سلايد ٣**»
        self.assertEqual(slides[2]["body"], "الألعاب متاحة على كل الخطط. الإعلانات للشركات بس. مثال للتوضيح.")  # checklist has no prose slot
        last = slides[-1]
        self.assertEqual(last["title"], "هتعمل لعبة عن إيه؟")                        # the ask, then his options under it
        self.assertEqual(last["body"], "سباق عربيات … ولا مغامرة في الصحرا؟")
        self.assertEqual(last["cta"], {"kind": "save", "text": "احفظ البوست، وتابعني للمزيد"})
        dump = json.dumps(slides, ensure_ascii=False)
        for label in ("الكافر", "القفلة", "سلايد", "*"):
            self.assertNotIn(label, dump)
        self.assertIn("save + follow", res.stdout)
        self.assertIn("never cut it yourself", res.stdout)                            # offered, not trimmed

    def test_a_long_cover_on_a_creators_script_is_a_note_and_keep_changes_nothing(self) -> None:
        long_cover = OWNER.replace("وكلاء AI اتواصلوا…\nمن غير إنترنت! 👀", "كلود يكتب الكود ويختبر النتيجة في دقائق… لكن ما الدليل؟")
        _, spec = self.step1(long_cover, "--style", "notebook", "--architecture", "news")
        n = len(spec["slides"])
        fill = {
            "bridges": ["ودي حصلت إزاي؟", "والرسالة عدّت منين؟", "طب إزاي من غير شبكة؟", "بس في تفصيلة", "وبعد النتيجة دي؟", "ودلوقتي دورك", "سؤال واحد بس…"],
            "caption": {"firstLine": "قبل ما تصدّق إن الكود صح… شوف الدليل اتعمل إزاي.",
                        "keywordLine": "التحقق الرسمي من الكود بالذكاء الاصطناعي.",
                        "body": "البرهان الرياضي بيثبت إن خاصية محددة بتتحقق لكل المدخلات اللي بتغطيها شروطه، مش لحالات معيّنة بس.",
                        "cta": "إنت بتراجع صلاحيات الـAgent قبل تشغيله؟", "hashtags": ["#ذكاء_اصطناعي", "#برمجة"]},
            "perSlide": ["سطر %d" % (i + 1) for i in range(n)],
            "alt": ["وصف الشريحة %d" % (i + 1) for i in range(n)],
        }
        f = self.dir / "fill.json"
        spec_path = self.dir / "post-20261024-0007" / "spec.json"
        f.write_text(json.dumps(fill, ensure_ascii=False), encoding="utf-8")
        res = run("--spec", str(spec_path), "--fill", str(f), "--brand", str(self.brand))
        # a creator's own cover is measured, never blocked (hook engine 2, C1 creatorScriptSev): the long cover is a NOTE and the words stay
        self.assertIn("0 BLOCK", res.stdout, res.stdout)
        self.assertNotIn("BLOCK s01 C1", res.stdout, res.stdout)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        self.assertIn("C1.hero-words", [r["rule"] for r in spec["qa"]["results"] if r.get("sev") == "NOTE" and r.get("slide") == "s01"])
        fill["keep"] = ["C1.hero-words", "C3.words@s02", "C9.nothing"]
        f.write_text(json.dumps(fill, ensure_ascii=False), encoding="utf-8")
        res = run("--spec", str(spec_path), "--fill", str(f), "--brand", str(self.brand))
        self.assertNotIn("BLOCK s01 C1", res.stdout, res.stdout)
        self.assertIn("keep C9.nothing: the check does not raise it", res.stdout)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        self.assertEqual(spec["slides"][0]["headline"], "كلود يكتب الكود ويختبر النتيجة في دقائق… لكن ما الدليل؟")  # the words stay
        check = subprocess.run([sys.executable, str(SCRIPT.parent / "validate.py"), "spec", str(spec_path), "--brand", str(self.brand)],
                               capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)          # spec.qa is schema-valid


    def test_a_creator_who_says_as_is_keeps_a_long_slide_and_a_long_last_slide(self) -> None:
        _, spec = self.step1(self.LONG, "--architecture", "news", "--no-split")  # «زي ما هو»
        n = len(spec["slides"])
        fill = {
            "bridges": ["طب ده بيحصل إزاي؟", "وإنت هتختار إيه؟"],
            "caption": {"firstLine": "العالم الافتراضي بقى بيتولّد قدامك… والسر في World Model.",
                        "keywordLine": "نماذج العالم بالذكاء الاصطناعي.",
                        "body": "نموذج بيحاكي عالم بيتغيّر حسب حركتك وأوامرك، مش فيديو محفوظ.",
                        "cta": "اكتب رأيك في الكومنتات!", "hashtags": ["#ذكاء_اصطناعي", "#WorldModel"]},
            "perSlide": ["سطر %d" % (i + 1) for i in range(n)],
            "alt": ["وصف الشريحة %d" % (i + 1) for i in range(n)],
            "keep": ["C2.body-words@s03", "C2.cta-words"],
        }
        f = self.dir / "fill.json"
        spec_path = self.dir / "post-20261024-0007" / "spec.json"
        f.write_text(json.dumps(fill, ensure_ascii=False), encoding="utf-8")
        res = run("--spec", str(spec_path), "--fill", str(f), "--brand", str(self.brand))
        self.assertNotIn("cannot be kept", res.stdout, res.stdout)
        self.assertIn("C2.body-words s03", res.stdout)
        self.assertIn("C2.cta-words s04", res.stdout)
        spec = json.loads(spec_path.read_text(encoding="utf-8"))
        kept = {(r["rule"], r["slide"]) for r in spec["qa"]["results"] if r.get("overridden")}
        self.assertTrue({("C2.body-words", "s03"), ("C2.cta-words", "s04")} <= kept, kept)
        self.assertEqual(len(spec["slides"][2]["body"].split()), 27)                  # every word stays


class NoiseCaseTests(unittest.TestCase):
    """Item 8: the cases from the sessions' evidence that the script import used to get wrong. Invented text only."""
    parse = PastedFormatsTests.parse

    def test_import_removes_a_grammar_label_from_the_covers_own_text(self):
        cases = [
            ("سلايد ١\n**1. الغلاف: قبل ما تنشر**", "قبل ما تنشر"),
            ("سلايد ١\n1. الغلاف: قبل ما تنشر", "قبل ما تنشر"),
            ("سلايد ١\n1. الغلاف:\nقبل ما تنشر", "قبل ما تنشر"),
            ("# الغلاف: قبل ما تنشر", "قبل ما تنشر"),
            ("# تصميم الغلاف: قبل ما تنشر", "تصميم الغلاف: قبل ما تنشر"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "script.md"
            for i, (heading, headline) in enumerate(cases, 1):
                with self.subTest(heading=heading):
                    script.write_text(heading + "\nمن غير مصمم\n---\n2. الغلاف: إزاي تختاره؟\nتجربة صغيرة."
                                      "\n---\n3. احفظ المنشور.", encoding="utf-8", newline="\n")
                    post = root / ("post-20261205-%04d" % i)
                    result = run("--script", str(script), "--out", str(post), "--no-split")
                    self.assertIn(result.returncode, (0, 1, 2), result.stderr)
                    self.assertFalse(result.stderr)
                    spec = json.loads((post / "spec.json").read_text(encoding="utf-8"))
                    self.assertEqual(len(spec["slides"]), 3)
                    cover, inner = spec["slides"][:2]
                    self.assertEqual((cover["headline"], cover["sub"]), (headline, "من غير مصمم"))
                    self.assertEqual(inner["title"], "الغلاف: إزاي تختاره؟")

    def test_hook_and_intro_words_need_a_dotted_number_to_be_cover_labels(self):
        headlines = ("البداية: أصعب خطوة في أي مشروع", "الهوك: أهم ٣ ثواني في الريل",
                     "Hook: the first line decides everything", "هوك: سطر واحد", "Intro: first impressions")
        for headline in headlines:
            words = headline.split(": ", 1)[1]
            for heading, expected in ((headline, headline), ("سلايد ١ — ١. " + headline, words), ("١. " + headline, words)):
                with self.subTest(heading=heading):
                    spec, _ = self.parse(heading + "\n---\nسلايد ٢ — احفظ المنشور",
                                         digits="arabic-indic", no_split=True)
                    self.assertEqual(spec["slides"][0]["headline"], expected.replace("٣ ثواني", "٣\u00a0ثواني"))

    def test_the_two_cover_lines_become_headline_and_sub_not_one_headline(self):
        spec, _ = self.parse("١ | الغلاف\nالرف فاضي… بس فين الأدوات؟\nرتّبنا ثلاث مرات ومعانا المقارنة.\n٢ | البداية\nرتّب الأدوات في مكان واحد.\n٣ | الخلاصة\nاحفظ المنشور", no_split=True)
        cover = spec["slides"][0]
        self.assertEqual(cover["headline"], "الرف فاضي… بس فين الأدوات؟")
        self.assertEqual(cover["sub"], "رتّبنا ثلاث مرات ومعانا المقارنة.")
        self.assertEqual(spec["hook"]["cover"].split(), "الرف فاضي… بس فين الأدوات؟ رتّبنا ثلاث مرات ومعانا المقارنة.".split(), "every word, in order")

    def test_a_headline_the_creator_broke_over_two_lines_stays_when_they_wrote_the_sub_as_its_own_paragraph(self):
        spec, _ = self.parse("١ | الغلاف\nالرفوف اتملت…\nمن غير ما نحس!\n\nإيه اللي اتغيّر في الترتيب؟\n٢ | الثانية\nنص.\n٣ | الخلاصة\nاحفظ المنشور", no_split=True)
        self.assertEqual(spec["slides"][0]["headline"], "الرفوف اتملت…\nمن غير ما نحس!")
        self.assertEqual(spec["slides"][0]["sub"], "إيه اللي اتغيّر في الترتيب؟")

    def test_a_third_cover_line_is_kept_after_the_second(self):
        spec, _ = self.parse("١ | الغلاف\nسطر أول\nسطر ثان\nسطر ثالث\n٢ | الثانية\nنص.\n٣ | الخلاصة\nاحفظ المنشور", no_split=True)
        self.assertEqual(spec["slides"][0]["headline"], "سطر أول")
        self.assertEqual(spec["slides"][0]["sub"].replace("\n", " "), "سطر ثان سطر ثالث")

    def test_the_closing_label_follows_the_posts_language_not_the_letters_of_the_ask(self):
        arabic, _ = self.parse("فكرة واضحة\n---\nتفصيل مفيد\n---\nSave this post", no_split=True, dialect="eg")
        self.assertEqual(arabic["slides"][-1]["type"], "cta")
        self.assertEqual(arabic["slides"][-1]["title"], "الخلاصة", "an Arabic post never gets an English label")
        english, _ = self.parse("A clear idea\n---\nA useful detail\n---\nSave this post", no_split=True, dialect="en")
        self.assertEqual(english["slides"][-1]["title"], "Next step", "an English post keeps it")


if __name__ == "__main__":
    unittest.main()


class RebuildAndStandingAnswersTests(unittest.TestCase):
    """Item 5 and 4: a rebuild keeps the shape of the post; the brand's saved answers reach the post."""
    SCRIPT = "١ | الغلاف" + chr(10) + "الرف فاضي… بس فين الأدوات؟" + chr(10) + "رتّبنا ثلاث مرات ومعانا المقارنة." + chr(10) + "٢ | البداية" + chr(10) + "رتّب الأدوات في مكان واحد." + chr(10) + "٣ | الخلاصة" + chr(10) + "احفظ المنشور"

    def run_step1(self, root, brand=None, script=None, *more):
        (root / "script.md").write_text(script or self.SCRIPT, encoding="utf-8")
        brand_file = root / "brand.json"
        brand_file.write_text(json.dumps(brand or {"slug": "demo-brand", "locale": {"digits": "western", "dialect": "eg"}}), encoding="utf-8")
        res = subprocess.run([sys.executable, str(SCRIPT), "--script", str(root / "script.md"), "--brand", str(brand_file), "--out", str(root), "--no-split", *more],
                             capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        return json.loads((root / "spec.json").read_text(encoding="utf-8"))

    def test_a_post_from_before_keeps_its_slides_when_its_script_is_read_again(self):
        """3.0 keeps the lines of a creator's script apart. A post made before that may carry changes made on the old slides."""
        script = "ليه زرعتك بتدبل؟\n---\nاختبار الصباع\nدخّل صباعك في التربة\n---\nاحفظ البوست للمرة الجاية"
        shape = lambda spec: [(s["type"], s.get("title"), s.get("body"), (s.get("cta") or {}).get("text")) for s in spec["slides"][1:]]
        now = [("item", "اختبار الصباع", "دخّل صباعك في التربة", None), ("cta", "احفظ البوست", None, "للمرة الجاية")]
        before = [("story-beat", None, "اختبار الصباع دخّل صباعك في التربة", None), ("cta", "الخلاصة", None, "احفظ البوست للمرة الجاية")]

        def aged(root, slides):
            """The post as 2.1 left it: its slides in the shape they had, and no word in the record about how the script was read."""
            spec, record = (json.loads((root / n).read_text(encoding="utf-8")) for n in ("spec.json", "spec.edits.json"))
            self.assertTrue(record.pop("ownLines"))
            for slide, (kind, title, body, ask) in zip(spec["slides"][1:], slides):
                slide.update({"type": kind, "title": title, "body": body})
                if ask:
                    slide["cta"]["text"] = ask
            spec["slides"] = [{k: v for k, v in s.items() if v is not None} for s in spec["slides"]]
            for name, doc in (("spec.json", spec), ("spec.edits.json", record)):
                (root / name).write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for time in ("first", "again", "after its record was started again"):
                self.assertEqual(shape(self.run_step1(root, None, script)), now, time)
                if time == "again":
                    done = subprocess.run([sys.executable, str(SCRIPT.with_name("spec_edit.py")), "--spec", str(root / "spec.json"), "reset-record"], capture_output=True, text=True, encoding="utf-8", env=ENV)
                    self.assertIn(done.returncode, (0, 1, 2), done.stdout + done.stderr)
            aged(root, before)
            self.assertEqual(shape(self.run_step1(root, None, script)), before, "an old post")
            (root / "spec.edits.json").unlink()
            self.assertEqual(shape(self.run_step1(root, None, script)), before, "and one from before there was a record")
            (root / "spec.edits.json.bak").unlink()
            self.assertEqual(shape(self.run_step1(root, None, script, "--discard-edits")), now, "started over, it is read as a new one")
            root, script = root / "team", script.replace("البوست للمرة", "البوست\nللمرة")
            root.mkdir()
            now[0] = before[0]   # the team's own lines run on, as ever
            self.assertEqual(shape(self.run_step1(root, None, script, "--team-mode", "fast")), now, "the team's post")
            aged(root, before)
            self.assertEqual(shape(self.run_step1(root, None, script, "--team-mode", "fast")), before, "the team's post from before")

    def test_a_first_import_splits_the_cover_and_a_rebuild_keeps_the_shape_the_post_has(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = self.run_step1(root)
            self.assertEqual(first["slides"][0]["headline"], "الرف فاضي… بس فين الأدوات؟")
            again = self.run_step1(root)
            self.assertEqual(again["slides"][0]["headline"], first["slides"][0]["headline"])
            self.assertEqual(again["slides"][0].get("sub"), first["slides"][0].get("sub"))
            self.assertEqual(first["ext"]["lighterTeam"], {"v": 1})
            self.assertTrue((root / "team-budget.json").exists(), "the post starts with its budget record")

    def test_a_field_the_fill_took_out_stays_out_however_often_the_post_is_written_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sid = self.run_step1(root)["slides"][1]["id"]
            fill = root / "fill.json"
            fill.write_text(json.dumps({"edits": {sid: {"type": "rehook", "headline": "رتّب الأدوات", "title": None, "body": None}}}, ensure_ascii=False), encoding="utf-8")
            for round_ in range(3):
                subprocess.run([sys.executable, str(SCRIPT), "--spec", str(root / "spec.json"), "--fill", str(fill), "--brand", str(root / "brand.json")],
                               capture_output=True, text=True, encoding="utf-8", env=ENV)
                slide = json.loads((root / "spec.json").read_text(encoding="utf-8"))["slides"][1]
                self.assertEqual((slide["headline"], slide.get("title"), slide.get("body")), ("رتّب الأدوات", None, None), "time %d" % (round_ + 1))
                self.run_step1(root)

    def test_a_script_with_a_slide_less_is_written_again_with_the_drawings_of_the_others(self):
        """«unknown slide s06»: what stood on the slide that is gone was put back on a post that no longer has it."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_file, fill = root / "spec.json", root / "fill.json"
            script = lambda n: "سلايد 1 — الغلاف\nنظّم شغلك\n" + "".join("\nسلايد %d — عنوان %s\nكلام قصير هنا\n" % (i, w) for i, w in
                                                                      zip(range(2, n), ("واحد", "اتنين", "تلاتة", "أربعة"))) + "\nسلايد %d — ابدأ\nاحفظ البوست.\n" % n

            def write(n, *icons):
                (root / "script.md").write_text(script(n), encoding="utf-8")
                edits = {"s%02d" % i: {"visual": {"anchor": {"kind": "icon", "icon": icon}}} for i, icon in enumerate(icons, 2)}
                fill.write_text(json.dumps({"perSlide": ["ا"] * n, "alt": ["وصف"] * n, "edits": edits}, ensure_ascii=False), encoding="utf-8")
                for step in (["--script", root / "script.md", "--out", root, "--team-mode", "fast"], ["--spec", spec_file, "--fill", fill]):
                    done = subprocess.run([sys.executable, str(SCRIPT), *map(str, step)], capture_output=True, text=True, encoding="utf-8", env=ENV)
                    self.assertIn(done.returncode, (0, 1, 2), done.stdout + done.stderr)
                spec = json.loads(spec_file.read_text(encoding="utf-8"))
                self.assertEqual((len(spec["captionPack"]["alt"]), [s["type"] for s in spec["slides"]][-2:]), (n, ["item", "cta"]))
                return [((s.get("visual") or {}).get("anchor") or {}).get("icon") for s in spec["slides"][1:]]

            for n, icons in ((6, ("cake", "cookie", "coffee", "house", "bookmark")), (5, ("cake", "cookie", "coffee", "bookmark")),
                             (6, ("cake", "cookie", "coffee", "house", "bookmark"))):
                self.assertEqual(write(n, *icons), list(icons), "%d slides" % n)

    def test_a_drawing_the_fill_names_later_replaces_the_one_a_tool_guessed(self):
        """The look puts a guessed icon on the cover, the next rebuild records it, and the icon named in the fill after that was ignored without a word."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fill, spec_file = root / "fill.json", root / "spec.json"

            def put(icon, **more):
                spec = json.loads(spec_file.read_text(encoding="utf-8"))
                spec["slides"][0]["visual"] = {"anchor": {"kind": "icon", "icon": icon, **more}}
                spec_file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

            def build(icon=None):
                fill.write_text(json.dumps({"edits": {"s01": {"visual": {"anchor": {"kind": "icon", "icon": icon}}}} if icon else {}}), encoding="utf-8")
                self.run_step1(root)
                subprocess.run([sys.executable, str(SCRIPT), "--spec", str(spec_file), "--fill", str(fill), "--brand", str(root / "brand.json")],
                               capture_output=True, text=True, encoding="utf-8", env=ENV)
                return json.loads(spec_file.read_text(encoding="utf-8"))["slides"][0]["visual"]["anchor"]

            self.run_step1(root)
            put("cake")
            self.assertEqual(build()["icon"], "cake", "nobody named one")
            self.assertEqual([build("cookie")["icon"], build("cookie")["icon"]], ["cookie", "cookie"])
            put("coffee")
            self.assertEqual([build("cookie")["icon"], build("cookie")["icon"]], ["coffee", "coffee"], "the Studio's choice is newer than a fill that says what it said")
            self.assertEqual(build("croissant")["icon"], "croissant", "and a new name is newer than that")
            put("croissant", object="tea-glass")
            self.assertEqual(build("cookie"), {"kind": "icon", "icon": "cookie", "object": "tea-glass"}, "a drawing stays on the cover: a name for the icon is not a word about it")

    def test_a_fill_the_old_tool_rewrote_does_not_undo_the_creators_choice(self):
        """Up to 2.1 a rebuild wrote the Studio's drawing into the record's copy of the fill: the same file again is still no new choice."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.run_step1(root)
            record = json.loads((root / "spec.edits.json").read_text(encoding="utf-8"))
            coffee = {"visual": {"anchor": {"kind": "icon", "icon": "coffee"}}}
            self.assertTrue(record.pop("fillAsSaid"))
            record["fill"] = {"edits": {"s01": copy.deepcopy(coffee)}}
            record["edits"].append({"kind": "fields", "slides": {"s01": copy.deepcopy(coffee)}})
            (root / "spec.edits.json").write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
            (root / "fill.json").write_text(json.dumps({"edits": {"s01": {"visual": {"anchor": {"kind": "icon", "icon": "cookie"}}}}}), encoding="utf-8")
            subprocess.run([sys.executable, str(SCRIPT), "--spec", str(root / "spec.json"), "--fill", str(root / "fill.json"), "--brand", str(root / "brand.json")],
                           capture_output=True, text=True, encoding="utf-8", env=ENV)
            self.assertEqual(json.loads((root / "spec.json").read_text(encoding="utf-8"))["slides"][0]["visual"]["anchor"]["icon"], "coffee")

    def test_an_old_post_with_the_two_lines_in_the_headline_is_not_changed_by_a_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec = self.run_step1(root)
            old = copy.deepcopy(spec)
            old["slides"][0]["headline"] = "الرف فاضي… بس فين الأدوات؟" + chr(10) + "رتّبنا ثلاث مرات ومعانا المقارنة."
            old["slides"][0].pop("sub", None)
            old["ext"].pop("lighterTeam", None)                       # an old post: no stamp, no budget record
            (root / "spec.json").write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            (root / "team-budget.json").unlink()
            rebuilt = self.run_step1(root)
            self.assertEqual(rebuilt["slides"][0]["headline"], old["slides"][0]["headline"])
            self.assertNotIn("sub", rebuilt["slides"][0])
            self.assertNotIn("lighterTeam", rebuilt.get("ext", {}))
            self.assertFalse((root / "team-budget.json").exists(), "an old post gets no budget record")

    def test_the_brands_saved_answers_reach_the_post_and_a_still_cover_is_calm(self):
        with tempfile.TemporaryDirectory() as tmp:
            brand = {"slug": "demo-brand", "locale": {"digits": "western", "dialect": "eg"}, "ext": {"coverKind": "still", "logoChoice": "hide", "firstComment": "skip", "ctaKind": "save"}}
            spec = self.run_step1(Path(tmp), brand)
            self.assertEqual(spec["ext"]["standing"], {"coverKind": "still", "logoChoice": "hide", "ctaKind": "save", "firstComment": "skip"})
            self.assertEqual(spec["cover"]["motion"]["recipe"], "calm")
            plain = self.run_step1(Path(tmp) / "x" if (Path(tmp) / "x").mkdir() is None else Path(tmp))
            self.assertNotIn("standing", plain.get("ext", {}))
