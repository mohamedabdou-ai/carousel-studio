"""Claim review through the public post writer, including ownership and disclosure."""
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

    def test_new_numbers_nonclaims_caveats_and_rebuild(self):
        self.edit("text", "s03", "--field", "body", "--text", "Two people joined. Keep the idea handy.")
        self.edit("caption", "--field", "body", "Membership is free.")
        self.edit("cover", "--headline", "Your account gets banned")
        listing = self.edit("claim", "list")
        by_text = {c["text"]: c for c in listing["claims"]}
        checks = self.spec()["qa"]["results"]
        self.assertTrue(any(r["rule"] == "SRC1.team-number" and r["sev"] == "BLOCK" for r in checks))
        self.assertTrue(any(r["rule"] == "SRC1.team-claim" and r["el"] == "caption.body" and r["sev"] == "FIX" for r in checks))
        self.assertTrue(any(r["rule"] == "SRC1.cover-consequence" and "banned" in r["msg"]["en"] for r in checks))
        self.assertEqual(by_text["Membership is free."]["kind"], "price")
        self.edit("claim", "source", by_text["Membership is free."]["id"], "--type", "third-party",
                  "--url", "https://example.test/terms", "--title", "Terms", "--quote", "Basic membership is free.",
                  "--page-date", "2026-10-11", "--caveat", "Only the basic plan is free.")
        self.edit("claim", "add", "--where", "s03.body", "--text", "Keep the idea handy.", "--kind", "other")
        self.edit("claim", "dismiss", by_text["Two people joined."]["id"], "--reason", "An example in this draft.")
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


if __name__ == "__main__":
    unittest.main()
