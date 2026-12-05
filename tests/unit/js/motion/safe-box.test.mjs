// Every shipped recipe, on every kind of cover, never scales a word out of the cover's safe box and never cuts one: at every sampled frame each visible
// word lies inside the slide less a margin, and inside the camera's clip when the recipe has one. The 2.7x zoom that cut words in a real session
// is exactly what this watches for.
//
// "Visible" is opacity 0.9 or more (the product of the word's and its ancestors' opacities). A word fading in from outside the box is an entrance, not a cut.
export const SAFE_BOX_FIXTURES = ["counter", "opinion", "mistakes", "english", "urgent", "bare", "heritage"];
export const SAFE_BOX_MARGIN = 12;

export default {
  module: "motion",
  tests: [
    {
      name: "safe box: no recipe on any cover shows a word outside the poster's own box or cut by the slide, at any sampled frame",
      async run(t) {
        const r = await t.page.evaluate(async ([fixtures, margin]) => {
          const out = [], ids = CS.motion.list({ shippedOnly: true }).map((x) => x.id).filter((id) => id !== "none");
          for (const fx of fixtures) for (const id of ids) for (const seconds of [5, 6]) {
            const spec = JSON.parse(JSON.stringify(CS_FIXTURES[fx === "bare" ? "opinion" : fx]));
            if (fx === "bare") { spec.slides[0] = { id: "s01", n: 1, type: "cover", headline: spec.slides[0].headline.split(" ")[0] }; spec.locale.swipeCue = "neutral"; }
            const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] }), el = deck.slides[0].el;
            const box = (n) => { const r = n.getBoundingClientRect(), s = el.getBoundingClientRect(), k = s.width / el.offsetWidth; return { x: (r.left - s.left) / k, y: (r.top - s.top) / k, w: r.width / k, h: r.height / k }; };
            const words = Array.from(el.querySelectorAll(".w"));
            // the safe box: the slide less the margin on every side; a camera that clips the content (zoom) gets the clip as a tighter box
            let x0 = margin, x1 = 1080 - margin, y0 = margin, y1 = 1440 - margin, tl; try { tl = CS.motion.build(el, { recipe: id, seconds, seed: 7 }); } catch (e) { out.push({ fx, id, seconds, error: String(e && e.message) }); deck.dispose(); continue; }
            if (tl.contentClip) { const c = tl.contentClip; x0 = Math.max(x0, c.x); x1 = Math.min(x1, c.x + c.w); y0 = Math.max(y0, c.y); y1 = Math.min(y1, c.y + c.h); }
            const ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
            const bad = []; let worst = 0;
            const frames = tl.frames;
            for (let i = 0; i < frames; i += 3) {
              ctrl.seek(i / 30);
              for (const w of words) {
                let a = 1; for (let n = w; n && n !== el; n = n.parentElement) a *= parseFloat(getComputedStyle(n).opacity);
                if (a < 0.9) continue;
                const b = box(w), over = Math.max(x0 - b.x, b.x + b.w - x1, y0 - b.y, b.y + b.h - y1);
                if (over > 0.5) { worst = Math.max(worst, over); if (bad.length < 3) bad.push({ t: +(i / 30).toFixed(2), word: w.textContent, over: Math.round(over) }); }
              }
            }
            out.push({ fx, id, seconds, bad, worst: Math.round(worst) });
            ctrl.destroy(); deck.dispose();
          }
          return out;
        }, [SAFE_BOX_FIXTURES, SAFE_BOX_MARGIN]);
        const errors = r.filter((x) => x.error), failing = r.filter((x) => x.bad && x.bad.length);
        t.eq(errors.map((x) => x.fx + "/" + x.id + ": " + x.error), [], "recipes that could not be built");
        t.eq(failing.map((x) => `${x.fx}/${x.id}/${x.seconds}s worst ${x.worst}px ${JSON.stringify(x.bad)}`), [], "words outside the safe box");
        t.gte(r.length, SAFE_BOX_FIXTURES.length * 14 * 2 - 6, "the check really ran over every recipe, cover and length");
      }
    }
  ]
};
