// The three recipes of the cover-motion gallery (2.0): tally (a cover with a number), read-along (a long sentence) and arrive (Presence, the person then the words).
// Each is judged at the frame level on a real cover: what is on screen at every sampled moment, never only the timeline.
import fs from "node:fs";
import path from "node:path";
import { openGeometryPage } from "../../../geometry/page.mjs";
import { presenceCatalog } from "../../../mobile-e2e/presence-fixture.mjs";

const skill = path.join(process.cwd(), "plugins/carousel-studio/skills/carousel-design");

export default {
  module: "motion",
  tests: [
    {
      name: "tally: the figure counts from zero to its real value and lands on it, in the brand's digits, with the sentence formed after it",
      async run(t) {
        const r = await t.page.evaluate(async () => {
          const out = [];
          for (const digits of ["western", "arabic-indic"]) for (const headline of ["٤١٣ مستخدم ==بدّلوا== العادة", "كان ==88%== من الناس", "جرّب 3.5 ساعات", "2,400 كلمة في ==دقيقة=="]) {
            const spec = JSON.parse(JSON.stringify(CS_FIXTURES.counter));
            spec.locale.digits = digits; spec.slides[0] = { ...spec.slides[0], headline };
            const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] }), el = deck.slides[0].el;
            const poster = el.querySelector('[data-m-slot="headline"]') && Array.from(el.querySelectorAll('.w[data-m-slot="headline"]')).map((w) => w.textContent).join("|");
            const tl = CS.motion.build(el, { recipe: "tally", seed: 7 });
            const ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
            const holder = el.querySelector('[data-m-count="1"]'), counter = tl.counters[0], num = (s) => parseFloat(s.replace(/[٠-٩]/g, (c) => "٠١٢٣٤٥٦٧٨٩".indexOf(c)).replace(/٫/g, ".").replace(/[٬,]/g, "").replace(/[^0-9.]/g, ""));
            const shown = [], rects = [], words = Array.from(el.querySelectorAll('.w[data-m-slot="headline"]')), numberWord = holder.closest(".w");
            const slide = el.getBoundingClientRect(), k = slide.width / el.offsetWidth;
            for (let i = 0; i < tl.frames; i++) {
              ctrl.seek(i / 30);
              shown.push([i / 30, holder.textContent]);
              const b = numberWord.getBoundingClientRect(); rects.push({ x: (b.left - slide.left) / k, y: (b.top - slide.top) / k, w: b.width / k, h: b.height / k, o: parseFloat(getComputedStyle(numberWord).opacity) });
            }
            ctrl.seek(counter.t0 - 0.01);
            const hiddenBefore = words.filter((w) => w !== numberWord && !w.closest("mark")).map((w) => parseFloat(getComputedStyle(w).opacity)).filter((o) => o > 0.25).length;
            ctrl.seek(counter.t1);
            const hiddenAtLanding = words.filter((w) => w !== numberWord && !w.closest("mark")).map((w) => parseFloat(getComputedStyle(w).opacity)).filter((o) => o > 0.25).length;
            ctrl.seek(0); const atRest = holder.textContent; ctrl.seek(tl.duration); const atEnd = holder.textContent;
            const first = tl.tracks.filter((x) => /^word-/.test(x.id)).map((x) => x.t0);
            out.push({ digits, headline, problems: CS.motion.validate(el, tl), counter: { from: counter.from, to: counter.to, t0: counter.t0, t1: counter.t1 }, values: shown.map(([s, text]) => [s, text, num(text)]),
              atRest, atEnd, rects, hiddenBefore, hiddenAtLanding, firstWord: Math.min(...first), poster, recipe: tl.recipe, fallback: tl.fallbackFrom || null });
            ctrl.destroy(); deck.dispose();
          }
          return out;
        });
        for (const x of r) {
          const id = x.digits + " · " + x.headline;
          t.eq([x.recipe, x.fallback], ["tally", null], id + " is the recipe itself");
          t.eq(x.problems, [], id + " validate()");
          t.eq(x.counter.from, 0, id + " counts from zero");
          const values = x.values.map((v) => v[2]), stated = x.counter.to;
          t.ok(values.every((v) => v <= stated + 1e-9), id + " never shows a value above the one it states: " + Math.max(...values) + " > " + stated);
          const during = x.values.filter((v) => v[0] >= x.counter.t0 && v[0] <= x.counter.t1).map((v) => v[2]);
          t.ok(during.every((v, i) => i === 0 || v >= during[i - 1] - 1e-9), id + " counts up without stepping back");
          t.eq(x.atEnd, x.atRest, id + " lands exactly on the poster's own text, in the poster's own digits");
          t.ok(x.values.filter((v) => v[0] >= x.counter.t1).every((v) => v[1] === x.atRest), id + " from the landing on, the text is the stated one");
          if (!/[0-9]/.test(x.atRest)) t.ok(x.values.every((v) => !/[0-9]/.test(v[1])), id + " never shows a western digit when the cover states Arabic-Indic ones");
          else t.ok(x.values.every((v) => !/[٠-٩]/.test(v[1])), id + " never shows an Arabic-Indic digit when the cover states western ones");
          t.eq(x.hiddenBefore, 0, id + " the figure is the only piece of the headline at full strength when it starts (the rest is a ghost)");
          t.eq(x.hiddenAtLanding, 0, id + " the sentence is still a ghost when the figure lands");
          t.gte(x.firstWord, x.counter.t1 - 0.001, id + " the words arrive after the figure has landed");
          // the figure, enlarged on the stage, stays inside the slide and clear of its edges
          const shownRects = x.rects.filter((b) => b.o > 0.5);
          t.ok(shownRects.every((b) => b.x >= 24 && b.y >= 24 && b.x + b.w <= 1080 - 24 && b.y + b.h <= 1440 - 24), id + " the figure never leaves the safe box");
          const last = x.rects[x.rects.length - 1], first = x.rects[0];
          t.near(last.x, first.x, 0.6, id + " the figure ends where the poster has it"); t.near(last.w, first.w, 0.6, id + " and at its size");
        }
      }
    },
    {
      name: "tally: from the reset on, a highlight leaves with its word (never more opaque than its fading word), and while the figure counts and travels its box overlaps no visible word and the figure is never clipped away, no highlight paint of a hidden word is visible, for every shipped look (creator: chip, poster: colour only, notebook: underline, heritage, interface, swiss: bar, presence), Arabic and English, 1 and 3 lines, with and without a picture, figure inside the highlight or not, in the middle of a line, as a percent, in Arabic-Indic digits, and with a marked phrase that wraps over two lines)",
      async run(t) {
        const h = await openGeometryPage();
        try {
          for (const chunk of ["paint", "motion", "hf"]) await h.page.addScriptTag({ content: fs.readFileSync(path.join(skill, "runtime/cs-" + chunk + ".js"), "utf8") });
          const base = JSON.parse(fs.readFileSync("tests/cover-baseline/baseline/input/spec.json", "utf8"));
          const r = await h.page.evaluate(async ({ base }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const out = []; let runs = 0, frames = 0, inked = 0, resetFrames = 0, paintedInReset = 0;
            const heads = (en, lines, inside) => (en ? (inside ? ["==3 ideas== for a", "stronger cover", "starts here"] : ["3 ==ideas== for a", "stronger cover", "starts here"]) : (inside ? ["==٣ أفكار== جديدة", "بتغير شغلك", "من أول يوم"] : ["٣ أفكار ==جديدة==", "بتغير شغلك", "من أول يوم"])).slice(0, lines).join("\n");
            // the headlines that are not the plain one: the figure in the middle of a line, a percent, Arabic-Indic digits, a marked phrase that wraps over two lines
            const extras = [
              { id: "mid-in", en: "Save ==3 hours== each week", ar: "وفّر ==٣ ساعات== كل أسبوع" }, { id: "mid-out", en: "Save 3 hours each ==week==", ar: "وفّر ٣ ساعات كل ==أسبوع==" },
              { id: "percent", en: "==88%== of covers lose people", ar: "كان ==88%== من الناس" },
              { id: "indic-in", digits: "arabic-indic", ar: "==٣ أفكار== جديدة\nبتغير شغلك" }, { id: "indic-out", digits: "arabic-indic", ar: "٣ أفكار ==جديدة==\nبتغير شغلك" },
              { id: "wrap", en: "==3 ideas for a stronger cover that starts here== today", ar: "==٣ أفكار جديدة بتغير شغلك من أول يوم== وبس" }];
            const jobs = [];
            for (const preset of ["creator", "poster", "notebook", "heritage", "interface", "swiss", "presence"]) for (const en of [false, true]) for (const lines of [1, 3]) for (const feature of [0, 1]) for (const inside of [false, true]) {
              if ((preset === "notebook" || preset === "swiss" || preset === "presence") && !(inside && !feature)) continue;
              jobs.push({ preset, en, lines, feature, inside, id: (en ? "en/" : "ar/") + lines + "l/" + (feature ? "pic" : "bare") + "/" + (inside ? "in the highlight" : "plain"), headline: heads(en, lines, inside), digits: "western" });
            }
            for (const preset of ["creator", "poster", "notebook", "heritage", "interface", "swiss"]) for (const x of extras) for (const en of [false, true]) {
              if (en && !x.en) continue; if (!en && !x.ar) continue;
              jobs.push({ preset, en, lines: 0, feature: 0, inside: x.id.endsWith("-in") || x.id === "percent" || x.id === "wrap", id: (en ? "en/" : "ar/") + x.id, headline: en ? x.en : x.ar, digits: x.digits || "western" });
            }
            for (const j of jobs) {
              const { preset, en, feature, inside } = j, label = preset + "/" + j.id;
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: preset + "@1.0" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: j.digits, appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline: j.headline, kicker: en ? "For you" : "ليك", ...(feature ? { sub: en ? "An idea worth sharing." : "فكرة تستاهل المشاركة.", media: { slot: "photo", assetId: "motion-photo" } } : {}) };
              spec.assets = [{ id: "motion-photo", kind: "photo", mime: "image/svg+xml", ref: "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="200"><rect width="400" height="200" fill="#888"/></svg>') }];
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              const tl = CS.motion.build(el, { recipe: "tally", seconds: preset === "creator" ? 5 : 6, seed: 7 }); runs++;
              const ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
              const slide = el.getBoundingClientRect(), k = slide.width / el.offsetWidth, holder = el.querySelector('[data-m-count="1"]'), fig = holder && holder.closest(".w");
              if (!fig) { out.push(`${label}: no figure found`); deck.dispose(); ctrl.destroy(); continue; }
              const words = Array.from(el.querySelectorAll(".w")).filter((w) => w !== fig);
              const rel = (n) => { const b = n.getBoundingClientRect(); return { x: (b.left - slide.left) / k, y: (b.top - slide.top) / k, w: b.width / k, h: b.height / k }; };
              // how much of an element is on the canvas: its own opacity and every ancestor's, nothing when hidden or when an ancestor's wipe has closed on it
              const alphaOf = (n) => {
                if (getComputedStyle(n).visibility === "hidden") return 0;
                let a = 1; for (let m = n; m && m !== el; m = m.parentElement) {
                  a *= parseFloat(getComputedStyle(m).opacity);
                  const c = /inset\(([^)]*)\)/.exec(getComputedStyle(m).clipPath || "");
                  if (c) { const v = c[1].split(/\s+/).map(parseFloat); if (v[0] + v[2] >= 99 || v[1] + v[3] >= 99) return 0; }
                }
                return a;
              };
              const shown = (w) => alphaOf(w) >= 0.05;
              const counter = tl.counters[0], reset0 = tl.times.holdIn, from = counter.t0, to = counter.t1 + 0.1 + 0.65, bad = [];
              const marks = Array.from(el.querySelectorAll("mark.cs-em")), fresh = (m) => m.querySelectorAll(".w");
              const drawnPaint = (m) => { const c = getComputedStyle(m); return (c.backgroundColor !== "rgba(0, 0, 0, 0)" && c.backgroundColor !== "transparent") || c.backgroundImage !== "none" || c.boxShadow !== "none" || c.textDecorationLine !== "none"; };
              const paintOf = (m) => alphaOf(m) >= 0.05 && drawnPaint(m);   // the mark's own highlight (chip, bar, underline) is on the canvas: painted, not hidden, not wiped away, not faded out
              // A line box can overlap the figure's box in the finished cover (tight leading, a kicker line): that overlap, measured at rest, is the layout's. It is allowed only once the figure is
              // home (its box within 3 px of the poster's, position and size) and only up to the amount it has at rest plus 2 px; anywhere else or deeper, an overlap still fails.
              ctrl.seek(0);
              const f0 = rel(fig), overlapOf = (b, f) => ({ dx: Math.min(b.x + b.w, f.x + f.w) - Math.max(b.x, f.x), dy: Math.min(b.y + b.h, f.y + f.h) - Math.max(b.y, f.y) });
              const atRest = new Map(words.map((w) => [w, overlapOf(rel(w), f0)]).filter(([, o]) => o.dx > 0 && o.dy > 0));
              const isHome = (f) => Math.abs(f.x - f0.x) <= 3 && Math.abs(f.y - f0.y) <= 3 && Math.abs(f.w - f0.w) <= 3 && Math.abs(f.h - f0.h) <= 3;
              for (let i = Math.floor(reset0 * 30); i <= Math.ceil(to * 30) && i < tl.frames; i++) {
                const time = i / 30; ctrl.seek(time); frames++;
                if (time < from) {                      // the break-apart before the count: a highlight goes with its word, in the same fade, and is never solid under a faded word
                  resetFrames++;
                  for (const m of marks) {
                    if (!drawnPaint(m) || alphaOf(m) <= 0) continue;
                    paintedInReset++;
                    const own = Math.max(0, ...Array.from(fresh(m)).map(alphaOf));
                    if (alphaOf(m) > own + 0.02 && bad.length < 2) bad.push([+time.toFixed(2), "the highlight is " + alphaOf(m).toFixed(2) + " strong over a word at " + own.toFixed(2)]);
                  }
                  continue;
                }
                const f = rel(fig);
                for (const m of marks) {                // no highlight is drawn where no drawn word of it stands: not a chip left empty, not a chip under another word
                  if (!paintOf(m)) continue;
                  const mb = rel(m), held = Array.from(fresh(m)).some((w) => { if (!shown(w)) return false; const b = rel(w), cx = b.x + b.w / 2, cy = b.y + b.h / 2; return cx > mb.x - 2 && cx < mb.x + mb.w + 2 && cy > mb.y - 2 && cy < mb.y + mb.h + 2; });
                  if (!held && bad.length < 2) bad.push([+time.toFixed(2), "an empty highlight is drawn at " + Math.round(mb.x) + "," + Math.round(mb.y)]);
                }
                if (!shown(fig)) { if (time > from + 0.3 && bad.length < 2) bad.push([+time.toFixed(2), "the figure itself is not drawn"]); continue; }
                for (const w of words) {
                  if (!shown(w)) continue;
                  const o = overlapOf(rel(w), f);
                  if (o.dx <= 0 || o.dy <= 0) continue;
                  const own = atRest.get(w);
                  if (own && isHome(f) && o.dx <= own.dx + 2 && o.dy <= own.dy + 2) continue;
                  if (bad.length < 2) bad.push([+time.toFixed(2), w.textContent, Math.round(o.dx) + "x" + Math.round(o.dy) + " px over the figure (at rest " + (own ? Math.round(own.dx) + "x" + Math.round(own.dy) : "none") + ")"]);
                }
              }
              if (inside) {                             // the figure inside the highlight: its ink is really on the canvas while it counts
                ctrl.seek(counter.t1 - 0.2); frames++;
                const f = rel(fig), cv = await CS.paint.toCanvas(el, { scale: 0.5 }), g = cv.getContext("2d"), d = g.getImageData(Math.max(0, Math.round(f.x / 2)), Math.max(0, Math.round(f.y / 2)), Math.max(1, Math.round(f.w / 2)), Math.max(1, Math.round(f.h / 2))).data;
                let dark = 0; for (let p = 4; p < d.length; p += 4) if (Math.abs(d[p] - d[0]) + Math.abs(d[p + 1] - d[1]) + Math.abs(d[p + 2] - d[2]) > 120) dark++;       // ink: what differs from the box's own corner (the look decides dark or light type)
                inked++; if (dark < 200) bad.push([counter.t1 - 0.2, "no ink of the figure on the canvas: " + dark]);
              }
              ctrl.destroy(); deck.dispose();
              if (bad.length) out.push(`${label} ${JSON.stringify(bad)}`);
            }
            return { out, runs, frames, inked, resetFrames, paintedInReset };
          }, { base });
          t.eq(r.runs, 136, "the check ran on every combination (76 plain runs and 60 of the other headlines)");
          t.gte(r.inked, 8, "the ink check ran on the covers with the figure inside the highlight");
          t.gte(r.paintedInReset, 100, "the reset check saw highlights painted while their words fade: " + r.paintedInReset + " in " + r.resetFrames + " frames");
          t.eq(r.out, [], "something is drawn under the counting figure, a highlight outstays its word, or the figure is not drawn");
        } finally { await h.close(); }
      }
    },
    {
      name: "tally: a cover without a number gives the word cascade, never an empty cover",
      async run(t) {
        const r = await t.page.evaluate(async () => {
          const deck = await CS.core.render.deck(CS_FIXTURES.opinion, null, { slideIds: ["s01"] }), el = deck.slides[0].el;
          const tl = CS.motion.build(el, { recipe: "tally", seed: 7 }), plain = CS.motion.build(el, { recipe: "highlight-sweep", seed: 7 }); deck.dispose();
          return { same: JSON.stringify(tl.tracks) === JSON.stringify(plain.tracks), counters: tl.counters.length, recipe: tl.recipe };
        });
        t.ok(r.same && r.counters === 0 && r.recipe === "tally", "no number: the cascade");
      }
    },
    {
      name: "read-along: the whole sentence stays on screen, every word is lit once in reading order, and nothing moves",
      async run(t) {
        const r = await t.page.evaluate(async () => {
          const out = [];
          for (const [fx, headline] of [["opinion", "كنت فاكر إن ==تعديل ملف== كامل محتاج ساعة، لحد ما جرّبت Claude"], ["english", "I used to think ==editing a file== took an hour, until I tried the new way"], ["opinion", null]]) {
            const spec = JSON.parse(JSON.stringify(CS_FIXTURES[fx])); if (headline) spec.slides[0] = { ...spec.slides[0], headline };
            const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] }), el = deck.slides[0].el;
            const tl = CS.motion.build(el, { recipe: "read-along", seed: 7 }), ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
            const words = Array.from(el.querySelectorAll('.w[data-m-slot="headline"]')), lit = words.map(() => null), minOpacity = [], moved = [];
            for (let i = 0; i < tl.frames; i++) {
              ctrl.seek(i / 30);
              words.forEach((w, n) => {
                const o = parseFloat(getComputedStyle(w).opacity), tf = getComputedStyle(w).transform;
                if (i / 30 >= 0.75) minOpacity.push(o);
                if (tf !== "none" && tf !== "matrix(1, 0, 0, 1, 0, 0)") moved.push([i, n, tf]);
                if (lit[n] === null && i / 30 > 0.8 && o > 0.99) lit[n] = i / 30;
              });
            }
            out.push({ fx, headline, n: words.length, problems: CS.motion.validate(el, tl), litAt: lit, min: Math.min(...minOpacity), moved: moved.length, recipe: tl.recipe, overlays: (tl.overlays || []).filter((o) => !/^em-trace-/.test(o.id)).length });
            ctrl.destroy(); deck.dispose();
          }
          return out;
        });
        for (const x of r) {
          const id = x.fx + " · " + x.n + " words";
          t.eq(x.recipe, "read-along"); t.eq(x.problems, [], id + " validate()");
          t.gte(x.min, 0.3, id + " no word ever disappears: the sentence is readable throughout the rebuild");
          t.eq(x.moved, 0, id + " no word travels, turns or scales"); t.eq(x.overlays, 0, id + " nothing but the highlight's underline trace is drawn");
          t.ok(x.litAt.every((v) => v !== null), id + " every word ends up lit");
          t.ok(x.litAt.every((v, i) => i === 0 || v >= x.litAt[i - 1] - 1 / 30), id + " words are lit in reading order: " + JSON.stringify(x.litAt));
        }
      }
    },
    {
      name: "read-along: on the real engine a headline of nine words that fits its cover is read word by word with nothing cut or moved, and a twelve-word cover headline never reaches the creator: QA blocks it (C1.hero-words and the overflow gate of the rendered cover)",
      async run(t) {
        const h = await openGeometryPage();
        try {
          for (const chunk of ["paint", "motion", "hf"]) await h.page.addScriptTag({ content: fs.readFileSync(path.join(skill, "runtime/cs-" + chunk + ".js"), "utf8") });
          const base = JSON.parse(fs.readFileSync("tests/cover-baseline/baseline/input/spec.json", "utf8"));
          const r = await h.page.evaluate(async ({ base }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const out = [];
            for (const [en, headline] of [[false, "كل يوم ==خطوة==\nصغيرة بتفرق في\nشغلك وفي وقتك"], [true, "I did it in a day,\nnot a ==week=="], [false, "كنت فاكر إن ==تعديل ملف== كامل محتاج ساعة، لحد ما جرّبت Claude"]]) {
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: "creator@1.0" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: "western", appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline };
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              const words = Array.from(el.querySelectorAll('.w[data-m-slot="headline"]')), slide = el.getBoundingClientRect(), k = slide.width / el.offsetWidth;
              const cut = words.filter((w) => { const b = w.getBoundingClientRect(); return (b.left - slide.left) / k < -1 || (b.right - slide.left) / k > 1081; }).length;
              const tl = CS.motion.build(el, { recipe: "read-along", seed: 7 }), ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
              const lit = words.map(() => null), low = [], moved = [];
              for (let i = 0; i < tl.frames; i++) {
                ctrl.seek(i / 30);
                words.forEach((w, n) => {
                  const o = parseFloat(getComputedStyle(w).opacity), tf = getComputedStyle(w).transform;
                  if (i / 30 >= 0.75) low.push(o);
                  if (tf !== "none" && tf !== "matrix(1, 0, 0, 1, 0, 0)") moved.push(n);
                  if (lit[n] === null && i / 30 > 0.8 && o > 0.99) lit[n] = i / 30;
                });
              }
              out.push({ en, n: words.length, cut, min: Math.min(...low), moved: moved.length, lit, problems: CS.motion.validate(el, tl), recipe: tl.recipe, spec, headline });
              ctrl.destroy(); deck.dispose();
            }
            // What protects the creator is the QA of the post, not the motion: the twelve-word headline goes through the same gates an export does.
            const qa = await window.__q7a.run({ spec: out[2].spec, brand });
            for (const x of out) { delete x.spec; delete x.headline; }
            out.push({ qa: qa.findings.filter((f) => f.sev === "BLOCK").map((f) => f.rule) });
            return out;
          }, { base });
          for (const x of r.slice(0, 2)) {
            const id = (x.en ? "en" : "ar") + " · " + x.n + " words";
            t.gte(x.n, 9, id + " is a long headline"); t.eq(x.cut, 0, id + " fits its cover: no word is cut by the slide edge");
            t.eq(x.recipe, "read-along"); t.eq(x.problems, [], id + " validate()");
            t.gte(x.min, 0.3, id + " the sentence is readable throughout"); t.eq(x.moved, 0, id + " nothing travels");
            t.ok(x.lit.every((v) => v !== null) && x.lit.every((v, i) => i === 0 || v >= x.lit[i - 1] - 1 / 30), id + " every word is lit, in reading order: " + JSON.stringify(x.lit));
          }
          t.gte(r[2].n, 12, "the long headline has twelve words");
          const blocks = new Set(r[3].qa);
          t.ok(blocks.has("C1.hero-words"), "QA blocks a twelve-word cover headline (C1.hero-words): " + JSON.stringify([...blocks]));
          t.ok(blocks.has("D2.overflow") || blocks.has("D2.outside-content") || blocks.has("D2.clipped-paint"), "when the words do not fit the slide the rendered gates block it as well (D2.overflow, D2.outside-content or D2.clipped-paint): " + JSON.stringify([...blocks]));
        } finally { await h.close(); }
      }
    },
    {
      name: "proposal: the spec schema lists exactly the shipped motions for cover.motion.proposal.recipe (none excluded), so the two lists cannot drift",
      async run(t) {
        const schema = JSON.parse(fs.readFileSync(path.join(skill, "schemas/spec.schema.json"), "utf8"));
        const listed = schema.$defs.shippedMotion.enum;       // cover.motion.proposal.recipe refers to it
        const shipped = await t.page.evaluate(() => CS.motion.list({ shippedOnly: true }).map((x) => x.id).filter((id) => id !== "none"));
        t.eq([...listed].sort(), [...shipped].sort(), "schema list against CS.motion.list({ shippedOnly: true })");
      }
    },
    {
      name: "arrive: the person enters first, the words follow, nothing is drawn over the person and no word passes in front of the face",
      async run(t) {
        const h = await openGeometryPage();
        try {
          for (const chunk of ["paint", "motion", "hf"]) await h.page.addScriptTag({ content: fs.readFileSync(path.join(skill, "runtime/cs-" + chunk + ".js"), "utf8") });
          const base = JSON.parse(fs.readFileSync("tests/cover-baseline/baseline/input/spec.json", "utf8"));
          const showcase = { ...structuredClone(base), assets: base.assets || [], sources: base.sources || [] };
          const results = await h.page.evaluate(async ({ base, presenter }) => {
            const brand = JSON.parse(document.getElementById("cs-brand").textContent); if (brand.visual) { delete brand.visual.fonts; delete brand.visual.palette; }
            const out = [];
            for (const [en, headline, sub] of [[false, "عدّل ملف ==Google==\nبـClaude", "من غير ما تفتح تاب"], [true, "Edit a ==Google file==\nwith Claude", "Without a second tab"], [false, "٥ أفكار ==لغلاف أقوى==", null]]) for (const seconds of [5, 6]) {
              const spec = JSON.parse(JSON.stringify(base)); spec.style = { presetId: "presence@1.0", metaLabel: "Claude" }; delete spec.frozen;
              spec.locale = { dialect: en ? "en" : "eg", register: "dialect", digits: "western", appLanguage: en ? "en" : "ar", swipeCue: en ? "arrow-ltr" : "arrow-rtl" };
              spec.assets = [...(spec.assets || []).filter((a) => a.id !== presenter.id), presenter];
              spec.cover = { ...(spec.cover || {}), presenter: { assetId: presenter.id, treatment: "cutout" } };
              spec.slides[0] = { id: "s01", n: 1, type: "cover", headline, ...(sub ? { sub } : {}), variant: "presenter" };
              const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: ["s01"] }), el = deck.slides[0].el;
              const host = el.querySelector('[data-slot="presenter"]'), poster = await CS.paint.toCanvas(el, { scale: 1 });
              if (!host) { out.push({ en, seconds, missing: true }); deck.dispose(); continue; }
              const slide = el.getBoundingClientRect(), k = slide.width / el.offsetWidth, rel = (n) => { const b = n.getBoundingClientRect(); return { x: (b.left - slide.left) / k, y: (b.top - slide.top) / k, w: b.width / k, h: b.height / k }; };
              const img = host.querySelector("img"), ib = rel(img), css = getComputedStyle(img); let fw = ib.w, fh = ib.h;
              if (img.naturalWidth && (css.objectFit === "cover" || css.objectFit === "contain")) { const s = (css.objectFit === "cover" ? Math.max : Math.min)(ib.w / img.naturalWidth, ib.h / img.naturalHeight); fw = img.naturalWidth * s; fh = img.naturalHeight * s; }
              const pos = css.objectPosition.split(/\s+/), off = (v, sp) => /px$/.test(v) ? parseFloat(v) : sp * ((parseFloat(v) || 0) / 100), fx = (host.dataset.presenterFace || "0.25,0.1,0.5,0.45").split(",").map(Number);
              const fl = Math.max(ib.x + off(pos[0], ib.w - fw) + fx[0] * fw, ib.x), ft = Math.max(ib.y + off(pos[1], ib.h - fh) + fx[1] * fh, ib.y);
              const face = { x: fl, y: ft, w: Math.min(ib.x + off(pos[0], ib.w - fw) + (fx[0] + fx[2]) * fw, ib.x + ib.w) - fl, h: Math.min(ib.y + off(pos[1], ib.h - fh) + (fx[1] + fx[3]) * fh, ib.y + ib.h) - ft };
              const tl = CS.motion.build(el, { recipe: "arrive", seconds, seed: 7 }), ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
              const words = Array.from(el.querySelectorAll(".w")), crossed = [], overlap = (b) => b.x < face.x + face.w && b.x + b.w > face.x && b.y < face.y + face.h && b.y + b.h > face.y;
              const atRest = new Set(words.filter((w) => overlap(rel(w))));          // a word the poster itself puts there is the poster's affair, not the motion's
              for (let i = 0; i < tl.frames; i++) {
                ctrl.seek(i / 30);
                if (i % 2) continue;
                words.forEach((w) => {
                  let a = 1; for (let n = w; n && n !== el; n = n.parentElement) a *= parseFloat(getComputedStyle(n).opacity);
                  if (a < 0.05) return;
                  if (!atRest.has(w) && overlap(rel(w)) && crossed.length < 3) crossed.push([+(i / 30).toFixed(2), w.textContent]);
                });
              }
              ctrl.seek(0); const first = await CS.paint.toCanvas(el, { scale: 1 });
              ctrl.seek(tl.times.settleBy); const hold = await CS.paint.toCanvas(el, { scale: 1 });
              ctrl.seek((tl.frames - 1) / 30); const last = await CS.paint.toCanvas(el, { scale: 1 });
              const person = tl.tracks.find((x) => x.id === "arrive-person"), wordTracks = tl.tracks.filter((x) => /^word-/.test(x.id));
              out.push({ en, seconds, problems: CS.motion.validate(el, tl), crossed, overlays: (tl.overlays || []).length, recipe: tl.recipe, fallback: tl.fallbackFrom || null,
                personAt: person && person.t0, firstWordAt: Math.min(...wordTracks.map((x) => x.t0)), personKeys: person && Object.keys(person.from),
                loop: [CS.paint.metrics.ssim(first, poster), CS.paint.metrics.ssim(hold, poster), CS.paint.metrics.ssim(last, poster)], ends: Math.max(...tl.tracks.map((x) => x.t1 + (x.then || []).reduce((s, y) => s + y.dt, 0))) });
              ctrl.destroy(); deck.dispose();
            }
            return out;
          }, { base: showcase, presenter: presenceCatalog(showcase).assets.find((a) => a.id === "demo-presenter") });
          t.gte(results.length, 6);
          for (const x of results) {
            const id = (x.en ? "en" : "ar") + "/" + x.seconds + "s";
            if (x.missing) t.fail(id + ": the cover has no presenter to arrive");
            t.eq([x.recipe, x.fallback], ["arrive", null], id + " is the recipe itself"); t.eq(x.problems, [], id + " validate()");
            t.eq(x.overlays, 0, id + " nothing is drawn over the person"); t.eq(x.personKeys.sort(), ["opacity", "y"], id + " the person only fades in and rises inside its own box");
            t.lte(x.personAt, 0.76, id + " the person is the first piece"); t.gte(x.firstWordAt, x.personAt + 0.5, id + " the words start after the person has arrived");
            t.eq(x.crossed, [], id + " no visible word passes in front of the face");
            t.eq(x.loop.map((v) => Math.round(v * 1e4) / 1e4), [1, 1, 1], id + " frame 0, the hold and the last frame are the poster"); t.lte(x.ends, 5.6 + 0.0005, id + " settled by 5.6 s");
          }
        } finally { await h.close(); }
      }
    }
  ]
};
