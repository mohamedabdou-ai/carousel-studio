"""Tests for brand-setup/scripts/brand_io.py (run as a CLI, the way Claude runs it)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import b7_support as support

ROOT = Path(__file__).resolve().parents[3]
SKILLS = Path(os.environ.get("CS_TEST_SKILLS") or ROOT / "plugins" / "carousel-studio" / "skills")
SCRIPT = SKILLS / "brand-setup" / "scripts" / "brand_io.py"
# before tools/sync_shared.py has copied _cs into the skill, fall back to the canonical package
FALLBACK = SKILLS / "carousel-design" / "scripts"
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "CS_NOW": "2026-10-22T10:00:00Z",
       "PYTHONPATH": os.pathsep.join(filter(None, [str(FALLBACK), os.environ.get("PYTHONPATH", "")]))}

HAVE_CS = any((p / "_cs" / "__init__.py").exists() for p in (SCRIPT.parent, FALLBACK))
NEEDS_CS = unittest.skipUnless(HAVE_CS, "the _cs package is not in place yet (run tools/sync_shared.py)")


def run(*args, stdin=None):
    p = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8",
                       env=ENV, input=stdin)
    return p.returncode, p.stdout, p.stderr


@NEEDS_CS
class BrandIoTests(unittest.TestCase):
    def test_remember_help_names_move_and_verdict_values(self):
        code, out, err = run("remember", "--help")
        self.assertEqual(code, 0, err)
        for value in ("big-number", "enemy", "reveal", "mirror", "before-after", "cheat-sheet", "insider-leak", "confession", "free-vs-paid", "countdown", "ship", "revised", "killed"):
            self.assertIn(value, out)

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = self._tmp.name

    def cli(self, cmd, *args, **kw):
        return run(cmd, "--dir", self.dir, *args, **kw)

    def brand(self, slug="demo-brand"):
        return json.loads((Path(self.dir) / "brands" / slug / "brand.json").read_text(encoding="utf-8"))

    def new(self, slug="demo-brand", *extra):
        code, out, err = self.cli("new", "--slug", slug, "--name", "معمل المحتوى", "--dialect", "eg", *extra)
        self.assertEqual(code, 0, err)
        return json.loads((Path(self.dir) / "brands" / slug / "brand.json").read_text(encoding="utf-8"))

    def write(self, name, obj):
        p = Path(self.dir) / name
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return str(p)

    # -- new ------------------------------------------------------------------------------
    def test_studio_approval_upserts_the_visible_creator_cover_and_replaces_the_keyword(self):
        self.new()
        post = "post-20261022-0001"
        spec = {"id": post, "rev": 7, "checkpoint": "ready", "brand": {"slug": "demo-brand"},
                "meta": {"updatedBy": "studio"}, "approvals": {"design": {"rev": 6, "at": "2026-10-22T10:00:00Z"}},
                "frozen": {"engine": "cs-3.0.0", "tokensHash": "0"*16, "lines": {}, "sizes": {}, "approvedAt": "2026-10-22T10:00:00Z"},
                "slides": [{"type": "cover", "headline": "==مقاس== الرف", "sub": "قبل الطلب"},
                           {"type": "cta", "cta": {"kind": "keyword-dm", "text": "اكتب رف وهيوصلك جدول المقاسات"}}],
                "hook": {"id": "creator-script", "source": "creator", "family": "P6", "cover": "مقاس الرف… قبل الطلب"},
                "captionPack": {"asset": {"keyword": "رف", "description": "جدول المقاسات", "delivery": "instant"}}}
        def record():
            code, _, err = self.cli("record-hook", "--slug", "demo-brand", "--spec", self.write("approved.json", spec))
            self.assertEqual(code, 0, err)
            return self.brand()
        brand = record()
        self.assertEqual(brand["ext"]["hookHistory"][post]["keyword"], "رف")
        self.assertNotIn("hookId", brand["hooks"]["history"][0])
        # Old append-only callers could have written the same post twice.
        brand["hooks"]["history"].append(dict(brand["hooks"]["history"][0]))
        self.write("brands/demo-brand/brand.json", brand)
        spec["slides"][-1]["cta"] = {"kind": "save", "text": "احفظ الجدول"}
        brand = record()
        self.assertEqual(len(brand["hooks"]["history"]), 1)
        self.assertNotIn("keyword", brand["ext"]["hookHistory"][post])
        spec["rev"] += 1
        self.assertNotEqual(self.cli("record-hook", "--slug", "demo-brand", "--spec", self.write("stale.json", spec))[0], 0)

    def test_local_median_of_rates_and_minimum_sample(self):
        self.new()
        data = [{"postId": "post-%d" % n, "family": family, "saves": saves, "views": views}
                for n, (family, saves, views) in enumerate([("P1", 1, 10), ("P1", 3, 10), ("P1", 80, 100),
                                                          ("P2", 1, 20), ("P2", 2, 10)])]
        csv_file = Path(self.dir) / "desk.csv"
        csv_file.write_text("postId,family,saves,views\n" + "".join(
            "{postId},{family},{saves},{views}\n".format(**row) for row in data), encoding="utf-8")
        for file in (self.write("desk.json", data), str(csv_file)):
            code, out, err = self.cli("learn-hooks", "--slug", "demo-brand", "--file", file)
            self.assertEqual(code, 0, err)
            self.assertEqual(self.brand()["hooks"]["familyPriors"], {
                "P1": {"metric": "saves-per-view", "value": .3, "baseline": .2, "n": 3}})
        before = self.brand()
        for rows in (data + [data[0]], [{**data[0], "views": 0}]):
            code, _, _ = self.cli("learn-hooks", "--slug", "demo-brand", "--file", self.write("bad.json", rows))
            self.assertNotEqual(code, 0)
            self.assertEqual(self.brand(), before)

    def test_the_three_hook_writers_wait_for_the_same_brand_lock(self):
        self.new()
        self.remember("post-0001", family="P3", verdict="ship", hook="First saved cover")
        post = "post-20261022-0002"
        spec = {"id": post, "brand": {"slug": "demo-brand"}, "slides": [{"type": "cover", "headline": "Second cover"}],
                "hook": {"source": "creator", "family": "P6", "cover": "Second cover"}}
        rows = [{"postId": "post-%d" % i, "family": "P6", "saves": i, "views": 20} for i in (1, 2, 3)]
        commands = [("record-hook", "--spec", self.write("approved.json", spec), "--approved"),
                    ("backfill-hooks",), ("learn-hooks", "--file", self.write("counts.json", rows))]
        profile = Path(self.dir) / "brands/demo-brand/brand.json"
        brand_io = support.load_script("brand-setup", "brand_io.py")
        self.addCleanup(support.cleanup)
        with brand_io.brand_lock(profile):
            before = profile.read_bytes()
            for cmd, *args in commands:
                with self.subTest(cmd=cmd):
                    code, out, err = self.cli(cmd, "--slug", "demo-brand", *args)
                    self.assertEqual(code, 75, out + err)
                    self.assertEqual(profile.read_bytes(), before)
        for cmd, *args in commands:
            code, out, err = self.cli(cmd, "--slug", "demo-brand", *args)
            self.assertEqual(code, 0, out + err)
        brand = self.brand()
        self.assertEqual(brand["ext"]["hookHistory"]["post-0001"]["text"], "First saved cover")
        self.assertEqual(brand["ext"]["hookHistory"][post]["text"], "Second cover")
        self.assertEqual(brand["hooks"]["familyPriors"]["P6"]["n"], 3)

    def test_unknown_brand_hook_writers_leave_a_missing_workspace_alone(self):
        workspace = Path(self.dir) / "absent"
        for cmd, args in [("record-hook", ("--spec", "unused.json")), ("backfill-hooks", ()), ("learn-hooks", ("--file", "unused.json"))]:
            with self.subTest(cmd=cmd):
                code, out, err = run(cmd, "--dir", str(workspace), "--slug", "unknown-brand", *args)
                self.assertEqual(code, 66, out + err)
                self.assertIn("not found", err)
                self.assertFalse(workspace.exists())

    def test_name_only_slug_is_readable_unique_and_explicit_slug_wins(self):
        for expected in ("byt-alzatr", "byt-alzatr-2", "own-name"):
            args = ["--slug", expected] if expected == "own-name" else []
            code, out, err = self.cli("new", "--name", "بَيْت الزَّعْتَر", "--dialect", "levant", "--format", "json", *args)
            self.assertEqual(code, 0, err)
            self.assertEqual(json.loads(out)["slug"], expected)
            self.assertEqual(self.brand(expected)["name"], "بَيْت الزَّعْتَر")

    def test_new_defaults(self):
        b = self.new()
        self.assertEqual(b["schemaVersion"], 1)
        self.assertEqual(b["locale"]["dialect"], "eg")
        self.assertEqual(b["locale"]["digits"], "western")  # Q38: Western by default
        self.assertEqual(b["locale"]["register"], "dialect")
        self.assertEqual((b["locale"]["appLanguage"], b["locale"]["swipeCue"]), ("ar", "arrow-rtl"))
        self.assertEqual(b["onboarding"]["sections"], {s: "todo" for s in
                                                       ("identity", "audience", "voice", "visual", "strategy", "tools")})
        self.assertTrue(b["id"].startswith("brand-demo-brand-"))
        self.assertEqual(b["createdAt"], "2026-10-22T10:00:00Z")

    def test_new_mixed_audience_gets_neutral_cue(self):
        code, _, err = self.cli("new", "--slug", "mix", "--name", "Mix", "--dialect", "gulf", "--country", "AE,EG")
        self.assertEqual(code, 0, err)
        loc = self.brand("mix")["locale"]
        self.assertEqual((loc["appLanguage"], loc["swipeCue"]), ("mixed", "neutral"))
        self.assertEqual(loc["countries"], ["AE", "EG"])

    def test_new_english_dialect_defaults_to_english_app(self):
        self.assertEqual(self.cli("new", "--slug", "en-brand", "--name", "E", "--dialect", "en")[0], 0)
        loc = self.brand("en-brand")["locale"]
        self.assertEqual((loc["appLanguage"], loc["swipeCue"], loc["register"]), ("en", "arrow-ltr", "white"))

    def test_new_refuses_duplicates_and_bad_slugs(self):
        self.new()
        code, _, err = self.cli("new", "--slug", "demo-brand", "--name", "x", "--dialect", "eg")
        self.assertEqual(code, 75, err)
        for bad in ("Bad Slug", "x", "-nope", "ab_c"):
            self.assertEqual(self.cli("new", "--slug", bad, "--name", "x", "--dialect", "eg")[0], 64, bad)
        self.assertEqual(self.cli("new", "--slug", "ok-slug", "--name", "x", "--dialect", "klingon")[0], 64)

    # -- sections -------------------------------------------------------------------------
    def test_save_section_merges_and_advances(self):
        self.new()
        f = self.write("identity.json", {"identity": {"who": "صانع محتوى", "niche": "AI", "goal": "followers"},
                                         "handle": "@content.lab"})
        code, out, err = self.cli("save-section", "--slug", "demo-brand", "--section", "identity", "--file", f,
                                  "--format", "json")
        self.assertEqual(code, 0, err)
        res = json.loads(out)
        self.assertEqual((res["next"], res["progress"]["done"]), ("audience", 1))
        b = self.brand()
        self.assertEqual(b["identity"]["niche"], "AI")
        self.assertEqual(b["handle"], "@content.lab")
        self.assertEqual(b["onboarding"]["sections"]["identity"], "done")
        self.assertEqual(b["onboarding"]["current"], "audience")

    def test_skipped_section_returns_next_todo_and_stays_a_gap(self):
        self.new()
        f = self.write("empty.json", {})
        self.assertEqual(self.cli("save-section", "--slug", "demo-brand", "--section", "identity", "--file", f,
                                  "--status", "skipped")[0], 0)
        code, out, _ = self.cli("resume", "--slug", "demo-brand", "--format", "json")
        res = json.loads(out)
        self.assertEqual((code, res["next"]), (0, "audience"))
        self.assertIn("identity", res["gaps"])

    def test_save_section_refuses_keys_outside_the_section(self):
        self.new()
        f = self.write("bad.json", {"identity": {"who": "x"}, "slug": "hijack"})
        code, _, err = self.cli("save-section", "--slug", "demo-brand", "--section", "identity", "--file", f)
        self.assertEqual(code, 64, err)
        self.assertEqual(self.brand()["slug"], "demo-brand")

    def test_audience_section_rederives_swipe_cue_when_app_language_changes(self):
        self.new()
        f = self.write("aud.json", {"audience": {"persona": "موظف"}, "locale": {"appLanguage": "mixed", "countries": ["AE", "EG"]}})
        self.assertEqual(self.cli("save-section", "--slug", "demo-brand", "--section", "audience", "--file", f)[0], 0)
        loc = self.brand()["locale"]
        self.assertEqual((loc["appLanguage"], loc["swipeCue"]), ("mixed", "neutral"))

    def test_resume_reaches_close_when_every_section_is_closed(self):
        self.new()
        sections = {"identity": {}, "audience": {}, "voice": {}, "visual": {}, "strategy": {}, "tools": {}}
        f = self.write("e.json", {})
        for name in sections:
            self.assertEqual(self.cli("save-section", "--slug", "demo-brand", "--section", name, "--file", f)[0], 0)
        _, out, _ = self.cli("resume", "--slug", "demo-brand", "--format", "json")
        res = json.loads(out)
        self.assertEqual((res["next"], res["gaps"]), ("close", []))

    # -- set / validate ---------------------------------------------------------------------
    def test_set_updates_nested_values_and_lists(self):
        self.new()
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "voice.use", "--json", '["ببلاش","جرّب"]')[0], 0)
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "voice.use.-", "--value", "جديد")[0], 0)
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "visual.palette.bg", "--value", "#F4F4F2")[0], 2)  # incomplete palette
        self.assertEqual(self.brand()["voice"]["use"], ["ببلاش", "جرّب", "جديد"])

    def test_set_refuses_protected_paths_and_invalid_values(self):
        self.new()
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "id", "--value", "x")[0], 64)
        before = (Path(self.dir) / "brands" / "demo-brand" / "brand.json").read_text(encoding="utf-8")
        code, _, err = self.cli("set", "--slug", "demo-brand", "--path", "locale.dialect", "--value", "klingon")
        self.assertEqual(code, 2, err)
        after = (Path(self.dir) / "brands" / "demo-brand" / "brand.json").read_text(encoding="utf-8")
        self.assertEqual(before, after, "an invalid change must never be written")

    def test_arabic_indic_digits_need_a_recorded_reason(self):
        self.new()
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "locale.digitsReason", "--value", " ")[0], 0)
        code, _, err = self.cli("set", "--slug", "demo-brand", "--path", "locale.digits", "--value", "arabic-indic")
        self.assertEqual(code, 2, err)
        self.assertIn("digitsReason", err)
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "locale.digitsReason", "--value", "جمهور حكومي")[0], 0)
        self.assertEqual(self.cli("set", "--slug", "demo-brand", "--path", "locale.digits", "--value", "arabic-indic")[0], 0)

    def test_validate(self):
        self.new()
        code, out, _ = self.cli("validate", "--slug", "demo-brand", "--format", "json")
        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])
        p = Path(self.dir) / "brands" / "demo-brand" / "brand.json"
        data = json.loads(p.read_text(encoding="utf-8"))
        data["kind"] = "robot"
        p.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(self.cli("validate", "--slug", "demo-brand")[0], 2)

    # -- capsule / hash ---------------------------------------------------------------------
    def test_dialect_strength_round_trips_and_reaches_capsule(self):
        before = self.new()
        self.assertNotIn("dialectStrength", before.get("voice", {}))
        for strength in ("light", "full"):
            code, out, err = self.cli("set", "--slug", "demo-brand", "--path", "voice.dialectStrength", "--value", strength)
            self.assertEqual(code, 0, err)
            self.assertEqual(self.brand()["voice"]["dialectStrength"], strength)
            code, out, err = self.cli("capsule", "--slug", "demo-brand")
            self.assertEqual(code, 0, err)
            self.assertIn("dialect-strength: " + strength, out)
        code, out, err = self.cli("set", "--slug", "demo-brand", "--path", "voice.dialectStrength", "--value", "medium")
        self.assertEqual(code, 2)
        self.assertEqual(self.brand()["voice"]["dialectStrength"], "full")

    def test_capsule_shape_and_size(self):
        self.new()
        self.cli("set", "--slug", "demo-brand", "--path", "voice", "--json",
                 json.dumps({"tone": {"formalFriendly": 4, "seriousPlayful": 3, "calmEnergetic": 4},
                             "use": ["ببلاش", "جرّب", "ملخص"] + ["كلمة%d" % i for i in range(80)],
                             "avoid": ["ثورة", "سر خطير"]}, ensure_ascii=False))
        self.cli("set", "--slug", "demo-brand", "--path", "visual", "--json", json.dumps({
            "palette": {"bg": "#F4F4F2", "ink": "#111111", "accent": "#E3262B"},
            "fonts": {"display": "ibm-plex-sans-arabic", "body": "readex-pro", "latin": "inter"}, "presetId": "swiss"}))
        code, out, err = self.cli("capsule", "--slug", "demo-brand")
        self.assertEqual(code, 0, err)
        lines = out.strip().split("\n")
        self.assertEqual(lines[0], "[Carousel Studio brand capsule v1]")
        self.assertEqual(len(lines), 5)
        self.assertLessEqual(len(out.encode("utf-8")), 1500)
        self.assertIn("dialect: eg | register: dialect | digits: western | swipe: arrow-rtl", lines[1])
        self.assertTrue(lines[2].startswith("voice: "))
        self.assertLessEqual(len(lines[2]) - len("voice: "), 200)
        self.assertIn("avoid:", lines[2])
        self.assertEqual(lines[3], "palette: bg #F4F4F2 ink #111111 accent #E3262B | fonts: ibm-plex-sans-arabic / readex-pro / inter | preset: swiss")
        self.assertEqual(lines[4], "home: -")

    def test_snapshot_hash_ignores_volatile_fields_only(self):
        self.new()
        h1 = self.cli("snapshot-hash", "--slug", "demo-brand")[1].strip()
        self.assertRegex(h1, r"^[0-9a-f]{16}$")
        self.cli("set", "--slug", "demo-brand", "--path", "onboarding.current", "--value", "voice")  # volatile (onboarding)
        self.assertEqual(self.cli("snapshot-hash", "--slug", "demo-brand")[1].strip(), h1)
        self.cli("set", "--slug", "demo-brand", "--path", "name", "--value", "اسم جديد")
        self.assertNotEqual(self.cli("snapshot-hash", "--slug", "demo-brand")[1].strip(), h1)

    # -- stock example values never reach the header of a slide -----------------------------
    def test_a_stock_handle_or_name_is_refused(self):
        for handle in ("@yourbrand", "@YourBrand", "your_brand", "@handle", "@<handle>", "@example"):
            code, _, err = self.cli("new", "--slug", "stock", "--name", "معمل المحتوى", "--dialect", "eg", "--handle", handle)
            self.assertNotEqual(code, 0, handle)
            self.assertIn("stock example", err, handle)
        code, _, err = self.cli("new", "--slug", "stock", "--name", "براند تجريبي", "--dialect", "eg")
        self.assertNotEqual(code, 0)
        self.assertIn("stock example", err)
        self.assertFalse((Path(self.dir) / "brands" / "stock").exists(), "nothing is written for a refused brand")
        self.new()
        for handle in ("@yourbrand", "@<their real handle>"):
            f = self.write("identity.json", {"handle": handle, "identity": {"who": "x", "niche": "y", "goal": "followers"}})
            code, _, err = self.cli("save-section", "--slug", "demo-brand", "--section", "identity", "--file", f)
            self.assertNotEqual(code, 0, handle)
        self.assertNotIn("handle", self.brand())

    def test_a_real_or_missing_handle_is_fine_and_approve_says_what_missing_means(self):
        self.assertEqual(self.cli("new", "--slug", "real", "--name", "معمل المحتوى", "--dialect", "eg", "--handle", "@content.lab.eg")[0], 0)
        self.new()
        code, out, err = self.cli("approve", "--slug", "demo-brand", "--format", "json")
        self.assertEqual(code, 0, err)
        self.assertIn("no handle", json.loads(out)["warnings"][0])
        code, out, err = self.cli("approve", "--slug", "real", "--format", "json")
        self.assertEqual(json.loads(out)["warnings"], [])

    def test_the_stock_lists_equal_the_ones_gate_b2_reads(self):
        # read in a child process: importing the script here would leave this skill's copy of _cs in sys.modules for the tests that run after
        code = ("import json, sys; sys.path.insert(0, sys.argv[1]); import brand_io as b; "
                "print(json.dumps({'handles': sorted(b.PLACEHOLDER_HANDLES), 'names': sorted(b.PLACEHOLDER_NAMES), "
                "'contains': list(b.PLACEHOLDER_CONTAINS), 'tokens': list(b.PLACEHOLDER_TOKENS)}))")
        p = subprocess.run([sys.executable, "-c", code, str(SCRIPT.parent)], capture_output=True, text=True, encoding="utf-8", env=ENV)
        self.assertEqual(p.returncode, 0, p.stderr)
        mine = json.loads(p.stdout)
        rules = json.loads((SKILLS / "carousel-design" / "data" / "qa-rules.json").read_text(encoding="utf-8"))
        params = next(c for g in rules["gates"] if g["id"] == "B2" for c in g["checks"])["params"]
        self.assertEqual(sorted(params["handles"]), mine["handles"])
        self.assertEqual(sorted(params["names"]), mine["names"])
        self.assertEqual(list(params["contains"]), mine["contains"])
        self.assertEqual(list(params["templateTokens"]), mine["tokens"])

    # -- approve / list / use / import / migrate -------------------------------------------
    def test_approve_stamps_then_versions(self):
        self.new()
        self.assertEqual(self.cli("approve", "--slug", "demo-brand")[0], 0)
        b = self.brand()
        self.assertEqual((b["version"], b["approvedAt"], b["onboarding"]["current"]), (1, "2026-10-22T10:00:00Z", "close"))
        self.assertEqual(self.cli("approve", "--slug", "demo-brand")[0], 0)
        self.assertEqual(self.brand()["version"], 2)

    def test_list_and_use(self):
        self.new("a-brand")
        self.new("b-brand")
        self.assertEqual(self.cli("use", "--slug", "b-brand")[0], 0)
        _, out, _ = self.cli("list", "--format", "json")
        res = json.loads(out)
        self.assertEqual(res["default"], "b-brand")
        self.assertEqual([b["slug"] for b in res["brands"]], ["a-brand", "b-brand"])
        self.assertEqual(self.cli("use", "--slug", "missing-one")[0], 66)

    def test_the_only_brand_is_the_one_a_request_means(self):
        """A creator with one brand asked for a post and was asked which brand, and in which dialect: the list said that there was no default."""
        meant = lambda: (json.loads(self.cli("list", "--format", "json")[1]), json.loads(self.cli("use", "--format", "json")[1])["default"])
        self.assertEqual(meant(), ({"default": None, "brands": []}, None))
        self.new("a-brand")
        listed, used = meant()
        self.assertEqual((listed["default"], [b["default"] for b in listed["brands"]], used), ("a-brand", [True], "a-brand"))
        self.new("b-brand")
        listed, used = meant()
        self.assertEqual((listed["default"], [b["default"] for b in listed["brands"]], used), (None, [False, False], None), "of two, nobody said which")
        self.assertEqual(self.cli("use", "--slug", "b-brand")[0], 0)
        self.assertEqual((meant()[0]["default"], meant()[1]), ("b-brand", "b-brand"))
        shutil.rmtree(Path(self.dir) / "brands" / "b-brand")
        self.assertEqual((meant()[0]["default"], meant()[1]), ("a-brand", "a-brand"), "the one that was set is gone")

    def test_import_refuses_overwrite_without_flag(self):
        b = self.new()
        f = self.write("exported.json", b)
        self.assertEqual(self.cli("import", "--file", f)[0], 75)
        self.assertEqual(self.cli("import", "--file", f, "--overwrite")[0], 0)

    def test_migrate_upgrades_the_draft_shape(self):
        b = self.new()
        legacy = dict(b)
        del legacy["schemaVersion"]
        legacy["voice"] = {"tone": {"formal_friendly": 4, "serious_playful": 2, "calm_energetic": 3}}
        del legacy["onboarding"]
        p = Path(self.dir) / "brands" / "demo-brand" / "brand.json"
        p.write_text(json.dumps(legacy, ensure_ascii=False), encoding="utf-8")
        code, out, err = self.cli("migrate", "--slug", "demo-brand", "--format", "json")
        self.assertEqual(code, 0, err)
        fixed = self.brand()
        self.assertEqual(fixed["schemaVersion"], 1)
        self.assertEqual(fixed["voice"]["tone"], {"formalFriendly": 4, "seriousPlayful": 2, "calmEnergetic": 3})
        self.assertEqual(self.cli("validate", "--slug", "demo-brand")[0], 0)

    def test_missing_brand_and_usage_errors(self):
        self.assertEqual(self.cli("get", "--slug", "nope-nope")[0], 66)
        self.assertEqual(self.cli("get")[0], 64)
        self.assertEqual(run("frobnicate")[0], 64)


    # ---- the creative team's memory -------------------------------------------------------------------------------------------------
    def remember(self, post_id, **fields):
        entry = {"postId": post_id, "date": "2026-10-2%d" % (int(post_id[-2:]) % 10), "idea": "فكرة " + post_id, **fields}
        code, out, err = self.cli("remember", "--slug", "demo-brand", "--json", json.dumps(entry, ensure_ascii=False), "--format", "json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_remember_appends_newest_last_and_a_post_never_appears_twice(self):
        self.new()
        self.assertEqual(self.remember("post-0001", family="P3")["count"], 1)
        self.assertEqual(self.remember("post-0002", family="P4")["count"], 2)
        self.assertEqual(self.remember("post-0001", family="P1")["count"], 2, "approving a revision again replaces the earlier entry")
        memory = self.brand()["creativeMemory"]
        self.assertEqual([e["postId"] for e in memory], ["post-0002", "post-0001"])
        self.assertEqual(memory[-1]["family"], "P1")

    def test_remember_keeps_the_last_thirty(self):
        self.new()
        for n in range(1, 34):
            self.remember("post-%04d" % n)
        memory = self.brand()["creativeMemory"]
        self.assertEqual(len(memory), 30)
        self.assertEqual((memory[0]["postId"], memory[-1]["postId"]), ("post-0004", "post-0033"))
        self.assertEqual(self.cli("validate", "--slug", "demo-brand")[0], 0, "the brand with its memory still validates")

    def test_memory_names_what_to_rest_and_what_was_loved(self):
        self.new()
        self.remember("post-0001", family="P4", move="enemy", motion="stamp", loved="الرقم الكبير")
        self.remember("post-0002", family="P4", move="reveal", motion="counter", rejected="الفيديو الطويل")
        code, out, err = self.cli("memory", "--slug", "demo-brand", "--format", "json")
        self.assertEqual(code, 0, err)
        summary = json.loads(out)
        self.assertEqual(summary["count"], 2)
        self.assertEqual(summary["rest"], {"family": "P4"}, "only the value both of the last two posts used is rested")
        self.assertEqual((summary["loved"], summary["rejected"]), (["الرقم الكبير"], ["الفيديو الطويل"]))

    def test_memory_holds_the_cover_pitch_cta_panel_and_series_and_the_director_reads_them(self):
        self.new()
        self.remember("post-0001", family="P3", pitch="safe", cta="save", hook="5 أخطاء بتموّت الكاروسيل", series="أخطاء البرومبت",
                      panel={"stops": 1, "depth": 8, "slides": 10})
        self.remember("post-0002", family="F17", pitch="bold", cta="question", hook="بطّل تكتب برومبتات", series="أخطاء البرومبت",
                      panel={"stops": 2, "depth": 10, "slides": 10})
        summary = json.loads(self.cli("memory", "--slug", "demo-brand", "--format", "json")[1])
        self.assertEqual(summary["ctaAvoid"], ["save", "question"], "the next call to action is a different kind from both")
        self.assertEqual(summary["familyAvoid"], ["P3", "F17"], "the hook engine drops a family used in either of the last two posts")
        self.assertEqual(summary["hooks"], ["5 أخطاء بتموّت الكاروسيل", "بطّل تكتب برومبتات"])
        self.assertEqual(summary["series"], {"name": "أخطاء البرومبت", "count": 2})
        self.assertIsNone(summary["pitchBias"], "two picks are not a habit")
        for n in (3, 4):
            self.remember("post-000%d" % n, family="P4", pitch="bold", cta="send")
        self.assertEqual(json.loads(self.cli("memory", "--slug", "demo-brand", "--format", "json")[1])["pitchBias"], "bold")
        text = self.cli("memory", "--slug", "demo-brand")[1]
        self.assertIn("سلسلة مفتوحة", text)
        self.assertIn("الجريء", text)

    def test_a_killed_idea_is_remembered_with_its_reason(self):
        self.new()
        self.remember("post-0001", verdict="killed", rejected="الفكرة مجرد موضوع من غير عدو")
        summary = json.loads(self.cli("memory", "--slug", "demo-brand", "--format", "json")[1])
        self.assertEqual(summary["killed"], [{"idea": "فكرة post-0001", "why": "الفكرة مجرد موضوع من غير عدو"}])
        self.assertEqual(summary["rejected"], [], "a killed post's reason is listed once, under killed")

    def test_remember_checks_the_new_fields_and_fills_the_date(self):
        self.new()
        for bad in ({"pitch": "loud"}, {"cta": "shout"}, {"panel": {"stops": 4}}, {"hook": "x" * 161}):
            entry = {"postId": "post-0009", "idea": "فكرة", **bad}
            self.assertEqual(self.cli("remember", "--slug", "demo-brand", "--json", json.dumps(entry, ensure_ascii=False))[0], 2, bad)
        ok = self.cli("remember", "--slug", "demo-brand", "--json", json.dumps({"postId": "post-0009", "idea": "فكرة"}, ensure_ascii=False))
        self.assertEqual(ok[0], 0, ok[2])
        self.assertRegex(self.brand()["creativeMemory"][-1]["date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_memory_is_not_part_of_the_brand_snapshot(self):
        self.new()
        before = json.loads(self.cli("snapshot-hash", "--slug", "demo-brand", "--format", "json")[1])["snapshotHash"]
        self.remember("post-0001", family="P3")
        after = json.loads(self.cli("snapshot-hash", "--slug", "demo-brand", "--format", "json")[1])["snapshotHash"]
        self.assertEqual(before, after, "remembering a post must not make every earlier post look stale")

    def test_remember_refuses_unreadable_entries(self):
        self.new()
        self.assertEqual(self.cli("remember", "--slug", "demo-brand", "--json", "not json")[0], 65)
        self.assertEqual(self.cli("remember", "--slug", "demo-brand", "--json", "[1]")[0], 65)
        self.assertEqual(self.cli("remember", "--slug", "demo-brand")[0], 64)



@NEEDS_CS
class OpeningQuestionTests(unittest.TestCase):
    """Item 6: the opening questions are asked once and kept in the brand's own fields."""
    setUp = BrandIoTests.setUp
    cli = BrandIoTests.cli
    brand = BrandIoTests.brand
    new = BrandIoTests.new
    write = BrandIoTests.write

    def asked(self):
        code, out, err = self.cli("questions", "--slug", "demo-brand", "--format", "json")
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_voice_answers_and_absent_logo_are_saved_once(self):
        for i, (answer, value) in enumerate([
            ("save", "save"), ("send", "send"), ("question", "question"),
            ("keyword in DM", "keyword-dm"), ("follow", "follow"), ("keyword-dm", "keyword-dm"),
            ("احفظ", "save"), ("أرسل لصديق", "send"), ("سؤال للمتابعين", "question"),
            ("كلمة بالخاص", "keyword-dm"), ("تابعني", "follow"),
        ]):
            with self.subTest(answer=answer):
                slug = "choice-" + str(i)
                b = self.new(slug)
                b["voice"] = {"ctaStyle": answer}
                self.write("brands/" + slug + "/brand.json", b)
                code, out, err = self.cli("questions", "--slug", slug, "--format", "json")
                self.assertEqual(code, 0, err)
                self.assertFalse({"logo", "cta-kind"} & {q["id"] for q in json.loads(out)["ask"]})
                ext = self.brand(slug)["ext"]
                self.assertEqual(ext["ctaKind"], value)
                self.assertNotIn("logoChoice", ext, "no logo yet, so nothing was decided about it")
                self.cli("answer", "--slug", slug, "--id", "cta-kind", "--value", "ask")
                self.cli("questions", "--slug", slug, "--defaults")
                self.assertEqual(self.brand(slug)["ext"]["ctaKind"], "ask")

    def test_a_brand_without_answers_is_asked_once_and_then_remembered(self):
        self.new()
        first = self.asked()
        ids = [q["id"] for q in first["ask"]]
        self.assertEqual(ids[:2], ["fixed-look", "publish-route"])
        self.assertNotIn("look", ids)
        for qid in ("fixed-look", "cover-kind", "cta-kind", "first-comment", "publish-route"):
            self.assertIn(qid, ids)
        self.assertEqual(set(first["answered"]), {"dialect", "digits"}, "a brand always has its dialect and digits")
        for qid, value in (("look", "notebook"), ("cover-kind", "video"), ("logo", "hide"), ("cta-kind", "save"), ("first-comment", "ask")):
            code, out, err = self.cli("answer", "--slug", "demo-brand", "--id", qid, "--value", value)
            self.assertEqual(code, 0, err)
        again = self.asked()
        self.assertEqual([q["id"] for q in again["ask"]], ["publish-route"], "nothing already answered is asked again")
        self.assertEqual(again["answered"]["look"], "notebook")
        ext = self.brand()["ext"]
        self.assertEqual((ext["styleChoice"], ext["coverKind"], ext["logoChoice"], ext["ctaKind"], ext["firstComment"]),
                         ("notebook", "video", "hide", "save", "ask"))

    def test_skip_saves_only_missing_choices_and_skips_the_old_look_menu(self):
        self.new()
        self.assertEqual(self.cli("answer", "--slug", "demo-brand", "--id", "cover-kind", "--value", "still")[0], 0)
        brand = self.brand()
        del brand["locale"]["digits"]
        brand["visual"] = {"logo": {"mirror": "never", "assetId": "demo-logo"}}
        self.write("brands/demo-brand/brand.json", brand)
        code, out, err = self.cli("questions", "--defaults", "--slug", "demo-brand", "--format", "json")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out)["ask"], [])
        self.assertEqual(self.asked()["ask"], [])
        b = self.brand()
        self.assertEqual(b["locale"]["digits"], "western")
        ext = b["ext"]
        self.assertEqual([ext[k] for k in ("identityChoice", "coverKind", "logoChoice", "ctaKind", "firstComment", "publish")],
                         ["later", "still", "show", "topic", "skip", "manual"])
        self.assertNotIn("styleChoice", ext)
        self.assertEqual(ext["publishRoute"]["kind"], "manual")
        self.assertEqual(self.cli("questions", "--defaults", "--slug", "demo-brand")[0], 0)
        self.assertEqual(self.brand(), b)
        self.assertEqual(self.cli("whats-new", "--slug", "demo-brand"), (0, "", ""))

    def test_identity_and_legacy_choices_survive_defaults_and_one_sentence_changes_a_choice(self):
        for key, value in (("identity", {"name": "Paper"}), ("styleChoice", "swiss"), ("savedLook", {"name": "Paper"})):
            slug = "demo-" + key.lower()
            brand = self.new(slug)
            brand["ext"] = {key: value, "publish": "tool", "firstComment": "write"}
            self.write("brands/" + slug + "/brand.json", brand)
            code, out, err = self.cli("questions", "--slug", slug, "--format", "json")
            self.assertEqual(code, 0, err)
            self.assertEqual([q["id"] for q in json.loads(out)["ask"]], ["cover-kind", "cta-kind"])
            code, _, err = self.cli("questions", "--slug", slug, "--defaults")
            self.assertEqual(code, 0, err)
            ext = self.brand(slug)["ext"]
            self.assertNotIn("identityChoice", ext)
            self.assertEqual((ext["firstComment"], ext["coverKind"], ext["publish"]), ("write", "video", "tool"))
            self.assertEqual(ext[key], value)
        self.new()
        for answer in ("kit", "posts", "later"):
            code, _, err = self.cli("answer", "--slug", "demo-brand", "--id", "fixed-look", "--value", answer)
            self.assertEqual(code, 0, err)
            self.assertEqual(self.brand()["ext"]["identityChoice"], answer)
            self.assertNotIn("fixed-look", [q["id"] for q in self.asked()["ask"]])

    def test_new_brand_only_gets_route_once_on_code_even_after_non_code_defaults(self):
        for host in ("app", "cowork"):
            slug = "fresh-" + host
            brand = self.new(slug)
            self.assertEqual(brand.get("ext", {}).get("since"), "2.1")
            args = ["--slug", slug]
            self.assertEqual(self.cli("whats-new", *args, "--host", host), (0, "", ""))
            self.assertEqual(self.cli("questions", *args, "--host", host, "--defaults")[0], 0)
            self.assertFalse({"publish", "publishRoute"} & self.brand(slug)["ext"].keys())
            code, out, err = self.cli("whats-new", *args, "--host", "code", "--format", "json")
            self.assertEqual(code, 0, err)
            data = json.loads(out)
            self.assertEqual([q["id"] for q in data["ask"]], ["publish-route"])
            self.assertEqual(data["text"], data["ask"][0]["ask"])
            self.assertEqual(self.cli("whats-new", *args), (0, "", ""))

    def test_a_brand_from_before_the_week_hears_of_it_once(self):
        for host in ("code", "app", "cowork"):
            for n, ext in enumerate(({"since": "2.1", "publish": "manual"}, {"seen": {"2.1": "earlier"}})):
                with self.subTest(host=host, ext=ext):
                    slug = f"demo-{host}-{n}"
                    self.write(f"brands/{slug}/brand.json", dict(self.new(slug), ext=ext))
                    code, out, err = self.cli("whats-new", "--slug", slug, "--host", host)
                    self.assertEqual((code, err, len(out.splitlines())), (0, "", 1), out)
                    self.assertIn("«اعمل محتوى الأسبوع»", out)
                    self.assertTrue(self.brand(slug)["ext"]["seen"]["3.0"])
                    self.assertEqual(self.cli("whats-new", "--slug", slug, "--host", host), (0, "", ""))

    def test_whoever_is_making_a_week_is_asked_only_how_to_publish(self):
        for n, host in enumerate(("code", "app")):
            slug = f"demo-{host}"
            self.write(f"brands/{slug}/brand.json", dict(self.new(slug), ext={"since": "2.1"}))
            code, out, err = self.cli("whats-new", "--slug", slug, "--host", host, "--week")
            self.assertEqual((code, err), (0, ""))
            self.assertNotIn("محتوى الأسبوع", out)
            self.assertEqual("Instagram" in out, host == "code")
            self.assertEqual(self.cli("whats-new", "--slug", slug, "--host", host), (0, "", ""), "never after it either")
        self.assertIn("Instagram", self.cli("whats-new", "--slug", "demo-app", "--host", "code")[1], "the question waits for the computer")

    def test_old_ending_question_mentions_last_slide_and_remaining_defaults(self):
        brand = self.new()
        brand["ext"] = {"publish": "manual", "styleChoice": "swiss", "coverKind": "still"}
        self.write("brands/demo-brand/brand.json", brand)
        code, msg, err = self.cli("whats-new", "--slug", "demo-brand")
        self.assertEqual(code, 0, err)
        self.assertIn("آخر سلايد", msg)
        self.assertIn("أول كومنت", msg.splitlines()[-1])
        self.assertIn("غيّر", msg)
        self.assertNotIn("Claude Code", msg)
        self.assertEqual(msg.count("؟"), 2)

    def test_whats_new_prints_only_missing_choices_once_preserving_v20_routes_and_seen(self):
        for kind in ("manual", "tool"):
            slug = "demo-" + kind
            brand = self.new(slug)
            brand["ext"] = {"publish": kind, "seen": {"2.0": "earlier"}, "coverKind": "video"}
            self.write("brands/" + slug + "/brand.json", brand)
            code, out, err = self.cli("whats-new", "--slug", slug)
            self.assertEqual(code, 0, err)
            self.assertIn("وريني أغلفة", out)
            self.assertIn("بالفريق كله", out)
            self.assertIn("سؤالين", out.splitlines()[3])
            self.assertIn("شكلك الثابت", out.splitlines()[4])
            self.assertNotIn("Instagram", out)
            self.assertNotIn("الغلاف", out)
            self.assertNotIn("fixed-look", out)
            self.assertEqual(len(out.splitlines()), 7, "three lines, lead, two questions and remaining defaults")
            self.assertTrue(self.brand(slug)["ext"]["seen"]["2.1"])
            self.assertEqual(self.brand(slug)["ext"]["seen"]["2.0"], "earlier")
            self.assertEqual(self.cli("whats-new", "--slug", slug, "--format", "json"), (0, "", ""))
            self.assertEqual(self.brand(slug)["ext"]["publish"], kind)

    def test_app_and_cowork_never_ask_the_route_and_keep_the_saved_browser(self):
        for host in ("app", "cowork"):
            slug = "demo-" + host
            self.new(slug)
            args = ["--host", host, "--slug", slug]
            code, out, err = self.cli("questions", *args, "--format", "json")
            self.assertEqual(code, 0, err)
            self.assertNotIn("publish-route", [q["id"] for q in json.loads(out)["ask"]])
            self.assertNotIn("Instagram", self.cli("whats-new", *args)[1])
            saved = {"kind": "browser", "profile": "paper.notes", "platforms": ["instagram"]}
            self.assertEqual(self.cli("set", "--slug", slug, "--path", "ext.publishRoute", "--json", json.dumps(saved))[0], 0)
            code, out, err = self.cli("questions", *args, "--defaults")
            self.assertEqual(code, 0, err)
            self.assertEqual(len(out.splitlines()), 3)
            self.assertIn("Claude Code", out)
            self.assertEqual(self.brand(slug)["ext"]["publishRoute"], saved)

    def test_empty_visual_section_never_prompts_for_a_missing_logo_or_leaks_route_details(self):
        brand = self.new()
        brand["onboarding"]["sections"]["visual"] = "skipped"
        brand["ext"] = {"publish": "browser", "publishRoute": {"kind": "browser", "profile": "token=abc123"}}
        self.write("brands/demo-brand/brand.json", brand)
        output = self.asked()
        self.assertNotIn("abc123", json.dumps(output))
        self.assertNotIn("logo", [q["id"] for q in output["ask"]])

    def test_questions_defaults_and_closing_in_each_ui_dialect(self):
        support.prepare("carousel-design")
        self.addCleanup(support.cleanup)
        from _cs import lint
        brand_io = support.load_module(SCRIPT, "brand_io_dialects")
        choices = brand_io.OPENING_QUESTIONS
        self.assertEqual(choices["publish-route"]["values"], ("browser", "tool", "manual"))
        self.assertEqual(choices["fixed-look"]["values"], ("kit", "posts", "later"))
        for qid, item in choices.items():
            self.assertIn(item["default"], item["values"], qid)
            self.assertEqual(set(item["ask"]), set(brand_io.DIALECTS))
            for d, question in item["ask"].items():
                self.assertEqual(lint.lint_text(question, dialect=d), [], (qid, d))
        for d in brand_io.DIALECTS:
            slug = "demo-" + d
            self.new(slug, "--ui-dialect", d)
            code, out, err = self.cli("questions", "--slug", slug, "--format", "json")
            self.assertEqual(code, 0, err)
            pending = json.loads(out)["ask"]
            self.assertEqual(pending[0]["ask"], choices["fixed-look"]["ask"][d])
            self.assertEqual(pending[1]["ask"], choices["publish-route"]["ask"][d])
            self.assertIn("Instagram", pending[1]["ask"])
            code, out, err = self.cli("questions", "--slug", slug, "--defaults")
            self.assertEqual(code, 0, err)
            self.assertEqual(len(out.splitlines()), 3)
            self.assertNotIn("Claude Code", out)
            self.assertEqual(lint.lint_text(out, dialect=d), [], d)

    def test_one_sentence_changes_an_answer_and_a_bad_value_is_refused(self):
        self.new()
        self.cli("answer", "--slug", "demo-brand", "--id", "look", "--value", "poster")
        self.cli("answer", "--slug", "demo-brand", "--id", "look", "--value", "creator")
        self.assertEqual(self.brand()["ext"]["styleChoice"], "creator")
        code, out, err = self.cli("answer", "--slug", "demo-brand", "--id", "look", "--value", "swiss-ish")
        self.assertEqual(code, 64, err)
        self.assertEqual(self.brand()["ext"]["styleChoice"], "creator")
        code, out, err = self.cli("answer", "--slug", "demo-brand", "--id", "digits", "--value", "arabic-indic")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.brand()["locale"]["digits"], "arabic-indic")

    def test_the_looks_a_brand_can_fix_are_the_presets_the_editor_accepts(self):
        support.prepare("brand-setup")
        self.addCleanup(support.cleanup)
        brand_io = support.load_module(SCRIPT, "brand_io_looks")
        editor = SKILLS / "carousel-create" / "scripts" / "spec_edit.py"
        presets = re.search(r"PRESETS = \(([^)]*)\)", editor.read_text(encoding="utf-8")).group(1)
        self.assertEqual(set(brand_io.OPENING_QUESTIONS["look"]["values"]) - {"ask"}, set(re.findall(r'"([a-z]+)"', presets)))

    def test_the_look_question_offers_every_look_the_build_accepts_in_every_dialect_it_has(self):
        support.prepare("brand-setup")
        self.addCleanup(support.cleanup)
        brand_io = support.load_module(SCRIPT, "brand_io_looks")
        index = json.loads((SKILLS / "carousel-design" / "styles" / "index.json").read_text(encoding="utf-8"))
        names = {p["id"]: p["name"] for p in index["presets"]}
        question = brand_io.OPENING_QUESTIONS["look"]
        for dialect, text in question["ask"].items():
            for look in set(question["values"]) - {"ask"}:
                name = names[look]["en" if dialect == "en" else "ar"].lower()
                self.assertIn(name, text.lower(), "the %s look question does not offer %s" % (dialect, look))

    def test_the_route_is_answered_by_either_of_its_two_homes_and_has_its_own_command(self):
        self.new()
        self.cli("set", "--slug", "demo-brand", "--path", "ext.publish", "--value", "manual")
        self.assertNotIn("publish-route", [q["id"] for q in self.asked()["ask"]])
        code, out, err = self.cli("answer", "--slug", "demo-brand", "--id", "publish-route", "--value", "manual")
        self.assertEqual(code, 64)
        self.assertIn("publish_kit.py route", err)

    def test_only_the_publishing_question_is_marked_for_claude_code(self):
        self.new()
        hosts = {q["id"]: q["host"] for q in self.asked()["ask"] if "host" in q}
        self.assertEqual(hosts, {"publish-route": "Claude Code"})
        code, out, err = self.cli("questions", "--slug", "demo-brand")
        self.assertEqual(code, 0, err)
        self.assertEqual([line.split()[0] for line in out.splitlines() if "Claude Code" in line], ["publish-route"])

    def test_a_brand_with_answers_loads_in_the_validator_unchanged(self):
        self.new()
        self.cli("answer", "--slug", "demo-brand", "--id", "cta-kind", "--value", "keyword-dm")
        code, out, err = self.cli("validate", "--slug", "demo-brand")
        self.assertEqual(code, 0, out + err)


@NEEDS_CS
class WorkspacePointerTests(unittest.TestCase):
    """A brand created with --dir outside ~/CarouselStudio is found by a session started in any other folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.home, self.ws, self.other_tmp = base / "home", base / "carousel" / "ws", base / "tmp"
        for d in (self.home, self.ws, self.other_tmp):
            d.mkdir(parents=True)
        self.env = {**ENV, "HOME": str(self.home), "USERPROFILE": str(self.home), "TMP": str(self.other_tmp),
                    "TEMP": str(self.other_tmp), "TMPDIR": str(self.other_tmp)}
        for k in ("CS_WORKSPACE", "CLAUDE_PLUGIN_OPTION_WORKSPACE_DIR"):
            self.env.pop(k, None)

    def run_in(self, cwd, *args):
        p = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8",
                           env=self.env, cwd=cwd)
        return p.returncode, p.stdout, p.stderr

    def test_a_brand_created_in_another_folder_is_found_from_anywhere(self):
        code, _out, err = self.run_in(self.ws.parent, "new", "--slug", "mo", "--name", "مو", "--dialect", "eg", "--dir", str(self.ws))
        self.assertEqual(code, 0, err)
        self.assertEqual((self.home / ".carousel-studio-workspace").read_text(encoding="utf-8").strip(), str(self.ws.resolve()))
        code, out, err = self.run_in(self.other_tmp, "list")  # no --dir, another folder
        self.assertEqual(code, 0, err)
        self.assertIn("mo", out)
        (self.home / "CarouselStudio").mkdir()  # once the default folder exists, it wins
        self.assertNotIn("mo", self.run_in(self.other_tmp, "list")[1])

    def test_remember_uses_the_posts_own_workspace_unless_dir_is_explicit(self):
        default = self.home / "CarouselStudio"
        for root in (default, self.ws):
            code, _, err = self.run_in(self.other_tmp, "new", "--slug", "demo", "--name", "Demo", "--dialect", "en", "--dir", str(root))
            self.assertEqual(code, 0, err)
        profile = Path("brands/demo/brand.json")
        saved = (default / profile).read_bytes()
        post = "post-20261022-0001"
        path = self.ws / profile.parent / "posts" / post / "spec.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps({"id": post, "brand": {"slug": "demo"}, "slides": [{"type": "cover", "headline": "One idea"}],
                                    "hook": {"source": "creator", "family": "P6", "cover": "One idea"}}), encoding="utf-8")
        args = ("remember", "--slug", "demo", "--spec", str(path), "--approved", "--json", json.dumps({"postId": post, "idea": "One idea"}))
        code, _, err = self.run_in(self.other_tmp, *args)
        self.assertEqual(code, 0, err)
        self.assertEqual((default / profile).read_bytes(), saved)
        brand = json.loads((self.ws / profile).read_text(encoding="utf-8"))
        self.assertEqual(brand["creativeMemory"][0]["postId"], post)
        self.assertEqual(brand["ext"]["hookHistory"][post]["text"], "One idea")
        code, _, err = self.run_in(self.other_tmp, *args, "--dir", str(default))
        self.assertEqual(code, 0, err)
        self.assertNotEqual((default / profile).read_bytes(), saved)

    def test_temporary_folders_are_never_recorded(self):
        self.env.update(TMP=str(self.ws.parent), TEMP=str(self.ws.parent), TMPDIR=str(self.ws.parent))
        code, _out, err = self.run_in(self.ws.parent, "new", "--slug", "mo", "--name", "مو", "--dialect", "eg", "--dir", str(self.ws))
        self.assertEqual(code, 0, err)
        self.assertFalse((self.home / ".carousel-studio-workspace").exists())

if __name__ == "__main__":
    unittest.main()
