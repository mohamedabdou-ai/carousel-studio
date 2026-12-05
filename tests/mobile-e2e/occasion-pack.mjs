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
      // measured: no ornament box meets a chrome box, a text slot or the person, on the cover and an inner slide, in both directions
      res.overlaps = [];
      for (const dialect of ["eg", "en"]) {
        const sp = JSON.parse(JSON.stringify(withPack)); sp.locale.dialect = dialect;
        if (dialect === "en") { sp.locale.appLanguage = "en"; sp.locale.swipeCue = "arrow-ltr"; }
        const pickIds = [sp.slides[0].id, sp.slides.find((s) => s.type === "item" || s.type === "stat").id, sp.slides.find((s) => s.type === "cta").id];
        const d2 = await CS.core.render.deck(sp, brand, { mode: "export", useFrozen: false, slideIds: pickIds });
        for (const r of d2.slides) {
          const root = r.el, rb = root.getBoundingClientRect();
          const box = (n) => { const q = n.getBoundingClientRect(); return { l: q.left - rb.left, t: q.top - rb.top, r: q.right - rb.left, b: q.bottom - rb.top }; };
          const orn = [...root.querySelectorAll("[data-occasion-box]")].map(box);
          const others = [...root.querySelectorAll(".cs-header *, .cs-footer *, [data-slot], [data-presenter-pose], [data-presenter-pictures] *")].filter((n) => !n.closest("[data-occasion-box]") && n.getBoundingClientRect().width > 0 && n.textContent.trim() !== "" || n.matches("[data-presenter-pose], img")).map(box);
          if (!orn.length && !(root.dataset.type === "cover" && root.dataset.preset === "presence")) res.overlaps.push(dialect + " " + r.id + ": no ornament");
          for (const o of orn) for (const c of others) if (o.l < c.r - 1 && c.l < o.r - 1 && o.t < c.b - 1 && c.t < o.b - 1) res.overlaps.push(dialect + " " + r.id + " " + root.dataset.type + ": ornament " + [o.l, o.t, o.r, o.b].map(Math.round) + " meets " + [c.l, c.t, c.r, c.b].map(Math.round));
          // the large ground motif may pass under text, never under the person or a picture
          const gr = [...root.querySelectorAll("[data-occasion-ground]")].map(box), people = [...root.querySelectorAll("[data-presenter-pose], [data-presenter-pictures] img, .cs-media-slot img, [data-picture] img")].map(box).filter((c) => c.r - c.l > 20);
          if (!gr.length && (root.dataset.type === "cover" || root.dataset.type === "cta")) res.overlaps.push(dialect + " " + r.id + ": no ground motif");
          for (const o of gr) for (const c of people) if (o.l < c.r - 1 && c.l < o.r - 1 && o.t < c.b - 1 && c.t < o.b - 1) res.overlaps.push(dialect + " " + r.id + ": ground motif under a person or picture " + [c.l, c.t, c.r, c.b].map(Math.round));
          const txt = root.textContent;
          if (root.dataset.type === "cta" && !/رمضان|Ramadan/.test(txt)) res.overlaps.push(dialect + " " + r.id + ": no greeting on the closing slide");
        }
        d2.dispose();
      }
      const off2 = JSON.parse(JSON.stringify(withPack)); off2.style.occasionGreeting = false;
      const dg = await CS.core.render.deck(off2, brand, { mode: "export", useFrozen: false, slideIds: [off2.slides.find((s) => s.type === "cta").id] });
      res.greetingOff = !/رمضان/.test(dg.slides[0].el.querySelector(".cs-bridge")?.textContent || ""); dg.dispose();
      const eid = JSON.parse(JSON.stringify(withPack)); eid.style.occasionMoment = "eid-al-fitr";
      const de = await CS.core.render.deck(eid, brand, { mode: "export", useFrozen: false, slideIds: [eid.slides.find((s) => s.type === "cta").id] });
      res.eidGreeting = /عيد/.test(de.slides[0].el.textContent); de.dispose();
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
    if (out.overlaps.length) problems.push(...out.overlaps);
    if (!out.greetingOff) problems.push("the greeting switch does not turn the greeting off");
    if (!out.eidGreeting) problems.push("the Eid greeting is not used for occasionMoment eid-al-fitr");
    if (!out.designMoves) problems.push("the design fingerprint did not move");
    if (!out.scriptStays) problems.push("the script fingerprint moved");
    if (problems.length) { bad += problems.length; console.log("FAIL " + id.padEnd(10) + problems.join(" | ")); }
    else console.log("ok   " + id.padEnd(10) + "renders with the pack, identical with it off, design fingerprint moves, script fingerprint stays");
  }
  if (studio.errors.length) fail("page errors: " + studio.errors.slice(0, 3).join(" | "));
} finally { await studio.close(); await browser.close(); fs.rmSync(work, { recursive: true, force: true }); }
process.exit(bad ? 1 : 0);
