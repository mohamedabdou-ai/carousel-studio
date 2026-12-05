"""A prepared screenshot, its callouts and its layout survive a caption edit, a rebuild from the script, a fill and a restyle."""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
**سلايد ٢ — الخطوة الأولى**
افتح الإعدادات.
**سلايد ٣ — الخطوة الثانية**
اختار الساعة.
**سلايد ٤ — القفلة**
احفظ القائمة.
"""
PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="


def shot_asset():
    sys.path.insert(0, str(support.SKILLS / "carousel-design" / "scripts"))
    try:
        from _cs import approval
    finally:
        sys.path.pop(0)
    asset = _shot_asset()
    asset["shot"]["output"] = {"hash": approval.image_hash(asset)}
    return asset


def _shot_asset():
    return {"id": "shot-1", "kind": "image", "ref": PNG, "mime": "image/png", "width": 1, "height": 1, "aiGenerated": False, "mirror": "never",
            "shot": {"v": 1, "kind": "screenshot", "step": 1, "source": {"by": "creator"}, "original": {"file": "shots/original/shot-1.png", "sha256": "a" * 64, "width": 1000, "height": 600},
                     "textPx": 30, "steps": [{"op": "crop", "rect": {"x": 0, "y": 0, "w": 800, "h": 500}}],
                     "callouts": [{"id": "c1", "kind": "box", "at": {"x": 0.2, "y": 0.3, "w": 0.4, "h": 0.2}, "n": 1, "label": "دوس هنا"}], "layout": {"recipe": "step", "slide": "s02"}}}


FREE = {"html": '<div class="f-root"><h2 data-field="title"></h2><div class="f-shot" dir="ltr"><div class="f-band"><div class="f-leg"><div class="f-mk" data-role="small">1</div>'
                '<p class="f-chip" data-role="small" dir="rtl" data-edit="label-c1">دوس هنا</p></div></div><div class="f-area"><div class="f-pic" data-picture="shot-1" data-fit="contain"></div>'
                '<div class="f-bx f-c1"></div></div></div><p data-field="body"></p></div>',
        "css": ".f-bx{position:absolute}.f-c1{inset-inline-start:25%;inset-block-start:60%;inline-size:50%;block-size:40%}"}


class ShotsSurviveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.post = self.root / "post-20261205-0001"
        self.script = self.root / "script.md"
        self.script.write_text(PASTE, encoding="utf-8", newline="\n")
        self.spec = self.post / "spec.json"
        self.parse()
        self.fill = self.root / "fill.json"
        self.fill.write_text(json.dumps({
            "bridges": ["الخطوة الجاية", "كده خلصنا"],
            "caption": {"firstLine": "عنوان «موعد واضح»", "keywordLine": "تنظيم الإعدادات", "body": "شرح الإعدادات خطوة بخطوة.", "cta": "احفظ القائمة.", "hashtags": ["#تنظيم"]},
            "perSlide": ["موعد", "خطوة", "خطوة", "احفظ"], "alt": ["غلاف", "الإعدادات", "الساعة", "حفظ"]}, ensure_ascii=False), encoding="utf-8", newline="\n")
        self.parse("--spec", str(self.spec), "--fill", str(self.fill))

    def parse(self, *args):
        args = args or ("--script", str(self.script), "--out", str(self.post), "--no-split", "--architecture", "news")
        res = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=90)
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(res.stderr, res.stderr)

    def edit(self, *args):
        res = subprocess.run([sys.executable, str(EDITOR), "--spec", str(self.spec), *args], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=90)
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(res.stderr, res.stderr)

    def read(self):
        return json.loads(self.spec.read_text(encoding="utf-8"))

    def place(self, managed_plate=False):
        spec = self.read()
        spec["assets"] = [shot_asset()]
        spec["slides"][1]["free"] = copy.deepcopy(FREE)
        self.spec.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8", newline="\n")
        if managed_plate:
            plates = self.post / "plates"
            plates.mkdir(exist_ok=True)
            (plates / "plates.json").write_text(json.dumps({"version": 1, "plates": [{"slideId": "s03", "source": "o.png", "promptId": "p3", "tool": "t",
                                                                                       "textCheck": {"textChecked": True, "at": "2026-11-11T08:00:00Z"}}]}), encoding="utf-8")
        self.edit("caption", "--field", "body", "شرح أول")  # the next write records what the live post holds

    def assert_kept(self, label):
        spec = self.read()
        self.assertEqual(spec["assets"], [shot_asset()], label + ": the asset, its record and its callouts")
        self.assertEqual(spec["slides"][1]["free"], FREE, label + ": the layout with its callouts and label")
        self.assertEqual(spec["slides"][1]["free"]["html"].count('data-picture="shot-1"'), 1)

    def test_a_caption_edit_a_rebuild_a_fill_and_a_restyle_keep_the_shot(self):
        for managed in (False, True):
            with self.subTest(manifest_beside=managed):
                self.place(managed)
                self.assert_kept("placed")
                self.edit("caption", "--field", "body", "نص جديد للشرح")
                self.assert_kept("caption edit")
                self.assertEqual(self.read()["captionPack"]["body"], "نص جديد للشرح")
                self.parse()
                self.assert_kept("rebuild from the script")
                self.parse("--spec", str(self.spec), "--fill", str(self.fill))
                self.assert_kept("rebuild with the fill")
                self.edit("style", "poster")
                self.assert_kept("restyle")
                self.assertTrue(self.read()["style"]["presetId"].startswith("poster"))

    def test_a_word_edit_clears_only_the_script_approval_and_a_moved_callout_only_the_design_one(self):
        self.place()
        sys.path.insert(0, str(support.SKILLS / "carousel-design" / "scripts"))
        try:
            from _cs import approval
        finally:
            sys.path.pop(0)
        spec = self.read()
        base = [approval.fingerprint(spec, k) for k in ("script", "design")]
        moved = copy.deepcopy(spec)
        moved["assets"][0]["shot"]["callouts"][0]["at"]["x"] = 0.25
        moved["slides"][1]["free"]["css"] = moved["slides"][1]["free"]["css"].replace("25%", "30%")
        edited = copy.deepcopy(spec)
        edited["slides"][1]["free"]["html"] = edited["slides"][1]["free"]["html"].replace("دوس هنا", "اضغط هنا")
        self.assertEqual([approval.fingerprint(moved, k) != b for k, b in zip(("script", "design"), base)], [False, True])
        self.assertEqual([approval.fingerprint(edited, k) != b for k, b in zip(("script", "design"), base)], [True, True])

    def test_a_design_cannot_be_approved_over_a_screenshot_whose_original_is_gone(self):
        self.place()
        brand = Path(__file__).resolve().parents[3] / "docs" / "examples" / "brand.example.json"
        res = subprocess.run([sys.executable, str(EDITOR), "--spec", str(self.spec), "--brand", str(brand), "approve", "design"], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=90)
        self.assertNotEqual(res.returncode, 0, res.stdout)
        self.assertIn("shots/original", res.stderr)
        self.assertNotIn("design", self.read().get("approvals", {}))


if __name__ == "__main__":
    unittest.main()
