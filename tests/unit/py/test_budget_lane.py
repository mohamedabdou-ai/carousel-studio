"""A post keeps its lane and cumulative use across invocations of the team's budget CLI."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import b7_support as support


class BudgetLaneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.budget = support.load_script("carousel-create", "team_budget.py")
        cls.addClassCleanup(support.cleanup)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.post = Path(tmp.name)
        self.record = self.post / "team-budget.json"

    def cli(self, lane, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            rc = self.budget.main(["--post", str(self.post), "--lane", lane, *args])
        return rc, output.getvalue()

    def test_director_second_look_names_the_flag_only_while_available(self):
        dispatch = ("dispatch", "cs-creative-director")
        self.assertEqual(self.cli("guided", "round", "review")[0], 0)
        self.assertEqual(self.cli("guided", *dispatch)[0], 0)
        before = self.record.read_bytes()
        code, message = self.cli("guided", *dispatch)
        self.assertEqual(code, 3)
        self.assertIn("--resume", message)
        self.assertIn("REVISE", message)
        self.assertNotIn("Stop adding work", message)
        self.assertEqual(self.record.read_bytes(), before)
        self.assertEqual(self.cli("guided", *dispatch, "--resume")[0], 0)
        code, message = self.cli("guided", *dispatch)
        self.assertEqual(code, 3)
        self.assertNotIn("--resume", message)

    def test_another_lane_flag_cannot_reopen_a_full_ready_budget(self):
        self.assertEqual(self.cli("ready", "round", "design")[0], 0)
        self.assertEqual(self.cli("ready", "round", "review")[0], 0)
        for i in range(5):
            self.assertEqual(self.cli("ready", "dispatch", "cs-qa-producer")[0], 0, i)
        # A note for the cover and a spec in fast mode are normal in ready-script posts.
        (self.post / "board.md").write_text("## كلام المبدع {#creator}\n- [2026-12-01] عدّل الغلاف\n", encoding="utf-8")
        (self.post / "spec.json").write_text('{"mode":"fast","ext":{"source":"creator-script"}}', encoding="utf-8")
        before = self.record.read_bytes()
        for action in [("dispatch", "cs-art-director"), ("round", "extra"), ("init",)]:
            with self.subTest(action=action):
                self.assertEqual(self.cli("guided", *action)[0], 3)
                self.assertEqual(self.record.read_bytes(), before)

    def test_read_only_commands_show_the_recorded_limits_even_with_another_lane_flag(self):
        self.assertEqual(self.cli("ready", "round", "design")[0], 0)
        before = self.record.read_bytes()
        code, output = self.cli("guided", "--format", "json", "status")
        self.assertEqual(code, 0, output)
        report = json.loads(output)
        self.assertEqual((report["lane"], report["dispatchCeiling"], report["roundCeiling"]), ("ready", 5, 2))
        for command in ("brief", "report"):
            with self.subTest(command=command):
                self.assertIn("0 of 5 agents in 1 of 2 rounds", self.cli("guided", command, "--dialect", "en")[1])
        self.assertEqual(self.record.read_bytes(), before)

    def test_a_creator_lane_change_records_the_words_and_carries_use_and_reserves(self):
        words = "خلّينا نكمّل بالمسار السريع"
        self.assertEqual(self.cli("ready", "round", "design")[0], 0)
        for i in range(3):
            self.assertEqual(self.cli("ready", "dispatch", "cs-art-director")[0], 0, i)
        code, output = self.cli("fast", "change-lane", "--creator-words", words)
        self.assertEqual(code, 0, output)
        record = json.loads(self.record.read_text(encoding="utf-8"))
        self.assertEqual(record["lane"], "fast")
        change, = record["laneChanges"]
        self.assertEqual((change["from"], change["to"], change["creatorWords"]), ("ready", "fast", words))
        self.assertEqual((len(record["dispatches"]), len(record["rounds"])), (3, 1))
        for i in range(3):
            self.assertEqual(self.cli("fast", "dispatch", "cs-art-director")[0], 0, i)
        self.assertEqual(self.cli("fast", "dispatch", "cs-art-director")[0], 3, "two of the eight calls are reserved")
        self.assertEqual(self.cli("fast", "round", "review")[0], 0)
        self.assertEqual(self.cli("fast", "round", "fix")[0], 0)
        self.assertEqual(self.cli("fast", "round", "extra")[0], 3)
        after = self.record.read_bytes()
        self.assertEqual(self.cli("guided", "dispatch", "cs-art-director")[0], 3)
        self.assertEqual(self.cli("guided", "change-lane", "--creator-words", words)[0], 3, "cannot replay the earlier decision")
        self.assertEqual(self.record.read_bytes(), after)

    def test_a_lane_change_cannot_hide_excess_use_or_spend_beyond_a_smaller_lane(self):
        for current, target in [("ready", "guided"), ("guided", "ready")]:
            with self.subTest(current=current, target=target):
                record = {"schemaVersion": 1, "lane": current, "dispatches": [], "rounds": [{"name": n} for n in ("a", "b", "c")]}
                self.record.write_text(json.dumps(record), encoding="utf-8")
                before = self.record.read_bytes()
                self.assertEqual(self.cli(target, "change-lane", "--creator-words", "غيّر المسار")[0], 3)
                self.assertEqual(self.record.read_bytes(), before)

    def test_a_lane_change_needs_a_nonempty_creator_decision(self):
        self.assertEqual(self.cli("ready", "init")[0], 0)
        before = self.record.read_bytes()
        self.assertNotEqual(self.cli("guided", "change-lane", "--creator-words", "  ")[0], 0)
        self.assertEqual(self.record.read_bytes(), before)

    def test_retrying_a_decision_is_idempotent_and_its_words_can_choose_the_same_lane_again(self):
        self.assertEqual(self.cli("ready", "init")[0], 0)
        choose = ("change-lane", "--creator-words", "نكمّل خطوة خطوة في المسار الموجّه")
        self.assertEqual(self.cli("guided", *choose)[0], 0)
        before = self.record.read_bytes()
        with self.subTest(action="retry"):
            self.assertEqual(self.cli("guided", *choose)[0], 0)
            self.assertEqual(self.record.read_bytes(), before)
        self.assertEqual(self.cli("ready", "change-lane", "--creator-words", "ارجع للنص الجاهز")[0], 0)
        with self.subTest(action="revisit"):
            self.assertEqual(self.cli("guided", *choose)[0], 0)
            history = json.loads(self.record.read_text(encoding="utf-8"))["laneChanges"]
            self.assertEqual([(c["from"], c["to"]) for c in history],
                             [("ready", "guided"), ("guided", "ready"), ("ready", "guided")])

