"""Piped Arabic survives on a machine whose default code page is not UTF-8 (Windows pipes and consoles).

Every other script test sets PYTHONUTF8 for its child process, which hides the bug this one guards against: stdin was decoded with the ANSI
code page, so piped Arabic turned into mojibake without any error. The child here runs with PYTHONUTF8, PYTHONIOENCODING and the
legacy-stdio switches removed, and the text is sent as UTF-8 bytes.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "plugins" / "carousel-studio" / "skills"
CLEAN_ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONUNBUFFERED")}
CAPTIONS = ["أنا بحب القهوة… وبحب الشاي", "وبعدين نكمل… هنا", "مرة تالتة… كمان"]


def run(script: Path, *args: str, data: str) -> tuple[int, str, str]:
    p = subprocess.run([sys.executable, str(script), *args], input=data.encode("utf-8"), capture_output=True, env=CLEAN_ENV, timeout=120)
    return p.returncode, p.stdout.decode("utf-8", errors="strict"), p.stderr.decode("utf-8", errors="replace")


class TestStdinEncoding(unittest.TestCase):
    def test_the_shared_helper_reads_stdin_as_utf_8(self) -> None:
        code = ("import sys; sys.path.insert(0, %r); from _cs import paths; paths.ensure_utf8_stdio(); sys.stdout.write(sys.stdin.read())"
                % str(SKILLS / "carousel-design" / "scripts"))
        p = subprocess.run([sys.executable, "-c", code], input="سلسلة: ١٢٣ وABC…".encode("utf-8"), capture_output=True, env=CLEAN_ENV, timeout=60)
        self.assertEqual(p.stdout.decode("utf-8"), "سلسلة: ١٢٣ وABC…")

    def test_fingerprint_stdin_keeps_the_openers_and_the_ellipsis_rate(self) -> None:
        script = SKILLS / "brand-setup" / "scripts" / "fingerprint.py"
        code, out, err = run(script, "--stdin", "--format", "json", data="\n---\n".join(CAPTIONS))
        self.assertEqual(code, 0, err)
        fp = json.loads(out)
        self.assertEqual(fp["openers"], ["أنا بحب القهوة", "وبعدين نكمل", "مرة تالتة"])
        self.assertEqual(fp["ellipsisRate"], 1.0, "an ellipsis read as mojibake would not be counted")

    def test_compress_reads_the_cover_from_stdin(self) -> None:
        script = SKILLS / "carousel-create" / "scripts" / "compress.py"
        code, out, err = run(script, "--file", "-", "--dialect", "eg", "--format", "json", data=CAPTIONS[0] + "\n")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["source"]["text"], CAPTIONS[0])


class TestEveryScriptSetsItsOwnOutputEncoding(unittest.TestCase):
    """Item 10: no caller needs PYTHONIOENCODING. The children here run with every encoding switch removed."""

    def test_every_python_script_reconfigures_the_streams_it_prints_to(self) -> None:
        for script in sorted(SKILLS.glob("*/scripts/*.py")):
            source = script.read_text(encoding="utf-8")
            helper = "ensure_utf8_stdio()" in source
            loop = "(sys.stdin, sys.stdout, sys.stderr)" in source and ".reconfigure(" in source
            self.assertTrue(helper or loop, "%s sets no output encoding of its own" % script.relative_to(SKILLS))

    def test_arabic_output_of_the_team_scripts_survives_a_legacy_code_page(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            post = Path(tmp) / "post-20261201-0001"
            post.mkdir()
            create = SKILLS / "carousel-create" / "scripts"
            for args in (("team_budget.py", "--post", str(post), "--lane", "ready", "report", "--dialect", "eg"),
                         ("spec_edit.py", "--spec", str(post / "spec.json"), "note", "كلامي بالعربي"),
                         ("spec_edit.py", "--spec", str(post / "spec.json"), "notes"),
                         ("board_check.py", "--stage", "ready", "--spec", str(post / "spec.json"))):
                p = subprocess.run([sys.executable, str(create / args[0]), *args[1:]], capture_output=True, env=CLEAN_ENV, timeout=60)
                out = (p.stdout + p.stderr).decode("utf-8", errors="strict")
                self.assertNotIn("UnicodeEncodeError", out, args[0])
                self.assertNotIn("charmap", out, args[0])
            notes = subprocess.run([sys.executable, str(create / "spec_edit.py"), "--spec", str(post / "spec.json"), "notes"],
                                   capture_output=True, env=CLEAN_ENV, timeout=60).stdout.decode("utf-8")
            self.assertIn("كلامي بالعربي", notes)
            brand = SKILLS / "brand-setup" / "scripts" / "brand_io.py"
            made = subprocess.run([sys.executable, str(brand), "new", "--dir", tmp, "--slug", "demo-brand", "--name", "معمل المحتوى", "--dialect", "eg"],
                                  capture_output=True, env=CLEAN_ENV, timeout=60)
            self.assertEqual(made.returncode, 0, made.stderr.decode("utf-8", errors="replace"))
            asked = subprocess.run([sys.executable, str(brand), "questions", "--dir", tmp, "--slug", "demo-brand"], capture_output=True, env=CLEAN_ENV, timeout=60)
            self.assertEqual(asked.returncode, 0, asked.stderr.decode("utf-8", errors="replace"))
            self.assertIn("look", asked.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
