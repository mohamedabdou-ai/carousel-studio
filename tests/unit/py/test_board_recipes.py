"""The team's board contract for motion proposals and publishing verdicts."""
import json
import re
import unittest

import b7_support as support


def setUpModule():
    global board, preset_lint
    board = support.load_script("carousel-create", "board_check.py")
    preset_lint = support.load_script("carousel-design", "preset_lint.py")


def tearDownModule():
    support.cleanup()


class BoardContracts(unittest.TestCase):
    def test_recipe_lists_agree_on_selected_motion_and_the_huddle_proposal(self):
        schemas = support.SKILLS / "carousel-design" / "schemas"
        spec = json.loads((schemas / "spec.schema.json").read_text(encoding="utf-8"))
        preset = json.loads((schemas / "preset.schema.json").read_text(encoding="utf-8"))
        source = (support.REPO / "src" / "core" / "registry.js").read_text(encoding="utf-8")
        registry = re.search(r"\bRECIPES\s*=\s*(\[[^\]]*\])", source)
        self.assertIsNotNone(registry)
        selectable = spec["$defs"]["recipe"]["enum"]
        self.assertCountEqual(selectable, set(selectable))
        self.assertCountEqual(selectable, preset["$defs"]["recipe"]["enum"])
        self.assertCountEqual(selectable, json.loads(registry.group(1)))
        self.assertCountEqual(selectable, preset_lint.RECIPES)
        proposals = spec["$defs"]["shippedMotion"]["enum"]
        self.assertCountEqual(proposals, board.RECIPES)
        self.assertEqual(set(selectable) - set(proposals), {"morph", "cash-wipe", "scale", "none"})
        self.assertTrue(set(proposals) <= set(selectable))

        report = board.Report()
        board.check_huddle("عنصر البطل: الرقم | الوصفة: none | مصمم الحركة ✓", report)
        messages = [item["message"] for item in report.items if item["code"] == "T82"]
        self.assertEqual(len(messages), 1)
        self.assertIn("cover.motion.recipe", messages[0])
        self.assertIn("proposal", messages[0])

    def test_design_verdict_error_gives_a_case_sensitive_example_that_passes(self):
        for stage in ("fast", "ready"):
            entries = [("director", "agreed"), ("editor", "PASS")]
            for design in ("qa: pass, director: ship", "QA: BLOCK, director: SHIP"):
                with self.subTest(stage=stage, design=design):
                    report = board.Report()
                    board.check_log_entries(entries + [("design", design)], stage, report, "team log")
                    messages = [item["message"] for item in report.items if item["code"] == "T99"]
                    self.assertEqual(len(messages), 1)
                    self.assertIn("QA: PASS", messages[0])
                    self.assertIn("director: SHIP", messages[0])
            report = board.Report()
            board.check_log_entries(entries + [("design", "QA: PASS, director: SHIP")], stage, report, "team log")
            self.assertFalse(report.items, report.items)
