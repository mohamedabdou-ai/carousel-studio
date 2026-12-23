/* Rendered text integrity: compare the spec twin with visible words grouped
 * by slot key. Art may replace a native slot, but may not drop or double it. */
(function () {
  var Q = CS.qav;
  function words(text) {
    return CS.core.text.stripMarkup(String(text || '')).normalize('NFKC')
      .replace(/[\u0640\u064b-\u065f\u0670]/g, '')
      .replace(/[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g, '')
      .replace(/[\u0660-\u0669\u06f0-\u06f9]/g, function (d) { return String(d.charCodeAt(0) % 16); })
      .replace(/(?<=[0-9])[,\u066c](?=[0-9]{3}(?:[^0-9]|$))/g, '')
      .match(/[\p{L}\p{M}\p{N}]+/gu) || [];
  }
  function occurrences(hay, needle) {
    var count = 0;
    for (var i = 0; i <= hay.length - needle.length; i++) {
      if (needle.every(function (w, j) { return hay[i + j] === w; })) { count++; i += needle.length - 1; }
    }
    return count;
  }
  function collect(root, numerals) {
    var slots = new Map(), ignored = 'style,script,template,.cs-header,.cs-footer,.cs-decor,.cs-marks,[data-decor],[data-ghost="1"],[aria-hidden="true"]';
    function append(key, text) {
      if (!slots.has(key)) slots.set(key, []);
      slots.get(key).push(text);
    }
    function visit(e, key, figure) {
      // The export stage is aria-hidden; only exclusions inside this slide apply.
      if (e.matches(ignored) || e.hidden) return;
      var c = getComputedStyle(e);
      if (c.display === 'none' || c.visibility === 'hidden' || +c.opacity === 0) return;
      var own = e.getAttribute('data-slot-key'), slot = e.getAttribute('data-slot');
      if (numerals && e.matches('[data-art="numeral"] [data-part="figure"]')) figure = e;
      key = figure || own || (slot ? (root.getAttribute('data-cs-slide') || '') + '.' + slot : key);
      var boundary = own || slot || e.matches('br,.cs-ln') || /^(block|flex|grid|table|list-item)/.test(c.display);
      if (boundary) append(key, ' ');
      for (var n = e.firstChild; n; n = n.nextSibling) {
        if (n.nodeType === 1) { visit(n, key, figure); continue; }
        if (n.nodeType !== 3 || !Q._rendered.alpha(c.color)) continue;
        // A space at a soft line break can have no client rect and still separate two words.
        if (/^[ \t\n\r\f]+$/.test(n.nodeValue)) { append(key, ' '); continue; }
        var range = document.createRange(); range.selectNodeContents(n);
        if (Array.from(range.getClientRects()).some(function (r) { return r.width > 0 && r.height > 0; })) append(key, n.nodeValue);
      }
      if (boundary) append(key, ' ');
    }
    visit(root, (root.getAttribute('data-cs-slide') || '') + '.text');
    return new Map(Array.from(slots, function (pair) { return [pair[0], words(pair[1].join(''))]; }));
  }
  Q.collectSlotWords = collect;
  ['C2.text-dropped', 'C2.text-duplicated'].forEach(function (id) {
    Q.add('rendered', { id: id, ids: [id], run: function (ctx) {
      var out = [];
      (ctx.S || []).forEach(function (S) {
        if (ctx.slideFilter && !ctx.slideFilter.has(S.id)) return;
        // A stored non-mock plan does not promise the optional demo input.
        var anchor = S.slide.visual && S.slide.visual.anchor;
        var inactiveDemo = anchor && anchor.kind !== 'mock' && !CS.visual?.free?.active(S.slide);
        var expected = CS.qa._.slideFields(S.slide).filter(function (f) { return f.field !== 'number' && !(inactiveDemo && /^demo(?:\.|-caption$)/.test(f.field)); });
        var number = S.slide.number;
        if (number && number.value != null) expected.push({ key: S.id + '.number', text: String(number.value) + ' ' + (number.unit || '') });
        if (typeof S.slide.quote === 'string') expected.push({ key: S.id + '.quote', text: S.slide.quote });
        var slots = collect(S.el), actual = Array.from(slots.values()), twins = expected.map(function (f) { return words(f.text); }), seen = new Set();
        // Group numeral components through the same visibility-aware walk.
        var numbers = Array.from(collect(S.el, true).values());
        expected.forEach(function (f, i) {
          var needle = twins[i];
          if (!needle.length) return;
          var sequences = f.key === S.id + '.number' ? numbers : actual;
          var count = sequences.reduce(function (n, ws) { return n + occurrences(ws, needle); }, 0);
          var allowed = twins.reduce(function (n, ws) { return n + occurrences(ws, needle); }, 0);
          var bad = id === 'C2.text-dropped' ? count === 0 : count > allowed;
          var phrase = needle.join('\u0000');
          if (!bad || seen.has(phrase)) return;
          seen.add(phrase);
          // These are engine integrity failures, independent of visual rollout.
          out.push(Q._rendered.finding(ctx, id, S, 'BLOCK', { el: f.key }, f.key));
        });
      });
      return out;
    } });
  });
  /** The pieces an element is painted in, from the slide down (CSS 2.2 appendix E): a layer above or below the flow, or 0 for a box the flow paints as one piece. */
  function paintPieces(el, root) {
    const out = [];
    for (let n = el.ownerSVGElement ? el.closest("svg") : el; n && n !== root; n = n.parentElement) {
      const c = getComputedStyle(n), z = parseInt(c.zIndex, 10) || 0, item = /flex|grid/.test(getComputedStyle(n.parentElement).display), placed = c.position !== "static";
      const context = c.zIndex !== "auto" && (placed || item) || c.transform !== "none" || +c.opacity < 1 || c.filter !== "none" || c.isolation === "isolate";
      if (!context && !placed && !item && !/^inline-/.test(c.display) && !n.matches("svg,img,video")) continue;
      if (!context && out.some(u => u.level)) continue; // what is placed inside such a box is stacked with what is outside it
      out.unshift({ node: n, z, level: context || placed ? z < 0 ? -1 : 1 : 0 });
    }
    return out;
  }

  /** True when the fill of `shape` is painted after the words of `el`, or with `fill` after its own fill. */
  function paintsOver(shape, el, root, fill) {
    const a = paintPieces(shape, root), b = paintPieces(el, root), after = (p, q) => !!(p.compareDocumentPosition(q) & Node.DOCUMENT_POSITION_FOLLOWING);
    let i = 0;
    while (a[i] && b[i] && a[i].node === b[i].node) i++;
    const x = a[i], y = b[i];
    if (x && y) return x.level !== y.level ? x.level > y.level : x.z !== y.z ? x.z > y.z : after(y.node, x.node);
    return x ? x.level > 0 || !x.level && (fill || after(el, x.node)) : y ? y.level < 0 : !!fill && after(el, shape);
  }

  /** The part of a filled shape that is certainly painted: inside its rounded or turned corners and what its frames let through. Null when nothing is certain. */
  function solidPart(S, el, icon) {
    const parse = CS.qa._.dom.parseCssColor, c = getComputedStyle(el), svg = el.ownerSVGElement;
    let box = S.rel(el.getBoundingClientRect()), alpha = 1, turn = new DOMMatrix();
    if (c.clipPath !== "none" || !icon && c.maskImage && c.maskImage !== "none") return null;
    for (let n = el; n && n !== S.el; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.mixBlendMode !== "normal") return null;
      alpha *= +s.opacity;
      if (s.transform !== "none") turn = new DOMMatrix(s.transform).multiply(turn);
    }
    const ink = parse(icon ? c.color : svg ? c.fill : c.backgroundColor), full = ink && ink.a * alpha * (svg ? +c.fillOpacity : 1) >= 0.5;
    const paint = c.backgroundImage, stops = !svg && /gradient/.test(paint) && !/url\(/.test(paint) && c.backgroundSize === "auto" ? paint.match(/(?:rgba?|color)\([^()]*\)/g) || [] : [];
    if (!full && !(stops.length && stops.every(k => { const v = parse(k); return v && v.a * alpha >= 0.5; }))) return null;
    const size = Math.hypot(turn.a, turn.b) || 1, sin = Math.abs(turn.b) / size, cos = Math.abs(turn.a) / size;
    const w = svg ? box.w : el.offsetWidth * size, h = svg ? box.h : el.offsetHeight * size, r = c.borderTopLeftRadius || "0";
    const round = icon ? Math.min(w, h) * 0.2 : svg ? (el.localName === "rect" ? 0 : Math.min(w, h) * 0.15) : Math.min(parseFloat(r) * (/%/.test(r) ? Math.min(w, h) / 100 : 1), w / 2, h / 2) * 0.3;
    const iw = w * cos - h * sin - 2 * round, ih = h * cos - w * sin - 2 * round;
    box = { x: box.x + (box.w - iw) / 2, y: box.y + (box.h - ih) / 2, w: iw, h: ih };
    for (let n = el.parentElement; n && n !== S.el; n = n.parentElement) {
      if (getComputedStyle(n).overflow === "visible") continue;
      const f = S.rel(n.getBoundingClientRect()), x = Math.max(box.x, f.x), y = Math.max(box.y, f.y);
      box = { x, y, w: Math.min(box.x + box.w, f.x + f.w) - x, h: Math.min(box.y + box.h, f.y + f.h) - y };
    }
    return box.w > 0 && box.h > 0 ? { el, box, ink: full ? ink : null } : null;
  }

  /** Words of a free design that something is drawn on: the page's own header or footer, a shape in front of them, a shape of nearly their colour under part of them, or other words. */
  function coveredWords(rc, S) {
    const D = CS.qa._.dom, p = D.param(rc, "D2.text-covered"), texts = D.collectTexts(S), hit = (a, b) => D.intersects(a, b, p.tolerancePx);
    const lum = c => D.lumOf(c.r, c.g, c.b), near = (a, b) => !!a && !!b && D.lumRatio(lum(a), lum(b)) < p.minRatio;
    const holds = (b, r) => r.x >= b.x && r.y >= b.y && r.x + r.w <= b.x + b.w && r.y + r.h <= b.y + b.h;
    const wide = (a, b) => Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), tall = (a, b) => Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    const chrome = texts.filter(it => it.chrome).flatMap(it => it.inkRects);
    S.el.querySelectorAll(".cs-header,.cs-footer,.cs-header *,.cs-footer *").forEach(e => {
      if (D.paintedBox(e) && e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) chrome.push(S.rel(e.getBoundingClientRect()));
    });
    const words = texts.filter(it => !it.chrome && it.inkRects.length && D.paintVisible(it.el, S.el)).map(it => {
      const ink = D.parseCssColor(it.cs.color), ground = D.domBackground(it.el, S).colors;
      let line = it.el, alpha = ink ? ink.a : 0;
      while (getComputedStyle(line).display === "inline" && line.parentElement !== S.el) line = line.parentElement;
      for (let n = it.el; n && n !== S.el; n = n.parentElement) alpha *= +getComputedStyle(n).opacity;
      return { el: it.el, rects: it.inkRects, ink, line, field: it.el.closest("[data-field]"),
        // A giant numeral is often set half behind a panel on purpose, and a faint word is a drawing.
        giant: it.fontPx >= p.ornamentPx && /^[\p{N}%+.,٫٬]+$/u.test(it.text.trim()), faint: alpha < 0.5 || ground.length > 0 && ground.every(g => near(ink, g)) };
    }).filter(w => w.ink && w.ink.a > 0);
    const shapes = Array.from(S.el.querySelectorAll(".cs-content *")).filter(e => (!e.ownerSVGElement || /^(rect|circle|ellipse)$/.test(e.localName) && !e.closest(".cs-icon,[data-icon]")) && D.paintVisible(e, S.el))
      .map(e => solidPart(S, e, e.matches(".cs-icon,[data-icon]"))).filter(Boolean);
    const apart = (a, b, f) => !(a.contains(b) || b.contains(a) || f && b.closest("[data-field]") === f);
    function onWords(s, w) {
      if (!apart(w.el, s.el, w.field)) return false;
      const cut = w.rects.filter(r => hit(r, s.box)), b = s.box;
      if (!cut.length || w.giant && cut.reduce((n, r) => n + wide(r, b) * tall(r, b), 0) < w.rects.reduce((n, r) => n + r.w * r.h, 0) / 2) return false;
      // One thin line through the middle of the words strikes them out on purpose.
      const top = Math.min(...cut.map(r => r.y)), end = Math.max(...cut.map(r => r.y + r.h));
      if (b.h <= p.strikePx && b.w > 3 * b.h && Math.abs(2 * b.y + b.h - top - end) < (end - top) / 2) return false;
      if (paintsOver(s.el, w.el, S.el)) return true;
      if (!near(w.ink, s.ink) || w.rects.every(r => holds(b, r))) return false;
      // The words' own tile, or any other fill between the two, hides the shape there.
      return !shapes.some(k => k !== s && !k.el.contains(s.el) && cut.every(r => holds(k.box, r)) && paintsOver(k.el, s.el, S.el, true) && (k.el.contains(w.el) || !paintsOver(k.el, w.el, S.el)));
    }
    const mixed = (w, o) => o.line !== w.line && apart(w.el, o.el, w.field) && !w.faint && !o.faint && !w.giant && !o.giant &&
      w.rects.some(r => o.rects.some(b => hit(r, b) && tall(r, b) > Math.min(r.h, b.h) * 0.35));
    return words.filter(w => w.rects.some(r => chrome.some(b => D.intersects(r, b, 1))) || shapes.some(s => onWords(s, w)) || words.some(o => mixed(w, o))).map(w => w.el);
  }
  Q.add('rendered', { id: 'D2.text-covered', ids: ['D2.text-covered'], run: function (ctx) {
    return (ctx.S || []).filter(function (S) { return S.el.querySelector('.cs-content.cs-free'); }).flatMap(function (S) {
      var keys = coveredWords(ctx, S).map(function (el) { return CS.qa._.dom.domKey(S, el); });
      return Array.from(new Set(keys), function (key) { return Q._rendered.finding(ctx, 'D2.text-covered', S, 'BLOCK', { el: key }, key); });
    });
  } });

  Q.add('text', { id: 'D8.tone-flat', ids: ['D8.tone-flat'], run: function (ctx) {
    var entry = ctx.R.checks['D8.tone-flat'], p = entry && entry.def.params;
    if (!p || ctx.spec.style && ctx.spec.style.visualMode === 'off') return [];
    var ss = ctx.slides.filter(function (s) { return s.type !== 'cover' && s.type !== 'poster'; });
    if (ss.length < p.minInner || !ss.some(function (s) { return s.visual && !(s.visual.person && Object.keys(s.visual).length === 1); })) return [];
    var count = ss.filter(function (s) { return CS.visual?.free?.active(s) || s.visual && /^(field|invert)$/.test(s.visual.tone); }).length;
    if (count >= p.min) return [];
    var capped = p.rollout && p.rollout.stage === 0;
    var f = Q._rendered.finding(ctx, 'D8.tone-flat', { id: ss[0].id }, capped ? p.rollout.stage0Sev : 'FIX', { count: count, min: p.min });
    f.prospect = !!capped;
    return [f];
  } });
})();
