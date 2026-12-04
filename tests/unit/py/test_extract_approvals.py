"""A Studio patch applied by extract_spec.py never leaves an approval standing for words or a look it did not see."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DESIGN = ROOT / "plugins/carousel-studio/skills/carousel-design/scripts"
sys.path.insert(0, str(DESIGN))
from _cs import approval  # noqa: E402


class PatchApprovalTests(unittest.TestCase):
    def apply(self, spec, ops):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
            (tmp / "patch.json").write_text(json.dumps({"carouselStudioPatch": 1, "specId": spec["id"], "baseRev": spec["rev"], "patch": ops}), encoding="utf-8")
            res = subprocess.run([sys.executable, str(DESIGN / "extract_spec.py"), "--apply-patch", str(tmp / "patch.json"), "--spec",
                                  str(tmp / "spec.json"), "-o", str(tmp / "out.json")], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            return json.loads((tmp / "out.json").read_text(encoding="utf-8"))

    def base(self):
        spec = json.loads((ROOT / "tests/fixtures/spec.en.8slides.json").read_text(encoding="utf-8"))
        spec["approvals"] = {"script": approval.stamp(spec, "script", "2026-12-01T10:00:00Z", "studio"),
                             "design": approval.stamp(spec, "design", "2026-12-01T10:00:00Z", "studio")}
        return spec

    def test_words_clear_only_the_script_approval(self):
        out = self.apply(self.base(), [{"op": "replace", "path": "/slides/2/title", "value": "A different title"}])
        self.assertEqual(sorted(out["approvals"]), ["design"])

    def test_a_stamp_written_by_hand_is_not_an_approval(self):
        spec = self.base()
        del spec["approvals"]["design"]
        out = self.apply(spec, [{"op": "add", "path": "/approvals/design", "value": {"at": "2026-12-02T10:00:00Z", "rev": 1}}])
        self.assertNotIn("design", out["approvals"])

    def test_a_patch_that_changes_neither_leaves_both(self):
        out = self.apply(self.base(), [{"op": "add", "path": "/ext", "value": {"note": "x"}}])
        self.assertEqual(sorted(out["approvals"]), ["design", "script"])


if __name__ == "__main__":
    unittest.main()
