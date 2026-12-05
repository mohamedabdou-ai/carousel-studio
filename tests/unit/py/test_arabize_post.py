"""Exercise an attributed translation and a free picture through the public ready-script commands."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / "plugins" / "carousel-studio" / "skills"
CREATE = SKILLS / "carousel-create" / "scripts"
BRAND = ROOT / "tests" / "fixtures" / "brand.eg.creator.json"
HANDOFF = SKILLS / "arabize-post" / "references" / "art-handoff.md"


class ArabizePostTests(unittest.TestCase):
    @staticmethod
    def record_check(spec, asset_id, check):
        """The picture's no-text check is a trust key of ext: spec_edit apply refuses it (Trust part 1). plates.mjs writes it in real use; here the spec file is edited directly, as that tool would."""
        doc = json.loads(spec.read_text(encoding="utf-8"))
        doc.setdefault("ext", {}).setdefault("assetChecks", {})[asset_id] = check
        spec.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")

    def run_tool(self, name, *arguments):
        result = subprocess.run(
            [sys.executable, "-B", str(CREATE / name), "--brand", str(BRAND), *map(str, arguments)],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        )
        # A work-in-progress spec reports its open copy gates on stdout. A refused write reports on stderr.
        self.assertIn(result.returncode, (0, 1, 2), result.stdout + result.stderr)
        self.assertFalse(result.stderr, result.stderr)

    def test_source_credit_closing_and_editable_picture_survive_rebuild(self):
        match = re.search(r"```html\n(.*?)\n```", HANDOFF.read_text(encoding="utf-8"), re.DOTALL)
        self.assertIsNotNone(match, "The art handoff needs a worked free picture and editable text.")
        html = match.group(1)
        handle = json.loads(BRAND.read_text(encoding="utf-8"))["handle"]
        credit = "المنشور الأصلي من فريق أطلس."
        cta = "احفظ البوست."
        excerpt = "Atlas 2.5 gives the team plan 12 GB."
        with tempfile.TemporaryDirectory() as work:
            post = Path(work) / "post-20261130-0001"
            post.mkdir()
            script, spec = post / "script.md", post / "spec.json"
            original = post / "slide-02.txt"
            original.write_text(excerpt, encoding="utf-8", newline="\n")
            script.write_text(
                "**سلايد ١ — الغلاف**\n**مساحة الفريق في Atlas 2.5**\n"
                "**سلايد ٢ — مساحة الفريق**\nخطة الفريق ليها 12 GB.\n"
                f"**سلايد ٣ — لمستك**\nإضافة من {handle}\n«لخّص الملف».\n{cta}\n",
                encoding="utf-8", newline="\n",
            )
            build = ("--script", script, "--out", post, "--architecture", "news", "--no-split")
            self.run_tool("script_to_spec.py", *build)
            self.run_tool("spec_edit.py", "--spec", spec, "source", "add", "--kind", "file",
                          "--ref", original.name, "--label", "إعلان فريق أطلس", "--excerpt", excerpt, "--slide", "s02")
            fill = post / "fill.json"
            fill.write_text(json.dumps({
                "bridges": {"s02": "وفين تستخدمها؟"},
                "caption": {"firstLine": "بتختار مساحة لفريقك؟", "keywordLine": "مساحة خطة الفريق",
                            "body": credit, "cta": cta, "hashtags": ["#أدوات"]},
                "perSlide": ["إصدار أطلس", "مساحة الفريق", "اقتراح عملي"],
                "alt": ["غلاف الإصدار", "رسم لمساحة التخزين", "نصيحة من صاحب الحساب"],
            }, ensure_ascii=False), encoding="utf-8", newline="\n")
            self.run_tool("script_to_spec.py", "--spec", spec, "--fill", fill)

            # Stand-ins for the separately registered official mark and a real staging result.
            png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            encoded = base64.b64decode(png)
            common = {"kind": "image", "ref": "data:image/png;base64," + png, "mime": "image/png",
                      "width": 1, "height": 1, "bytes": len(encoded), "aiGenerated": False}
            logo = {**common, "id": "official-mark"}
            logo_check = {"textChecked": True, "at": "2026-11-30T10:00:00Z"}
            approved = post / "approved-design.json"
            approved.write_text(json.dumps({
                "post": {"assets": [logo], "cover": {"logo": {"assetId": logo["id"], "ground": "light"}}},
            }), encoding="utf-8", newline="\n")
            self.run_tool("spec_edit.py", "--spec", spec, "apply", "--file", approved)
            self.record_check(spec, logo["id"], logo_check)
            staged = {**common, "id": "plate-s02", "tool": "local-crop", "promptId": "crop-s02"}
            asset = {**staged, "id": "source-s02-chart"}
            check = {"textChecked": True, "at": "2026-11-30T10:05:00Z",
                     "sha256": hashlib.sha256(encoded).hexdigest()}
            approved.write_text(json.dumps({
                "post": {"assets": [asset]},
                "slides": {"s02": {"free": {"html": html, "css": ".f-picture{height:360px}"}}},
            }), encoding="utf-8", newline="\n")
            self.run_tool("spec_edit.py", "--spec", spec, "apply", "--file", approved)
            self.record_check(spec, asset["id"], check)
            self.run_tool("script_to_spec.py", *build)
            saved = json.loads(spec.read_text(encoding="utf-8"))

        cover, detail, close = saved["slides"]
        self.assertIn("Atlas 2.5", " ".join(cover["headline"].split()))
        self.assertEqual(" ".join(detail["body"].split()), "خطة الفريق ليها 12 GB.")
        source = next(s for s in saved["sources"] if s["id"] in detail["sourceIds"])
        self.assertEqual((source["kind"], source["ref"], source["excerpt"]), ("file", original.name, excerpt))
        self.assertEqual(saved["captionPack"]["body"], credit)
        self.assertEqual(len(saved["captionPack"]["alt"]), 3)
        self.assertEqual(close["title"], "لمستك")
        self.assertIn(handle, close["body"])
        self.assertIn("«لخّص الملف»", close["body"])
        self.assertEqual(close["cta"]["text"], saved["captionPack"]["cta"])
        self.assertEqual(sum("cta" in slide for slide in saved["slides"]), 1)
        self.assertEqual(saved["assets"], [logo, asset])
        self.assertEqual(saved["cover"]["logo"], {"assetId": logo["id"], "ground": "light"})
        self.assertEqual(saved["ext"]["assetChecks"], {logo["id"]: logo_check, asset["id"]: check})
        self.assertIn('data-picture="source-s02-chart"', detail["free"]["html"])
        for field in ("title", "body", "bridge"):
            self.assertIn(f'data-field="{field}"', detail["free"]["html"])


if __name__ == "__main__":
    unittest.main()
