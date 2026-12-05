"""Exercise the product-ad handoff through the offline fast builder, editor and source gates."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "plugins" / "carousel-studio" / "skills" / "carousel-create" / "scripts"
BRAND = REPO / "tests" / "fixtures" / "brand.en.minimal.json"


class ProductAdHandoffTests(unittest.TestCase):
    def run_cli(self, script, *arguments):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / script), *map(str, arguments), "--format", "json"],
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True, encoding="utf-8", check=False,
        )
        # The production builder saves a provisional spec with open copy gates.
        self.assertIn(result.returncode, (0, 1, 2), result.stderr)
        self.assertNotIn("cs-error:", result.stderr)
        return json.loads(result.stdout)

    def test_ordered_product_copy_evidence_and_single_purchase_action(self):
        sections = [
            ("Power", "up to 8 h in Eco mode"),
            ("Controls", "tap control"),
            ("Power", "USB-C charging"),
            ("Price", "USD 45"),
        ]
        official = "https://maker.example.invalid/desk-lamp"
        purchase = "https://shop.example.invalid/order/lamp"
        action = "Order the lamp."
        with tempfile.TemporaryDirectory() as scratch:
            post = Path(scratch) / "post-20261025-0001"
            post.mkdir()
            script, spec = post / "script.md", post / "spec.json"
            script.write_text(
                "1. Cover\nWren lamp after dark\n"
                "2. Power\nup to 8 h in Eco mode\nUSB-C charging\n"
                "3. Controls\ntap control\n"
                "4. Desk use\nFor a reader who wants light beside a book.\n"
                "5. Price\nUSD 45\n"
                "6. Order the lamp.\n",
                encoding="utf-8",
            )
            build = ("--script", script, "--brand", BRAND, "--out", post,
                     "--team-mode", "fast", "--architecture", "offer", "--intent", "sell")
            self.run_cli("script_to_spec.py", *build)
            edit = ("--spec", spec, "--brand", BRAND)
            captions = ["Wren lamp", "Battery and charging", "Tap control",
                        "Desk reading", "Listed price", "Order the lamp"]
            fill = post / "fill.json"
            fill.write_text(json.dumps({
                "bridges": {"s02": "How is the light controlled?", "s03": "Where will it go?",
                            "s04": "What is the price?", "s05": "Ready to decide?"},
                "caption": {"firstLine": "A light beside your book.", "keywordLine": "Wren desk lamp.",
                            "body": "Purchase destination: " + purchase, "cta": action, "hashtags": ["#Reading"]},
                "perSlide": captions, "alt": captions,
            }), encoding="utf-8")
            self.run_cli("script_to_spec.py", *edit, "--fill", fill)
            # The editor deduplicates references by URL. Register this page's excerpts together.
            claims = "\n".join(quote for _, quote in sections)
            self.run_cli("spec_edit.py", *edit, "source", "add", "--url", official,
                         "--label", "Wren lamp / Power, Controls, Price", "--excerpt", claims,
                         "--verified", "--slide", "s02", "s03", "s05")
            self.run_cli("spec_edit.py", *edit, "cta", "--kind", "question",
                         "--title", "Ready to order?", "--text", action)
            # Use an existing labelled PNG as the local upload fixture. The offline route
            # preserves the bytes and genuine text without faking an AI no-text inspection.
            picture_bytes = (REPO / "tests/cover-baseline/baseline/creator/cover-photo.png").read_bytes()
            picture_ref = "data:image/png;base64," + base64.b64encode(picture_bytes).decode("ascii")
            design = post / "approved-design.json"
            design.write_text(json.dumps({
                "post": {"assets": [{"id": "lamp-photo", "kind": "image", "mime": "image/png",
                                     "ref": picture_ref, "aiGenerated": False}]},
                "slides": {"s03": {"media": {"slot": "photo", "assetId": "lamp-photo"}}},
            }), encoding="utf-8")
            self.run_cli("spec_edit.py", *edit, "apply", "--file", design)

            # Rebuilding from the same team script must replay the recorded evidence and CTA.
            self.run_cli("script_to_spec.py", *build)
            saved = json.loads(spec.read_text(encoding="utf-8"))
            self.assertEqual((saved["mode"], saved["architecture"], saved["intent"], saved["contentType"]),
                             ("fast", "offer", "sell", "soft-sell"))
            slides = saved["slides"]
            self.assertEqual([s.get("title") for s in slides[1:-1]], ["Power", "Controls", "Desk use", "Price"])
            sources = [src for src in saved["sources"] if src["ref"] == official]
            self.assertEqual(len(sources), 1)
            source = sources[0]
            self.assertTrue(source["verified"])
            self.assertEqual(source["excerpt"], claims)
            for index, section in ((1, 0), (1, 2), (2, 1), (4, 3)):
                rendered_words = " ".join(slides[index]["body"].split())
                self.assertIn(sections[section][1], rendered_words)
                self.assertIn(source["id"], slides[index]["sourceIds"])
            self.assertEqual([s["cta"] for s in slides if "cta" in s], [{"kind": "question", "text": action}])
            self.assertEqual(slides[-1]["title"], "Ready to order?")
            self.assertEqual(json.dumps(slides[-1]).count(action), 1)
            self.assertEqual(saved["captionPack"]["cta"], action)
            self.assertIn(purchase, saved["captionPack"]["body"])
            picture = next(a for a in saved["assets"] if a["id"] == slides[2]["media"]["assetId"])
            self.assertFalse(picture["aiGenerated"])
            self.assertEqual(picture["ref"], picture_ref)
            self.assertNotIn(picture["id"], saved.get("ext", {}).get("assetChecks", {}))
            # Trust part 1: a figure the team added is a claim until somebody decides it. The price comes from the maker's page (source it with its quote);
            # the section heading «Price» is the word, not a claim (set aside with a reason).
            listing = self.run_cli("spec_edit.py", *edit, "claim", "list")
            for item in listing["claims"]:
                if "45" in item["text"]:
                    self.run_cli("spec_edit.py", *edit, "claim", "source", item["id"], "--type", "official", "--url", official, "--title", "Wren lamp", "--quote", "USD 45")
                else:
                    self.run_cli("spec_edit.py", *edit, "claim", "dismiss", item["id"], "--reason", "name")
            gates = self.run_cli("lint_copy.py", "--spec", spec, "--brand", BRAND, "--gates", "C4,SRC1")
            self.assertEqual(gates["summary"]["exitCode"], 0, gates)


if __name__ == "__main__":
    unittest.main()
