#!/usr/bin/env python3
"""Build Studio and Brand Home pages for browser tests, with the stub engine standing in for the engine chunks.

The pages use the real runtime/cs-ui.js, cs-brandbook.js, studio.css, templates (primitives.css included), presets, fonts and rule data of the
skill. Only the engine chunks (core, qa, paint, motion, hf, mp4, export) are replaced by tests/unit/js/ui/stub-engine.js, so the UI can be
exercised before and without the real engine. The four chunks of the visual language (art, visual, qa-visual, visual-ui) are blanked in the same
way, so a stub page is the 1.0 page whether or not they have been built yet and its structure (thirteen chunk scripts) does not change at the
integration beat; they are real only with --real-engine, or, for cs-visual-ui alone, with --visual-ui. When fonts/registry.json is missing (the
fonts package has not landed) a registry is generated from the font files.

Usage: python tests/mobile-e2e/build_fixture.py --out DIR [--dialect eg|gulf|levant|msa-white|en] [--spec FILE] [--brand FILE] [--view script|design]
       [--real-engine] [--visual-ui] [--runtime DIR] [--week]
--real-engine keeps the shipped engine chunks (cs-core, cs-qa, cs-paint, ...) instead of the stub, so the same flows run against the real thing.
--visual-ui keeps the real cs-visual-ui.js on a stub page: the items and demo editors (and so the grid and timeline types) work over the stub
engine; the plan section needs CS.visual and stays out until that is real.
--runtime DIR takes the cs-*.js chunks from DIR (a private build: node tools/build.mjs --out DIR) instead of the shipped runtime/, so a package
can look at its own chunk in a browser without touching the shipped files.
Writes DIR/studio.html, DIR/studio-en.html and DIR/brand-home.html (full documents) and prints the folder. --week adds DIR/week.html, the page a
week of posts is reviewed on, DIR/week-2.html, the same page after one slide and one caption were changed (plain coloured pictures), and
DIR/week-3.html, with both posts approved. With --real-engine it also adds DIR/week-live.html: a post whose slides the page draws itself, one of
them designed by hand and changed since.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SKILL = REPO / "plugins" / "carousel-studio" / "skills" / "carousel-design"
STUB = REPO / "tests" / "unit" / "js" / "ui" / "stub-engine.js"
CANON = REPO / "src" / "lib" / "canon.js"                           # the real canonical JSON and hashes: the approval chunk reads CS.core.canon
BOOKCSS = REPO / "src" / "bookcss" / "bookcss.js"                   # the Brand Book stylesheet: it ships in cs-export.js, and cs-brandbook.js reads it at load
STUBBED = ("qa", "paint", "motion", "hf", "mp4", "export")          # engine chunks replaced by an empty module (core carries the stub itself)
VISUAL = ("art", "visual", "qa-visual", "visual-ui")                  # the visual language, IS-1 order; blanked with the stub engine
FAMILIES = {
    "ibm-plex-sans-arabic": ("IBM Plex Sans Arabic", ["arabic"]), "readex-pro": ("Readex Pro", ["arabic", "latin"]), "alexandria": ("Alexandria", ["arabic", "latin"]),
    "playpen-sans-arabic": ("Playpen Sans Arabic", ["arabic"]), "noto-kufi-arabic": ("Noto Kufi Arabic", ["arabic"]), "reem-kufi": ("Reem Kufi", ["arabic"]),
    "el-messiri": ("El Messiri", ["arabic", "latin"]), "noto-sans-arabic": ("Noto Sans Arabic", ["arabic", "latin"]), "cairo": ("Cairo", ["arabic", "latin"]),
    "ibm-plex-sans": ("IBM Plex Sans", ["latin"]), "inter": ("Inter", ["latin"]),
}
STATIC_WEIGHTS = {"Thin": 100, "ExtraLight": 200, "Light": 300, "Regular": 400, "Medium": 500, "SemiBold": 600, "Bold": 700}


def generated_registry(fonts: Path) -> dict:
    families = []
    for folder in sorted(p for p in fonts.iterdir() if p.is_dir()):
        files = []
        for font in sorted(folder.glob("*.ttf")):
            if "[" in font.name:
                files.append({"file": f"{folder.name}/{font.name}", "style": "normal", "wght": [100, 900], "variable": True})
            else:
                weights = [w for suffix, w in STATIC_WEIGHTS.items() if font.stem.endswith("-" + suffix)]
                files.append({"file": f"{folder.name}/{font.name}", "style": "normal", "wght": weights[0] if weights else 400, "variable": False})
        for item in files:
            item["sha256"] = hashlib.sha256((fonts / item["file"]).read_bytes()).hexdigest()
        family, scripts = FAMILIES.get(folder.name, (folder.name, ["arabic"]))
        families.append({"id": folder.name, "family": family, "scripts": scripts, "license": "OFL-1.1", "files": files})
    return {"schemaVersion": 1, "dataVersion": "fixture", "families": families}


def assemble_root(dest: Path, real_engine: bool = False, visual_ui: bool = False, runtime_dir: Path | None = None) -> Path:
    root = dest / "skill"
    for name in ("runtime", "templates", "styles", "data", "schemas", "occasions", "fonts"):
        if (SKILL / name).exists():
            shutil.copytree(SKILL / name, root / name)
    (root / "occasions").mkdir(exist_ok=True)
    if not (root / "occasions" / "index.json").exists():
        (root / "occasions" / "index.json").write_text('{"schemaVersion":1,"packs":[]}', encoding="utf-8")
    fonts = root / "fonts"
    if not (fonts / "registry.json").exists():
        (fonts / "registry.json").write_text(json.dumps(generated_registry(fonts), ensure_ascii=False, indent=1), encoding="utf-8")
    if not (fonts / "coverage.json").exists():
        (fonts / "coverage.json").write_text('{"schemaVersion":1,"families":{}}', encoding="utf-8")
    runtime = root / "runtime"
    runtime.mkdir(exist_ok=True)
    if runtime_dir is not None:
        for chunk in sorted(runtime_dir.glob("cs-*.js")):
            shutil.copyfile(chunk, runtime / chunk.name)
    if real_engine:
        return root
    # The stub is followed by the real src/lib/canon.js (read, not copied), so the real cs-approval.js chunk runs on real hashes.
    canon = '(function () {\n  "use strict";\n  var CS = window.CS;\n' + CANON.read_text(encoding="utf-8") + "\n})();\n"
    # The Brand Book stylesheet is real too (read, not copied): the export chunk is blanked, and the book fails with E_DEP_LOAD without the string it carries.
    bookcss = '(function () {\n  "use strict";\n  var CS = window.CS;\n' + BOOKCSS.read_text(encoding="utf-8") + "\n})();\n"
    (runtime / "cs-core.js").write_text("(function () {\n" + STUB.read_text(encoding="utf-8") + "\n})();\n" + canon + bookcss, encoding="utf-8")
    for name in STUBBED + tuple(n for n in VISUAL if not (visual_ui and n == "visual-ui")):
        (runtime / f"cs-{name}.js").write_text("(function () {})();\n", encoding="utf-8")
    return root


def demo_brand(path: str, tmp: Path) -> str:
    """The example brand keeps its stock handle and name on purpose (gate B2 refuses them in a post, so a copy of the example cannot ship).
    The test pages need a brand a post may carry, so they get a copy whose header strings are real-looking."""
    brand = json.loads(Path(path).read_text(encoding="utf-8"))
    swaps = {"handle": {"@yourbrand": "@content.lab.demo"}, "name": {"براند تجريبي": "معمل المحتوى"}}
    changed = False
    for key, table in swaps.items():
        if brand.get(key) in table:
            brand[key] = table[brand[key]]
            changed = True
    if not changed:
        return path
    target = tmp / "brand.demo.json"
    target.write_text(json.dumps(brand, ensure_ascii=False), encoding="utf-8")
    return str(target)


def build(root: Path, out: Path, args: list[str]) -> None:
    command = [sys.executable, str(SKILL / "scripts" / "build_studio.py"), "--skill-root", str(root), "--no-validate", "--standalone", "--out", str(out), "--format", "json", *args]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", env=os.environ.copy())
    if result.returncode != 0:
        raise SystemExit(f"build failed ({result.returncode}): {result.stderr.strip()}")


def picture(file: Path, colour: tuple[int, int, int]) -> str:
    """A slide of one colour. Returns the name the page gives a picture: a hash of its bytes."""
    w, h = 270, 360
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    file.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress((b"\0" + bytes(colour) * w) * h)) + chunk(b"IEND", b""))
    return hashlib.sha256(file.read_bytes()).hexdigest()[:16]


BY_HAND = {"html": '<div class="f-root"><h2 class="f-title" data-field="title"></h2><ul><li data-field="body"></li></ul></div>',
           "css": ".f-root{display:flex;flex-direction:column;gap:40px}.f-title{margin:0;font-size:96px;color:var(--cs-accent)}"}


def build_live_week(tmp: Path, out: Path, brand: str, spec: str) -> None:
    """The first post has pictures. The page draws the second one: its fourth slide is designed by hand, and its words and its rules are not what they were."""
    old = json.loads(Path(spec).read_text(encoding="utf-8"))
    old["slides"][3].update(free=BY_HAND, title="أداة ==الكتابة==")
    now = json.loads(json.dumps(old))
    now["slides"][3]["body"] = "كابشن بلهجتك من ملاحظاتك."
    now["slides"][3]["free"]["css"] = BY_HAND["css"].replace("96px", "72px")
    for name, data in (("old", old), ("now", now)):
        (tmp / f"{name}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    picture(tmp / "one.png", (40, 90, 120))
    slides = [{"id": s["id"], "alt": f"سلايد {s['n']}"} for s in now["slides"]]
    slides[3].update(was="0123456789abcdef", note="أقصر")
    pack, row = now["captionPack"], {"v": "v1", "when": "8:30 بالليل"}
    caption = "\n\n".join([pack["firstLine"] + "\n" + pack["keywordLine"], pack["body"], pack["cta"], " ".join(pack["hashtags"])])      # as it will be posted
    posts = [{**row, "slot": "w5-1", "day": "الأحد 27", "title": "بوست بصوره", "caption": {"text": "أول سطر"}, "ok": True, "slides": [{"id": "s01", "alt": "الغلاف", "file": str(tmp / "one.png")}]},
             {**row, "slot": "w5-2", "day": "الثلاثاء 29", "title": "بوست الصفحة بترسمه", "caption": {"before": f"الكابشن ({len(caption)} حرف):", "text": caption}, "slides": slides, "spec": str(tmp / "now.json"), "old": str(tmp / "old.json")}]
    (tmp / "live.json").write_text(json.dumps({"week": "2026-12-26", "round": 2, "dates": "27 إلى 29 ديسمبر", "posts": posts}, ensure_ascii=False), encoding="utf-8")
    build(SKILL, out / "week-live.html", ["--week", str(tmp / "live.json"), "--brand", brand, "--ui-dialect", "eg"])


def build_week(tmp: Path, out: Path, brand: str) -> None:
    """Two posts of three slides, then the second round: the second slide and the caption of the second post are not what they were."""
    posts = []
    for number, (slot, day) in enumerate((("w5-1", "الأحد 27"), ("w5-2", "الثلاثاء 29"))):
        slides = []
        for n in range(3):
            file = tmp / f"{slot}-{n + 1}.png"
            picture(file, (40 + 60 * n, 90 + 80 * number, 120))
            slides.append({"id": f"s0{n + 1}", "alt": f"سلايد {n + 1}", "file": str(file)})
        posts.append({"slot": slot, "v": f"v{number}", "day": day, "when": "8:30 بالليل", "title": f"عنوان بوست {day}", "caption": {"before": "الحساب: @demo", "text": "أول سطر\nوآخر سطر"}, "slides": slides})
    week, file = {"week": "2026-12-26", "round": 1, "dates": "27 إلى 29 ديسمبر", "posts": posts}, tmp / "week.json"
    file.write_text(json.dumps(week, ensure_ascii=False), encoding="utf-8")
    build(SKILL, out / "week.html", ["--week", str(file), "--brand", brand, "--ui-dialect", "eg"])
    changed = posts[1]["slides"][1]
    changed.update(was=hashlib.sha256(Path(changed["file"]).read_bytes()).hexdigest()[:16], note="كبّر الرقم", file=str(tmp / "new.png"))
    picture(tmp / "new.png", (200, 60, 60))
    posts[1].update(v="v2", caption={"before": "الحساب: @demo", "text": "أول سطر", "was": "أول سطر\nوآخر سطر", "note": "شيل آخر سطر"})
    posts[0]["ok"] = True
    file.write_text(json.dumps({**week, "round": 2}, ensure_ascii=False), encoding="utf-8")
    build(SKILL, out / "week-2.html", ["--week", str(file), "--brand", brand, "--ui-dialect", "eg"])
    for key in ("was", "note"):
        changed.pop(key)
        posts[1]["caption"].pop(key)
    posts[1]["ok"] = True
    file.write_text(json.dumps({**week, "round": 2}, ensure_ascii=False), encoding="utf-8")
    build(SKILL, out / "week-3.html", ["--week", str(file), "--brand", brand, "--ui-dialect", "eg"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True)
    parser.add_argument("--dialect", default="eg")
    parser.add_argument("--spec", default=str(REPO / "docs" / "examples" / "spec.example.json"))
    parser.add_argument("--brand", default=str(REPO / "docs" / "examples" / "brand.example.json"))
    parser.add_argument("--plan", default=str(REPO / "docs" / "examples" / "plan.example.json"))
    parser.add_argument("--view", default="script", choices=["script", "design"])
    parser.add_argument("--real-engine", action="store_true", help="use the shipped engine chunks instead of the stub")
    parser.add_argument("--visual-ui", action="store_true", help="with the stub engine, keep the real cs-visual-ui.js (items and demo editors) instead of blanking it")
    parser.add_argument("--runtime", help="take the cs-*.js chunks from this folder (a private build) instead of the shipped runtime/")
    parser.add_argument("--week", action="store_true", help="also write the page a week of posts is reviewed on")
    options = parser.parse_args()
    out = Path(options.out)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cs-fixture-") as tmp:
        root = assemble_root(Path(tmp), options.real_engine, options.visual_ui, Path(options.runtime) if options.runtime else None)
        options.brand = demo_brand(options.brand, Path(tmp))
        common = ["--spec", options.spec, "--brand", options.brand, "--view", options.view]
        build(root, out / "studio.html", common + ["--ui-dialect", options.dialect])
        build(root, out / "studio-en.html", common + ["--ui-dialect", "en"])
        build(root, out / "brand-home.html", ["--brand-home", "--brand", options.brand, "--plan", options.plan, "--ui-dialect", options.dialect])
        if options.week:
            build_week(Path(tmp), out, options.brand)
            if options.real_engine:
                build_live_week(Path(tmp), out, options.brand, options.spec)
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
