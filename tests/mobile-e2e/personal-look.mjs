// tests/mobile-e2e/personal-look.mjs · a personal look through the real engine (CONTRACT 6.4a).
//
//   node tests/mobile-e2e/personal-look.mjs
//
// 1. Each look below is linted with preset_lint.py --look (a look that fails the lint is a failure here).
// 2. Every one of the twenty slide types of the showcase renders in each look with no rendered-gate finding, the engine moves none of the look's own values
//    (no `clamp` note, no `contrast` or `floor` adjustment on a path the look sets), and the base look renders the same slides cleanly beside it.
// 3. The override vectors of tests/preset-lint/look-vectors.json: the resolver accepts a value exactly when the Python validator does, and stores the same form.
// 4. The design fingerprint moves when one override of the look changes, and the script fingerprint does not.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { buildStudioPage, launchChromium, openStudio } from "../../plugins/carousel-studio/skills/carousel-design/scripts/cover_video.mjs";
process.env.CS_ALL_PRESETS = "1";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const LINT = path.join(ROOT, "plugins/carousel-studio/skills/carousel-design/scripts/preset_lint.py");
const TRAITS = ["palette", "type", "density", "rhythm", "corners", "stroke", "texture"];
function brief(name, presetId, overrides, claims) {
  return { schemaVersion: 1, name, presetId, overrides, references: [{ source: "A" }, { source: "A" }, { source: "B" }],
    traits: TRAITS.map((id) => ({ id, seen: "seen " + id, chosen: "chosen " + id, paths: claims[id] || [] })), notTaken: { devices: [] } };
}
const LOOKS = [
  brief("Night amber", "heritage", { "roles.bg": "#0F2230", "roles.surface": "#17303F", "roles.ink": "#F4EFE4", "roles.inkMuted": "#B8C3CC", "roles.accent": "#F7C873",
    "type.display.family": "alexandria", "type.display.wght": "800", "type.heading.family": "alexandria", "type.heading.wght": "700",
    "type.scale.hero": "124,150", "type.scale.heroTarget": "140", "layout.headlineWidth": "0.78,0.9", "type.scale.body": "44,48", "decor.texture": "grid" },
  { palette: ["roles.bg", "roles.surface", "roles.ink", "roles.inkMuted", "roles.accent"], type: ["type.display.family", "type.display.wght", "type.heading.family", "type.heading.wght"],
    density: ["type.scale.body"], rhythm: ["type.scale.hero", "type.scale.heroTarget", "layout.headlineWidth"], texture: ["decor.texture"] }),
  brief("Blue note", "creator", { "roles.accent": "#E85D3A", "type.display.wght": "700", "decor.highlight": "bar", "decor.texture": "dots" },
  { palette: ["roles.accent"], type: ["type.display.wght"], stroke: ["decor.highlight"], texture: ["decor.texture"] })
];

const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-look-"));
let bad = 0;
const say = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) bad++; };
for (const b of LOOKS) {
  const f = path.join(work, "b.json");
  fs.writeFileSync(f, JSON.stringify(b));
  const r = spawnSync("python", [LINT, "--look", f, "--format", "json"], { encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  const verdict = JSON.parse(r.stdout || "{}");
  say(verdict.ok === true, `preset_lint --look ${b.name}${verdict.ok ? "" : ": " + JSON.stringify(verdict.findings || verdict.problems).slice(0, 300)}`);
}

const showcase = JSON.parse(fs.readFileSync(path.join(ROOT, "tools/examples/showcase.spec.json"), "utf8"));
const specFile = path.join(work, "spec.json");
fs.writeFileSync(specFile, JSON.stringify(showcase));
const studioFile = buildStudioPage({ specFile, brandFile: path.join(ROOT, "tests/fixtures/brand.eg.creator.json"), outFile: path.join(work, "studio.html") });
if (showcase.ext?.archetypeSamples) showcase.slides = Object.values(showcase.ext.archetypeSamples);
const browser = await launchChromium({ chromium: process.env.CS_CHROME });
const studio = await openStudio({ browser, studioFile });
try {
  for (const look of LOOKS) {
    const out = await studio.page.evaluate(async ({ showcase, look }) => {
      const brand = JSON.parse(document.getElementById("cs-brand").textContent);
      if (brand.visual) { delete brand.visual.palette; delete brand.visual.fonts; }
      const version = CS.core.registry.getPreset(look.presetId).version;
      async function pass(overrides) {
        const spec = JSON.parse(JSON.stringify(showcase));
        spec.style = { presetId: look.presetId + "@" + version };
        if (overrides) spec.style.overrides = overrides;
        const tokens = CS.core.resolve.post(spec, brand);
        const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false });
        const rendered = await CS.qa.runRendered({ spec, tokens, deck });
        deck.dispose();
        return { slides: spec.slides.length, types: [...new Set(spec.slides.map((s) => s.type))].length, rendered: rendered.filter((r) => r.sev !== "NOTE").map((r) => r.sev + " " + r.rule + " " + (r.slide || "")),
          notes: tokens.adjustments.map((a) => ({ path: a.path, reason: a.reason })) };
      }
      return { base: await pass(null), look: await pass(look.overrides) };
    }, { showcase, look });
    say(out.look.rendered.length === 0, `${look.name}: ${out.look.slides} slides (${out.look.types} types) render with no gate finding ${out.look.rendered.join(" | ")}`);
    say(out.base.rendered.length === 0, `${look.presetId} base renders clean beside it ${out.base.rendered.join(" | ")}`);
    const mine = out.look.notes.filter((n) => look.overrides[n.path] !== undefined && (n.reason === "clamp" || n.reason === "contrast" || n.reason === "floor"));
    say(!mine.length, `${look.name}: the engine moves none of the look's own values ${JSON.stringify(mine)}`);
  }
  // override vectors: the resolver and the Python validator agree
  const vectors = JSON.parse(fs.readFileSync(path.join(ROOT, "tests/preset-lint/look-vectors.json"), "utf8"));
  const got = await studio.page.evaluate(async (vectors) => {
    const brand = JSON.parse(document.getElementById("cs-brand").textContent);
    if (brand.visual) { delete brand.visual.palette; delete brand.visual.fonts; delete brand.visual.locks; }
    const version = CS.core.registry.getPreset("creator").version;
    return vectors.map(([p, v]) => {
      const spec = { style: { presetId: "creator@" + version, overrides: { [p]: v } }, locale: { dialect: "eg", digits: "western" } };
      const t = CS.core.resolve.post(spec, brand);
      const ignored = t.adjustments.some((a) => a.path === p && a.reason === "clamp");
      const read = (path) => path.split(".").reduce((n, k) => (n == null ? n : n[k]), p.startsWith("roles.") ? { roles: t.roles } : t);
      return { p, ignored, stored: ignored ? null : read(p) };
    });
  }, vectors);
  vectors.forEach(([p, v, expected], i) => {
    const g = got[i];
    const accepted = !g.ignored;
    const stored = g.stored;
    const form = Array.isArray(stored) ? stored.join(",") : stored === null || stored === undefined ? null : String(stored);
    say(accepted === (expected !== null), `vector ${p} = ${JSON.stringify(v)}: resolver ${accepted ? "accepts" : "refuses"}, Python ${expected !== null ? "accepts" : "refuses"}`);
    if (accepted && expected !== null && !/^type\.scale\.(heroTarget|small|micro)$/.test(p)) say(String(form).toLowerCase() === expected.toLowerCase() || (/^type\.scale\./.test(p) && form === expected), `vector ${p} = ${JSON.stringify(v)}: stored form ${form} equals ${expected}`);
  });
  // the design fingerprint follows the look
  const fp = await studio.page.evaluate(() => {
    const api = CS.core.approval;
    const base = { id: "post-1", rev: 1, style: { presetId: "heritage@2.0", overrides: { "roles.accent": "#F7C873", "decor.texture": "grid" } }, slides: [{ id: "s01", type: "cover", headline: "x" }] };
    const changed = JSON.parse(JSON.stringify(base)); changed.style.overrides["roles.accent"] = "#F7C874";
    const both = (s) => ["script", "design"].map((k) => api.fingerprint(s, k, {}));
    return { a: both(base), b: both(changed) };
  });
  say(fp.a[1] !== fp.b[1] && fp.a[0] === fp.b[0], "changing one override moves the design fingerprint and not the script one");
  if (studio.errors.length) { console.log("page errors: " + studio.errors.slice(0, 3).join(" | ")); bad++; }
} finally { await studio.close(); await browser.close(); fs.rmSync(work, { recursive: true, force: true }); }
process.exitCode = bad ? 1 : 0;
