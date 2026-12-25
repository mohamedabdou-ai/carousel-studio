"""Presence part 3: validate.py reads slide.visual.person exactly as the JavaScript engine does, and a brand records a generated pose."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import b7_support as support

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

    def test_a_part_moved_by_hand_is_named_by_its_slot_and_counts_in_the_design_alone(self):
        for place, fine in (({"media": {"y": 48, "scale": 1.1}, "headline-2": {"y": 26}}, True), ({"photo": {"y": 48}}, False),
                            ({"media": {"y": 900}}, False), ({"media": {}}, False), ({}, False)):
            spec = self.base()
            spec["slides"][0]["visual"] = {"place": place}
            self.assertEqual(not validate(spec)[1]["errors"], fine, place)
        support.prepare("carousel-design")
        self.addCleanup(support.cleanup)
        from _cs import approval
        spec = self.base()
        before = {kind: approval.fingerprint(spec, kind) for kind in ("script", "design")}
        spec["slides"][0].setdefault("visual", {})["place"] = {"media": {"y": 48}}
        self.assertEqual(before["script"], approval.fingerprint(spec, "script"))
        self.assertNotEqual(before["design"], approval.fingerprint(spec, "design"))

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


class PersonEditTests(unittest.TestCase):
    """spec_edit.py person: the command writes the whole choice and replays it with the rest of the record."""
    from test_spec_edit import EditorTests as _Base
    setUp = _Base.setUp
    parse = _Base.parse

    def edit(self, *args):
        import test_spec_edit
        done = subprocess.run([sys.executable, str(test_spec_edit.EDITOR), "person", *args, "--spec", str(self.spec), "--format", "json"],
                              capture_output=True, text=True, encoding="utf-8", env=test_spec_edit.ENV, timeout=120)
        return done

    def visual(self, slide="s02"):
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        return next(s for s in spec["slides"] if s["id"] == slide).get("visual")

    def test_choose_replace_and_clear(self):
        self.assertIn(self.edit("s02", "--pose", "thinking", "--side", "right").returncode, (0, 1, 2))
        self.assertEqual(self.visual()["person"], {"pose": "thinking", "side": "right"})
        self.assertIn(self.edit("s02", "--hide").returncode, (0, 1, 2))
        self.assertEqual(self.visual()["person"], {"show": False}, "the new choice replaces the old one")
        self.assertIn(self.edit("s02", "--pose", "talking").returncode, (0, 1, 2))
        self.assertEqual(self.visual()["person"], {"pose": "talking"})
        self.assertIn(self.edit("s02", "--auto").returncode, (0, 1, 2))
        self.assertIsNone(self.visual(), "no empty visual is left behind: it would read as a stored plan")

    def test_refusals_leave_the_spec_alone(self):
        before = self.spec.read_bytes()
        for args in (("s02", "--hide", "--pose", "talking"), ("s02",), ("s02", "--auto"), ("s01", "--hide"), ("s01", "--side", "left")):
            done = self.edit(*args)
            self.assertEqual(done.returncode, 64, (args, done.stdout, done.stderr))
        self.assertEqual(self.spec.read_bytes(), before)


class GeneratedPoseAssetTests(unittest.TestCase):
    def test_a_generated_pose_travels_as_an_ai_asset_and_an_uploaded_one_does_not(self):
        import base64, hashlib
        sys.path.insert(0, str(SKILLS / "carousel-design" / "scripts"))
        try:
            import presenter_assets
        finally:
            sys.path.pop(0)
        webp = base64.b64decode("UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==")
        other = webp[:-1] + bytes([webp[-1] ^ 1])
        ids = ["p-" + hashlib.sha256(b).hexdigest()[:24] for b in (webp, other)]
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "brands" / "demo"
            folder = home / "assets" / "presenter" / "v1"
            folder.mkdir(parents=True)
            for ident, data in zip(ids, (webp, other)):
                (folder / (ident + ".webp")).write_bytes(data)
            library = {"version": 1, "poses": {"thinking": {"portraitAssetId": ids[0], "generated": True}, "talking": {"portraitAssetId": ids[1]}}}
            spec = {"style": {"presetId": "presence@1.0"}, "assets": []}
            brand = {"visual": {"presenter": library}}
            presenter_assets.materialize(spec, brand, str(home / "brand.json"))
        flags = {a["id"].split("_")[0]: a["aiGenerated"] for a in spec["assets"]}
        self.assertEqual(flags, {ids[0]: True, ids[1]: False})


class PersonStringsTests(unittest.TestCase):
    """Every word the picker shows exists in all five dialects, and no pose id or reason code can reach a creator raw."""
    DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")
    POSES = ("presenting", "pointing", "thinking", "arms-crossed", "talking")
    REASONS = ("repeat", "missing", "no-cutout", "long", "layout", "picture", "hand-none", "hand-side", "removed",
               "cover-side", "cover-remove", "cover-layout", "cover-picture")

    def strings(self):
        file = SKILLS / "carousel-design" / "runtime" / "ui-strings-studio.json"
        return json.loads(file.read_text(encoding="utf-8"))["strings"]

    def test_the_family_keys_the_picker_builds_exist_in_every_dialect(self):
        strings = self.strings()
        keys = (["person." + k for k in ("title", "hint", "pose", "side", "side.left", "side.right", "add", "remove", "auto", "done", "auto.done",
                                           "nolib", "make", "add.short", "remove.short", "auto.short", "framed", "checking", "removed.edit", "removed.leave",
                                           "confirm.text", "confirm.keep", "confirm.remove", "confirm.done")]
                + ["person.pose." + p for p in self.POSES] + ["person.why." + r for r in self.REASONS])
        for key in keys:
            self.assertIn(key, strings, key)
            for dialect in self.DIALECTS:
                self.assertTrue(strings[key].get(dialect, "").strip(), (key, dialect))

    def test_every_literal_person_key_in_the_sources_exists(self):
        import re
        strings = self.strings()
        for source in ("src/visual-ui/person.js", "src/visual-ui/person-model.js", "src/brandbook/editor.js"):
            text = (REPO / source).read_text(encoding="utf-8")
            for key in set(re.findall(r'"(person\.[a-z][a-z.\-]*[a-z])"', text)):
                self.assertIn(key, strings, (source, key))

    def test_the_model_only_names_reasons_that_have_words(self):
        import re
        text = (REPO / "src/visual-ui/person-model.js").read_text(encoding="utf-8")
        codes = set(re.findall(r'(?:reason|why|return) *(?:=|:)? *"([a-z]+(?:-[a-z]+)*)"', text)) | set(re.findall(r'"((?:cover|hand)-[a-z]+|no-cutout|repeat|missing|layout|picture|long)"', text))
        for code in codes & set(self.REASONS):
            self.assertIn("person.why." + code, self.strings())
        self.assertTrue({"cover-layout", "hand-none", "layout", "picture", "long", "no-cutout", "repeat", "missing"} <= codes)

    def test_no_arabic_word_has_a_raw_id_or_stray_latin_but_claude(self):
        import re
        for key, value in self.strings().items():
            if not key.startswith("person."):
                continue
            for dialect in self.DIALECTS[:4]:
                latin = set(re.findall(r"[A-Za-z]+", re.sub(r"\{[a-z]+\}", "", value[dialect])))
                self.assertLessEqual(latin, {"Claude"}, (key, dialect, latin))
