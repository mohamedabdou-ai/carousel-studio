"""Claim review through the public post writer, including ownership and disclosure."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "plugins/carousel-studio/skills/carousel-create/scripts"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}


class ClaimTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.post = Path(tmp.name) / "post-20261125-0011"
        self.post.mkdir()
        self.path = self.post / "spec.json"
        self.script = self.post / "script.md"
        self.script.write_text("1 — Cover\nMy workshop\n2 — Results\nWe saved 37% last month.\n"
                               "3 — Some context\nI like this workflow.\n4 — Next\nSave the notes.\n", encoding="utf-8")
        self.build()

    def run_cli(self, script, *args):
        result = subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args), "--format", "json"],
                                capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertTrue(result.stdout.startswith("{"), (result.returncode, result.stdout, result.stderr))
        return json.loads(result.stdout)

    def build(self):
        return self.run_cli("script_to_spec.py", "--script", self.script, "--out", self.post, "--no-split", "--dialect", "en")

    def edit(self, *args):
        return self.run_cli("spec_edit.py", "--spec", self.path, *args)

    def spec(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_text_list_gives_one_actionable_line_per_claim(self):
        rows = self.edit("claim", "list")["claims"]
        self.assertTrue(rows)
        result = subprocess.run([sys.executable, str(SCRIPTS / "spec_edit.py"), "claim", "list", "--spec", str(self.path)],
                                capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(len(result.stdout.splitlines()), len(rows), result.stdout)
        for line, row in zip(result.stdout.splitlines(), rows):
            for key in ("id", "where", "text", "status"):
                self.assertIn(row[key], line)

    def test_a_claim_is_found_where_the_spec_spells_its_place(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import claims
        finally:
            sys.path.remove(str(SCRIPTS))
        spec = {"slides": [{"id": "s04", "n": 4, "type": "step", "title": "t", "items": [{"title": "One", "text": "saved 37%", "value": "5"}]}]}
        for where, text, key in (("s04.items.0.text", "saved 37%", "s04.items-text.0"), ("s04.items.0.title", "One", "s04.items.0"),
                                 ("s04.items.0.value", "5", "s04.items-value.0"), ("s04.items-text.0", "saved 37%", "s04.items-text.0")):
            self.assertEqual(claims.add_manual(spec, where, text, "number")["where"], key)
        for where in ("s04.items.3.text", "s09.items.0.text"):
            with self.assertRaisesRegex(ValueError, "no text at"):
                claims.add_manual(spec, where, "saved 37%", "number")

    def test_review_preserves_creator_words_and_resets_when_copy_changes(self):
        listing = self.edit("claim", "list")
        candidate = next(c for c in listing["claims"] if "37%" in c["text"])
        self.assertEqual((candidate["introducedBy"], candidate["review"], candidate["status"]),
                         ("creator-script", "proposed", "not-checked"))
        self.assertFalse([r for r in self.spec()["qa"]["results"] if r["gate"] == "SRC1" and r["sev"] == "BLOCK"])
        words = "Leave it as I wrote it, please."
        self.edit("claim", "dismiss", "--creator", "--words", words)
        self.build()
        claim = next(c for c in self.spec()["claims"] if c["id"] == candidate["id"])
        self.assertEqual((claim["status"], claim["creatorWords"]), ("creator-word", words))
        self.script.write_text(self.script.read_text(encoding="utf-8").replace("37%", "46%"), encoding="utf-8")
        self.build()
        changed = next(c for c in self.spec()["claims"] if "46%" in c["text"])
        self.assertEqual(changed["status"], "not-checked")
        self.assertNotIn("creatorWords", changed)

    def test_sourced_price_survives_a_text_edit_but_not_a_changed_source(self):
        self.edit("text", "s03", "--field", "body", "--text", "Basic costs $37 a month.")
        link = ("source", "add", "--url", "https://example.test/terms", "--slide", "s03", "--verified", "--excerpt")
        self.edit(*link, "Basic costs $37 a month.")
        old = next(c for c in self.spec()["claims"] if c["where"] == "s03.body")
        self.edit("claim", "source", old["id"], "--type", "official", "--url", "https://example.test/terms",
                  "--quote", "Basic costs $37 a month.", "--caveat", "Tax is extra.")
        reviewed = next(c for c in self.spec()["claims"] if c["where"] == "s03.body")
        self.edit("text", "s03", "--field", "body", "--text", "In short, Basic costs $37 a month!")
        for step in ("edit", "rebuild"):
            if step == "rebuild":
                self.build()
            current = self.spec()
            row, = [c for c in current["claims"] if c["where"] == "s03.body"]
            self.assertNotEqual(row["id"], old["id"])
            self.assertEqual(row["text"], "In short, Basic costs $37 a month!")
            for key in ("status", "review", "source", "caveat", "decidedBy", "decidedAt"):
                self.assertEqual(row.get(key), reviewed[key], (step, key))
            self.assertNotIn("SRC1.team-claim", [r["rule"] for r in current["qa"]["results"] if r.get("el") == "s03.body"])
        self.edit(*link, "The student plan costs $37 a month.")
        row, = [c for c in self.spec()["claims"] if c["where"] == "s03.body"]
        self.assertEqual(row["status"], "not-checked")
        self.assertNotIn("source", row)
        self.assertIn("SRC1.team-claim", [r["rule"] for r in self.spec()["qa"]["results"] if r.get("el") == "s03.body"])

    def test_figure_review_matching_table(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import claims
        finally:
            sys.path.remove(str(SCRIPTS))
        cases = [
            # before, after, carry the decision
            ("الاشتراك 37 جنيه.", "باختصار، الاشتراك ٣٧ جنيه!", True),
            ("التوصيل خلال 5 أيام.", "التوصيل خلال ٥ أيام!", True),
            ("Delivery takes three days.", "Delivery takes three days!", True),
            ("الخصم ٣٧٪.", "الخصم 37 %!", True),
            ("We saved 37% on tools.", "In short, We saved 37% on tools!", True),
            ("We saved 37% on tools.", "We saved 38% on tools.", False),
            ("التوصيل خلال 5 أيام.", "التوصيل خلال 5 ساعات.", False),
            ("المبيعات زادت 37%.", "الأرباح زادت 37%.", False),
            ("دفع 1 من 3 مشتركين 37 جنيه.", "دفع 2 من 3 مشتركين 37 جنيه.", False),
            ("دفع 1 من 3 مشتركين 37 جنيه.", "دفع 1 من 4 مشتركين 37 جنيه.", False),
            ("37% of teams saved time.", "Up to 37% of teams saved time.", False),
            ("Up to 37% of teams saved time.", "37% of teams saved time.", False),
            ("37% من المشتركين.", "لحد 37% من المشتركين.", False),
            ("We saved 37% on tools.", "We saved 37% on tools last year.", False),
            ("We saved 3.7% on tools.", "We saved 37% on tools.", False),
            ("Growth was +37%.", "Growth was -37%.", False),
            ("Basic costs $37.", "Basic costs €37.", False),
            ("Basic costs $37.", "Pro costs $37.", False),
            ("Basic is free.", "In short, Basic is free!", False),
        ]
        decisions = [
            dict(status="official", review="confirmed", decidedBy="team", source={"type": "official", "url": "https://example.test/a"}),
            dict(status="creator-word", review="confirmed", decidedBy="creator", creatorWords="أؤكد، وعلى مسؤوليتي"),
            dict(status="not-checked", review="dismissed", decidedBy="team", reason="count"),
        ]
        for before, after, carry in cases:
            for decision in decisions:
                with self.subTest(before=before, after=after, decision=decision["review"], status=decision["status"]):
                    spec = {"slides": [{"id": "s03", "body": before}]}
                    claims.refresh(spec, "team")
                    row, = spec["claims"]
                    row.update(decision)
                    spec["slides"][0]["body"] = after
                    claims.refresh(spec, "team")
                    current, = spec["claims"]
                    self.assertEqual(current["text"], after)
                    if carry:
                        self.assertEqual({key: current.get(key) for key in decision}, decision)
                    else:
                        self.assertEqual((current["review"], current["status"]), ("proposed", "not-checked"))
                        self.assertFalse(set(current) & {"creatorWords", "source", "reason", "decidedBy"})

    def test_stat_review_needs_the_same_subject_and_linked_source(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import claims
        finally:
            sys.path.remove(str(SCRIPTS))
        before = {"slides": [{"id": "s03", "type": "stat", "title": "Sales",
                              "number": {"value": "37", "unit": "%", "sourceId": "a"}}],
                  "sources": [{"id": "a", "kind": "file", "ref": "sales.pdf", "excerpt": "9%"},
                              {"id": "b", "kind": "file", "ref": "costs.pdf", "excerpt": "9%"}]}
        claims.refresh(before, "team")
        row, = before["claims"]
        row.update(status="creator-word", review="confirmed", decidedBy="creator", creatorWords="I confirm")
        for change, carry in [("unrelated", True), ("title", False), ("reference", False), ("link", False)]:
            with self.subTest(change=change):
                current = copy.deepcopy(before)
                slide = current["slides"][0]
                if change == "title":
                    slide["title"] = "Costs"
                elif change == "link":
                    slide["number"]["sourceId"] = "b"
                else:
                    current["sources"][int(change == "unrelated")]["ref"] = "another.pdf"
                claims.refresh(current, "team", before)
                claims.carry_review(current, before)
                number, = [c for c in current["claims"] if c["where"] == "s03.number"]
                self.assertEqual("creatorWords" in number, carry)

    def test_attest_a_single_figure_in_a_sentence_with_two_figures(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import claims, qa
        finally:
            sys.path.remove(str(SCRIPTS))
        spec = self.spec()
        slide = spec["slides"][2]
        slide.update(body="We saved 37% on rent and 42% on shipping.", sourceIds=["a"])
        spec["sources"] = [{"id": "a", "kind": "file", "ref": "old.pdf", "excerpt": "9%"}]
        claims.refresh(spec, "team")
        def mismatches():
            return [r["msg"]["en"] for r in qa.run_text_gates(spec, gates=["SRC1"]) if r["rule"] == "SRC1.mismatch"]
        decision = dict(status="creator-word", review="confirmed", decidedBy="creator", creatorWords="I confirm")
        next(c for c in spec["claims"] if c["where"] == "s03.body").update(decision)
        self.assertEqual(len(mismatches()), 2, "a whole-sentence decision is ambiguous")
        claims.add_manual(spec, "s03.body", "37%", "number").update(decision)
        claims.refresh(spec, "team")
        left, = mismatches()
        self.assertIn("42%", left)

    def test_newline_separates_figures_and_manual_spans_lose_changed_context(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import claims, qa
        finally:
            sys.path.remove(str(SCRIPTS))
        spec = self.spec()
        slide = spec["slides"][2]
        slide.update(title="Savings", body="Rent fell 37%\nShipping fell 42%", sourceIds=["a"])
        spec["sources"] = [{"id": "a", "kind": "file", "ref": "old.pdf", "excerpt": "9%"}]
        claims.refresh(spec, "team")
        rows = [c for c in spec["claims"] if c["where"] == "s03.body"]
        self.assertEqual([c["text"] for c in rows], ["Rent fell 37%", "Shipping fell 42%"])
        decision = dict(status="creator-word", review="confirmed", decidedBy="creator", creatorWords="I confirm")
        rows[0].update(decision)
        left, = [r["msg"]["en"] for r in qa.run_text_gates(spec, gates=["SRC1"]) if r["rule"] == "SRC1.mismatch"]
        self.assertIn("42%", left)
        claims.add_manual(spec, "s03.body", "37%", "number").update(decision)
        for change in ({"title": "Losses"}, {"body": "Up to 37% off"}, {"body": "Did rent fall 37%?"}):
            with self.subTest(change=change):
                edited = copy.deepcopy(spec)
                edited["slides"][2].update(change)
                claims.refresh(edited, "team", spec)
                self.assertFalse([c for c in edited["claims"] if c.get("creatorWords")])

    def test_attest_clears_only_the_selected_mismatch(self):
        self.edit("text", "s03", "--field", "body", "--text", "We saved 37% on rent. We cut shipping by 42%.")
        self.edit("source", "add", "--url", "https://example.test/old", "--slide", "s02", "s03", "--excerpt", "Last year: 9%.", "--verified")
        target = next(c for c in self.spec()["claims"] if c["where"] == "s03.body" and "37%" in c["text"])
        def mismatches():
            return [(r["el"], r["msg"]["en"]) for r in self.spec()["qa"]["results"] if r["rule"] == "SRC1.mismatch"]
        self.assertEqual(len(mismatches()), 3)
        self.edit("claim", "attest", target["id"], "--creator", "--words", "أؤكد، وعلى مسؤوليتي")
        left = mismatches()
        self.assertEqual([el for el, _ in left], ["s02.body", "s03.body"])
        self.assertIn("37%", left[0][1])
        self.assertIn("42%", left[1][1])

    def test_attest_rejects_blank_creator_words(self):
        row = next(c for c in self.spec()["claims"] if "37%" in c["text"])
        before = self.path.read_bytes()
        self.assertNotIn(self.raw("claim", "attest", row["id"], "--creator", "--words", "   ").returncode, (0, 1, 2))
        self.assertEqual(self.path.read_bytes(), before)

    def test_new_numbers_nonclaims_caveats_and_rebuild(self):
        self.edit("text", "s03", "--field", "body", "--text", "Two people joined. We got 40% more saves. Keep the idea handy.")
        self.edit("caption", "--field", "body", "Membership is free.")
        self.edit("cover", "--headline", "Your account gets banned")
        listing = self.edit("claim", "list")
        by_text = {c["text"]: c for c in listing["claims"]}
        checks = self.spec()["qa"]["results"]
        self.assertTrue(any(r["rule"] == "SRC1.team-number" and r["sev"] == "BLOCK" and "40%" in r["msg"]["en"] for r in checks))
        self.assertNotIn("Two people joined.", by_text, "a number word with no unit is a count of things, and a count is not proposed")
        self.assertFalse(any(r["rule"] == "SRC1.team-number" and "Two people" in r["msg"]["en"] for r in checks), "and never a BLOCK")
        self.assertTrue(any(r["rule"] == "SRC1.team-claim" and r["el"] == "caption.body" and r["sev"] == "FIX" for r in checks))
        self.assertTrue(any(r["rule"] == "SRC1.cover-consequence" and "banned" in r["msg"]["en"] for r in checks))
        self.assertEqual(by_text["Membership is free."]["kind"], "price")
        self.edit("claim", "source", by_text["Membership is free."]["id"], "--type", "third-party",
                  "--url", "https://example.test/terms", "--title", "Terms", "--quote", "Basic membership is free.",
                  "--page-date", "2026-10-11", "--caveat", "Only the basic plan is free.")
        self.edit("claim", "add", "--where", "s03.body", "--text", "Keep the idea handy.", "--kind", "other")
        counted = self.edit("claim", "add", "--where", "s03.body", "--text", "Two people joined.", "--kind", "count")
        self.edit("claim", "dismiss", next(c["id"] for c in self.spec()["claims"] if c["text"] == "Two people joined."), "--reason", "count")
        first = self.edit("claim", "present")
        self.assertIn("Keep the idea handy.", [a["text"] for a in first["addedMaterial"]])
        self.assertIn("Only the basic plan is free.", first["caveats"][0]["text"])
        self.build()
        second = self.edit("claim", "present")
        self.assertEqual(second["addedMaterial"], [])
        checked = next(c for c in self.spec()["claims"] if c["id"] == by_text["Membership is free."]["id"])
        self.assertEqual(checked["source"]["pageDate"], "2026-10-11")
        self.assertEqual(checked["status"], "third-party")
        self.assertIn("Only the basic plan is free.", second["caveats"][0]["text"])

    def test_dialect_markers_and_attribution_reach_the_caption(self):
        cases = [("العرض ببلاش", "price"), ("بلاش رسوم", "price"), ("الخدمة متوفرة الحين", "availability"),
                 ("حسب ما قالت الشركة", "attribution"), ("أرخص من البديل", "comparison"),
                 ("بيبدأ في يناير", "date"), ("يوصل خلال تلات أيام", "number"), ("أوفر بكتير", "comparison"),
                 ("الخدمة بعدها متاحة", "availability"), ("تكلف عشرين ريال", "price"),
                 ("Launching in February", "date"), ("The maker says so", "attribution"),
                 ("It is cheaper than the original", "comparison")]
        self.edit("caption", "--field", "body", ". ".join(x[0] for x in cases))
        rows = self.edit("claim", "list")["claims"]
        for phrase, kind in cases:
            with self.subTest(phrase=phrase):
                self.assertTrue(any(c["where"] == "caption.body" and phrase in c["text"] and c["kind"] == kind for c in rows))

    def test_instructions_counts_questions_examples_and_ui_states_are_not_proposed(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import claims
        finally:
            sys.path.remove(str(SCRIPTS))
        none = ["Split it in two with the same look", "في Slides: السلايد دي زحمة، قسّمها اتنين بنفس الشكل", "سيب الشريط مفتوح", "اكتبه، ومعاه أكتر حاجة بتاخد وقتك فيه.",
                "قبل ما تقول مش شغال", "هتجرّبه على أنهي ملف، وإيه أكتر حاجة بتاخد وقتك فيه؟", "مثال: الـAgent قال لعميل «تمام»", "لو المتصفح فاتح أكتر من حساب Google",
                "والتطبيق يقدر يبعتلك إشعارات حسب الصلاحيات اللي بتديهاله.", "Three easy steps", "افتح القايمة وهتلاقي الزرار متاح", "Is it free?"]
        env = claims.numeric_env(self.spec())
        for sentence in none:
            with self.subTest(sentence=sentence):
                self.assertIsNone(claims.kind_of(sentence, env), sentence)
        kept = [("وفقًا لتقييم مستقل من METR، التحسن تضاعف", "attribution"), ("قال المدير «الخدمة مجانية للجميع»", "price"), ("الأسعار بتبدأ من 99 جنيه", "price"),
                ("بيبدأ في يناير 2027", "date"), ("متاح للخطط المدفوعة بس", "availability"), ("الخدمة متوفرة في مصر", "availability"), ("أرخص من البديل", "comparison"),
                ("أكتر من 3 ملفات", "comparison"), ("وفّرنا 40% من الوقت", "number"), ("جرّب، فهي ببلاش", "price"), ("The maker says so", "attribution")]
        for sentence, kind in kept:
            with self.subTest(sentence=sentence):
                self.assertEqual(claims.kind_of(sentence, env), kind, sentence)
        # an instruction beside a fact does not hide the fact
        self.assertEqual(claims.kind_of("اكتب الرقم، وهو 40% من الوقت", env), "number")

    def test_a_post_without_the_record_keeps_the_old_source_rule(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import qa
        finally:
            sys.path.remove(str(SCRIPTS))
        spec = self.spec()
        self.assertTrue(spec["claims"])
        blocks = lambda s: [r["rule"] for r in qa.run_text_gates(s) if r["gate"] == "SRC1" and r["sev"] == "BLOCK"]
        self.assertEqual(blocks(spec), [], "the creator's own figure never blocks")
        legacy = {k: v for k, v in spec.items() if k != "claims"}
        self.assertEqual(blocks(legacy), ["SRC1.missing"], "a post made before the record blocks as it always did")
        for c in spec["claims"]:
            c["introducedBy"] = "team"
        self.assertEqual(blocks(spec), ["SRC1.team-number"], "the same figure written by the team is a BLOCK")

    def test_number_words_and_figures_are_gated_the_same_way(self):
        self.edit("caption", "--field", "body", "Three easy steps. It arrives in three days. 3 easy steps. Membership is free.")
        rows = {c["text"]: c for c in self.edit("claim", "list")["claims"] if c["where"] == "caption.body"}
        self.assertEqual(rows["It arrives in three days."]["kind"], "number", "a number word with a unit is a figure")
        self.assertNotIn("Three easy steps.", rows, "a count of steps is not a claim")
        self.assertNotIn("3 easy steps.", rows, "a bare count of items is not proposed")
        checks = [(r["rule"], r["sev"]) for r in self.spec()["qa"]["results"] if r.get("el") == "caption.body"]
        self.assertIn(("SRC1.team-number", "BLOCK"), checks)
        self.assertIn(("SRC1.team-claim", "FIX"), checks)

    def test_a_figure_typed_in_the_studio_keeps_its_button_and_the_old_post_gets_no_new_gate(self):
        sys.path.insert(0, str(SCRIPTS))
        try:
            from _cs import qa
        finally:
            sys.path.remove(str(SCRIPTS))
        spec = self.spec()
        spec["slides"][2]["body"] = spec["slides"][2]["body"] + " It cut 55% of the time."
        found = [r["rule"] for r in qa.run_text_gates(spec) if r["gate"] == "SRC1" and r["sev"] == "BLOCK"]
        self.assertEqual(found, ["SRC1.missing"], "no claim row knows a figure typed after the record was written, so the Studio button still answers it")
        spec["claims"][0]["text"] = "words nobody wrote any more"
        self.assertNotIn("SRC1.team-number", [r["rule"] for r in qa.run_text_gates({**spec, "claims": [
            {**spec["claims"][0], "introducedBy": "team"}]})], "a claim whose words were edited away is not judged")
        # a team post that predates the record: its figures keep the old rule, nothing else it already said starts gating
        old = self.spec()
        old.pop("claims")
        old["ext"] = {}
        old["mode"], old["checkpoint"] = "guided", "design"
        old["captionPack"] = {"firstLine": "x", "keywordLine": "x", "body": "Membership is free. Teams said so.", "cta": "x", "hashtags": []}
        self.path.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
        self.edit("claim", "present")
        gated = [(r["rule"], r["el"]) for r in self.spec()["qa"]["results"] if r["rule"] in ("SRC1.team-claim", "SRC1.team-number")]
        self.assertEqual(gated, [("SRC1.team-number", "s02.body")], "only the figure, as the old rule did; the free and said lines it already had do not gate")

    def raw(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "spec_edit.py"), "--spec", str(self.path), *map(str, args), "--format", "json"],
                              capture_output=True, text=True, encoding="utf-8", env=ENV)

    def test_the_team_cannot_wave_its_own_figure_through(self):
        self.edit("text", "s03", "--field", "body", "--text", "We got 40% more saves.")
        figure = next(c for c in self.edit("claim", "list")["claims"] if "40%" in c["text"])
        self.assertEqual(figure["introducedBy"], "team")
        refused = self.raw("claim", "attest", figure["id"], "--words", "fine")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--creator", refused.stderr)
        self.assertNotEqual(self.raw("claim", "dismiss", figure["id"], "--reason", "it is only an example").returncode, 0, "free text is not a reason")
        self.assertNotEqual(self.raw("claim", "dismiss", figure["id"], "--creator", "--reason", "count").returncode, 0, "the creator path needs his words")
        self.assertTrue([r for r in self.spec()["qa"]["results"] if r["rule"] == "SRC1.team-number"])
        self.assertIn("Source the figure", next(r["fix"]["en"] for r in self.spec()["qa"]["results"] if r["rule"] == "SRC1.team-number"))
        # the one team way to set a false positive aside: a fixed reason, recorded, and listed every time
        self.edit("claim", "dismiss", figure["id"], "--reason", "name")
        row = next(c for c in self.spec()["claims"] if c["id"] == figure["id"])
        self.assertEqual((row["review"], row["reason"], row["decidedBy"]), ("dismissed", "name", "team"))
        self.assertRegex(row["decidedAt"], r"^\d{4}-\d\d-\d\dT")
        for _ in range(2):
            self.assertEqual([d["text"] for d in self.edit("claim", "present")["teamDismissed"]], [figure["text"]])
        # the creator may vouch for anything, a team claim included, only with his words
        self.edit("text", "s03", "--field", "body", "--text", "We got 55% more saves.")
        again = next(c for c in self.edit("claim", "list")["claims"] if "55%" in c["text"])
        self.edit("claim", "attest", again["id"], "--creator", "--words", "I checked it myself")
        row = next(c for c in self.spec()["claims"] if c["id"] == again["id"])
        self.assertEqual((row["status"], row["decidedBy"], row["creatorWords"]), ("creator-word", "creator", "I checked it myself"))
        self.assertFalse([r for r in self.spec()["qa"]["results"] if r["rule"] == "SRC1.team-number"])
        self.edit("source", "add", "--url", "https://example.test/a", "--slide", "s03")

    def test_the_script_cannot_be_approved_before_the_creator_saw_what_was_added(self):
        self.edit("caption", "--field", "body", "A brand new caption line.")
        self.edit("text", "s03", "--field", "body", "I like this workflow. A sentence the team wrote.")
        refused = self.raw("approve", "script")
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("claim present", refused.stderr)
        self.assertIn("اعرض للمبدع", refused.stderr)
        shown = self.edit("claim", "present")
        self.assertIn("A sentence the team wrote.", [a["text"] for a in shown["addedMaterial"]])
        self.assertIn("A brand new caption line.", [a["text"] for a in shown["addedMaterial"]])
        self.raw("approve", "script")
        self.assertIn("script", self.spec()["approvals"])
        self.assertEqual(self.edit("claim", "present")["addedMaterial"], [], "listed once")
        self.edit("text", "s03", "--field", "body", "I like this workflow. Another team sentence.")
        self.assertEqual(self.raw("approve", "script").returncode, 75, "a later addition reopens it")
        self.edit("claim", "present")
        self.edit("claim", "add", "--where", "s03.body", "--text", "Another team sentence.", "--kind", "other")
        self.edit("claim", "source", next(c["id"] for c in self.spec()["claims"] if c["text"] == "Another team sentence."),
                  "--type", "official", "--url", "https://example.test/x", "--quote", "q", "--caveat", "Only in some regions.")
        self.assertNotEqual(self.raw("approve", "script").returncode, 0, "a new caveat reopens it")
        self.assertIn("Only in some regions.", self.edit("claim", "present")["caveats"][0]["text"])
        self.raw("approve", "script")
        self.assertIn("script", self.spec()["approvals"])

    def test_apply_cannot_write_the_trust_keys_and_an_unrelated_ext_patch_keeps_them(self):
        self.edit("text", "s03", "--field", "body", "--text", "I like this workflow. A team sentence.")
        self.edit("claim", "present")
        before = self.spec()["ext"]
        for key in ("claimsPresented", "scriptImport", "reviewPending", "assetChecks", "source"):
            patch = self.post / "patch.json"
            patch.write_text(json.dumps({"post": {"ext": {key: None}}}), encoding="utf-8")
            refused = self.raw("apply", "--file", patch)
            self.assertNotEqual(refused.returncode, 0, key)
            self.assertIn("approve, claim", refused.stderr)
        patch.write_text(json.dumps({"post": {"ext": {"coverSymbol": "clock"}}}), encoding="utf-8")
        self.assertIn(self.raw("apply", "--file", patch).returncode, (0, 1, 2))
        after = self.spec()["ext"]
        for key in ("claimsPresented", "scriptImport", "source"):
            self.assertEqual(after[key], before[key], key)
        self.assertEqual(after["coverSymbol"], "clock")
        self.assertEqual(self.raw("approve", "script").returncode in (0, 1, 2), True)
        self.assertIn("script", self.spec()["approvals"])

    def test_a_team_decision_after_the_presentation_reopens_the_gate(self):
        self.edit("text", "s03", "--field", "body", "--text", "We got 40% more saves.")
        figure = next(c for c in self.edit("claim", "list")["claims"] if "40%" in c["text"])
        self.edit("claim", "present")
        self.raw("approve", "script")
        self.assertIn("script", self.spec()["approvals"])
        self.edit("claim", "dismiss", figure["id"], "--reason", "name")
        self.assertEqual(self.raw("approve", "script").returncode, 75, "a reason given after the presentation is news to the creator")
        shown = self.edit("claim", "present")
        self.assertEqual([d["decision"] for d in shown["teamDecisions"]], ["not a claim: a version or product name"])
        self.raw("approve", "script")
        self.assertIn("script", self.spec()["approvals"])
        self.edit("text", "s03", "--field", "body", "--text", "Prices start in 2026.")
        price = next(c for c in self.edit("claim", "list")["claims"] if "2026" in c["text"])
        self.edit("claim", "present")
        self.edit("claim", "source", price["id"], "--type", "official", "--url", "https://example.test/p", "--quote", "q")
        self.assertEqual(self.raw("approve", "script").returncode, 75, "a source attached later is a decision too, of any kind")

    def test_a_source_needs_an_address(self):
        self.edit("text", "s03", "--field", "body", "--text", "Prices start in 2026.")
        price = next(c for c in self.edit("claim", "list")["claims"] if "2026" in c["text"])
        self.assertNotEqual(self.raw("claim", "source", price["id"], "--type", "third-party", "--quote", "q").returncode, 0)
        self.assertNotEqual(self.raw("claim", "source", price["id"], "--type", "official", "--title", "T", "--quote", "q").returncode, 0)
        self.assertEqual(self.raw("claim", "source", price["id"], "--type", "third-party", "--title", "T", "--quote", "q").returncode in (0, 1, 2), True)
        self.assertEqual(next(c for c in self.spec()["claims"] if c["id"] == price["id"])["status"], "third-party")

    def test_the_source_of_a_big_number_is_on_its_slide_too(self):
        file = self.path.with_name("stat.json")
        file.write_text(json.dumps({"slides": {"s03": {"type": "stat", "number": {"value": "220", "unit": "degrees"}, "body": "The oven is hot first."}}}), encoding="utf-8")
        self.edit("apply", "--file", file)
        self.assertIn("needs a source", self.raw("show").stdout)
        figure = next(c for c in self.edit("claim", "list")["claims"] if c["where"] == "s03.number")
        self.edit("claim", "source", figure["id"], "--type", "third-party", "--url", "https://example.test/bread", "--title", "Bread", "--quote", "Bake at 220")
        for step in ("source", "edit", "rebuild"):
            if step == "edit":
                self.edit("text", "s02", "--field", "body", "--text", "Knead it well.")
            if step == "rebuild":
                self.build()
            slide = next(s for s in self.spec()["slides"] if s["id"] == "s03")
            source, = [s for s in self.spec()["sources"] if s["id"] in slide["sourceIds"]]
            self.assertEqual((source["ref"], source["location"], source["excerpt"]), ("https://example.test/bread", "Bread", "Bake at 220"), step)
            self.assertNotIn("needs a source", self.raw("show").stdout, step)
            row, = [c for c in self.spec()["claims"] if c["where"] == "s03.number"]
            self.assertEqual(row["status"], "third-party", step)

    def test_a_big_number_stands_on_the_word_of_whoever_vouched_for_it(self):
        file = self.path.with_name("stat.json")
        send = lambda value: file.write_text(json.dumps({"slides": {"s03": {"type": "stat", "number": {"value": value, "unit": "pounds"}, "body": "To your door."}}}),
                                             encoding="utf-8") and self.edit("apply", "--file", file)
        figure = lambda: next(c for c in self.edit("claim", "list")["claims"] if c["where"] == "s03.number")
        for vouch in (("attest", "--creator", "--words", "Delivery is 35 pounds"), ("source", "--type", "third-party", "--title", "Post office", "--quote", "35 pounds a parcel")):
            with self.subTest(vouch=vouch[0]):
                send("35")
                self.assertIn("needs a source", self.raw("show").stdout)
                self.edit("claim", vouch[0], figure()["id"], *vouch[1:])
                for step in ("vouched", "edit", "rebuild"):
                    if step == "edit":
                        self.edit("text", "s02", "--field", "body", "--text", "Knead it well.")
                    if step == "rebuild":
                        self.build()
                    self.assertNotIn("needs a source", self.raw("show").stdout, step)
                send("50")
                self.assertIn("the figure 50 needs a source", self.raw("show").stdout, "nobody said this one")
                self.edit("claim", "dismiss", figure()["id"], "--reason", "count")
                self.assertIn("needs a source", self.raw("show").stdout, "to set a figure aside is not to vouch for it")

    def test_a_proofread_change_and_a_creator_caption_are_not_the_teams(self):
        self.edit("text", "s02", "--field", "body", "--text", "We saved ٣٧% last month!")
        shown = self.edit("claim", "present")
        self.assertEqual([a for a in shown["addedMaterial"] if "saved" in a["text"]], [], "digits and punctuation are folded away")
        fill = self.post / "fill.json"
        fill.write_text(json.dumps({"caption": {"firstLine": "x", "keywordLine": "y", "body": "The creator wrote this caption.",
                                                 "cta": "Save", "hashtags": ["#a"]}, "creatorCaption": True}), encoding="utf-8")
        self.run_cli("script_to_spec.py", "--spec", self.path, "--fill", fill)
        self.assertEqual([a for a in self.edit("claim", "present")["addedMaterial"] if "creator wrote" in a["text"]], [])
        fill.write_text(json.dumps({"caption": {"firstLine": "x", "keywordLine": "y", "body": "The team wrote this caption.",
                                                 "cta": "Save", "hashtags": ["#a"]}, "creatorCaption": False}), encoding="utf-8")
        self.run_cli("script_to_spec.py", "--spec", self.path, "--fill", fill)
        self.assertTrue([a for a in self.edit("claim", "present")["addedMaterial"] if "team wrote" in a["text"]])


if __name__ == "__main__":
    unittest.main()
