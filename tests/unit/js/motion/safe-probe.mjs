// The page-side half of the safe-box check (tests/unit/js/motion/safe-box.test.mjs): what is on screen at one moment of a cover's motion, judged against a box.
// It is injected into the test page as `window.__csProbe` and reads only what the browser draws (text rects, opacity and clip of every ancestor), never the timeline.
//
// A "text element" is every text node of the slide: the words of the headline, the figure of tally, the kicker, the sub-line (no overlay carries text today; the drawn pieces are judged as boxes).
// It is "readable" at 0.9 effective opacity (its own opacity times those of its ancestors) and when something of it is left after the clip-path wipes of its ancestors.
// "Cut" means a readable text element reaches beyond the box: the slide edge, the 4:5 crop, or the recipe's own camera clip (for everything that moves with the content).
export const PROBE_SOURCE = `(() => {
  const SKIP = { STYLE: 1, SCRIPT: 1, TITLE: 1 };
  const CHROME = '[data-m="chrome"], [data-m="footer"], .cs-header, .cs-footer';
  window.__csProbe = {
    /** Every text node of the slide that has something to read. */
    collect(el) {
      const items = [], walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT); let n;
      while ((n = walker.nextNode())) {
        if (!/\\S/.test(n.nodeValue)) continue;
        const p = n.parentElement; if (!p || SKIP[p.tagName]) continue;
        const chain = []; for (let a = p; a && a !== el.parentElement; a = a.parentElement) chain.push(a);
        items.push({ text: n, el: p, chain, chrome: !!p.closest(CHROME) });
      }
      // The drawn pieces of the story (a bubble, a symbol, a ring, a curtain panel) are figures: their container's box is judged like a word.
      el.querySelectorAll("[data-m-ov]").forEach((ov) => {
        const chain = []; for (let a = ov; a && a !== el.parentElement; a = a.parentElement) chain.push(a);
        items.push({ figure: ov, el: ov, chain, chrome: false, name: ov.dataset.mOv });
      });
      return items;
    },
    /**
     * One moment. o = { el, items, bounds: [{ id, x0, y0, x1, y1, chrome: false|true }], clip (the camera's clip or null), floor (readable opacity) }.
     * Returns { n (readable text elements), worst: { [boundsId]: px beyond }, hits: [{ id, text, over, x, y, w, h }] }.
     */
    look(o) {
      const slide = o.el.getBoundingClientRect(), k = slide.width / o.el.offsetWidth, rel = (b) => ({ x: (b.left - slide.left) / k, y: (b.top - slide.top) / k, w: b.width / k, h: b.height / k });
      const style = new Map(), box = new Map();
      const st = (n) => { let s = style.get(n); if (!s) { const c = getComputedStyle(n); s = { o: parseFloat(c.opacity), clip: c.clipPath }; style.set(n, s); } return s; };
      const bx = (n) => { let b = box.get(n); if (!b) { b = rel(n.getBoundingClientRect()); box.set(n, b); } return b; };
      const out = { n: 0, worst: {}, hits: [], who: {} };
      const kind = (it) => it.figure ? 'figure:' + it.name : it.el.closest('.w[data-m-slot]') ? 'headline-word' : 'other:' + ((it.el.closest('[data-m]') || {dataset: {}}).dataset.m || it.el.tagName.toLowerCase());
      for (const it of o.items) {
        let a = 1, region = null;
        for (const n of it.chain) {
          const s = st(n); a *= s.o;
          if (s.clip && s.clip !== "none") {
            const m = /inset\\(([^)]*)\\)/.exec(s.clip);
            if (m) {
              const v = m[1].split(/\\s+round\\s+/)[0].trim().split(/\\s+/).map(parseFloat), b = bx(n);
              const r = { x0: b.x + b.w * v[3] / 100, y0: b.y + b.h * v[0] / 100, x1: b.x + b.w * (1 - v[1] / 100), y1: b.y + b.h * (1 - v[2] / 100) };
              region = region ? { x0: Math.max(region.x0, r.x0), y0: Math.max(region.y0, r.y0), x1: Math.min(region.x1, r.x1), y1: Math.min(region.y1, r.y1) } : r;
            }
          }
        }
        if (a < o.floor) continue;
        let r;
        if (it.figure) r = bx(it.figure);
        else { const range = document.createRange(); range.selectNodeContents(it.text); r = rel(range.getBoundingClientRect()); }
        if (r.w <= 0 || r.h <= 0) continue;
        let x0 = r.x, y0 = r.y, x1 = r.x + r.w, y1 = r.y + r.h;
        if (region) { x0 = Math.max(x0, region.x0); y0 = Math.max(y0, region.y0); x1 = Math.min(x1, region.x1); y1 = Math.min(y1, region.y1); if (x1 - x0 <= 0.5 || y1 - y0 <= 0.5) continue; }
        out.n++;
        for (const b of o.bounds) {
          if (it.chrome && !b.chrome) continue;                      // the header and footer are not part of the content's camera
          const over = Math.max(b.x0 - x0, x1 - b.x1, b.y0 - y0, y1 - b.y1), key = it.figure ? b.id + "Fig" : b.id;
          if (over > (out.worst[key] || 0)) out.worst[key] = over;
          if (over > b.tol) (out.who[key] = out.who[key] || {})[kind(it)] = 1;      // which kind of element is cut (the test pins it)
          if (over > b.tol && out.hits.length < 3) out.hits.push({ id: b.id, text: it.figure ? "[" + it.name + "]" : it.text.nodeValue.trim().slice(0, 14), over: Math.round(over * 10) / 10, x: Math.round(x0), y: Math.round(y0), w: Math.round(x1 - x0), h: Math.round(y1 - y0) });
        }
      }
      return out;
    },
    /**
     * Build, install and play a recipe on a rendered cover and judge every sampled frame.
     * o = { recipe, seconds, every (sample every n-th frame), tol, safe: {x,y,w,h}, crop: {x,y,w,h}, canvas: {w,h} }.
     * -> { frames, sampled, n, worst: { slide, crop, clip, safe (at rest) }, hits: [{ t, ... }], restHits: [...] , rest: { n } }
     */
    async run(el, o) {
      const tl = CS.motion.build(el, { recipe: o.recipe, seconds: o.seconds, seed: 7 });
      const ctrl = CS.motion.hf.install(el, tl, "cs-cover"); await ctrl.ready;
      const items = this.collect(el), tol = o.tol, W = o.canvas.w, H = o.canvas.h;
      const edge = { id: "slide", x0: 0, y0: 0, x1: W, y1: H, chrome: true, tol }, crop = { id: "crop", x0: o.crop.x, y0: o.crop.y, x1: o.crop.x + o.crop.w, y1: o.crop.y + o.crop.h, chrome: true, tol };
      const bounds = [edge, crop];
      if (tl.contentClip) { const c = tl.contentClip; bounds.push({ id: "clip", x0: c.x, y0: c.y, x1: c.x + c.w, y1: c.y + c.h, chrome: false, tol }); }
      const res = { frames: tl.frames, sampled: 0, n: 0, figures: items.filter((x) => x.figure).length, worst: { slide: 0, crop: 0, clip: 0, safe: 0, slideFig: 0, cropFig: 0, clipFig: 0 }, span: {}, who: {}, hits: [], restHits: [], restN: 0, clip: !!tl.contentClip };
      for (let i = 0; i < tl.frames; i += o.every) {
        ctrl.seek(i / 30); res.sampled++;
        const r = this.look({ el, items, bounds, floor: 0.9 }); res.n += r.n;
        for (const id in r.worst) {
          res.worst[id] = Math.max(res.worst[id], r.worst[id]);
          if (r.worst[id] > tol) { const t = i / 30, sp = res.span[id]; res.span[id] = sp ? [Math.min(sp[0], t), Math.max(sp[1], t)] : [t, t]; }   // when it is cut: first and last offending moment
        }
        for (const id in r.who) res.who[id] = Object.assign(res.who[id] || {}, r.who[id]);
        r.hits.forEach((h) => { if (res.hits.length < 3) res.hits.push(Object.assign({ t: +(i / 30).toFixed(2) }, h)); });
      }
      for (const id in res.who) res.who[id] = Object.keys(res.who[id]).sort();
      const safe = [{ id: "safe", x0: o.safe.x, y0: o.safe.y, x1: o.safe.x + o.safe.w, y1: o.safe.y + o.safe.h, chrome: true, tol }];
      for (const [name, time] of [["first", 0], ["hold", tl.times.settleBy], ["last", (tl.frames - 1) / 30]]) {
        ctrl.seek(time); const r = this.look({ el, items, bounds: safe, floor: 0.9 }); res.restN += r.n;
        res.worst.safe = Math.max(res.worst.safe, r.worst.safe || 0);
        r.hits.forEach((h) => { if (res.restHits.length < 3) res.restHits.push(Object.assign({ at: name }, h)); });
        if (!r.n) res.restHits.push({ at: name, text: "nothing readable at rest" });
      }
      ctrl.destroy();
      return res;
    }
  };
})();`;
