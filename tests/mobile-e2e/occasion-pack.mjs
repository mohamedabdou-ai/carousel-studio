// tests/mobile-e2e/occasion-pack.mjs · the Ramadan pack (occasions/ramadan-2027) through the real engine, on every look.
//
//   node tests/mobile-e2e/occasion-pack.mjs [--dialect eg|en] [--presets a,b]
//
// For each of the seven looks (the held-back ones load with CS_ALL_PRESETS):
//   - the pack is registered in the built page and its ornament sheet is in the page (kept by the serialiser, read by the painter);
//   - a deck of the showcase catalogue with style.occasionId on has data-occasion on every slide and passes the rendered gates (no BLOCK, no FIX);
//   - with the pack off (no occasionId, or null) the slide markup is identical to the markup without the key, and the painted cover is pixel-identical;
//   - with the pack on, the painted cover differs (the ornament is painted by the painter too, not only by the browser);
//   - switching the pack moves the design fingerprint and leaves the script fingerprint where it was.
// Exit 0 = clean.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { buildStudioPage, launchChromium, openStudio } from "../../plugins/carousel-studio/skills/carousel-design/scripts/cover_video.mjs";
import { presenceCatalog } from "./presence-fixture.mjs";
process.env.CS_ALL_PRESETS = "1";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const args = process.argv.slice(2);
const flag = (n) => { const i = args.indexOf("--" + n); return i >= 0 ? args[i + 1] : null; };
const showcase = JSON.parse(fs.readFileSync(path.join(ROOT, "tools/examples/showcase.spec.json"), "utf8"));
if (flag("dialect")) { showcase.locale.dialect = flag("dialect"); if (flag("dialect") === "en") { showcase.locale.appLanguage = "en"; showcase.locale.swipeCue = "arrow-ltr"; } }
const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-occasion-"));
const specFile = path.join(work, "spec.json");
fs.writeFileSync(specFile, JSON.stringify(showcase));
const studioFile = buildStudioPage({ specFile, brandFile: path.join(ROOT, "tests/fixtures/brand.eg.creator.json"), outFile: path.join(work, "studio.html") });
if (showcase.ext?.archetypeSamples) showcase.slides = Object.values(showcase.ext.archetypeSamples);
const browser = await launchChromium({});
const studio = await openStudio({ browser, studioFile });
let bad = 0;
const fail = (m) => { bad++; console.log("FAIL " + m); };
try {
  const page = studio.page;
  const info = await page.evaluate(() => ({
    packs: CS.core.registry.listOccasions().map((o) => o.id),
    sheet: !!document.querySelector('style[data-cs-decor="occasion-ramadan-2027"][data-cs-slide-css]'),
    presets: CS.core.registry.listPresets().map((p) => p.id),
  }));
  if (!info.packs.includes("ramadan-2027")) fail("ramadan-2027 is not registered in the page");
  if (!info.sheet) fail("the ornament sheet is not in the page");
  const ids = flag("presets") ? flag("presets").split(",") : info.presets;
  if (!flag("presets") && ids.length !== 7) fail("expected seven looks, got " + ids.join(","));
  for (const id of ids) {
    const out = await page.evaluate(async ({ showcase, presence, id }) => {
      const brand = JSON.parse(document.getElementById("cs-brand").textContent);
      if (brand.visual) { delete brand.visual.palette; delete brand.visual.fonts; }
      const base = JSON.parse(JSON.stringify(id === "presence" ? presence : showcase));
      base.style.presetId = id + "@" + CS.core.registry.getPreset(id).version;
      const withPack = JSON.parse(JSON.stringify(base)); withPack.style.occasionId = "ramadan-2027";
      const nulled = JSON.parse(JSON.stringify(base)); nulled.style.occasionId = null;
      const html = async (spec) => {
        const post = CS.core.resolve.post(spec, brand);
        return spec.slides.map((s) => CS.core.compose.slide(spec, s, CS.core.resolve.slide(post, s), brand, { mode: "export" }).outerHTML);
      };
      const off = await html(base), offNull = await html(nulled), on = await html(withPack);
      const res = { offSame: off.every((h, i) => h === offNull[i]), onTagged: on.every((h) => /data-occasion="ramadan-2027"/.test(h)), offTagged: off.some((h) => /data-occasion="[^"]/.test(h)) };
      const tokens = CS.core.resolve.post(withPack, brand);
      const deck = await CS.core.render.deck(withPack, brand, { mode: "export", useFrozen: false });
      const rendered = await CS.qa.runRendered({ spec: withPack, tokens, deck });
      res.findings = rendered.filter((r) => r.sev === "BLOCK" || r.sev === "FIX").map((r) => r.sev + " " + r.rule + " " + (r.slide || "") + " " + r.msg.en);
      deck.dispose();
      const paint = async (spec) => {
        const r = await CS.core.render.slide(spec, brand, 0, { mode: "export" });
        const c = await CS.paint.toCanvas(r.el, { scale: 0.25 });
        const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
        let h = 0; for (let i = 0; i < d.length; i += 7) h = (h * 31 + d[i]) | 0;
        r.el.remove();
        return h;
      };
      res.pixOff = await paint(base); res.pixNull = await paint(nulled); res.pixOn = await paint(withPack);
      const A = CS.core.approval, fp = (k, s) => A.fingerprint(s, k, brand);
      res.designMoves = fp("design", base) !== fp("design", withPack);
      res.scriptStays = fp("script", base) === fp("script", withPack);
      return res;
    }, { showcase, presence: presenceCatalog(showcase), id });
    const problems = [];
    if (!out.offSame) problems.push("off (null) markup differs from no key");
    if (out.offTagged) problems.push("a slide carries data-occasion with the pack off");
    if (!out.onTagged) problems.push("a slide lacks data-occasion with the pack on");
    if (out.findings.length) problems.push(...out.findings);
    if (out.pixOff !== out.pixNull) problems.push("painted cover differs with occasionId null");
    if (out.pixOn === out.pixOff) problems.push("the painter does not paint the ornament");
    if (!out.designMoves) problems.push("the design fingerprint did not move");
    if (!out.scriptStays) problems.push("the script fingerprint moved");
    if (problems.length) { bad += problems.length; console.log("FAIL " + id.padEnd(10) + problems.join(" | ")); }
    else console.log("ok   " + id.padEnd(10) + "renders with the pack, identical with it off, design fingerprint moves, script fingerprint stays");
  }
  if (studio.errors.length) fail("page errors: " + studio.errors.slice(0, 3).join(" | "));
} finally { await studio.close(); await browser.close(); fs.rmSync(work, { recursive: true, force: true }); }
process.exit(bad ? 1 : 0);
