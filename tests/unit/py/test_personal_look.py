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
        t["sources"] = ["A", "B"]
        if t["id"] == "palette":
            t["roleSources"] = {"roles.accent": "A"}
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
        self.assertIn("base-presence", self.codes(brief(presetId="presence"))[1])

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


def record_for(brief_obj, brand_obj, **changes):
    """What look_sheet.mjs writes after the matrix of the base ran clean: built here without a browser (the e2e test runs the real one)."""
    code = ("preset=json.load(open(%r,encoding='utf-8'));b=json.loads(%r);br=json.loads(%r);look,_=looks.validate_brief(b);"
            "print(json.dumps({'schemaVersion':1,'kind':'look-render','briefHash':looks.brief_hash(b),'lookHash':looks.look_hash(look['presetId'],look['overrides']),'brandHash':looks.brand_hash(br),"
            "'presetId':look['presetId'],'presetVersion':preset['version'],'dialect':'eg','cells':[{'type':c.split(':')[0],'variant':c.split(':')[1],'block':0,'fix':0} for c in looks.matrix_cells(preset)],'dialectFlags':0,'sheetSlides':[]}))"
            % (str(SKILLS / "carousel-design" / "styles" / brief_obj["presetId"] / "preset.json"), json.dumps(brief_obj, ensure_ascii=False), json.dumps(brand_obj, ensure_ascii=False)))
    p = subprocess.run([sys.executable, "-c", import_looks() + code], capture_output=True, text=True, encoding="utf-8", env=ENV)
    assert p.returncode == 0, p.stderr
    rec = json.loads(p.stdout)
    rec.update(changes)
    return rec


class LintAndSave(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.ws = self.dir / "ws"
        code, out, err = run(BRAND_IO, "new", "--dir", str(self.ws), "--slug", "trial", "--name", "Trial Studio", "--dialect", "eg", "--handle", "@trialstudio")
        self.assertEqual(code, 0, err)
        self.brand_file = self.ws / "brands" / "trial" / "brand.json"

    def brand(self):
        return json.loads(self.brand_file.read_text(encoding="utf-8"))

    def lint(self, b, *extra):
        f = self.dir / "brief.json"
        f.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        code, out, err = run(LINT, "--look", str(f), "--brand", str(self.brand_file), "--dialect", "eg", "--format", "json", *extra)
        return code, json.loads(out), f

    def save(self, b, approved="auto", record="auto", extra=()):
        f = self.dir / "brief.json"
        f.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        r = self.dir / "record.json"
        if record == "auto":
            record = record_for(b, self.brand())
        if record is not None:
            r.write_text(json.dumps(record), encoding="utf-8")
        elif r.exists():
            r.unlink()
        if approved == "auto":
            approved = py("looks.brief_hash(json.loads(%r))" % json.dumps(b, ensure_ascii=False))
        return run(BRAND_IO, "look-save", "--dir", str(self.ws), "--slug", "trial", "--file", str(f), "--record", str(r), "--approved", approved, *extra)

    def test_a_clean_look_lints_and_saves_in_the_adapter_shape(self):
        code, verdict, f = self.lint(brief())
        self.assertEqual((code, verdict["ok"]), (0, True), verdict["findings"])
        code, out, err = self.save(brief())
        self.assertEqual(code, 0, err)
        look = self.brand()["ext"]["savedLook"]
        self.assertEqual(set(look), {"name", "presetId", "overrides"})
        self.assertEqual(look["presetId"], "heritage")
        self.assertTrue(all(isinstance(x, str) for x in look["overrides"].values()))
        self.assertEqual(run(BRAND_IO, "validate", "--dir", str(self.ws), "--slug", "trial")[0], 0)

    def test_there_is_no_verdict_to_forge(self):
        code, out, err = run(BRAND_IO, "look-save", "--dir", str(self.ws), "--slug", "trial", "--file", "x", "--verdict", "y", "--record", "z", "--approved", "h")
        self.assertEqual(code, 64)
        self.assertNotIn("savedLook", self.brand().get("ext", {}))

    def test_the_save_lints_the_brief_itself(self):
        b = brief(overrides={"roles.bg": "#808080", "roles.ink": "#8A8A8A", "roles.accent": "#F7C873"})
        b["traits"][0]["paths"] = ["roles.bg", "roles.ink", "roles.accent"]
        b["traits"][0]["roleSources"] = {"roles.bg": "A", "roles.ink": "B", "roles.accent": "A"}
        b["traits"][1]["paths"] = []
        b["traits"][6]["paths"] = []
        code, verdict, f = self.lint(b)
        self.assertEqual(code, 2)
        self.assertTrue(any(x["code"] == "contrast" for x in verdict["findings"]))
        self.assertNotEqual(self.save(b)[0], 0)
        self.assertNotIn("savedLook", self.brand().get("ext", {}))

    def test_a_warn_is_a_failure_too(self):
        b = brief(overrides={"roles.inkMuted": "#7A8A92", "roles.accent": "#F7C873"})
        for t in b["traits"]:
            t["paths"] = ["roles.inkMuted", "roles.accent"] if t["id"] == "palette" else []
        b["traits"][0]["roleSources"] = {"roles.inkMuted": "A", "roles.accent": "B"}
        self.assertFalse(self.lint(b)[1]["ok"])
        self.assertNotEqual(self.save(b)[0], 0)

    def test_the_brands_locks_and_fonts_are_part_of_the_save(self):
        self.assertEqual(run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "visual.locks", "--json", '["roles.accent"]')[0], 0)
        code, out, err = self.save(brief())
        self.assertNotEqual(code, 0)
        self.assertNotIn("savedLook", self.brand().get("ext", {}))
        run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "visual.locks", "--json", "[]")
        b = brief()
        b["overrides"]["type.display.family"] = "no-such-font"
        self.assertNotEqual(self.save(b)[0], 0)

    def test_nothing_is_saved_without_the_approval_of_the_whole_brief(self):
        b = brief()
        self.assertNotEqual(self.save(b, approved="0000000000000000")[0], 0)
        # the approved hash is the whole brief as shown: another name, trait text or limit is another brief
        shown = py("looks.brief_hash(json.loads(%r))" % json.dumps(b, ensure_ascii=False))
        for edit in (lambda x: x.update(name="Another name"), lambda x: x["traits"][0].update(chosen="something else"),
                     lambda x: x.update(limits=[{"trait": "stroke", "why": "added later"}]), lambda x: x["notTaken"]["devices"].append({"what": "a device"})):
            changed = copy.deepcopy(b)
            edit(changed)
            code, out, err = self.save(changed, approved=shown, record=record_for(changed, self.brand()))
            self.assertNotEqual(code, 0)
        self.assertNotIn("savedLook", self.brand().get("ext", {}))

    def test_the_render_record_must_exist_and_match_this_look_and_brand(self):
        b = brief()
        self.assertNotEqual(self.save(b, record=None)[0], 0)
        other = brief(name="Other")
        stale = record_for(other, self.brand())
        self.assertNotEqual(self.save(b, record=stale)[0], 0)
        rec = record_for(b, self.brand())
        rec["cells"] = rec["cells"][:-3]
        self.assertNotEqual(self.save(b, record=rec)[0], 0)
        rec = record_for(b, self.brand())
        rec["cells"][4]["block"] = 1
        self.assertNotEqual(self.save(b, record=rec)[0], 0)
        rec = record_for(b, self.brand())
        rec["cells"][2]["fix"] = 1
        self.assertNotEqual(self.save(b, record=rec)[0], 0)
        rec = record_for(b, self.brand(), dialectFlags=2)
        self.assertNotEqual(self.save(b, record=rec)[0], 0)
        rec = record_for(b, self.brand(), lookHash="0000000000000000")
        self.assertNotEqual(self.save(b, record=rec)[0], 0)
        # a run made for the brand as it was is stale once the brand's palette changes
        rec = record_for(b, self.brand())
        run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "visual.palette", "--json", '{"bg":"#102030","ink":"#F0F0F0","inkMuted":"#CCCCCC","accent":"#334455"}')
        code, out, err = self.save(b, record=rec)
        self.assertNotEqual(code, 0)
        self.assertNotIn("savedLook", self.brand().get("ext", {}))

    def test_no_route_writes_an_unchecked_look(self):
        personal = {"savedLook": {"name": "Sneaky", "presetId": "heritage", "overrides": {"roles.accent": "#F7C873"}}}
        self.assertEqual(run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext", "--json", json.dumps(personal))[0], 64)
        self.assertEqual(run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext.savedLook", "--json", json.dumps(personal["savedLook"]))[0], 64)
        brand = self.brand()
        brand["ext"] = copy.deepcopy(personal)
        brand["ext"]["savedLook"]["overrides"]["type.display.family"] = "missing-font"
        f = self.dir / "import.json"
        f.write_text(json.dumps(brand), encoding="utf-8")
        code, out, err = run(BRAND_IO, "import", "--dir", str(self.dir / "ws2"), "--file", str(f))
        self.assertNotEqual(code, 0, out)
        self.assertFalse((self.dir / "ws2" / "brands" / "trial" / "brand.json").exists())
        section = self.dir / "section.json"
        section.write_text(json.dumps({"visual": {"palette": {"accent": "#334455"}}, "ext": personal}), encoding="utf-8")
        run(BRAND_IO, "save-section", "--dir", str(self.ws), "--slug", "trial", "--section", "visual", "--file", str(section))
        self.assertNotIn("savedLook", self.brand().get("ext", {}))

    def test_new_import_lints_the_compact_look_without_the_original_references(self):
        look = {"name": "Amber", "presetId": "heritage", "overrides": {"roles.accent": "#F7C873"},
                "palette": {"accent": "#123456"}, "note": "older palette"}
        brand = self.brand()
        brand["ext"] = {"savedLook": look}
        src = self.dir / "exported.json"
        src.write_text(json.dumps(brand), encoding="utf-8")
        target = self.dir / "restored"
        code, out, err = run(BRAND_IO, "new", "--dir", str(target), "--slug", "other", "--name", "Other Studio", "--dialect", "en")
        self.assertEqual(code, 0, err)
        neighbor = target / "brands/other/brand.json"
        untouched = neighbor.read_bytes()
        code, out, err = run(BRAND_IO, "import", "--dir", str(target), "--file", str(src))
        self.assertEqual(code, 0, err)
        restored = json.loads((target / "brands/trial/brand.json").read_text(encoding="utf-8"))
        self.assertEqual(restored["ext"]["savedLook"], look)
        self.assertEqual(neighbor.read_bytes(), untouched)

    def test_personal_look_import_refusals_explain_the_folder_recovery(self):
        brand = self.brand()
        brand["locale"]["uiDialect"] = "en"
        src = self.dir / "exported.json"
        valid = {"name": "Amber", "presetId": "heritage", "overrides": {"roles.accent": "#F7C873"}}
        target = self.dir / "restored"
        for overrides, locks in [({"type.display.family": "missing-font"}, []),
                                 ({"roles.accent": "#F7C873"}, ["roles.accent"]),
                                 ({"roles.ink": "#133B31"}, []),
                                 ({"roles.accent": "#F7C873", "type.display.wght": 800}, [])]:
            with self.subTest(overrides=overrides, locks=locks):
                brand["ext"] = {"savedLook": {**valid, "overrides": overrides}}
                brand.setdefault("visual", {})["locks"] = locks
                src.write_text(json.dumps(brand), encoding="utf-8")
                code, out, err = run(BRAND_IO, "import", "--dir", str(target), "--file", str(src))
                self.assertNotEqual(code, 0, out)
                self.assertIn("copy", err.lower())
                self.assertIn("brands/trial", err.replace(chr(92), "/"))
                self.assertNotIn("empty workspace", err.lower())
                self.assertFalse((target / "brands/trial/brand.json").exists())
        brand["ext"] = {"savedLook": valid}
        src.write_text(json.dumps(brand), encoding="utf-8")
        before = self.brand_file.read_bytes()
        for options in [(), ("--overwrite",)]:
            with self.subTest(options=options):
                code, out, err = run(BRAND_IO, "import", "--dir", str(self.ws), "--file", str(src), *options)
                self.assertNotEqual(code, 0, out)
                self.assertIn("copy", err.lower())
                self.assertIn("brands/trial", err.replace(chr(92), "/"))
                self.assertEqual(self.brand_file.read_bytes(), before)

    def test_the_overrides_lint_against_the_base_with_the_brand_palette(self):
        self.assertEqual(run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "visual.palette", "--json", '{"bg":"#102030","ink":"#F0F0F0","inkMuted":"#CCCCCC","accent":"#334455"}')[0], 0)
        code, verdict, f = self.lint(brief())
        self.assertIn("brandHash", verdict)
        self.assertEqual(verdict["brandHash"], py("looks.brand_hash(json.load(open(%r,encoding='utf-8')))" % str(self.brand_file)))

    def test_hero_over_the_cap_and_tight_line_height_are_refused(self):
        b = brief(overrides={"type.scale.hero": "120,200", "type.display.lh": "1.1"})
        for t in b["traits"]:
            t["paths"] = ["type.scale.hero"] if t["id"] == "rhythm" else ["type.display.lh"] if t["id"] == "type" else []
        code, verdict, f = self.lint(b)
        codes = [p["code"] for p in verdict["problems"]]
        self.assertIn("hero-too-big", codes)
        self.assertIn("lh-too-tight", codes)

    def test_save_keeps_an_older_palette_and_clear_leaves_it(self):
        run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext.savedLook", "--json", '{"palette":{"accent":"#123456"},"note":"older"}')
        self.assertEqual(self.save(brief())[0], 0)
        look = self.brand()["ext"]["savedLook"]
        self.assertEqual(look["palette"], {"accent": "#123456"})
        self.assertEqual(look["note"], "older")
        code, out, err = run(BRAND_IO, "look-clear", "--dir", str(self.ws), "--slug", "trial")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.brand()["ext"]["savedLook"], {"palette": {"accent": "#123456"}, "note": "older"})

    def test_the_old_palette_only_shape_is_never_a_personal_look(self):
        run(BRAND_IO, "set", "--dir", str(self.ws), "--slug", "trial", "--path", "ext.savedLook", "--json", '{"palette":{"accent":"#123456"}}')
        code, out, err = run(BRAND_IO, "look-show", "--dir", str(self.ws), "--slug", "trial", "--format", "json")
        self.assertIsNone(json.loads(out)["look"])

    def test_the_free_text_is_checked_against_the_brands_dialect(self):
        b = brief()
        b["traits"][0]["seen"] = "ده شكله حلو وعايز كده"      # Egyptian words
        f = self.dir / "b.json"
        f.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        code, out, err = run(LINT, "--look", str(f), "--brand", str(self.brand_file), "--dialect", "gulf", "--format", "json")
        verdict = json.loads(out)
        self.assertFalse(verdict["ok"])
        self.assertTrue(verdict["dialectChecked"])
        self.assertTrue(any(x["where"] == "traits.0.seen" for x in verdict["dialectFlags"]))
        code, out, err = run(LINT, "--look", str(f), "--brand", str(self.brand_file), "--dialect", "eg", "--format", "json")
        self.assertTrue(json.loads(out)["ok"])

    def test_no_reference_image_reaches_the_brand_or_the_disk(self):
        self.save(brief())
        blob = json.dumps(self.brand())
        for needle in ("data:image", "base64", ".png", ".jpg", "http"):
            self.assertNotIn(needle, blob)
        self.assertFalse([p for p in self.dir.rglob("*") if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")])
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
        b = brief()
        f = self.dir / "brief.json"
        f.write_text(json.dumps(b, ensure_ascii=False), encoding="utf-8")
        r = self.dir / "record.json"
        r.write_text(json.dumps(record_for(b, json.loads((ws / "brands" / "trial" / "brand.json").read_text(encoding="utf-8")))), encoding="utf-8")
        h = py("looks.brief_hash(json.loads(%r))" % json.dumps(b, ensure_ascii=False))
        code, out, err = run(BRAND_IO, "look-save", "--dir", str(ws), "--slug", "trial", "--file", str(f), "--record", str(r), "--approved", h)
        self.assertEqual(code, 0, err)
        before = json.loads((ws / "brands" / "trial" / "brand.json").read_text(encoding="utf-8"))
        self.assertEqual(before["ext"]["savedLook"]["presetId"], "heritage")
        self.assertEqual(run(old_io, "validate", "--dir", str(ws), "--slug", "trial")[0], 0)
        code, out, err = run(old_io, "set", "--dir", str(ws), "--slug", "trial", "--path", "handle", "--value", "@trialstudio2")
        self.assertEqual(code, 0, err)
        after = json.loads((ws / "brands" / "trial" / "brand.json").read_text(encoding="utf-8"))
        self.assertEqual(after["ext"]["savedLook"], before["ext"]["savedLook"])
        self.assertEqual({k for k in after if k not in ("updatedAt", "handle")}, {k for k in before if k not in ("updatedAt", "handle")})


class Overlap(unittest.TestCase):
    def codes(self, b):
        return py("[p['code'] for p in looks.validate_brief(json.loads(%r))[1]]" % json.dumps(b, ensure_ascii=False))

    def test_a_trait_seen_in_one_source_is_flagged_and_taken_only_by_request(self):
        b = brief()
        b["traits"][2]["paths"] = []
        b["traits"][5]["paths"] = []
        b["traits"][1]["sources"] = ["A"]
        self.assertIn("trait-one-source", self.codes(b))
        b["traits"][1]["byRequest"] = True
        self.assertNotIn("trait-one-source", self.codes(b))
        b["traits"][3]["byRequest"] = True        # seen in two sources: the mark is not needed
        self.assertIn("by-request-needless", self.codes(b))

    def test_sources_must_be_letters_of_the_references_and_present_for_an_applied_trait(self):
        b = brief()
        b["traits"][1]["sources"] = ["A", "Z"]
        self.assertIn("trait-sources", self.codes(b))
        b = brief()
        b["traits"][1]["sources"] = []
        self.assertIn("trait-no-source", self.codes(b))

    def test_the_palette_is_never_one_sources_palette_wholesale(self):
        roles = {"roles.bg": "#0F2230", "roles.surface": "#17303F", "roles.ink": "#F4EFE4"}
        b = brief(overrides=roles)
        for t in b["traits"]:
            t["paths"] = list(roles) if t["id"] == "palette" else []
        b["traits"][0]["roleSources"] = {k: "A" for k in roles}
        self.assertIn("palette-one-source", self.codes(b))
        b["traits"][0]["roleSources"] = {"roles.bg": "A", "roles.surface": "B", "roles.ink": "A"}
        self.assertNotIn("palette-one-source", self.codes(b))
        b["traits"][0]["roleSources"] = {"roles.bg": "A", "roles.surface": "brand", "roles.ink": "A"}
        self.assertNotIn("palette-one-source", self.codes(b))
        b["traits"][0]["roleSources"] = {"roles.bg": "A"}
        self.assertIn("palette-sources", self.codes(b))

    def test_presence_is_refused_with_a_reason_and_the_look_that_fits(self):
        self.assertIn("base-presence", self.codes(brief(presetId="presence")))
        text = py("looks.say({'code':'base-presence','where':'presetId','params':{'nearest':'creator'}}, 'eg')")
        self.assertIn("صانع المحتوى", text)
        self.assertNotIn("creator", text)


class Sentences(unittest.TestCase):
    def test_no_sentence_carries_another_dialects_words(self):
        """The plugin's own dialect check (arabic-proofread's lint) over every sentence the scripts print and the sheet shows."""
        code = ("import sys,json;sys.path.insert(0,%r);from _cs import looks,lint;bad=[]\n"
                "for c,t in looks.SAY.items():\n for d in ('eg','gulf','levant','msa-white'):\n  for i in lint.lint_text(t[d],dialect=d):\n   if i['rule'] in ('deny-marker','warn-marker'): bad.append([c,d,i['original']])\n"
                "S=json.load(open(%r,encoding='utf-8'))\n"
                "def walk(n,p):\n if isinstance(n,dict):\n  if 'eg' in n or ('ar' in n and 'en' in n):\n   for d in ('eg','gulf','levant','msa-white'):\n    t=n[d] if 'eg' in n else n['ar']\n    for i in lint.lint_text(t,dialect=d):\n     if i['rule'] in ('deny-marker','warn-marker'): bad.append([p,d,i['original']])\n  else:\n   [walk(v,p+'.'+k) for k,v in n.items()]\n"
                "walk(S['sentences'],'s');walk(S['labels'],'l');print(json.dumps(bad,ensure_ascii=False))") % (str(DESIGN), str(SKILLS / "carousel-design" / "data" / "look-sheet-strings.json"))
        p = subprocess.run([sys.executable, "-c", code.replace("\\n", "\n")], capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), [])


class SheetStrings(unittest.TestCase):
    def test_formatted_source_lists_follow_the_label_in_every_dialect(self):
        js = """
            import fs from 'node:fs';
            import { pathToFileURL } from 'node:url';
            const { sheetHtml } = await import(pathToFileURL(process.argv[2]));
            const [brief, strings, preset] = JSON.parse(fs.readFileSync(0, 'utf8'));
            for (const lang of ['eg', 'gulf', 'levant', 'msa-white', 'en']) {
                const html = sheetHtml({brief, strings, lang, preset, fonts: {}, baseName: 'Heritage',
                    rows: {base: [], look: []}, contrast: [{ratio: 6, floor: 4.5}], gates: {cells: 40}});
                console.log(JSON.stringify([...html.matchAll(/<div class="si">(.*?)<[/]div>/g)].map(m => m[1])));
            }
        """
        data = [brief(), json.loads((DESIGN.parent / "data/look-sheet-strings.json").read_text(encoding="utf-8")),
                json.loads((DESIGN.parent / "styles/heritage/preset.json").read_text(encoding="utf-8"))]
        cmd = ["node", "--input-type=module", "-e", js, "sheet-test", str(DESIGN / "look_sheet.mjs")]
        result = subprocess.run(cmd, input=json.dumps(data), capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(result.returncode, 0, result.stderr)
        labels = ["اتشاف عند", "انشاف عند", "انشاف عند", "ظهر عند", "Seen with"]
        expected = [[label + ': <bdi dir="ltr">A, B</bdi>'] * 7 for label in labels]
        self.assertEqual([json.loads(row) for row in result.stdout.splitlines()], expected)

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
