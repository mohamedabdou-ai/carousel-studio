// Every shipped recipe, on real covers of every look (Presence with its person included), never cuts what it shows and keeps what it leaves at rest inside the safe box.
//
//  * Never cut: no text element of the story (a headline word, tally's figure, a bubble's text, a label, the kicker, the sub-line) that is readable (0.9 opacity or more) reaches beyond
//    the slide edge, beyond the 4:5 crop (the frames of 4x5/01-cover.mp4 show y 45 to 1395 only), or beyond the recipe's own camera clip. 1 px of tolerance for rounding, no exemption for a
//    travelling element: once it is readable it is whole.
//  * At rest: on frame 0, on the hold and on the last frame every text element lies inside the engine's safeBox (platform-instagram.json: x 34, y 45, 1012 by 1350).
//  * Frames: every frame of every recipe (30 frames a second of a 5 or 6 s loop). Measured here: about 70 s for the 672 runs over the six looks, about 6 s for the Presence run.
//
// What exists today and is not changed by this task is named in KNOWN below with its measured number; the test fails when a recipe goes beyond it, or when a case that is not listed shows any cut.
import fs from "node:fs";
import path from "node:path";
import { openGeometryPage } from "../../../geometry/page.mjs";
import { presenceCatalog } from "../../../mobile-e2e/presence-fixture.mjs";
import { PROBE_SOURCE } from "./safe-probe.mjs";

export const TOLERANCE = 1;                 // px: rounding of the browser's layout, nothing more
// "<rule>/<recipe>[/presence]": the largest overshoot in px measured on the covers of this test, for recipes that shipped before this round.
// An entry is a measurement, not a licence: the motion of a listed recipe is left as it is and the case is in the report (studio-2b3-report.md, "Fix round 1").
export const KNOWN = {
  // split: its two halves slide in from beyond the slide edge at full opacity, so between 0.87 s and 1.67 s a word is cut by the edge while it is readable (measured: first and last offending frame;
  // 427 px at the worst on the 3:4 slide, 307 px on a Presence cover). The slide's own story, shipped in 1.0, not changed here (report, "Fix round 1"). The allowance is for that window only.
  "slide/split": { px: 428, until: 1.7 }, "crop/split": { px: 428, until: 1.7 }, "slide/split/presence": { px: 308, until: 1.7 }, "crop/split/presence": { px: 308, until: 1.7 }
};

const skill = path.join(process.cwd(), "plugins/carousel-studio/skills/carousel-design");
const platform = JSON.parse(fs.readFileSync(path.join(skill, "data/platform-instagram.json"), "utf8"));
const BOXES = { safe: platform.geometry.safeBox, crop: platform.geometry.crop4x5 };       // x 34, y 45, 1012 by 1350 and the 4:5 file's window (x 0, y 45, 1080 by 1350)
const known = (rule, id, presence) => KNOWN[rule + "/" + id + (presence ? "/presence" : "")] || { px: 0, until: -1 };

async function load(h) {
  for (const chunk of ["paint", "motion", "hf"]) await h.page.addScriptTag({ content: fs.readFileSync(path.join(skill, "runtime/cs-" + chunk + ".js"), "utf8") });
  await h.page.addScriptTag({ content: PROBE_SOURCE });
}

function judge(rows, presence) {
  // rows: [{ key, id, res }] -> the cases that cut something beyond tolerance (or beyond what KNOWN lists, in size or in time), the rest-state failures, and the table of worst numbers per rule and recipe
  const bad = [], rest = [], worst = {}, spans = {};
  for (const { key, id, res } of rows) {
    for (const rule of ["slide", "crop", "clip", "slideFig", "cropFig", "clipFig"]) {
      const w = res.worst[rule] || 0, k = rule + "/" + id + (presence ? "/presence" : ""), kn = known(rule, id, presence), sp = res.span[rule];
      worst[k] = Math.max(worst[k] || 0, w);
      if (sp) spans[k] = [Math.min(spans[k] ? spans[k][0] : sp[0], sp[0]), Math.max(spans[k] ? spans[k][1] : sp[1], sp[1])];
      if (w > TOLERANCE && (w > kn.px + 0.01 || (sp && sp[1] > kn.until + 0.001))) bad.push(`${key} ${rule} ${Math.round(w * 10) / 10}px from ${sp && sp[0].toFixed(2)} s to ${sp && sp[1].toFixed(2)} s ${JSON.stringify(res.hits)}`);
    }
    if (res.worst.safe > TOLERANCE) rest.push(`${key} safe box ${Math.round(res.worst.safe * 10) / 10}px ${JSON.stringify(res.restHits)}`);
    else if (res.restHits.length) rest.push(`${key} ${JSON.stringify(res.restHits)}`);
  }
  return { bad, rest, worst, spans };
}

export default {
  module: "motion",
  tests: [
    {
      name: "safe box: no recipe on any look shows a text element cut by the slide edge, the 4:5 crop or the camera's clip, and every text element rests inside the safe box (frame 0, the hold, the last frame)",
      async run(t) {
        const h = await openGeometryPage();
        try {
          await load(h);
          const base = JSON.parse(fs.readFileSync("tests/cover-baseline/baseline/input/spec.json", "utf8"));
          const t0 = Date.now();
          const r = await h.page.evaluate(async ({ base, tol, boxes }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const ids = CS.motion.list({ shippedOnly: true }).map((x) => x.id).filter((id) => id !== "none" && id !== "arrive");
            const rows = [];
            for (const preset of ["creator", "poster", "notebook", "heritage", "interface", "swiss"]) for (const en of [false, true]) for (const lines of [1, 3]) for (const feature of [0, 1]) {
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: preset + "@1.0" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: "western", appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              const headline = (en ? ["3 ==ideas== for a", "stronger cover", "starts here"] : ["٣ أفكار ==جديدة==", "بتغير شغلك", "من أول يوم"]).slice(0, lines).join("\n");
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline, kicker: en ? "For you" : "ليك", ...(feature ? { sub: en ? "An idea worth sharing." : "فكرة تستاهل المشاركة.", media: { slot: "photo", assetId: "motion-photo" } } : {}) };
              spec.assets = [{ id: "motion-photo", kind: "photo", mime: "image/svg+xml", ref: "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"><rect width="400" height="200" fill="#888"/></svg>') }];
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              for (const id of ids) {
                const seconds = preset === "creator" ? 5 : 6;
                const res = await window.__csProbe.run(el, { recipe: id, seconds, every: 1, tol, safe: boxes.safe, crop: boxes.crop, canvas: { w: 1080, h: 1440 } });
                rows.push({ key: `${preset}/${en ? "en" : "ar"}/${lines}l/${feature ? "pic" : "bare"}/${id}/${seconds}s`, id, res });
              }
              deck.dispose();
            }
            return rows;
          }, { base, tol: TOLERANCE, boxes: BOXES });
          const ms = Date.now() - t0;
          const j = judge(r, false);
          if (process.env.CS_PROBE_REPORT) fs.writeFileSync(process.env.CS_PROBE_REPORT, JSON.stringify({ ms, runs: r.length, worst: j.worst, spans: j.spans, bad: j.bad, rest: j.rest, figures: r.filter((x) => x.res.figures).length, zoomClip: r.filter((x) => x.id === "zoom").every((x) => x.res.clip) }, null, 1));
          t.gte(r.length, 6 * 2 * 2 * 2 * 12, "the check really ran over every recipe, look, language, size and picture (" + Math.round(ms / 1000) + " s)");
          t.ok(r.every((x) => x.res.n > 0), "every run saw readable text");
          t.eq(j.bad, [], "a readable text element is cut by the slide edge, the 4:5 crop or the camera's clip");
          t.eq(j.rest, [], "a text element rests outside the safe box");
          t.ok(r.every((x) => x.res.sampled === x.res.frames), "every frame of every run is sampled");
          t.ok(r.filter((x) => x.id === "zoom").length > 0 && r.filter((x) => x.id === "zoom").every((x) => x.res.clip), "zoom runs under its camera clip, so the clip rule really judged it");
          t.gte(r.filter((x) => x.res.figures > 0).length, 6 * 2 * 2 * 2 * 7, "the drawn pieces of the story (bubble, symbols, ring, panels) were judged too");
        } finally { await h.close(); }
      }
    },
    {
      name: "safe box: the probe is not blind: it reports text beyond the slide edge, the 4:5 crop and the camera clip, and ignores what is hidden",
      async run(t) {
        await t.page.addScriptTag({ content: PROBE_SOURCE });
        const r = await t.page.evaluate(() => {
          const el = document.createElement("div"); el.style.cssText = "position:fixed;left:0;top:0;width:1080px;height:1440px;font:40px sans-serif";
          const put = (text, css) => { const n = document.createElement("span"); n.style.cssText = "position:absolute;white-space:nowrap;" + css; n.textContent = text; el.appendChild(n); return n; };
          put("edge", "left:-50px;top:600px"); put("crop", "left:300px;top:10px"); put("clipped", "left:100px;top:700px");
          put("inside", "left:300px;top:700px"); put("faint", "left:-50px;top:900px;opacity:0.5"); put("wiped", "left:-50px;top:1000px;clip-path:inset(0 100% 0 0)");
          const frame = put("framed", "left:300px;top:300px"); frame.dataset.m = "chrome";
          document.body.appendChild(el);
          const items = window.__csProbe.collect(el);
          const bounds = [{ id: "slide", x0: 0, y0: 0, x1: 1080, y1: 1440, chrome: true, tol: 1 }, { id: "crop", x0: 0, y0: 45, x1: 1080, y1: 1395, chrome: true, tol: 1 }, { id: "clip", x0: 200, y0: 0, x1: 900, y1: 1440, chrome: false, tol: 1 }];
          const out = window.__csProbe.look({ el, items, bounds, floor: 0.9 }); el.remove();
          return { n: out.n, worst: out.worst, hits: out.hits.map((h) => h.id + ":" + h.text) };
        });
        t.gte(r.worst.slide, 49, "the word at x -50 is cut by the slide edge: " + JSON.stringify(r));
        t.gte(r.worst.crop, 49, "the word above y 45 is cut by the 4:5 crop (and the edge word with it): " + JSON.stringify(r));
        t.gte(r.worst.clip, 99, "a word left of the camera clip is cut by it: " + JSON.stringify(r));
        t.eq(r.n, 5, "five readable text elements: edge, crop, clipped, inside and the chrome one; the faint and the wiped-away ones are not counted");
      }
    },
    {
      name: "safe box: the Presence look with its person, every recipe it offers a person cover (arrive included), is never cut and rests inside the safe box",
      async run(t) {
        const h = await openGeometryPage();
        try {
          await load(h);
          const base = JSON.parse(fs.readFileSync("tests/cover-baseline/baseline/input/spec.json", "utf8"));
          const showcase = { ...structuredClone(base), assets: base.assets || [], sources: base.sources || [] };
          const rows = await h.page.evaluate(async ({ base, presenter, tol, boxes }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const preset = CS.core.registry.getPreset("presence"), ids = preset.motion.allowed.filter((id) => preset.motion.presenterExcluded.indexOf(id) < 0 && id !== "none");
            const out = [];
            for (const [en, headline] of [[false, "٣ أفكار ==جديدة==\nبتغير شغلك"], [true, "3 ==ideas== for a\nstronger cover"]]) for (const seconds of [5, 6]) {
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: "presence@1.0", metaLabel: "Claude" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: "western", appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              spec.assets = [...(spec.assets || []).filter((a) => a.id !== presenter.id), presenter];
              spec.cover = { ...(spec.cover || {}), presenter: { assetId: presenter.id, treatment: "cutout" } };
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline, sub: en ? "An idea" : "فكرة", variant: "presenter" };
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              for (const id of ids) {
                const res = await window.__csProbe.run(el, { recipe: id, seconds, every: 1, tol, safe: boxes.safe, crop: boxes.crop, canvas: { w: 1080, h: 1440 } });
                out.push({ key: `presence/${en ? "en" : "ar"}/${id}/${seconds}s`, id, res });
              }
              deck.dispose();
            }
            return { out, ids };
          }, { base: showcase, presenter: presenceCatalog(showcase).assets.find((a) => a.id === "demo-presenter"), tol: TOLERANCE, boxes: BOXES });
          t.ok(rows.ids.includes("arrive"), "arrive is in the Presence run: " + rows.ids);
          t.gte(rows.out.length, 4 * rows.ids.length, "the Presence run really ran");
          const j = judge(rows.out, true);
          if (process.env.CS_PROBE_REPORT) fs.writeFileSync(process.env.CS_PROBE_REPORT.replace(/\.json$/, "-presence.json"), JSON.stringify({ worst: j.worst, spans: j.spans, bad: j.bad, rest: j.rest }, null, 1));
          t.eq(j.bad, [], "Presence: a readable text element is cut by the slide edge, the 4:5 crop or the camera's clip");
          t.eq(j.rest, [], "Presence: a text element rests outside the safe box");
        } finally { await h.close(); }
      }
    }
  ]
};
