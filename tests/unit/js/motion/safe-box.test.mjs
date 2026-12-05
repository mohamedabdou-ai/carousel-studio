// Every shipped recipe, on real covers of every look (Presence with its person included), never scales a word out of the cover's safe box and never cuts one: at every sampled frame each visible
// word lies inside the slide (1 px of tolerance), and inside the camera's clip when the recipe has one. The 2.7x zoom that cut words in a real session is exactly
// what this watches for.
//
// "Visible" is opacity 0.9 or more (the product of the word's and its ancestors' opacities). A word that is itself moved by a track whose `from` is 40 px or more
// away (split's two sides, reorder's displaced words) is exempt until that track has landed: the entrance is the recipe's story and its last frame is checked by the
// loop tests. A camera that moves the whole content layer is never exempt: that is the defect this test exists for.
import fs from "node:fs";
import path from "node:path";
import { openGeometryPage } from "../../../geometry/page.mjs";
import { presenceCatalog } from "../../../mobile-e2e/presence-fixture.mjs";

export const SAFE_BOX_MARGIN = 1;           // px: the slide edge itself (the stamp's slam on a Presence cover comes within 2 px of it, whole)
const skill = path.join(process.cwd(), "plugins/carousel-studio/skills/carousel-design");

export default {
  module: "motion",
  tests: [
    {
      name: "safe box: no recipe on any look shows a word outside the safe box or cut by the camera's clip, at any sampled frame",
      async run(t) {
        const h = await openGeometryPage();
        try {
          for (const chunk of ["paint", "motion", "hf"]) await h.page.addScriptTag({ content: fs.readFileSync(path.join(skill, "runtime/cs-" + chunk + ".js"), "utf8") });
          const base = JSON.parse(fs.readFileSync("tests/cover-baseline/baseline/input/spec.json", "utf8"));
          const r = await h.page.evaluate(async ({ base, margin }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const ids = CS.motion.list({ shippedOnly: true }).map((x) => x.id).filter((id) => id !== "none" && id !== "arrive");
            const out = []; let runs = 0;
            for (const preset of ["creator", "poster", "notebook", "heritage", "interface", "swiss"]) for (const en of [false, true]) for (const lines of [1, 3]) for (const feature of [0, 1]) {
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: preset + "@1.0" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: "western", appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              const headline = (en ? ["3 ==ideas== for a", "stronger cover", "starts here"] : ["٣ أفكار ==جديدة==", "بتغير شغلك", "من أول يوم"]).slice(0, lines).join("\n");
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline, kicker: en ? "For you" : "ليك", ...(feature ? { sub: en ? "An idea worth sharing." : "فكرة تستاهل المشاركة.", media: { slot: "photo", assetId: "motion-photo" } } : {}) };
              spec.assets = [{ id: "motion-photo", kind: "photo", mime: "image/svg+xml", ref: "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"><rect width="400" height="200" fill="#888"/></svg>') }];
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              const slide = el.getBoundingClientRect(), k = slide.width / el.offsetWidth;
              const box = (n) => { const b = n.getBoundingClientRect(); return { x: (b.left - slide.left) / k, y: (b.top - slide.top) / k, w: b.width / k, h: b.height / k }; };
              const words = Array.from(el.querySelectorAll(".w"));
              for (const id of ids) {
                const seconds = preset === "creator" ? 5 : 6;
                const tl = CS.motion.build(el, { recipe: id, seconds, seed: 7 }); runs++;
                let x0 = margin, x1 = 1080 - margin, y0 = margin, y1 = 1440 - margin;
                if (tl.contentClip) { const c = tl.contentClip; x0 = Math.max(x0, c.x); x1 = Math.min(x1, c.x + c.w); y0 = Math.max(y0, c.y); y1 = Math.min(y1, c.y + c.h); }
                // words that travel in from beyond the slide are exempt until their track has landed
                const exempt = new Map();
                tl.tracks.filter((x) => x.from && (Math.abs(x.from.x || 0) >= 40 || Math.abs(x.from.y || 0) >= 40)).forEach((x) => {
                  const end = x.t1 + (x.then || []).reduce((s, y) => s + y.dt, 0);
                  el.querySelectorAll(x.sel).forEach((n) => { if (n.matches(".w, mark.cs-em")) words.forEach((w) => { if (n === w || n.contains(w)) exempt.set(w, Math.max(exempt.get(w) || 0, end)); }); });
                });
                const ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
                const bad = []; let worst = 0, maxScale = 1;
                for (let i = 0; i < tl.frames; i += 4) {
                  const time = i / 30; ctrl.seek(time);
                  const layer = el.querySelector('[data-m-layer="content"]');
                  if (layer) { const m = getComputedStyle(layer).transform; if (m && m !== "none") maxScale = Math.max(maxScale, new DOMMatrix(m).a); }
                  for (const w of words) {
                    if (time < (exempt.get(w) || 0)) continue;
                    let a = 1; for (let n = w; n && n !== el; n = n.parentElement) a *= parseFloat(getComputedStyle(n).opacity);
                    if (a < 0.9) continue;
                    const b = box(w), over = Math.max(x0 - b.x, b.x + b.w - x1, y0 - b.y, b.y + b.h - y1);
                    if (over > 0.5) { worst = Math.max(worst, over); if (bad.length < 2) bad.push([+time.toFixed(2), w.textContent, Math.round(over)]); }
                  }
                }
                ctrl.destroy();
                if (bad.length) out.push(`${preset}/${en ? "en" : "ar"}/${lines}l/${feature ? "pic" : "bare"}/${id}/${seconds}s worst ${Math.round(worst)}px ${JSON.stringify(bad)} scale ${maxScale.toFixed(2)}`);
              }
              deck.dispose();
            }
            return { out, runs };
          }, { base, margin: SAFE_BOX_MARGIN });
          t.gte(r.runs, 6 * 2 * 2 * 2 * 13, "the check really ran over every recipe, look, language, size and picture");
          t.eq(r.out, [], "words outside the safe box or cut by the camera");
          // the Presence look with its person: every recipe the look offers a person cover, `arrive` included
          const showcase = { ...structuredClone(base), assets: base.assets || [], sources: base.sources || [] };
          const presence = await h.page.evaluate(async ({ base, presenter, margin }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const preset = CS.core.registry.getPreset("presence"), ids = preset.motion.allowed.filter((id) => preset.motion.presenterExcluded.indexOf(id) < 0 && id !== "none");
            const out = []; let runs = 0;
            for (const [en, headline] of [[false, "٣ أفكار ==جديدة==\nبتغير شغلك"], [true, "3 ==ideas== for a\nstronger cover"]]) for (const seconds of [5, 6]) {
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: "presence@1.0", metaLabel: "Claude" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: "western", appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              spec.assets = [...(spec.assets || []).filter((a) => a.id !== presenter.id), presenter];
              spec.cover = { ...(spec.cover || {}), presenter: { assetId: presenter.id, treatment: "cutout" } };
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline, sub: en ? "An idea" : "فكرة", variant: "presenter" };
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              const slide = el.getBoundingClientRect(), k = slide.width / el.offsetWidth, words = Array.from(el.querySelectorAll(".w"));
              for (const id of ids) {
                const tl = CS.motion.build(el, { recipe: id, seconds, seed: 7 }); runs++;
                let x0 = margin, x1 = 1080 - margin, y0 = margin, y1 = 1440 - margin;
                if (tl.contentClip) { const c = tl.contentClip; x0 = Math.max(x0, c.x); x1 = Math.min(x1, c.x + c.w); y0 = Math.max(y0, c.y); y1 = Math.min(y1, c.y + c.h); }
                const exempt = new Map();
                tl.tracks.filter((x) => x.from && (Math.abs(x.from.x || 0) >= 40 || Math.abs(x.from.y || 0) >= 40)).forEach((x) => {
                  const end = x.t1 + (x.then || []).reduce((s, y) => s + y.dt, 0);
                  el.querySelectorAll(x.sel).forEach((n) => { if (n.matches(".w, mark.cs-em")) words.forEach((w) => { if (n === w || n.contains(w)) exempt.set(w, Math.max(exempt.get(w) || 0, end)); }); });
                });
                const ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready; const bad = [];
                for (let i = 0; i < tl.frames; i += 4) {
                  const time = i / 30; ctrl.seek(time);
                  for (const w of words) {
                    if (time < (exempt.get(w) || 0)) continue;
                    let a = 1; for (let n = w; n && n !== el; n = n.parentElement) a *= parseFloat(getComputedStyle(n).opacity);
                    if (a < 0.9) continue;
                    const b = w.getBoundingClientRect(), r = { x: (b.left - slide.left) / k, y: (b.top - slide.top) / k, w: b.width / k, h: b.height / k }, over = Math.max(x0 - r.x, r.x + r.w - x1, y0 - r.y, r.y + r.h - y1);
                    if (over > 0.5 && bad.length < 2) bad.push([+time.toFixed(2), w.textContent, Math.round(over)]);
                  }
                }
                ctrl.destroy(); if (bad.length) out.push(`presence/${en ? "en" : "ar"}/${id}/${seconds}s ${JSON.stringify(bad)}`);
              }
              deck.dispose();
            }
            return { out, runs, ids };
          }, { base: showcase, presenter: presenceCatalog(showcase).assets.find((a) => a.id === "demo-presenter"), margin: SAFE_BOX_MARGIN });
          t.ok(presence.ids.includes("arrive"), "arrive is in the Presence run: " + presence.ids);
          t.gte(presence.runs, 4 * presence.ids.length, "the Presence run really ran");
          t.eq(presence.out, [], "Presence: words outside the safe box or cut by the camera");
        } finally { await h.close(); }
      }
    }
  ]
};
