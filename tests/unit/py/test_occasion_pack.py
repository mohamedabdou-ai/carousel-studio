"""The Ramadan 1448 occasion pack (carousel-design/occasions/ramadan-2027): data, lint, dates, plan offer and the built page."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SKILLS = REPO / "plugins" / "carousel-studio" / "skills"
DESIGN = SKILLS / "carousel-design"
PLAN = SKILLS / "content-plan"
PACK = DESIGN / "occasions" / "ramadan-2027"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")


def run(args, **kw):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, encoding="utf-8", **{"env": ENV, **kw})


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class PackData(unittest.TestCase):
    def setUp(self):
        self.pack = load(PACK / "pack.json")

    def test_registered_and_valid(self):
        index = load(DESIGN / "occasions" / "index.json")
        self.assertEqual([p["id"] for p in index["packs"]], ["ramadan-2027"])
        self.assertEqual(index["packs"][0]["names"], self.pack["names"])
        r = run([DESIGN / "scripts" / "validate.py", "occasion", PACK / "pack.json", "--format", "json"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run([DESIGN / "scripts" / "preset_lint.py", "--occasion", PACK])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_overlay_is_palette_only_and_every_look_is_allowed(self):
        ov = self.pack["overlay"]
        self.assertEqual(ov["allowedKeys"], ["roles.accent2"])
        self.assertNotIn("presetsAllowed", ov)          # every look, including later ones

    def test_dates_come_from_the_calendar(self):
        out = run([PLAN / "scripts" / "calendar.py", "occasions", "--from", "2027-02-01", "--to", "2027-03-20", "--format", "json"])
        self.assertEqual(out.returncode, 0, out.stderr)
        data = json.loads(out.stdout)
        occ = {o["id"]: o for o in data.get("occasions", data)}
        for moment, cal_id in (("ramadan", "ramadan-2027"), ("eid-al-fitr", "eid-al-fitr-2027")):
            rows = [d for d in self.pack["dates"] if d["moment"] == moment]
            self.assertTrue(rows)
            for d in rows:
                self.assertEqual((d["start"], d["end"]), (occ[cal_id]["start"], occ[cal_id]["end"]), moment)
                self.assertEqual(d["confidence"], "±1d")
                self.assertEqual(d["rule"], "hijri")
        self.assertEqual(occ["ramadan-2027"]["start"], "2027-02-08")
        self.assertEqual(occ["ramadan-2027"].get("pack"), "ramadan-2027")
        self.assertEqual(occ["eid-al-fitr-2027"].get("pack"), "ramadan-2027")

    def test_greetings_in_every_dialect_and_no_religious_text(self):
        kit = self.pack["copyKit"]
        for key in ("greetings", "eidGreetings"):
            self.assertEqual(sorted(kit[key]), sorted(DIALECTS), key)
        text = json.dumps(kit, ensure_ascii=False)
        # sensitivities.md: plain greetings only; no verse, no invocation formulas, no Shahada
        for banned in ("قال الله", "﴿", "بسم الله", "لا إله", "صلى الله", "آية"):
            self.assertNotIn(banned, text.replace("لا تربط عرضًا تجاريًا بالصيام أو الصلاة، ولا تستخدم آية أو دعاء للترويج.", ""))
        s = self.pack["sensitivities"]
        for flag in ("noQuranOnPromo", "noShahada", "noSaudiFlagOnPromo", "noKaabaForSelling", "noDisputedMaps"):
            self.assertTrue(s[flag], flag)
        self.assertEqual(s["term"], "الخليج العربي")

    def test_ornament_is_vector_and_scoped(self):
        css = (PACK / "decor.css").read_text(encoding="utf-8")
        bare = css.replace("http://www.w3.org/2000/svg", "")        # the SVG namespace is not a network reference
        self.assertNotRegex(bare, r"https?:|@import|<script|filter\s*:|mask|animation")
        for sel in re.findall(r"([^{}]+)\{[^{}]*\}", re.sub(r"/\*.*?\*/", "", css, flags=re.S)):
            for part in sel.split(","):
                self.assertIn('[data-occasion="ramadan-2027"]', part, part)
        self.assertLess(len(css.encode("utf-8")), 64 * 1024)
        # the motif files are the gold drawings inside the sheet
        for name in self.pack["overlay"]["motifs"]:
            svg = (PACK / name).read_text(encoding="utf-8").strip()
            enc = svg.replace("%", "%25").replace("<", "%3C").replace(">", "%3E").replace("#", "%23")
            self.assertIn(enc, css, name)
            self.assertNotRegex(svg, r"<text|<image|href=")


class PlanOffer(unittest.TestCase):
    def month(self, month):
        brand = REPO / "tests" / "fixtures" / "brand.eg.creator.json"
        with tempfile.TemporaryDirectory() as tmp:            # plan.py writes plan-YYYY-MM.json into the working folder
            r = run([PLAN / "scripts" / "plan.py", "new", "--brand", brand, "--month", month, "--format", "json"], cwd=tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        return data.get("plan", data)

    def test_slots_inside_the_range_name_the_pack(self):
        plan = self.month("2027-03")
        by_date = {s["date"]: s for s in plan["slots"]}
        packed = [d for d, s in by_date.items() if s.get("pack")]
        self.assertTrue(packed)
        for d in packed:
            self.assertEqual(by_date[d]["pack"], "ramadan-2027")
            self.assertTrue("2027-02-08" <= d <= "2027-03-11", d)
        for d, s in by_date.items():
            if d > "2027-03-11":
                self.assertNotIn("pack", s)

    def test_other_months_and_years_offer_nothing(self):
        for m in ("2027-06", "2026-03"):
            self.assertFalse([s for s in self.month(m)["slots"] if s.get("pack")], m)


class BuiltPage(unittest.TestCase):
    def test_page_carries_the_pack_and_its_sheet(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "studio.html"
            spec = REPO / "tools" / "examples" / "showcase.spec.json"
            r = run([DESIGN / "scripts" / "build_studio.py", "--spec", spec, "--view", "design", "--standalone", "--out", out], env=dict(ENV, CS_ALL_PRESETS="1"))
            self.assertEqual(r.returncode, 0, r.stderr)
            html = out.read_text(encoding="utf-8")
            self.assertIn('<style data-cs-decor="occasion-ramadan-2027" data-cs-slide-css>', html)
            m = re.search(r'<script type="application/json" id="cs-occasions">(.*?)</script>', html, re.S)
            self.assertEqual([p["id"] for p in json.loads(m.group(1))], ["ramadan-2027"])


if __name__ == "__main__":
    unittest.main()
