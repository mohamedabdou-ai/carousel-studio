"""Tests for the personal look (CONTRACT 6.4a): the brief rules, the override vectors, the lint on a base preset, the save into the brand, the 1.2.0 load."""

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / "plugins" / "carousel-studio" / "skills"
DESIGN = SKILLS / "carousel-design" / "scripts"
LINT = DESIGN / "preset_lint.py"
BRAND_IO = SKILLS / "brand-setup" / "scripts" / "brand_io.py"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "CS_NOW": "2026-12-01T10:00:00Z"}
VECTORS = json.loads((ROOT / "tests" / "preset-lint" / "look-vectors.json").read_text(encoding="utf-8"))

TRAIT_TEXT = {t: ("seen " + t, "chosen " + t) for t in ("palette", "type", "density", "rhythm", "corners", "stroke", "texture")}


def brief(**over):
    b = {"schemaVersion": 1, "name": "Night amber", "presetId": "heritage",
         "overrides": {"roles.accent": "#F7C873", "type.display.family": "alexandria", "type.display.wght": "800", "decor.texture": "grid"},
         "references": [{"source": "A"}, {"source": "A"}, {"source": "B"}],
         "traits": [{"id": t, "seen": s, "chosen": c, "paths": []} for t, (s, c) in TRAIT_TEXT.items()],
         "notTaken": {"devices": []}}
    claim = {"palette": ["roles.accent"], "type": ["type.display.family", "type.display.wght"], "texture": ["decor.texture"]}
    for t in b["traits"]:
        t["paths"] = claim.get(t["id"], [])
    b.update(over)
    return b


def run(script, *args):
    p = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, encoding="utf-8", env=ENV)
    return p.returncode, p.stdout, p.stderr


def import_looks():
    code = "import sys,json;sys.path.insert(0,%r);from _cs import looks;" % str(DESIGN)
    return code


def py(expr):
    p = subprocess.run([sys.executable, "-c", import_looks() + "print(json.dumps(" + expr + ",ensure_ascii=False))"], capture_output=True, text=True, encoding="utf-8", env=ENV)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


class Vectors(unittest.TestCase):
    def test_every_vector_matches_the_resolver_form(self):
        got = py("[looks.normalize_value(p, v) for p, v, _ in json.load(open(%r, encoding='utf-8'))]" % str(ROOT / "tests" / "preset-lint" / "look-vectors.json"))
        self.assertEqual(got, [e for _, _, e in VECTORS])

    def test_check_overrides_refuses_outside_the_closed_set(self):
        clean, problems = py("looks.check_overrides({'roles.accent2':'#112233','chrome.counter.format':'{i}','decor.motif':'x','roles.ink':'#111111'})") if False else (None, None)
        res = py("[looks.check_overrides({'roles.accent2':'#112233','chrome.counter.format':'{i}','decor.motif':'x','background.kind':'photo','roles.ink':'#111111'})[0], [p['code'] for p in looks.check_overrides({'roles.accent2':'#112233','chrome.counter.format':'{i}','decor.motif':'x','background.kind':'photo','roles.ink':'#111111'})[1]]]")
        self.assertEqual(res[0], {"roles.ink": "#111111"})
        self.assertEqual(res[1], ["path-unknown"] * 4)

    def test_a_non_string_value_is_refused(self):
        res = py("[p['code'] for p in looks.check_overrides({'type.display.wght': 800, 'type.scale.hero': [120,150]})[1]]")
        self.assertEqual(res, ["value-not-string"] * 2)

    def test_presence_role_outside_bindings_is_refused(self):
        res = py("[p['code'] for p in looks.check_overrides({'roles.bg':'#000000','roles.accent':'#112233'}, ['accent'])[1]]")
        self.assertEqual(res, ["path-unbound"])


class Brief(unittest.TestCase):
    def codes(self, b):
        look, problems = py("[(lambda r: [r[0], [p['code'] for p in r[1]]])(looks.validate_brief(%s))][0]" % json.dumps(b, ensure_ascii=False)) if False else (None, None)
        r = py("(lambda r: [r[0], [p['code'] for p in r[1]]])(looks.validate_brief(json.loads(%r)))" % json.dumps(b, ensure_ascii=False))
        return r

    def test_a_good_brief_gives_the_saved_shape(self):
        look, codes = self.codes(brief())
        self.assertEqual(codes, [])
        self.assertEqual(set(look), {"name", "presetId", "overrides"})
        self.assertTrue(all(isinstance(v, str) for v in look["overrides"].values()))

    def test_declines_with_fewer_than_three_references(self):
        look, codes = self.codes(brief(references=[{"source": "A"}, {"source": "B"}]))
        self.assertIsNone(look)
        self.assertIn("refs-few", codes)

    def test_declines_with_one_source(self):
        look, codes = self.codes(brief(references=[{"source": "A"}] * 4))
        self.assertIsNone(look)
        self.assertIn("refs-one-source", codes)
        self.assertNotIn("refs-few", codes)

    def test_no_pointer_to_a_picture_or_account(self):
        for key in ("image", "path", "url", "data", "file"):
            b = brief()
            b["references"][0][key] = "x"
            self.assertIn("key-unknown", self.codes(b)[1], key)
        b = brief()
        b["traits"][0]["seen"] = "see https://example.com/p/1"
        self.assertIn("text-pointer", self.codes(b)[1])
        b = brief()
        b["traits"][0]["seen"] = "like @somecreator does"
        self.assertIn("text-pointer", self.codes(b)[1])
        b = brief()
        b["traits"][0]["seen"] = "C:\\Users\\x\\a.png"
        self.assertIn("text-pointer", self.codes(b)[1])
        b = brief()
        b["references"][0]["source"] = "someone_handle"
        self.assertIn("source-label", self.codes(b)[1])

    def test_unknown_top_level_key_is_refused(self):
        self.assertIn("key-unknown", self.codes(brief(screenshots=["a"]))[1])

    def test_every_override_is_explained_and_every_trait_listed(self):
        b = brief()
        b["traits"][0]["paths"] = []
        self.assertIn("override-unexplained", self.codes(b)[1])
        b = brief()
        b["traits"] = b["traits"][:-1]
        self.assertIn("trait-absent", self.codes(b)[1])
        b = brief()
        b["traits"][4]["paths"] = ["roles.bg"]
        self.assertIn("trait-path", self.codes(b)[1])

    def test_a_device_marked_excluded_cannot_be_taken(self):
        b = brief(overrides={"decor.highlight": "underline", "roles.accent": "#F7C873"})
        b["traits"][5]["paths"] = ["decor.highlight"]
        b["traits"][0]["paths"] = ["roles.accent"]
        b["traits"][1]["paths"] = []
        b["traits"][6]["paths"] = []
        b["notTaken"] = {"devices": [{"what": "double underline", "avoid": {"decor.highlight": "underline"}}]}
        self.assertIn("device-taken", self.codes(b)[1])

    def test_name_of_a_shipped_look_is_refused_and_presence_is_not_a_base(self):
        self.assertIn("name-shipped", self.codes(brief(name="Swiss"))[1])
        self.assertIn("base-unknown", self.codes(brief(presetId="presence"))[1])

    def test_every_problem_has_a_sentence_in_every_dialect(self):
        res = py("{c: [bool(looks.SAY[c].get(d)) for d in looks.DIALECTS] for c in looks.SAY}")
        for code, flags in res.items():
            self.assertTrue(all(flags), code)
        used = py("sorted({p['code'] for p in []})")
        src = (DESIGN / "_cs" / "looks.py").read_text(encoding="utf-8") + (DESIGN / "preset_lint.py").read_text(encoding="utf-8")
        import re
        for code in set(re.findall(r'Problem\("([a-z-]+)"', src)):
            self.assertIn(code, res, code)
        sample = py("looks.say({'code':'refs-few','where':'references','params':{'have':2,'need':3}}, 'gulf')")
        self.assertIn("3", sample)


class LintAndSave(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.ws = self.dir / "ws"
        code, out, err = run(BRAND_IO, "new", "--dir", str(self.ws), "--slug", "trial", "--name", "Trial Studio", "--dialect", "eg", "--handle", "@trialstudio")
        self.assertEqual(code, 0, err)

    def lint(self, b, *extra):
        f = self.dir / "brief.json"
        f.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        v = self.dir / "verdict.json"
        code, out, err = run(LINT, "--look", str(f), "--verdict", str(v), "--format", "json", *extra)
        return code, json.loads(out), f, v

    def save(self, f, v, approved):
        return run(BRAND_IO, "look-save", "--dir", str(self.ws), "--slug", "trial", "--file", str(f), "--verdict", str(v), "--approved", approved)

    def brand(self):
        return json.loads((self.ws / "brands" / "trial" / "brand.json").read_text(encoding="utf-8"))

    def test_a_clean_look_lints_and_saves_in_the_adapter_shape(self):
        code, verdict, f, v = self.lint(brief())
        self.assertEqual((code, verdict["ok"]), (0, True), verdict["findings"])
        code, out, err = self.save(f, v, verdict["lookHash"])
        self.assertEqual(code, 0, err)
        look = self.brand()["ext"]["savedLook"]
        self.assertEqual(set(look), {"name", "presetId", "overrides"})
        self.assertEqual(look["presetId"], "heritage")
        self.assertTrue(all(isinstance(x, str) for x in look["overrides"].values()))
        code, out, err = run(BRAND_IO, "validate", "--dir", str(self.ws), "--slug", "trial")
        self.assertEqual(code, 0, err)

    def test_nothing_is_saved_without_the_approved_hash(self):
        code, verdict, f, v = self.lint(brief())
        code, out, err = self.save(f, v, "0000000000000000")
        self.assertNotEqual(code, 0)
        self.assertNotIn("ext", self.brand())

    def test_a_brief_changed_after_the_lint_is_refused(self):
        code, verdict, f, v = self.lint(brief())
        b = brief()
        b["overrides"]["roles.accent"] = "#FFD23F"
        f.write_text(json.dumps(b), encoding="utf-8")
        code, out, err = self.save(f, v, verdict["lookHash"])
        self.assertNotEqual(code, 0)
        self.assertNotIn("ext", self.brand())

    def test_a_failing_contrast_blocks_the_look_and_suggests_a_near_accent(self):
        b = brief(overrides={"roles.bg": "#808080", "roles.ink": "#8A8A8A", "roles.accent": "#F7C873"})
        b["traits"][0]["paths"] = ["roles.bg", "roles.ink", "roles.accent"]
        b["traits"][1]["paths"] = []
        b["traits"][6]["paths"] = []
        code, verdict, f, v = self.lint(b)
        self.assertEqual(code, 2)
        self.assertFalse(verdict["ok"])
        self.assertTrue(any(x["code"] == "contrast" for x in verdict["findings"]))
        self.assertIsNone(verdict["lookHash"])
        code, out, err = self.save(f, v, "x")
        self.assertNotEqual(code, 0)

    def test_a_warn_is_a_failure_too(self):
        code, verdict, f, v = self.lint(brief(overrides={"roles.inkMuted": "#7A8A92", "roles.accent": "#F7C873"}, traits=[
            {"id": t, "seen": "s", "chosen": "c", "paths": (["roles.inkMuted", "roles.accent"] if t == "palette" else [])} for t in TRAIT_TEXT]))
        self.assertFalse(verdict["ok"])

    def test_the_overrides_lint_against_the_base_with_the_brand_palette_and_locks(self):
        b = brief()
        brand = {"visual": {"locks": ["roles.accent"]}}
        bf = self.dir / "brand.json"
        bf.write_text(json.dumps(brand), encoding="utf-8")
        code, verdict, f, v = self.lint(b, "--brand", str(bf))
        self.assertFalse(verdict["ok"])
        self.assertIn("path-locked", [p["code"] for p in verdict["problems"]])

    def test_hero_over_the_cap_and_tight_line_height_are_refused(self):
        b = brief(overrides={"type.scale.hero": "120,200", "type.display.lh": "1.1"}, traits=[
            {"id": t, "seen": "s", "chosen": "c", "paths": (["type.scale.hero"] if t == "rhythm" else ["type.display.lh"] if t == "type" else [])} for t in TRAIT_TEXT])
        code, verdict, f, v = self.lint(b)
        codes = [p["code"] for p in verdict["problems"]]
        self.assertIn("hero-too-big", codes)
        self.assertIn("lh-too-tight", codes)

    def test_save_keeps_an_older_palette_and_set_cannot_write_a_personal_look(self):
        run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext.savedLook", "--json", '{"palette":{"accent":"#123456"},"note":"older"}')
        code, verdict, f, v = self.lint(brief())
        self.assertEqual(self.save(f, v, verdict["lookHash"])[0], 0)
        look = self.brand()["ext"]["savedLook"]
        self.assertEqual(look["palette"], {"accent": "#123456"})
        self.assertEqual(look["note"], "older")
        code, out, err = run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext.savedLook.overrides", "--json", "{}")
        self.assertEqual(code, 64)
        code, out, err = run(BRAND_IO, "look-clear", "--dir", str(self.ws), "--slug", "trial")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.brand()["ext"]["savedLook"], {"palette": {"accent": "#123456"}, "note": "older"})

    def test_the_old_palette_only_shape_is_never_a_personal_look(self):
        run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext.savedLook", "--json", '{"palette":{"accent":"#123456"}}')
        code, out, err = run(BRAND_IO, "look-show", "--dir", str(self.ws), "--slug", "trial", "--format", "json")
        self.assertIsNone(json.loads(out)["look"])

    def test_no_reference_image_reaches_the_brand_or_the_disk(self):
        code, verdict, f, v = self.lint(brief())
        self.save(f, v, verdict["lookHash"])
        before = {p.name for p in self.dir.rglob("*") if p.is_file()}
        blob = json.dumps(self.brand())
        for needle in ("data:image", "base64", ".png", ".jpg", "http"):
            self.assertNotIn(needle, blob)
        self.assertFalse([n for n in before if n.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))])
        for script in (LINT, BRAND_IO):
            src = script.read_text(encoding="utf-8")
            self.assertNotIn("urllib", src)
            self.assertNotIn("socket", src)

    def test_a_brand_with_a_personal_look_still_loads_in_1_2_0(self):
        """The real check: the 1.2.0 plugin (git archive of the tag) creates the brand, this build saves the look, 1.2.0 validates, reads and rewrites it."""
        git = shutil.which("git")
        if not git or subprocess.run([git, "-C", str(ROOT), "rev-parse", "--verify", "-q", "v1.2.0"], capture_output=True).returncode != 0:
            self.skipTest("git or the v1.2.0 tag is not available")
        old = self.dir / "old"
        old.mkdir()
        tar = self.dir / "old.tar"
        subprocess.run([git, "-C", str(ROOT), "archive", "-o", str(tar), "v1.2.0", "plugins/carousel-studio/skills/brand-setup"], check=True)
        shutil.unpack_archive(str(tar), str(old))
        old_io = old / "plugins" / "carousel-studio" / "skills" / "brand-setup" / "scripts" / "brand_io.py"
        ws = self.dir / "ws120"
        code, out, err = run(old_io, "new", "--dir", str(ws), "--slug", "trial", "--name", "Trial Studio", "--dialect", "eg", "--handle", "@trialstudio")
        self.assertEqual(code, 0, err)
        code, verdict, f, v = self.lint(brief())
        code, out, err = run(BRAND_IO, "look-save", "--dir", str(ws), "--slug", "trial", "--file", str(f), "--verdict", str(v), "--approved", verdict["lookHash"])
        self.assertEqual(code, 0, err)
        before = json.loads((ws / "brands" / "trial" / "brand.json").read_text(encoding="utf-8"))
        self.assertEqual(before["ext"]["savedLook"]["presetId"], "heritage")
        code, out, err = run(old_io, "validate", "--dir", str(ws), "--slug", "trial")
        self.assertEqual(code, 0, out + err)
        code, out, err = run(old_io, "set", "--dir", str(ws), "--slug", "trial", "--path", "handle", "--value", "@trialstudio2")
        self.assertEqual(code, 0, err)
        after = json.loads((ws / "brands" / "trial" / "brand.json").read_text(encoding="utf-8"))
        self.assertEqual(after["ext"]["savedLook"], before["ext"]["savedLook"])
        self.assertEqual({k for k in after if k not in ("updatedAt", "handle")}, {k for k in before if k not in ("updatedAt", "handle")})


class SheetStrings(unittest.TestCase):
    def test_every_sentence_the_sheet_uses_exists_in_every_dialect(self):
        import re
        strings = json.loads((SKILLS / "carousel-design" / "data" / "look-sheet-strings.json").read_text(encoding="utf-8"))
        dialects = ("eg", "gulf", "levant", "msa-white", "en")
        src = (DESIGN / "look_sheet.mjs").read_text(encoding="utf-8")
        used = set(re.findall(r'S\("([A-Za-z]+)"', src))
        self.assertTrue(used)
        for key in used:
            self.assertIn(key, strings["sentences"], key)
        def walk(node, where):
            if isinstance(node, dict) and set(node) >= {"eg", "en"}:
                for d in dialects:
                    self.assertTrue(node.get(d), where + "." + d)
            elif isinstance(node, dict):
                for k, v in node.items():
                    walk(v, where + "." + k)
        walk(strings["sentences"], "sentences")
        for trait in ("palette", "type", "density", "rhythm", "corners", "stroke", "texture"):
            self.assertIn(trait, strings["labels"]["traits"])
        for path in py("list(looks.ALLOWED_PATHS)"):
            self.assertIn(path, strings["labels"]["paths"], path)
        for path, values in py("looks.ENUMS").items():
            for value in values:
                self.assertIn(value, strings["labels"]["values"][path], path + "=" + value)

    def test_the_allowed_bases_and_bindings_match_the_shipped_presets(self):
        bases = py("list(looks.BASES)")
        for base in bases:
            preset = json.loads((SKILLS / "carousel-design" / "styles" / base / "preset.json").read_text(encoding="utf-8"))
            self.assertEqual(set(preset["brandBindings"]), set(py("list(looks.BOUND_ROLES)")) | {"fonts"}, base)


if __name__ == "__main__":
    unittest.main()
