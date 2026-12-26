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
        # The live writer is a sleeping process: its id is in the lock, so the lock is not stale while it runs.
        self.holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(lambda: (self.holder.kill(), self.holder.wait()))

    def busy(self):
        self.lock.write_text(str(self.holder.pid), encoding="utf-8")

    def assert_refused(self, result, who):
        self.assertEqual(result.returncode, 75, "%s: %s%s" % (who, result.stdout, result.stderr))
        self.assertEqual(self.spec.read_bytes(), self.before, who + " wrote through a busy lock")
        self.assertEqual(self.lock.read_text(encoding="utf-8"), str(self.holder.pid), who + " touched a lock that is not its own")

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

    def test_when_no_browser_starts_the_message_names_the_one_that_is_here(self):
        import shutil
        for name in ("chromium.mjs", "usage.mjs"):
            shutil.copy(DESIGN / name, self.root / name)
        fake = self.root / "node_modules" / "playwright-core"
        fake.mkdir(parents=True)
        (fake / "package.json").write_text('{"name": "playwright-core", "type": "module", "main": "index.js"}', encoding="utf-8")
        (fake / "index.js").write_text(
            "const say = { chrome: 'Timeout 30000ms exceeded.\\nCall log', msedge: \"Chromium distribution 'msedge' is not found at C:/x\" };\n"
            "export const chromium = { launch: async (o) => { throw new Error(say[o.channel] || \"Executable doesn't exist at C:/y\"); } };\n", encoding="utf-8")
        got = self.node("import {launchChromium} from %s; try { await launchChromium(); } catch (e) { console.log(JSON.stringify([e.code, e.message])); }"
                        % json.dumps((self.root / "chromium.mjs").as_uri()))
        self.assertEqual(got[0], "E_NO_CAPABILITY")
        self.assertIn("(Timeout 30000ms exceeded.)", got[1])

    def test_the_tools_of_the_creators_folder_are_found_from_the_skills_own(self):
        """Claude often steps into the skill's folder before a command: what was installed in the folder it left counts all the same. What lies beside a post
        or a brand the command names never does: it is run, and the post can come from somebody else."""
        skill, home = self.root / "skill", self.root / "home"
        post = home / "CarouselStudio" / "posts" / "raihan" / "post-1"
        skill.mkdir()
        post.mkdir(parents=True)
        for name in ("chromium.mjs", "usage.mjs"):
            shutil.copy(DESIGN / name, skill / name)

        def install(folder):
            fake = folder / "node_modules" / "playwright-core"
            fake.mkdir(parents=True)
            (fake / "package.json").write_text('{"name": "playwright-core", "type": "module", "main": "index.js"}', encoding="utf-8")
            (fake / "index.js").write_text("export const here = %s;\n" % json.dumps(folder.name), encoding="utf-8")

        code = "import {loadPlaywright} from %s; try { console.log(JSON.stringify((await loadPlaywright()).here)); } catch (e) { console.log(JSON.stringify(e.code)); }" % (
            json.dumps((skill / "chromium.mjs").as_uri()))
        env = {k: v for k, v in os.environ.items() if k not in ("CS_PLAYWRIGHT_PATH", "OLDPWD", "NODE_PATH")}
        env["npm_config_prefix"] = str(self.root / "no-global")
        found = lambda *words, **more: json.loads(subprocess.run(["node", "--input-type=module", "-e", code, "--", *map(str, words)], cwd=skill, env={**env, **more},
                                                                 capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual(found(OLDPWD=str(home)), "E_NO_CAPABILITY", "nothing is installed yet")
        for folder in (post, home / "CarouselStudio", home):
            install(folder)
        for words in (("--spec", post / "spec.json"), ("--out", post / "kit" / "new"), ("--spec", post / "spec.json", "--brand", home / "CarouselStudio" / "brands" / "raihan" / "brand.json")):
            self.assertEqual(found(*words), "E_NO_CAPABILITY", words)
        self.assertEqual(found("--spec", post / "spec.json", OLDPWD=str(home)), "home", "the folder a cd left")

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

    def test_no_step_is_non_blocking_and_every_unit_test_folder_is_run(self):
        self.assertNotIn("continue-on-error", self.ci)
        engine = self.package["scripts"]["test:engine"]
        for folder in sorted(p.name for p in (REPO / "tests" / "unit" / "js").iterdir() if p.is_dir()):
            wired = ("tests/unit/js/%s/" % folder) in (self.ci + " " + " ".join(self.package["scripts"].values()))
            self.assertTrue(wired, "tests/unit/js/%s is run by no CI step or npm script" % folder)

    def test_the_visual_language_suites_are_wired_by_their_real_names(self):
        for name in ("test:icons", "test:visual", "test:marks", "test:art", "test:rendered", "test:engine"):
            self.assertIn("npm run " + name, self.ci, name)
        for dead in ("test:vui", "test:qav", "test:auto", "test:calibration"):
            self.assertNotIn(dead, self.ci)
            self.assertNotIn(dead, self.package["scripts"])


if __name__ == "__main__":
    unittest.main()


class StaleLockTests(unittest.TestCase):
    """A killed process must not leave a post busy for good: its lock is taken over, and a live writer's lock never is."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.post = Path(self.tmp.name) / "post-20261203-0001"
        self.post.mkdir()
        self.spec = self.post / "spec.json"
        shutil.copyfile(REPO / "tests/fixtures/spec.en.8slides.json", self.spec)
        self.lock = self.post / "spec.json.lock"
        gone = subprocess.Popen([sys.executable, "-c", "pass"])
        gone.wait()
        self.dead_pid = gone.pid

    def edit(self, *args):
        return run(sys.executable, CREATE / "spec_edit.py", "--spec", self.spec, *args)

    def test_a_lock_whose_process_is_gone_is_taken_over_by_python_and_node(self):
        self.lock.write_text(str(self.dead_pid), encoding="utf-8")
        res = self.edit("show")
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(self.lock.exists())
        self.lock.write_text(str(self.dead_pid), encoding="utf-8")
        res = run(NODE, DESIGN / "plan.mjs", "--spec", self.spec, "--save-plan", "--format", "json")
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(self.lock.exists())

    def test_a_lock_older_than_half_an_hour_is_taken_over_even_with_a_live_id(self):
        self.lock.write_text(str(os.getpid()), encoding="utf-8")
        old = self.lock.stat().st_mtime - 3 * 3600
        os.utime(self.lock, (old, old))
        res = self.edit("show")
        self.assertIn(res.returncode, (0, 1, 2), res.stdout + res.stderr)
        self.assertFalse(self.lock.exists())

    def test_a_live_writers_lock_is_refused_with_a_message_in_both_languages(self):
        self.lock.write_text(str(os.getpid()), encoding="utf-8")
        res = self.edit("show")
        self.assertEqual(res.returncode, 75)
        self.assertIn("another writer holds", res.stderr)
        self.assertRegex(res.stderr, "[\u0600-\u06FF]")
        self.assertTrue(self.lock.exists())


class MoreLockRefusalTests(unittest.TestCase):
    """script_to_spec.py, publish_kit.py, render.mjs --save-plan and plates.mjs refuse a busy post and leave it as it was."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.post = Path(self.tmp.name) / "post-20261203-0002"
        self.post.mkdir()
        self.spec = self.post / "spec.json"
        shutil.copyfile(REPO / "tests/fixtures/spec.en.8slides.json", self.spec)
        self.before = self.spec.read_bytes()
        self.holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        self.addCleanup(lambda: (self.holder.kill(), self.holder.wait()))
        self.lock = self.post / "spec.json.lock"
        self.lock.write_text(str(self.holder.pid), encoding="utf-8")

    def refused(self, res, who):
        self.assertNotEqual(res.returncode, 0, who)
        self.assertIn("another writer holds", res.stdout + res.stderr, who)
        self.assertEqual(self.spec.read_bytes(), self.before, who)
        self.assertEqual(self.lock.read_text(encoding="utf-8"), str(self.holder.pid), who)

    def test_script_to_spec(self):
        script = self.post / "script.md"
        script.write_text("1 | Cover" + chr(10) + "A clear idea" + chr(10) + "2 | Second" + chr(10) + "Text." + chr(10) + "3 | End" + chr(10) + "Save this.", encoding="utf-8")
        self.refused(run(sys.executable, CREATE / "script_to_spec.py", "--script", script, "--brand", REPO / "tests/fixtures/brand.en.minimal.json", "--out", self.post), "script_to_spec.py")

    def test_publish_kit(self):
        alt = self.post / "alt.json"
        alt.write_text(json.dumps({"slides": ["a"] * 8, "whole": "x"}), encoding="utf-8")
        self.refused(run(sys.executable, DESIGN / "publish_kit.py", "alt", "--post", self.post, "--file", alt), "publish_kit.py")

    def test_render_save_plan(self):
        res = run(NODE, DESIGN / "render.mjs", "--spec", self.spec, "--out", self.post / "out", "--formats", "qa", "--video", "none", "--save-plan", "--format", "json")
        self.refused(res, "render.mjs --save-plan")

    def test_plates_writes_the_spec_through_the_planners_locked_save(self):
        source = (DESIGN / "plates.mjs").read_text(encoding="utf-8")
        self.assertIn("savePlanSpec(specFile, spec, input.raw)", source)
        plan = (DESIGN / "plan.mjs").read_text(encoding="utf-8")
        self.assertRegex(plan, r"export function savePlanSpec\([^)]*\) \{\s*return withPostLock")


class PathsOfEveryScriptTests(unittest.TestCase):
    """A path that climbs out with .., an absolute path elsewhere or a link that points out is refused (exit 64) by each script that takes one;
    a file the creator names on purpose to read (an import source, a patch) stays allowed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.post = self.root / "post-20261203-0003"
        self.post.mkdir()
        self.elsewhere = self.root / "elsewhere"
        self.elsewhere.mkdir()
        shutil.copyfile(REPO / "tests/fixtures/spec.en.8slides.json", self.post / "spec.json")
        self.brand_file = self.root / "brands" / "demo-brand" / "brand.json"
        self.brand_file.parent.mkdir(parents=True)
        shutil.copyfile(REPO / "tests/fixtures/brand.en.minimal.json", self.brand_file)

    def link(self, name, target):
        path = self.post / name
        try:
            os.symlink(target, path)
        except (OSError, NotImplementedError):
            self.skipTest("this machine does not let tests create symbolic links")
        return path

    def test_script_to_spec_out(self):
        script = self.post / "script.md"
        script.write_text("1 | Cover" + chr(10) + "Idea" + chr(10) + "2 | Two" + chr(10) + "Text." + chr(10) + "3 | End" + chr(10) + "Save this.", encoding="utf-8")
        brand = self.brand_file
        for out in (self.elsewhere / "post", self.post / ".." / "elsewhere" / "post"):
            res = run(sys.executable, CREATE / "script_to_spec.py", "--script", script, "--brand", brand, "--out", out)
            self.assertEqual(res.returncode, 64, (out, res.stdout, res.stderr))
        self.assertFalse((self.elsewhere / "post").exists())

    def test_extract_spec_out(self):
        spec = json.loads((self.post / "spec.json").read_text(encoding="utf-8"))
        patch = self.post / "patch.json"
        patch.write_text(json.dumps({"carouselStudioPatch": 1, "specId": spec["id"], "baseRev": spec["rev"], "patch": [{"op": "add", "path": "/ext", "value": {"n": 1}}]}), encoding="utf-8")
        for out in (self.elsewhere / "spec.json", self.post / ".." / "elsewhere" / "spec.json"):
            res = run(sys.executable, DESIGN / "extract_spec.py", "--apply-patch", patch, "--spec", self.post / "spec.json", "-o", out)
            self.assertEqual(res.returncode, 64, (out, res.stdout, res.stderr))
        self.assertFalse((self.elsewhere / "spec.json").exists())

    def test_import_hooks_out(self):
        bank = self.post / "bank.md"
        bank.write_text("## Desk bank" + chr(10) + "| id | text |" + chr(10) + "|---|---|" + chr(10) + "| H901 | Is your [tray] full? |" + chr(10), encoding="utf-8")
        for out in (self.elsewhere / "lib.json", self.post / ".." / "elsewhere" / "lib.json"):
            res = run(sys.executable, BRAND / "import_hooks.py", "--in", bank, "--brand", self.brand_file, "--out", out)
            self.assertEqual(res.returncode, 64, (out, res.stdout, res.stderr))
        self.assertFalse((self.elsewhere / "lib.json").exists())

    def test_plan_out(self):
        outside = Path(tempfile.mkdtemp())  # beside the workspace, not inside it
        self.addCleanup(shutil.rmtree, outside, True)
        script = SKILLS / "content-plan" / "scripts" / "plan.py"
        for out in (outside / "plan.json", self.brand_file.parent / ".." / ".." / ".." / outside.name / "plan.json"):
            res = run(sys.executable, script, "new", "--brand", self.brand_file, "--month", "2026-12", "--out", out)
            self.assertEqual(res.returncode, 64, (out, res.stdout, res.stderr))
        self.assertFalse((outside / "plan.json").exists())
        # anywhere inside the workspace the brand lives in is the creator's own place
        res = run(sys.executable, script, "new", "--brand", self.brand_file, "--month", "2026-12", "--out", self.root / "plan.json")
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        self.assertTrue((self.root / "plan.json").is_file())
        # so is the folder the command runs in: a relative --out from a project folder that is not the workspace
        project = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, project, True)
        res = subprocess.run([sys.executable, str(script), "new", "--brand", str(self.brand_file), "--month", "2026-12", "--out", "plan.json"],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120, cwd=project)
        self.assertEqual(res.returncode, 0, (res.stdout, res.stderr))
        self.assertTrue((project / "plan.json").is_file())
        # and from there a path that climbs out of the project folder is still refused
        res = subprocess.run([sys.executable, str(script), "new", "--brand", str(self.brand_file), "--month", "2026-12", "--out", str(Path("..") / outside.name / "plan.json")],
                             capture_output=True, text=True, encoding="utf-8", env=ENV, timeout=120, cwd=project)
        self.assertEqual(res.returncode, 64, (res.stdout, res.stderr))
        self.assertFalse((outside / "plan.json").exists())

    def test_brand_io_slug_cannot_climb_out_of_the_workspace(self):
        for slug in ("../evil", "a/b", "..", "x" * 80):
            res = run(sys.executable, BRAND / "brand_io.py", "new", "--dir", self.root / "ws", "--slug", slug, "--name", "x", "--dialect", "eg")
            self.assertNotEqual(res.returncode, 0, slug)
        self.assertFalse((self.root / "evil").exists())
        self.assertFalse((self.root / "ws" / "evil").exists())

    def test_a_spec_that_is_a_link_to_a_file_elsewhere_is_refused_by_the_writers(self):
        (self.elsewhere / "spec.json").write_bytes((self.post / "spec.json").read_bytes())
        (self.post / "spec.json").unlink()
        link = self.link("spec.json", self.elsewhere / "spec.json")
        before = (self.elsewhere / "spec.json").read_bytes()
        for argv in ((sys.executable, CREATE / "spec_edit.py", "--spec", link, "style", "poster"),
                     (sys.executable, CREATE / "spec_edit.py", "--spec", link, "note", "words"),
                     (sys.executable, CREATE / "team_budget.py", "--post", self.post, "--lane", "ready", "round", "design"),
                     (sys.executable, DESIGN / "publish_kit.py", "status", "--post", self.post)):
            res = run(*argv)
            self.assertEqual(res.returncode, 64 if "publish_kit" not in str(argv[1]) else res.returncode, (argv, res.stdout, res.stderr))
            self.assertNotEqual(res.returncode, 0, argv)
            self.assertEqual((self.elsewhere / "spec.json").read_bytes(), before, argv)

    def test_the_budget_record_that_is_a_link_elsewhere_is_refused(self):
        (self.elsewhere / "record.json").write_text("{}", encoding="utf-8")
        self.link("team-budget.json", self.elsewhere / "record.json")
        res = run(sys.executable, CREATE / "team_budget.py", "--post", self.post, "--lane", "ready", "round", "design")
        self.assertEqual(res.returncode, 64, res.stdout + res.stderr)
        self.assertEqual((self.elsewhere / "record.json").read_text(encoding="utf-8"), "{}")


class OutputEncodingBehaviourTests(unittest.TestCase):
    """Item 12 as behaviour: each script that prints Arabic runs under a legacy console encoding with every override removed."""
    CLEAN = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING", "PYTHONLEGACYWINDOWSSTDIO", "PYTHONUNBUFFERED")}

    def test_every_script_prints_arabic_without_help_from_the_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            post = Path(tmp) / "post-20261203-0004"
            post.mkdir()
            shutil.copyfile(REPO / "tests/fixtures/spec.en.8slides.json", post / "spec.json")
            ws = Path(tmp) / "ws"
            brand = BRAND / "brand_io.py"
            cases = [
                (BRAND / "brand_io.py", "new", "--dir", ws, "--slug", "demo-brand", "--name", "معمل المحتوى", "--dialect", "eg"),
                (BRAND / "brand_io.py", "questions", "--dir", ws, "--slug", "demo-brand"),
                (CREATE / "team_budget.py", "--post", post, "--lane", "ready", "report", "--dialect", "eg"),
                (CREATE / "spec_edit.py", "--spec", post / "spec.json", "note", "كلامي بالعربي"),
                (CREATE / "spec_edit.py", "--spec", post / "spec.json", "notes"),
                (CREATE / "board_check.py", "--stage", "ready", "--spec", post / "spec.json"),
                (CREATE / "board_check.py", "--stage", "ready", "--spec", post / "spec.json", "--format", "json"),
                (CREATE / "lint_copy.py", "--spec", post / "spec.json", "--format", "json"),
                (CREATE / "validate.py", "spec", post / "spec.json", "--checkpoint", "script", "--format", "json"),
                (DESIGN / "publish_kit.py", "route-question", "--dialect", "eg"),
            ]
            for case in cases:
                p = subprocess.run([sys.executable, *[str(a) for a in case]], capture_output=True, env=self.CLEAN, timeout=90)
                text = (p.stdout + p.stderr).decode("utf-8", errors="strict")     # strict: the bytes are UTF-8, not a legacy page
                self.assertNotIn("UnicodeEncodeError", text, case[0])
                self.assertNotIn("charmap", text, case[0])
            self.assertTrue(brand.exists())


class BudgetIsBindingTests(unittest.TestCase):
    """Item 1: a post made by the 2.0 team carries a stamp, and from checkpoint design its budget record cannot be missing."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.post = Path(self.tmp.name) / "post-20261203-0005"
        self.post.mkdir()
        spec = json.loads((REPO / "tests/fixtures/spec.en.8slides.json").read_text(encoding="utf-8"))
        spec["ext"] = dict(spec.get("ext") or {}, lighterTeam={"v": 1})
        (self.post / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")

    def validate(self, checkpoint):
        res = run(sys.executable, CREATE / "validate.py", "spec", self.post / "spec.json", "--checkpoint", checkpoint, "--format", "json")
        report = json.loads(res.stdout)
        return [s for s in report["structure"] if s["path"] == "/ext/lighterTeam"]

    def test_a_stamped_post_without_a_record_is_refused_at_design_and_export(self):
        self.assertEqual(self.validate("script"), [], "before design nothing is required")
        for checkpoint in ("design", "ready", "exported"):
            self.assertEqual(len(self.validate(checkpoint)), 1, checkpoint)

    def test_a_record_with_a_lane_satisfies_design_and_rounds_are_needed_to_export(self):
        run(sys.executable, CREATE / "team_budget.py", "--post", self.post, "--lane", "ready", "init")
        self.assertEqual(self.validate("design"), [])
        self.assertEqual(len(self.validate("exported")), 1, "no round was recorded")
        run(sys.executable, CREATE / "team_budget.py", "--post", self.post, "--lane", "ready", "round", "design")
        self.assertEqual(self.validate("exported"), [])

    def test_a_post_without_the_stamp_is_left_alone(self):
        spec = json.loads((self.post / "spec.json").read_text(encoding="utf-8"))
        spec["ext"].pop("lighterTeam")
        (self.post / "spec.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        for checkpoint in ("design", "exported"):
            self.assertEqual(self.validate(checkpoint), [], checkpoint)

    def test_brand_setup_asks_the_opening_questions_through_the_same_command(self):
        skill = (SKILLS / "brand-setup" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("brand_io.py questions", skill)
        self.assertIn("brand_io.py answer", skill)
