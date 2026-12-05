"""Presence part 3: validate.py reads slide.visual.person exactly as the JavaScript engine does, and a brand records a generated pose."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "plugins" / "carousel-studio" / "skills"
VALIDATE = SKILLS / "carousel-design" / "scripts" / "validate.py"
CASES = REPO / "tests" / "unit" / "js" / "core" / "fixtures" / "person-check-cases.json"
FIXTURES = REPO / "tests" / "fixtures"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}


def validate(spec, *extra):
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "spec.json"
        file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        done = subprocess.run([sys.executable, str(VALIDATE), "spec", str(file), "--format", "json", *extra],
                              capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120)
    return done.returncode, json.loads(done.stdout)


class PersonChoiceTests(unittest.TestCase):
    def base(self):
        return json.loads((FIXTURES / "spec.eg.8slides.json").read_text(encoding="utf-8"))

    def test_the_shared_cases_give_the_same_paths_as_the_engine(self):
        for case in json.loads(CASES.read_text(encoding="utf-8"))["cases"]:
            spec = self.base()
            keep = spec["slides"]
            slides = []
            for i, partial in enumerate(case["slides"]):
                slide = json.loads(json.dumps(keep[0 if partial["type"] == "cover" else min(i, len(keep) - 1)]))
                slide.pop("free", None)
                slide.pop("visual", None)
                slide.update(partial)
                slide["id"] = "s%02d" % (i + 1)
                slide["n"] = i + 1
                slides.append(slide)
            spec["slides"] = slides
            code, report = validate(spec)
            paths = [s["path"] for s in report["structure"] if "/visual/person" in s["path"]]
            self.assertEqual(paths, case["paths"], case["name"])
            self.assertEqual(report["errors"], [], case["name"])

    def test_the_schema_refuses_an_unknown_pose_side_or_key(self):
        for bad in ({"pose": "waving"}, {"side": "up"}, {"show": "yes"}, {}, {"extra": 1}):
            spec = self.base()
            spec["slides"][2]["visual"] = {"person": bad}
            code, report = validate(spec)
            self.assertEqual(code, 2, bad)
            self.assertTrue(report["errors"], bad)

    def test_a_pose_the_brand_lacks_is_a_note_not_an_error(self):
        spec = self.base()
        spec["style"]["presetId"] = "presence@1.0"
        spec["slides"][2]["visual"] = {"person": {"pose": "pointing"}}
        brand = {"visual": {"presenter": {"version": 1, "poses": {"thinking": {"portraitAssetId": "p-" + "a" * 24}}}}}
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "brand.json"
            file.write_text(json.dumps(brand), encoding="utf-8")
            spec_file = Path(tmp) / "spec.json"
            spec_file.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
            done = subprocess.run([sys.executable, str(VALIDATE), "spec", str(spec_file), "--brand", str(file), "--checkpoint", "script", "--format", "json"],
                                  capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120)
        report = json.loads(done.stdout)
        notes = [n for n in report["notes"] if n["code"] == "PERSON.pose-missing"]
        self.assertEqual([n["path"] for n in notes], ["/slides/2/visual/person/pose"], done.stdout[:800])
        self.assertIn("pointing", notes[0]["message"])


if __name__ == "__main__":
    unittest.main()
