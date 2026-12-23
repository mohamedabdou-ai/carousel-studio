"""Synthetic private pack through scoring, a fitted choice, replay and approved brand history."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SKILLS = ROOT / "plugins/carousel-studio/skills"
CREATE = SKILLS / "carousel-create/scripts"
BRAND = SKILLS / "brand-setup/scripts"


def run(script, *args):
    return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                          env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}, timeout=60)


class ChoiceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        brand = json.loads((ROOT / "tests/fixtures/brand.en.minimal.json").read_text(encoding="utf-8"))
        self.slug = brand["slug"]
        self.home = self.root / "brands" / self.slug
        self.home.mkdir(parents=True)
        self.brand = self.save("brands/" + self.slug + "/brand.json", brand)
        bank = self.root / "desk.csv"
        bank.write_text("id,text,family,dialect,reuse,role\nH801,Which [object] fits your [space]?,QUESTION,EN,T,cover\n", encoding="utf-8")
        result = run(BRAND / "import_hooks.py", "--in", bank, "--brand", self.brand, "--pack", "desk")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.rows = []
        for family, template, covers in [
            ("P6", "P6-QUESTION-h801", ["Which tray fits your shelf?", "Which bin fits your drawer?", "Which label fits your box?"]),
            ("P4", "P4-FLIP-not-always", ["Labels save space? Not always", "Trays save time? Not always", "Folders save paper? Not always"]),
            ("P3", "P3-MISTAKE-count-cost", ["3 mistakes wasting your shelf space", "2 mistakes wasting your desk space", "4 mistakes wasting your filing time"]),
            ("P1", "P1-LIST-number-outcome", ["3 trays… that help you sort mail", "4 bins… that help you find pens", "2 folders… that help you file bills"])]:
            for n, cover in enumerate(covers):
                self.rows.append({"id": family + str(n), "family": family, "templateId": template, "text": cover, "cover": cover,
                                  "slide2": "Match the tray width to the shelf."})
        self.fast = [r for r in self.rows if not r["id"].endswith("2")]

    def save(self, name, obj):
        p = self.root / name
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return p

    def score(self, rows, lane="fast", *extra):
        r = run(CREATE / "hook_features.py", "--batch", self.save("batch.json", rows), "--lane", lane, "--dialect", "en",
                "--brand", self.brand, "--intent", "save", "--awareness", "problem", *extra)
        self.assertIn(r.returncode, (0, 2), r.stderr)
        return r.returncode, json.loads(r.stdout)

    def test_team_sizes_distinct_covers_and_free_fallback(self):
        for lane, rows in [("guided", self.rows), ("fast", self.fast), ("one", self.fast)]:
            code, out = self.score(rows, lane)
            self.assertEqual(code, 0, out["summary"])
            self.assertEqual(out["top3"][0][:2], "P6")
            self.assertEqual(len(out["top3"]), 3)
        for rows in (self.fast[:-1], self.fast[:1] * 8, self.rows[:6]):
            code, out = self.score(rows)
            self.assertEqual(code, 2)
            self.assertTrue(out["summary"]["problems"])
        free = [{**r, "freeReason": "The desk owner describes this particular drawer."} for r in self.fast]
        for row in free:
            del row["templateId"]
        self.assertEqual(self.score(free)[0], 0)
        free[0] = self.fast[0]
        _, out = self.score(free)
        self.assertEqual(out["ranking"], [free[0]["id"]])
        self.assertFalse(out["summary"]["ok"])

    def test_one_needs_eight_candidates_and_three_families(self):
        limits = json.loads((CREATE.parent / "data/hooks/scoring.json").read_text(encoding="utf-8"))
        self.assertEqual(limits["selection"]["lanes"]["one"], {"minCandidates": 8, "minFamilies": 3})
        self.assertEqual(self.score(self.fast[:-1], "one")[0], 2)

    def test_scored_one_batch_over_twelve_can_be_locked_in_fast_spec(self):
        extra = dict(self.rows[0], id="another", text="Which basket fits your room?", cover="Which basket fits your room?")
        batch = [*self.rows, extra]
        spec = json.loads((ROOT / "tests/fixtures/spec.en.8slides.json").read_text(encoding="utf-8"))
        spec.update(brand={"slug": self.slug}, mode="fast", ext={"source": "team-script"}, style={"presetId": "creator@1.0"})
        path = self.save("spec.json", spec)
        self.save("team-budget.json", {"lane": "one", "dispatches": [], "rounds": []})
        lab = self.save("lab.json", {"mode": "covers", "specId": spec["id"], "rows": [
            {"id": r["id"], "preset": "creator", "hero130Px": 18, "counts": {"block": 0, "fix": 0},
             "arrangement": {"fields": {"headline": r["cover"]}}} for r in batch]})
        code, out = self.score(batch, "one", "--lab", lab, "--preset", "creator")
        self.assertEqual(code, 0, out["summary"])
        checks = self.save("checks.json", {key: dict.fromkeys(("concrete", "reader", "payoff", "open"), True)
                                           for key in out["top3"]})
        result = run(CREATE / "spec_edit.py", "--spec", path, "--brand", self.brand, "choose-hook",
                     "--batch", self.root / "batch.json", "--lab", lab, "--pick", out["top3"][0], "--checks", checks)
        self.assertIn(result.returncode, (0, 1, 2), result.stderr)
        self.assertEqual(len(json.loads(path.read_text(encoding="utf-8"))["hook"]["alternates"]), 2)
        self.assertEqual(self.score(batch, "fast")[0], 2)

    def test_template_structure_role_and_missing_pack(self):
        bad = {**self.fast[0], "cover": "My bicycle needs new brakes", "id": "bad"}
        wrong_role = {**self.fast[0], "templateId": "P1-LIST-rehook-item-one", "family": "P1", "id": "rehook"}
        _, out = self.score([*self.fast, bad, wrong_role])
        for row in out["results"][-2:]:
            self.assertIn("provenance", row["failed"])
        missing = self.home / "hooks/desk.json"
        missing.rename(self.home / "other.json")
        code, out = self.score([r for r in self.rows if r["family"] != "P6"])
        self.assertEqual(code, 0, out["summary"])
        self.assertIn("desk", out["notes"][0])

    def test_clamped_judge_and_ready_script(self):
        _, out = self.score(self.fast, "fast", "--judge", self.save("judge.json", {"P60": 999, "P61": -40}))
        self.assertEqual([r["J"] for r in out["results"][:2]], [40, 0])
        line = "Which tray fits the narrow shelf on your desk"
        code, out = self.score([{"id": "mine", "family": "P6", "cover": line}], "ready")
        self.assertEqual(code, 0, out["results"][0]["failed"])
        self.assertEqual(out["results"][0]["source"], "creator")
        self.assertEqual(out["results"][0]["gates"]["HG1"]["severity"], "NOTE")
        code, out = self.score([{"cover": line}, *self.fast], "ready")
        self.assertEqual((code, out["ranking"]), (0, ["creator-script"]))

    def test_choosing_a_hook_keeps_product_mentions_and_partial_words_in_the_caption_pack(self):
        spec = json.loads((ROOT / "tests/fixtures/spec.en.8slides.json").read_text(encoding="utf-8"))
        spec.update(brand={"slug": self.slug}, mode="fast", intent="save", awareness="problem",
                    ext={"source": "team-script"}, style={"presetId": "creator@1.0"})
        spec["slides"][0].update(headline="كاروسيل ستوديو", sub="فن", kicker="دليل")
        pack = spec["captionPack"]
        pack.update(firstLine="جرّب كاروسيل ستوديو.", keywordLine="فن التصميم", body="دليل الفنان للمحتوى.")
        pack["perSlide"][1] = "خيارات كاروسيل ستوديو"
        pack["alt"][1] = "واجهة كاروسيل ستوديو فيها دليل للفنان."
        path = self.save("spec.json", spec)
        rows = [{"id": r["id"], "preset": "creator", "hero130Px": 18, "counts": {"block": 0, "fix": 0},
                 "arrangement": {"fields": {"headline": r["cover"]}}} for r in self.fast]
        lab = self.save("lab.json", {"mode": "covers", "specId": spec["id"], "rows": rows})
        code, scored = self.score(self.fast, "fast", "--lab", lab, "--preset", "creator")
        self.assertEqual(code, 0, scored["summary"])
        pick = scored["top3"][0]
        checks = self.save("checks.json", {cid: dict.fromkeys(("concrete", "reader", "payoff", "open"), True)
                                           for cid in scored["top3"]})
        result = run(CREATE / "spec_edit.py", "--spec", path, "--brand", self.brand, "choose-hook",
                     "--batch", self.root / "batch.json", "--lab", lab, "--pick", pick, "--checks", checks)
        self.assertIn(result.returncode, (0, 1, 2), result.stderr)
        selected = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(selected["slides"][0]["headline"], next(r["cover"] for r in self.fast if r["id"] == pick))
        self.assertNotIn("sub", selected["slides"][0])
        self.assertNotIn("kicker", selected["slides"][0])
        for field in ("firstLine", "keywordLine", "body", "perSlide", "alt"):
            with self.subTest(field=field):
                self.assertEqual(selected["captionPack"][field], pack[field])
        rebuilt = run(CREATE / "script_to_spec.py", "--spec", path, "--fill", self.save("fill.json", {}))
        self.assertIn(rebuilt.returncode, (0, 1, 2), rebuilt.stderr)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["captionPack"], pack)

    def test_pick_rejects_unfitted_or_unchecked_covers_then_records_one_approved_row(self):
        spec = json.loads((ROOT / "tests/fixtures/spec.en.8slides.json").read_text(encoding="utf-8"))
        spec.update(brand={"slug": self.slug}, mode="fast", ext={"source": "team-script"}, style={"presetId": "creator@1.0"})
        self.spec = self.save("spec.json", spec)
        preset = spec["style"]["presetId"].split("@")[0]
        rows, checks = [], {}
        for row in self.fast:
            head, _, sub = row["cover"].partition("…")
            rows.append({"id": row["id"], "preset": preset, "hero130Px": 18, "counts": {"block": 0, "fix": 0},
                         "arrangement": {"fields": {"headline": head, **({"sub": sub.strip()} if sub else {})}}})
            checks[row["id"]] = dict.fromkeys(("concrete", "reader", "payoff", "open"), True)
        lab = {"mode": "covers", "specId": spec["id"], "rows": rows}
        # Supply the same scoring context as the post, then pick a two-beat cover from the actual offer.
        spec.update(intent="save", awareness="problem")
        self.save("spec.json", spec)
        kept = [r for r in rows if r["id"].startswith(("P6", "P1", "P3"))]
        lab["rows"] = kept
        pick = next(k for k in self.score(self.fast, "fast", "--lab", self.save("lab.json", lab), "--preset", preset)[1]["top3"] if k.startswith("P1"))
        flags = ("--spec", self.spec, "--brand", self.brand, "choose-hook", "--batch", self.root/"batch.json", "--lab", self.root/"lab.json",
                 "--pick", pick, "--checks", self.root/"checks.json", "--format", "json")
        checks[pick]["reader"] = False
        self.save("checks.json", checks)
        before = self.spec.read_bytes()
        result = run(CREATE/"spec_edit.py", *flags)
        self.assertEqual(result.returncode, 64, result.stderr)
        self.assertIn("FIX", result.stderr)
        self.assertEqual(before, self.spec.read_bytes())
        checks[pick]["reader"] = True
        self.save("checks.json", checks)
        result = run(CREATE/"spec_edit.py", *flags)
        self.assertIn(result.returncode, (0, 1, 2), result.stderr)
        self.assertIn("PASS", json.loads(result.stdout)["hookCheck"])
        spec = json.loads(self.spec.read_text(encoding="utf-8"))
        winner = spec["hook"]
        self.assertEqual(winner["candidateId"], pick)
        self.assertEqual((winner["source"], winner["templateId"]), ("library", "P1-LIST-number-outcome"))
        self.assertEqual(len({w["family"] for w in [winner, *winner["alternates"]]}), 3)
        self.assertIn("pack", [alt["source"] for alt in winner["alternates"]])
        final_checks = self.save("final-checks.json", {winner["id"]: checks[pick]})
        final = run(CREATE/"spec_edit.py", "--spec", self.spec, "--brand", self.brand, "check-hook",
                    "--checks", final_checks, "--lab", self.root/"lab.json")
        self.assertEqual(final.returncode, 0, final.stderr)
        self.assertEqual(len(final.stdout.splitlines()), 1)
        self.assertIn("PASS", final.stdout)
        history = (BRAND/"brand_io.py", "record-hook", "--dir", self.root, "--slug", self.slug, "--spec", self.spec)
        self.assertNotEqual(run(*history).returncode, 0)
        spec["approvals"]["design"] = {"rev": spec["rev"], "at": "2026-10-01T09:00:00Z"}
        spec["slides"][0]["headline"] = " ==" + spec["slides"][0]["headline"] + "== "
        # The Studio removed the ellipsis at the headline/sub split.
        self.save("spec.json", spec)
        for _ in range(2):
            result = run(*history)
            self.assertEqual(result.returncode, 0, result.stderr)
        b = json.loads(self.brand.read_text(encoding="utf-8"))
        hist = [r for r in b["hooks"]["history"] if r["postId"] == spec["id"]]
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist[0]["hookId"], winner["templateId"])
        _, out = self.score(self.fast)
        self.assertEqual(next(r for r in out["results"] if r["id"] == pick)["penalties"]["similar"], -15)
        spec["slides"][0]["sub"] = "unrelated copy"
        self.save("spec.json", spec)
        self.assertNotEqual(run(*history).returncode, 0)

        # A later Studio alternate is still the selection after the director adds a fill.
        alternate, other = winner["alternates"]
        old = {k: v for k, v in winner.items() if k != "alternates"}
        spec.update(rev=spec["rev"] + 1, hook={**alternate, "alternates": [old, other]})
        for key in ("headline", "sub", "kicker"):
            spec["slides"][0].pop(key, None)
        spec["slides"][0].update(alternate["fitted"])
        self.save("spec.json", spec)
        rebuilt = run(CREATE/"script_to_spec.py", "--spec", self.spec, "--brand", self.brand, "--fill", self.save("fill.json", {}))
        self.assertIn(rebuilt.returncode, (0, 1, 2), rebuilt.stderr)
        self.assertFalse(rebuilt.stderr)
        restored = json.loads(self.spec.read_text(encoding="utf-8"))
        self.assertEqual(restored["hook"], spec["hook"])
        for key in ("headline", "sub", "kicker"):
            self.assertEqual(restored["slides"][0].get(key), alternate["fitted"].get(key))
