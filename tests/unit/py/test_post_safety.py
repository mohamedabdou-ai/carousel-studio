"""Item 9 of the lighter-team task: one lock for every writer of a post, no path that leaves its folder, CI steps with real names.

Every fixture is invented text. Nothing here comes from a creator's posts.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "plugins" / "carousel-studio" / "skills"
CREATE = SKILLS / "carousel-create" / "scripts"
DESIGN = SKILLS / "carousel-design" / "scripts"
BRAND = SKILLS / "brand-setup" / "scripts"
NODE = shutil.which("node") or "node"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "CS_CHROME": os.environ.get("CS_CHROME", "")}


def run(*argv, input_text=None):
    return subprocess.run([str(a) for a in argv], capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120, input=input_text)


class PostLockTests(unittest.TestCase):
    """Every tool that writes a post takes `<spec>.lock` beside the spec; a busy post is a conflict (75) and nothing changes."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.post = Path(self.tmp.name) / "post-20261202-0001"
        self.post.mkdir()
        self.spec = self.post / "spec.json"
        shutil.copyfile(REPO / "tests/fixtures/spec.en.8slides.json", self.spec)
        self.lock = self.post / "spec.json.lock"
        self.before = self.spec.read_bytes()

    def busy(self):
        self.lock.write_text("4242", encoding="utf-8")

    def assert_refused(self, result, who):
        self.assertEqual(result.returncode, 75, "%s: %s%s" % (who, result.stdout, result.stderr))
        self.assertEqual(self.spec.read_bytes(), self.before, who + " wrote through a busy lock")
        self.assertEqual(self.lock.read_text(encoding="utf-8"), "4242", who + " touched a lock that is not its own")

    def test_the_python_writers_refuse_a_busy_post(self):
        self.busy()
        self.assert_refused(run(sys.executable, CREATE / "spec_edit.py", "--spec", self.spec, "style", "poster"), "spec_edit.py")
        self.assert_refused(run(sys.executable, CREATE / "spec_edit.py", "--spec", self.spec, "note", "words"), "spec_edit.py note")
        self.assert_refused(run(sys.executable, CREATE / "team_budget.py", "--post", self.post, "--lane", "ready", "round", "design"), "team_budget.py")
        patch = self.post / "patch.json"
        spec = json.loads(self.before.decode("utf-8"))
        patch.write_text(json.dumps({"carouselStudioPatch": 1, "specId": spec["id"], "baseRev": spec["rev"],
                                     "patch": [{"op": "add", "path": "/ext", "value": {"note": "x"}}]}), encoding="utf-8")
        self.assert_refused(run(sys.executable, DESIGN / "extract_spec.py", "--apply-patch", patch, "--spec", self.spec, "-o", self.spec), "extract_spec.py")

    def test_the_node_writers_refuse_a_busy_post(self):
        self.busy()
        planned = run(NODE, DESIGN / "plan.mjs", "--spec", self.spec, "--save-plan", "--format", "json")
        self.assert_refused(planned, "plan.mjs --save-plan")
        free = self.post / "free"
        free.mkdir()
        (free / "s02.html").write_text('<div class="f-root"><p data-field="body"></p></div>', encoding="utf-8")
        (free / "s02.css").write_text(".f-root{gap:40px}\n", encoding="utf-8")
        self.assert_refused(run(NODE, DESIGN / "merge-free.mjs", "--spec", self.spec, "--free-dir", free, "--slides", "s02"), "merge-free.mjs")

    def test_the_lock_is_released_after_a_write_and_after_a_refused_one(self):
        res = run(sys.executable, CREATE / "spec_edit.py", "--spec", self.spec, "style", "poster")
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(self.lock.exists())
        res = run(sys.executable, CREATE / "spec_edit.py", "--spec", self.spec, "style", "not-a-preset")
        self.assertEqual(res.returncode, 64)
        self.assertFalse(self.lock.exists())
        res = run(NODE, DESIGN / "plan.mjs", "--spec", self.spec, "--save-plan", "--format", "json")
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(self.lock.exists())

    def test_import_hooks_writes_a_workspace_brand_under_the_brand_lock(self):
        workspace = Path(self.tmp.name) / "ws"
        brand_dir = workspace / "brands" / "demo-brand"
        brand_dir.mkdir(parents=True)
        brand_file = brand_dir / "brand.json"
        brand_file.write_bytes((REPO / "tests/fixtures/brand.en.minimal.json").read_bytes())
        bank = Path(self.tmp.name) / "bank.md"
        bank.write_text("## Desk bank\n| id | text |\n|---|---|\n| H901 | Is your [tray] full? |\n", encoding="utf-8")
        fam = Path(self.tmp.name) / "map.json"
        fam.write_text(json.dumps({"H901": "P6"}), encoding="utf-8")
        args = [sys.executable, BRAND / "import_hooks.py", "--in", bank, "--brand", brand_file, "--pack", "desk", "--family-map", fam, "--format", "json"]
        # Hold the brand's lock from another process, the way a second session would.
        holder = subprocess.Popen([sys.executable, "-c",
                                   "import sys, time; sys.path.insert(0, sys.argv[1]); import brand_io, pathlib;"
                                   "cm = brand_io.brand_lock(pathlib.Path(sys.argv[2])); cm.__enter__(); print('held', flush=True); time.sleep(20)",
                                   str(BRAND), str(brand_file)], stdout=subprocess.PIPE, text=True, env=ENV)
        try:
            self.assertEqual(holder.stdout.readline().strip(), "held")
            before = brand_file.read_bytes()
            busy = run(*args)
            self.assertEqual(busy.returncode, 75, busy.stdout + busy.stderr)
            self.assertEqual(brand_file.read_bytes(), before, "the brand was written while another session held its lock")
        finally:
            holder.kill()
            holder.wait()
        free = run(*args)
        self.assertEqual(free.returncode, 0, free.stdout + free.stderr)
        self.assertIn("desk", json.loads(brand_file.read_text(encoding="utf-8"))["hooks"]["packs"])


class PathBoundaryTests(unittest.TestCase):
    """A name that comes from data (a spec, a manifest, a page's export list, a request) never reaches outside its folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def node(self, code):
        res = run(NODE, "--input-type=module", "-e", code)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        return json.loads(res.stdout)

    def test_inside_compares_path_parts_not_the_first_letters_of_a_name(self):
        base = self.root / "post"
        sibling = self.root / "post-evil"
        (base / "kit").mkdir(parents=True)
        sibling.mkdir()
        code = ('import {isInside} from %s; const b=%s, s=%s;'
                'console.log(JSON.stringify([isInside(b,b+"/kit/01.png"), isInside(b,b+"/new/deep/file.png"), isInside(b,s+"/x.png"), isInside(b,b+"/../post-evil/x"), isInside(b,b)]));'
                % (json.dumps((DESIGN / "chromium.mjs").as_uri()), json.dumps(str(base)), json.dumps(str(sibling))))
        self.assertEqual(self.node(code), [True, True, False, False, True])

    def test_a_link_that_points_out_of_the_folder_is_outside(self):
        base = self.root / "post"
        outside = self.root / "elsewhere"
        base.mkdir()
        outside.mkdir()
        link = base / "link"
        try:
            os.symlink(outside, link, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("this machine does not let tests create symbolic links")
        code = ('import {isInside} from %s; console.log(JSON.stringify([isInside(%s,%s), isInside(%s,%s)]));'
                % (json.dumps((DESIGN / "chromium.mjs").as_uri()), json.dumps(str(base)), json.dumps(str(link / "x.png")),
                   json.dumps(str(base)), json.dumps(str(base / "plain.png"))))
        self.assertEqual(self.node(code), [False, True])

    def test_a_name_from_a_page_must_be_a_plain_relative_file_inside_the_output_folder(self):
        out = self.root / "kit"
        out.mkdir()
        code = ('import {insideFile} from %s; const out=%s; const r={};'
                'for (const n of ["3x4/01-cover.png","caption.txt","../x.png","/etc/x","C:/x.png","a\\\\b.png","3x4//x.png","","3x4/../../x"]) {'
                ' try { insideFile(out, n); r[n]="ok"; } catch (e) { r[n]=e.code; } } console.log(JSON.stringify(r));'
                % (json.dumps((DESIGN / "chromium.mjs").as_uri()), json.dumps(str(out))))
        got = self.node(code)
        self.assertEqual(got["3x4/01-cover.png"], "ok")
        self.assertEqual(got["caption.txt"], "ok")
        for bad in ("../x.png", "/etc/x", "C:/x.png", "a\\b.png", "3x4//x.png", "", "3x4/../../x"):
            self.assertEqual(got[bad], "E_SCHEMA", repr(bad))

    def test_the_preview_server_refuses_a_sibling_folder_with_the_same_first_letters(self):
        base = self.root / "post"
        sibling = self.root / "post-secret"
        base.mkdir()
        sibling.mkdir()
        (base / "ok.txt").write_text("fine", encoding="utf-8")
        (sibling / "x.txt").write_text("private", encoding="utf-8")
        code = ('import {serveDirectory} from %s; const s = await serveDirectory(%s);'
                'const get = async (p) => (await fetch(s.url + p)).status;'
                'const r = [await get("/ok.txt"), await get("/..%%2Fpost-secret%%2Fx.txt"), await get("/%%E0%%A4%%A"), await get("/missing.txt")];'
                'await s.close(); console.log(JSON.stringify(r));'
                % (json.dumps((DESIGN / "cover_video.mjs").as_uri()), json.dumps(str(base))))
        self.assertEqual(self.node(code), [200, 403, 400, 404])

    def test_python_inside_is_the_same_rule(self):
        sys.path.insert(0, str(DESIGN))
        try:
            from _cs import paths
        finally:
            sys.path.remove(str(DESIGN))
        base = self.root / "post"
        (self.root / "post-evil").mkdir()
        base.mkdir()
        self.assertTrue(paths.inside(base, base / "kit" / "a.png"))
        self.assertFalse(paths.inside(base, self.root / "post-evil" / "a.png"))
        self.assertFalse(paths.inside(base, base / ".." / "post-evil" / "a.png"))


class NoRoleEndsInSilenceTests(unittest.TestCase):
    """A role that runs into its turn cap without a word is lost work: every agent carries the rule, the art director also its batches."""

    def test_every_generated_agent_says_what_to_do_near_its_turn_cap(self):
        agents = sorted((SKILLS.parent / "agents").glob("cs-*.md"))
        self.assertEqual(len(agents), 9)
        for agent in agents:
            text = agent.read_text(encoding="utf-8")
            self.assertIn("When about two thirds are used, start nothing new and return what you have", text, agent.name)
            self.assertIn("handoff card", text, agent.name)
        art = (SKILLS.parent / "agents" / "cs-art-director.md").read_text(encoding="utf-8")
        self.assertIn("art-handin.md", art)
        self.assertRegex(art, r"maxTurns: \d+")


class CiNamesTests(unittest.TestCase):
    """Every npm script, test file and test folder the CI calls exists; a step with a dead name cannot pass by running nothing."""

    def setUp(self):
        self.ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.package = json.loads((REPO / "package.json").read_text(encoding="utf-8"))

    def test_no_step_skips_a_missing_script_quietly(self):
        self.assertNotIn("--if-present", self.ci)

    def test_every_npm_script_the_ci_runs_is_in_package_json(self):
        called = set(re.findall(r"npm run (?:--[a-z-]+ )?([A-Za-z0-9:_-]+)", self.ci))
        called.discard("contact:sheets")           # the contact-sheet job checks for this script itself and skips without it
        self.assertTrue(called)
        for name in called:
            self.assertIn(name, self.package["scripts"], name)

    def test_every_test_file_and_folder_the_ci_names_exists(self):
        for match in re.findall(r"(?:node(?: --test)?|python(?: -m unittest)?) +\"?(tests/[A-Za-z0-9_./*-]+)", self.ci):
            if "*" in match:
                self.assertTrue(list(REPO.glob(match)), match)
            else:
                self.assertTrue((REPO / match).exists(), match)
        for module in re.findall(r"python -m unittest ([A-Za-z0-9_.]+)", self.ci):
            if module == "discover":
                continue
            self.assertTrue((REPO / (module.replace(".", "/") + ".py")).is_file(), module)

    def test_the_visual_language_suites_are_wired_by_their_real_names(self):
        for name in ("test:icons", "test:visual", "test:marks", "test:art", "test:rendered"):
            self.assertIn("npm run " + name, self.ci, name)
        for dead in ("test:vui", "test:qav", "test:auto", "test:calibration"):
            self.assertNotIn(dead, self.ci)
            self.assertNotIn(dead, self.package["scripts"])


if __name__ == "__main__":
    unittest.main()
