/* src/visual/identity.js - a creator's saved identity (CONTRACT 6.4b). style.identity is a frozen copy of the parts of identity.json that draw a post, and the identity
 * preset is the neutral look it is laid over. CS.identity.resolve adds it to the layer model (after the brand, before the post's own overrides), finish computes what the
 * preset's sheet reads, chrome builds the fixed marks (the creator's, the product's, the handle and the counter), decorate paints the slide's tone and the cover's picture, and
 * fit steps a template's type to its words. core calls these only for a post on the identity preset; nothing here touches another look. */
(function () {
  var V = CS.visual, C = CS.core;
  /* The fixed rows on the 1080 x 1440 canvas. The marks of a bar and a capsule sit between Instagram's corner controls (keepOuts), a split header sits under them; the body
   * takes what is left and ends above the lower controls. */
  var FOOT = { x: 174, y: 1322, w: 732, h: 49 }, TOP = { x: 234, y: 54, w: 612, h: 72 };
  var ROWS = {
    bar: { header: TOP, footer: FOOT, body: { x: 114, y: 206, w: 852, h: 1048 } },
    pill: { header: TOP, footer: FOOT, body: { x: 114, y: 182, w: 852, h: 1072 } },
    split: { header: { x: 114, y: 165, w: 852, h: 80 }, footer: FOOT, body: { x: 114, y: 261, w: 852, h: 993 } }
  };
  var CSS_ROLE = { bg: "bg", surface: "surface", ink: "ink", inkMuted: "ink-muted", accent: "accent", accent2: "accent-2", onAccent: "on-accent", line: "line" };
  var TINT = { bg: { mix: ["bg", "accent", 0.14] }, surface: "surface", ink: "ink", inkMuted: { muted: 4.7 }, accent: "accent" };

  function at(o, path) { return path.split(".").reduce(function (v, k) { return v == null ? v : v[k]; }, o); }
  function light(hex) { return C.color.contrast(hex, "#000000") > C.color.contrast(hex, "#FFFFFF"); }

  /* The snapshot as a layer: only the paths an override may touch, through the same checks. What the identity leaves out follows what it says. */
  function resolve(st, snap, R) {
    var t = snap.tokens, ty = t.type || {}, a = t.art || {}, r = a.radius || 0, line = a.outline || 0, sc = ty.scale || {}, given = JSON.parse(JSON.stringify(t));
    if (!ty.heading) given.type.heading = Object.assign({}, ty.display);
    if (sc.hero) given.type.scale.heroTarget = Math.round((sc.hero[0] + sc.hero[1]) / 2);
    if (sc.title) given.type.scale.h2 = given.type.scale.h1 = sc.title;
    st.artSupport = ["accent2", "accent"]; // the drawings wear the creator's own two colours
    st.roles.surface = st.roles.accent2 = null;
    if (!t.roles.inkMuted) given.roles.inkMuted = C.color.mix(t.roles.ink, t.roles.bg, 0.3);
    R.paths.forEach(function (path) {
      var v = at(given, path), ok;
      if (v === undefined) return;
      ok = R.sanitize(path, v);
      if (ok === undefined) R.note(st, path, v, at(st, path), "invalid"); else R.assign(st, path, ok, "identity");
    });
    st.art.radius = { chip: r ? 80 : 0, tile: Math.round(r * 0.6), card: r, panel: r, window: r };
    st.art.container = r ? "app-tile" : "square"; st.art.cap = r ? "round" : "butt"; st.art.join = r ? "round" : "miter";
    st.art.outline = line; st.art.mark = line >= 3 ? "outline" : "fill";
    st.art.shadow = a.shadow === "hard" ? { kind: "hard", dx: line ? 10 : 0, dy: line ? 10 : 16 } : a.shadow === "soft" ? { kind: "soft", dx: 0, dy: 10, blur: 34 } : { kind: "none" };
    if (a.fill === "tint") st.tones.field = { roles: TINT };
    if (st.ctx.visualMode === "off") st.ctx.visualMode = "manual";
    st.variants.cover = [snap.cover.variant].concat(st.variants.cover.filter(function (v) { return v !== snap.cover.variant; }));
    st.identity = JSON.parse(JSON.stringify(snap));
    st.chromeRows = ROWS[snap.chrome.arrangement];
  }

  /* An emphasised word in large type: the accent where it reads on the ground (over 3:1, as a thumbnail softens it), else the second accent, else the accent moved until it does. */
  function emphasis(tone) {
    var hit = [tone.accent, tone.accent2].filter(function (c) { return c && C.color.contrast(c, tone.bg) >= 3.3 && C.color.contrast(c, tone.ink) >= 1.6; })[0];
    return hit || C.color.ensureContrast(tone.accent, tone.bg, 3.3).hex;
  }

  /* A panel in the second accent (data-tone s1). */
  function second(r) {
    var bg = r.accent2, on = [r.ink, r.bg].filter(function (x) { return C.color.contrast(x, bg) >= 4.5; })[0] || C.color.onColor(bg);
    return Object.assign({}, r, { bg: bg, surface: C.color.mix(bg, r.surface, 0.5), ink: on, inkMuted: on, accent: C.color.contrast(r.accent, bg) >= 3 ? r.accent : on, accent2: on, line: C.color.mix(on, bg, 0.7) });
  }

  function finish(tokens) {
    var c = tokens.css, i = tokens.identity, r = tokens.roles, art = tokens.art, ch = i.chrome, mix = C.color.mix;
    tokens.tones.s1 = Object.assign({}, tokens.tones.base, second(tokens.tones.base));
    var ground = r[ch.ground || (ch.arrangement === "pill" ? "surface" : "bg")], sh = art.shadow;
    // Where no accent stands apart from the ink of its ground, the word keeps the ink and gets a line under it.
    Object.keys(tokens.tones).forEach(function (k) { var t = tokens.tones[k]; t.em = emphasis(t); t.emLine = t.em === t.ink ? t.accent2 : "transparent"; });
    c["--cs-tone-s1-bg"] = tokens.tones.s1.bg; c["--cs-tone-s1-ink"] = tokens.tones.s1.ink;
    c["--cs-id-em"] = tokens.tones.base.em; c["--cs-id-em-line"] = tokens.tones.base.emLine;
    var top = sizes(tokens.type.scale, STEPS, STEPS); Object.keys(top).forEach(function (k) { c["--cs-id-" + k] = top[k]; });
    c["--cs-header-pad-x"] = tokens.chromeRows.header.x + "px";
    c["--cs-id-mark-bg"] = ground;
    c["--cs-id-mark-ink"] = [r.ink, r.bg].filter(function (x) { return C.color.contrast(x, ground) >= 4.5; })[0] || C.color.onColor(ground);
    c["--cs-id-rule"] = (art.outline || (ground === r.bg ? 3 : 0)) + "px";
    // The shadow belongs to the ground it falls on: ink beside an ink outline, else a deeper shade of the ground.
    if (sh.kind !== "none") c["--cs-art-shadow"] = sh.dx + "px " + sh.dy + "px " + (sh.kind === "hard" ? 0 : sh.blur) + "px " + (sh.kind === "soft" ? r.ink + "2E" : art.outline ? r.ink : mix(r.bg, r.accent, 0.34));
  }

  /* ---- the fixed marks ---- */

  function chrome(cx, K) {
    var t = cx.tokens, i = t.identity, ch = i.chrome, p = i.product, split = ch.arrangement === "split", ground = t.css["--cs-id-mark-bg"], cover = cx.type === "cover";
    var header = K.set(K.el("header", "cs-header"), { "data-layer": "chrome", "data-m": "chrome" });
    var footer = K.set(K.el("footer", "cs-footer"), { "data-layer": "chrome", "data-m": "footer", "data-swipe": cx.swipe });
    function url(id) { var a = id && K.asset(cx, id); return a && a.url; }
    function mark(cls, name, pos, o) {
      var m = K.item(cx, cls, name, "header-" + pos).el, src = o.show !== "name" && o.url, text = src && o.show === "logo" ? "" : o.text;
      if (!src && !text) return null;
      m.innerHTML = (src ? '<img alt="" data-logo decoding="async" draggable="false" src="' + K.esc(src) + '">' : "") + (text ? "<bdi>" + K.html(text, cx, { markup: false, words: false }) + "</bdi>" : "");
      if (src && o.ground && (o.ground === "light") !== light(ground)) { m.dataset.plate = o.ground; m.firstElementChild.style.backgroundColor = o.ground === "dark" ? "#151515" : "#ffffff"; }
      return m;
    }
    var logo = url(ch.logo) || (typeof cx.opts.assets === "function" && cx.opts.assets("logo")?.url) || cx.brand?.visual?.logo?.dataUri;
    var own = mark("cs-own", "own", "start", { show: ch.own, url: logo, text: ch.name || cx.brand?.name || "" });
    var product = p && mark("cs-product", "product", "end", { show: p.show || "logo+name", url: url(p.assetId), text: p.name, ground: p.ground });
    if (split) [own, product].forEach(function (m) { if (m) header.appendChild(m); });
    else if (own || product) {
      var pill = K.set(K.el("span", "cs-id-pill"), { "data-pos": "center" });
      if (own) pill.appendChild(own);
      if (own && product) { var join = K.set(K.el("span", "cs-id-join"), { "data-part": "join", "aria-hidden": "true" }); if (ch.arrangement === "pill") join.textContent = "\u00D7"; pill.appendChild(join); }
      if (product) pill.appendChild(product);
      header.appendChild(pill);
    }
    var multi = cx.total > 1 && !cover, handle = !cover && ch.handle !== "none" && cx.brand?.handle, dots = ch.counter === "dots" && cx.total <= 12;
    if (handle) {
      var h = K.item(cx, "cs-handle", "handle", "footer-start").el;
      h.innerHTML = C.text.toHTML("@" + String(handle).replace(/^@/, ""), { digits: cx.digits, lang: cx.lang, markup: false, wordSpans: false });
      footer.appendChild(h);
    }
    if (multi && ch.counter !== "none") {
      var n = K.item(cx, "cs-counter", "counter", handle ? "footer-end" : "footer-center").el, conv = function (x) { return C.text.digits.convert(String(x), cx.digits); };
      if (dots) {
        var row = K.set(K.el("span", "cs-id-dots"), { "aria-hidden": "true" });
        for (var j = 0; j < cx.total; j++) row.appendChild(K.set(K.el("i"), { "data-on": j === cx.index ? 1 : 0 }));
        n.appendChild(row);
      } else n.innerHTML = '<bdi dir="ltr" class="' + (cx.digits === "arabic-indic" ? "cs-num" : "cs-ltr") + '" data-run="number">' + K.esc(conv(cx.index + 1) + " / " + conv(cx.total)) + "</bdi>";
      footer.appendChild(n);
    }
    return { header: header, footer: footer };
  }

  /* ---- tone and cover ---- */

  function toneOf(cx) {
    if (cx.type === "cover") return cx.variant === "id-band" ? "field" : "base";
    return cx.slide.visual?.tone || "base";
  }
  function setEm(n, tone) { n.style.setProperty("--cs-id-em", tone.em); n.style.setProperty("--cs-id-em-line", tone.emLine); }
  function paint(root, tone, name) {
    Object.keys(CSS_ROLE).forEach(function (k) { if (tone[k]) root.style.setProperty("--cs-" + CSS_ROLE[k], tone[k]); });
    setEm(root, tone); root.style.setProperty("--cs-bg-image", "none");
    root.dataset.tone = name;
  }

  function box(cls, m) { var n = document.createElement("div"); n.className = cls; n.dataset.m = m; return n; }
  function photo(cx, id, kind, slot) {
    var n = box("cs-media-slot " + (kind === "person" || slot === "main" ? "cs-id-photo" : "cs-id-object"), "media");
    n.dataset.slot = kind === "person" ? "presenter" : "media"; n.dataset.kind = "media"; n.dataset.optional = "";
    return C.compose.media(n, { slot: kind === "person" ? "cutout" : "photo", assetId: id, imageOnly: true }, cx) && n.querySelector("img") ? n : null;
  }
  /* The topic's own drawing (visual.anchor: an icon of the pack or one of the drawn objects), when the post brings no picture. */
  function drawing(cx, tone, size, main) {
    var a = cx.slide.visual?.anchor, A = CS.art, o, art, n;
    if (!a || !A || !(a.icon || a.object)) return null;
    o = { ctx: { slideId: cx.id, seed: C.canon.fnv1a64(cx.id + "|cover"), rtl: cx.dir !== "ltr", lang: cx.lang, tokens: tone, art: cx.tokens.art,
      data: { pack: V._.block("cs-icon-pack"), objects: V._.block("cs-icon-objects") } }, size: size, treatment: "bare" };
    art = (a.object && A.object?.(a.object, o)) || (a.icon && A.icon?.(a.icon, o));
    if (!art) return null;
    n = box("cs-media-slot " + (main ? "cs-id-photo" : "cs-id-object"), "media");
    n.dataset.slot = "media"; n.dataset.kind = "media"; n.dataset.mediaKind = "drawing"; n.dataset.drawingInk = tone.ink; n.appendChild(art);
    return n;
  }

  function cover(root, cx) {
    var i = cx.tokens.identity, v = cx.variant, main = root.querySelector(".cs-content"), own = i.cover, spec = cx.spec, clip = main.querySelector('[data-slot="media"]');
    var tones = cx.tokens.tones, person = spec.cover?.presenter?.assetId || (own.photoKind === "person" && own.photo), subject = box("cs-id-subject", "decor-item"), first, second;
    delete subject.dataset.m;
    // The post's own picture is already in the slot the template filled (footage and still pictures alike).
    if (clip && clip.dataset.mediaState === "missing") { if (!cx.isEdit) clip.remove(); clip = null; }
    if (person) {
      first = photo(cx, person, "person", "main");
      if (first && !root.dataset.coverClip) {
        first.dataset.presenterPose = "cover"; root.dataset.presenter = "1";
        if (own.face && person === own.photo) first.dataset.presenterFace = [own.face.x, own.face.y, own.face.w, own.face.h].join(",");
        var recipe = spec.cover?.motion?.recipe;
        if (recipe && CS.motion?.presenter?.excluded(recipe, cx.tokens.presetId)) root.dataset.presenterMotionFallback = recipe;
      }
    }
    if (clip) { clip.classList.add(first ? "cs-id-object" : "cs-id-photo"); if (first) second = clip; else first = clip; }
    if (!first && own.photo) first = photo(cx, own.photo, "object", "main");
    if (!first) first = drawing(cx, tones.field, 620, true);
    else if (!second && person) second = drawing(cx, tones.invert, 220, false);
    if (first) subject.appendChild(first);
    if (second) { subject.appendChild(second); subject.dataset.pair = "1"; }
    if (!first) subject.dataset.empty = "1";
    main.appendChild(subject);
  }

  function decorate(root, cx) {
    var t = cx.tokens, name = toneOf(cx);
    root.dataset.idMarks = t.identity.chrome.arrangement;
    if (name !== "base" && t.tones[name]) paint(root, t.tones[name], name);
    // A panel of a free slide has its own tone: its emphasis and its second accent follow it.
    root.querySelectorAll(".cs-free [data-tone]").forEach(function (n) {
      var k = t.tones[n.dataset.tone];
      if (k) { setEm(n, k); n.style.setProperty("--cs-accent-2", k.accent2 || k.accent); }
    });
    // The figure and its unit are two parts, so a template can set the figure bigger.
    root.querySelectorAll('.cs-free [data-field="number"]').forEach(function (n) {
      var v = cx.slide.number || {}, u = v.unit == null ? "" : String(v.unit);
      n.innerHTML = '<span class="cs-fig-v" data-run="number">' + C.compose.html(String(v.value), cx) + "</span>" + (u ? ' <span class="cs-fig-u">' + C.compose.html(u, cx) + "</span>" : "");
    });
    // A connector of one or two letters keeps its neighbour: no line of a template ends on it, and none is left alone on the last line.
    if (!cx.isEdit) root.querySelectorAll(".cs-free .w").forEach(function (w) {
      var gap = w.nextSibling, next = w.nextElementSibling, t = letters(w), last = next && !next.nextElementSibling && letters(next).length < 4;
      if (gap && next && gap.nodeType === 3 && /^ +$/.test(gap.data) && t && (t.length < 3 || t === "ولا" || last) && letters(next).length < 10 && t.length < 10) gap.data = "\u00A0";
    });
    if (cx.type === "cover" && /^id-/.test(cx.variant)) cover(root, cx);
  }
  function letters(n) { return n.textContent.replace(/[^\u0621-\u064A]/g, ""); }

  /* ---- the type of a free slide ---- */

  /* A template writes its type in the --cs-id-* sizes, in 14 steps: 14 is the top of the identity's own ranges and 4 the bottom. A page with many words goes on under
   * the ranges, down to the smallest type a phone reads (0), and its blocks move closer together (gap between them, pad inside a row, tight between a point and its text). */
  var STEPS = 14, LOW = 4;
  function sizes(sc, k, q) {
    function at(a, b, floor, x) { x = ((x == null ? k : x) - LOW) / (STEPS - LOW); return Math.round(x < 0 ? a + (a - Math.min(a, floor)) * x * (STEPS - LOW) / LOW : a + (b - a) * x) + "px"; }
    return { hero: at(sc.title[0], Math.max(sc.title[1], sc.hero[1]), 56), title: at(sc.title[0], sc.title[1], 56), h: at(Math.max(44, sc.body[0] * 1.1), Math.max(sc.body[1], sc.title[1] * 0.82), 42),
      body: at(sc.body[0], sc.body[1], 42), num: at(150, 400, 110, Math.min(q, 0.35 * STEPS + k * 0.65)), gap: at(36, 36, 22), pad: at(20, 24, 17), tight: at(16, 16, 4) };
  }
  /* Every text that stands in a painted box and grows with the steps, with the reach of its letters from the top of the line's own box, in parts of the type size: the tails
   * of an Arabic face hang lower than a tight line is high, so a box with room for the lines may still be touched (D2.text-padding, which leaves small tags out). */
  var pen, SPARE = 14.5;
  function painted(n) {
    var cs = getComputedStyle(n);
    return cs.backgroundImage !== "none" || !/^(transparent|rgba\(.*, 0\))$/.test(cs.backgroundColor) || parseFloat(cs.borderTopWidth) + parseFloat(cs.borderBottomWidth) > 0;
  }
  function px(n) { return parseFloat(getComputedStyle(n).fontSize); }
  function boxed(free, low, high) {
    var g = canvas(), out = [];
    free.querySelectorAll('[data-fit="css"]').forEach(function (n) {
      var cs = getComputedStyle(n), box = n, m, all = document.createRange();
      while (box !== free && !painted(box)) box = box.parentElement;
      if (box === free || /^(small|micro|chip|tool)$/.test(n.dataset.role) || n.dataset.field === "number" || !n.textContent.trim()) return;
      g.font = cs.fontWeight + " 64px " + cs.fontFamily; m = g.measureText(n.textContent); all.selectNodeContents(n);
      out.push({ n: n, box: box, all: all, up: (m.fontBoundingBoxAscent - m.actualBoundingBoxAscent) / 64, down: (m.fontBoundingBoxAscent + m.actualBoundingBoxDescent) / 64 });
    });
    low(); out.forEach(function (t) { t.low = px(t.n); });
    high(); return out.filter(function (t) { return px(t.n) > t.low; });
  }
  function touches(t, s) {
    var z = px(t.n) * s, b = t.box.getBoundingClientRect();
    return Array.prototype.some.call(t.all.getClientRects(), function (r) { return r.width > 1 && (r.top + t.up * z - b.top < SPARE * s || b.bottom - r.top - t.down * z < SPARE * s); });
  }
  function canvas() { return pen || (pen = document.createElement("canvas").getContext("2d", { willReadFrequently: true })); }

  /* The most lines the main text of a slide may run over (D6.lines), by type. */
  var LINES = { cta: [3, "title", "body"], rehook: [4, "headline", "sub"], poster: [3, "headline"], other: [6, "body"] };
  function spills(free, texts) {
    var z = free.getBoundingClientRect(), s = z.width / free.offsetWidth || 1, most = LINES[free.closest(".cs-slide")?.dataset.type] || LINES.other, sum = 0;
    if (texts) most.slice(1).forEach(function (f) {
      var n = free.querySelector('[data-field="' + f + '"]'), cs = n && getComputedStyle(n);
      if (n) sum += Math.round((n.getBoundingClientRect().height / s - parseFloat(cs.paddingBlockStart) - parseFloat(cs.paddingBlockEnd)) / parseFloat(cs.lineHeight));
    });
    if (sum > most[0] || (texts && texts.some(function (t) { return touches(t, s); }))) return true;
    return Array.prototype.some.call(free.querySelectorAll("*"), function (n) {
      if (n.closest("svg,style") || n.parentElement.closest("[data-fit]")) return false;
      if (n.matches("[data-icon],[data-object]") && n.parentElement.childElementCount === 1) return false; // a drawing alone in its tile may lean out of it
      var text = n.dataset.fit === "css";
      if (text && n.scrollWidth > n.clientWidth + 1 && n.clientWidth) return true;
      if (!texts) return false;
      // The words stay inside the padding of the block that holds them, not only inside its edge.
      var cs = getComputedStyle(n), ps = getComputedStyle(n.parentElement), r = n.getBoundingClientRect(), p = n.parentElement.getBoundingClientRect(), e = 1.5 * s;
      if (cs.position === "absolute" || cs.display === "inline") return false;
      if (/^H[23]$/.test(n.tagName) && r.height > (n.tagName === "H2" ? 3.4 : 4.4) * parseFloat(cs.lineHeight) * s) return true;
      function pad(k) { return (cs.transform === "none" ? parseFloat(ps["padding" + k]) * s : 0) - e; } // a turned tile may lean into the padding
      if (r.top < p.top + pad("Top") || r.bottom > p.bottom - pad("Bottom") || r.left < p.left + pad("Left") || r.right > p.right - pad("Right")) return true;
      // Nor may a card that cuts its overflow cut the words of a block inside it.
      for (var a = n.parentElement.parentElement, b; text && a && a !== free; a = a.parentElement)
        if (getComputedStyle(a).overflowY !== "visible" && (b = a.getBoundingClientRect(), r.top < b.top - e || r.bottom > b.bottom + e)) return true;
      return false;
    });
  }
  /* Two lines of large type never touch: where a tail (\u064A \u062C \u0642) comes down on a tall letter (\u0643 \u0623 \u0644) of the next line, the text opens by what is missing. It is read
   * from the glyphs, column by column at 64 px to the em, once the words have their lines. An approved post has the same fonts and sizes, so it opens the same way. */
  function ink(line, left, z, w) {
    var g = canvas(), h = 96, up = [], down = [], d, x, y;
    g.canvas.width = w; g.canvas.height = 2 * h; g.textAlign = "left";
    line.forEach(function (word) {
      var c = getComputedStyle(word.host);
      g.font = c.fontWeight + " 64px " + c.fontFamily; g.direction = c.direction;
      g.fillText(word.text, (word.left - left) * z, h);
    });
    d = g.getImageData(0, 0, w, 2 * h).data;
    for (x = 0; x < w; x++) for (up[x] = down[x] = -h, y = 0; y < 2 * h; y++) if (d[(y * w + x) * 4 + 3] > 127) { up[x] = Math.max(up[x], h - y); down[x] = y + 1 - h; }
    return { up: up, down: down };
  }
  /* The words of a text with their places, in reading order; the page being edited has no word marks, so they are read from the text itself. */
  function wordsOf(n) {
    var walk = document.createTreeWalker(n, 4), range = document.createRange(), out = [], node, m, r, find = /[^\s\u00A0]+/g;
    while ((node = walk.nextNode())) while ((m = find.exec(node.data))) {
      range.setStart(node, m.index); range.setEnd(node, m.index + m[0].length); r = range.getBoundingClientRect();
      if (r.width) out.push({ text: m[0], host: node.parentElement, left: r.left, right: r.right, mid: r.top + r.height / 2 });
    }
    return out;
  }
  /* A drawing alone in a box that cuts its overflow is drawn as large as the box shows whole. */
  function drawings(free) {
    free.querySelectorAll("[data-icon]").forEach(function (n) {
      var box = n.parentElement, cs = getComputedStyle(box), art = n.firstElementChild, room;
      if (!art || art.localName !== "svg" || box.childElementCount !== 1 || cs.overflowY === "visible") return;
      room = Math.floor(Math.min(box.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), box.clientHeight - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)));
      if (room > 0 && room < parseFloat(getComputedStyle(art).width)) art.style.width = art.style.height = room + "px";
    });
  }
  /* The widths of a text's lines, in the slide's own pixels. */
  function widths(n) {
    var lines = {}, s = n.getBoundingClientRect().width / n.offsetWidth || 1;
    wordsOf(n).forEach(function (w) { var k = Math.round(w.mid / s / 24), l = lines[k] || (lines[k] = [w.left, w.right]); l[0] = Math.min(l[0], w.left); l[1] = Math.max(l[1], w.right); });
    return Object.keys(lines).map(function (k) { return (lines[k][1] - lines[k][0]) / s; });
  }
  /* How much of its column the widest line of a poster's headline takes. */
  function across(n) { return Math.max.apply(null, [0].concat(widths(n))) / Math.max(0.85 * ROWS.bar.body.w, n.offsetWidth); }
  /* A title of three lines or more with a short word alone on one of them. */
  function ragged(n) { var w = widths(n), most = Math.max.apply(null, w); return w.length > 2 && w.some(function (x) { return x < 0.55 * most; }); }
  /* A picture with a clear edge is a cut-out: a frame shows it whole and does not crop it. */
  function cutout(img) {
    try {
      var g = document.createElement("canvas").getContext("2d"), d, k;
      g.canvas.width = g.canvas.height = 16; g.drawImage(img, 0, 0, 16, 16); d = g.getImageData(0, 0, 16, 16).data;
      for (k = 0; k < 16; k++) if (Math.min(d[k * 4 + 3], d[(k * 16) * 4 + 3], d[(k * 16 + 15) * 4 + 3]) > 200) return false; // the top row and both sides
      return true;
    } catch (e) { return false; }
  }
  function open(el) {
    var moved = false;
    el.querySelectorAll('.cs-content [data-slot="headline"], .cs-free h2, .cs-free h3').forEach(function (n) {
      var cs = getComputedStyle(n), px = parseFloat(cs.fontSize), box = n.getBoundingClientRect(), z = 64 / px * (n.offsetWidth / box.width), w = Math.ceil(box.width * z), lines = [], last, need = 0;
      wordsOf(n).forEach(function (word) {
        if (!lines.length || word.mid * z - last > 32) { lines.push([]); last = word.mid * z; }
        lines[lines.length - 1].push(word);
      });
      if (!lines.length || !(w > 0 && w < 4000)) return;
      var tail = lines.map(function (line) { return ink(line, box.left, z, w); }).reduce(function (a, b) {
        for (var x = 0, i; x < w; x++) for (i = Math.max(0, x - 3); i <= x + 3 && i < w; i++) need = Math.max(need, a.down[x] + b.up[i]);
        return b;
      });
      // On the cover, a tail of the last line that hangs out of its line keeps the same distance from the words under it.
      if (n.dataset.slot && !n.style.marginBlockEnd) {
        var foot = n.appendChild(document.createElement("i")); foot.style.cssText = "display:inline-block;width:0;height:0";
        var over = Math.max.apply(null, tail.down) + (foot.getBoundingClientRect().bottom - n.getBoundingClientRect().bottom) * z;
        foot.remove();
        if (over > 1) { n.style.marginBlockEnd = (over / 64).toFixed(2) + "em"; moved = true; }
      }
      need = Math.min(1.9, Math.ceil((need / 64 + 0.06) * 50) / 50);
      if (need > parseFloat(cs.lineHeight) / px + 0.005) { n.style.lineHeight = String(need); moved = true; }
    });
    return moved;
  }
  /* The chosen steps go into the approved layout (frozen.visual.type), so another machine's font metrics never pick another size for an approved post. */
  /* A long name gives way until the marks stand inside their row: the wider name first, at its first separator («محمصة ريحان | قهوة مختصة») or else a word at a time. */
  function shorten(n) {
    var dots = n.querySelector("i"), walk = document.createTreeWalker(n, 4), text, at, part, node, len;
    if (dots) dots.remove();
    text = n.textContent.replace(/\s+$/, ""); at = part = text.search(/\s*[|:(\u060C\u2013\u2014]|\s-\s/);
    if (part < 3) { at = text.search(/\s+\S+$/); if (at < 1) at = text.length - 1; }
    while ((node = walk.nextNode())) { len = node.length; node.data = node.data.slice(0, Math.max(0, at)); at -= len; }
    if (part < 3) n.appendChild(document.createElement("i")).textContent = "\u2026";
  }
  function marks(el) {
    var head = el.querySelector(".cs-header"), names = head ? Array.from(head.querySelectorAll(":is(.cs-own, .cs-product) > bdi")) : [], turns = 60;
    function over(n) {
      var box = n.closest(".cs-id-pill") || head, b = box.getBoundingClientRect(), r = n.getBoundingClientRect(), s = b.width / box.offsetWidth || 1, pad = (parseFloat(getComputedStyle(box).paddingInlineEnd) - 1) * s;
      return r.left < b.left + pad || r.right > b.right - pad;
    }
    names.forEach(function (n) { n.querySelectorAll("bdi").forEach(function (b) { b.style.whiteSpace = "nowrap"; }); }); // a Latin name in an Arabic row may wrap elsewhere
    while (turns-- && names.some(over)) shorten(names.sort(function (a, b) { return b.offsetWidth - a.offsetWidth; })[0]);
  }

  /* A logo in the colour of the ground it falls on cannot be seen (a cover in the brand's own colour): it gets a ground it can be seen on, as a product's logo does.
   * A picture that fills its frame brings its own. */
  function plates(el, tokens) {
    var r = tokens.roles, on = el.dataset.idMarks === "split" ? (tokens.tones[el.dataset.tone] || r).bg : tokens.css["--cs-id-mark-bg"];
    el.querySelectorAll(".cs-header :is(.cs-own, .cs-product):not([data-plate]) > img").forEach(function (img) {
      var d, seen = [], k, best;
      try {
        var g = document.createElement("canvas").getContext("2d");
        g.canvas.width = g.canvas.height = 24; g.drawImage(img, 0, 0, 24, 24); d = g.getImageData(0, 0, 24, 24).data;
      } catch (e) { return; }
      for (k = 0; k < d.length; k += 4) if (d[k + 3] > 127) seen.push(C.color.toHex({ r: d[k], g: d[k + 1], b: d[k + 2] }));
      if (!seen.length || seen.length > 0.97 * 576) return;
      function lost(ground) { return seen.filter(function (c) { return C.color.contrast(c, ground) < 1.5; }).length / seen.length; }
      if (lost(on) < 0.4) return;
      best = [r.bg, r.surface, r.ink].filter(function (c) { return lost(c) < 0.2; })[0];
      if (best) { img.parentElement.dataset.plate = "own"; img.style.backgroundColor = best; }
    });
  }

  function fit(el, tokens, frozen) {
    plates(el, tokens);
    marks(el);
    if (el.dataset.variant === "id-frame") el.querySelectorAll(".cs-id-photo > img").forEach(function (i) { if (cutout(i)) i.parentElement.dataset.cut = "1"; });
    var free = el.querySelector(".cs-free"), q = STEPS, k = STEPS, sc = tokens.type.scale, id = el.getAttribute("data-cs-slide"), was = frozen && C.freeze.visual.get(id, frozen).type;
    if (!free || !/--cs-id-/.test(free.querySelector("style")?.textContent || "")) return;
    function set() { var z = sizes(sc, k, q); Object.keys(z).forEach(function (x) { free.style.setProperty("--cs-id-" + x, z[x]); }); }
    if (was) { k = was[0]; q = was[1]; set(); open(el); drawings(free); return; }
    for (set(); q > 0 && spills(free); set()) q--;
    var texts = boxed(free, function () { k = 0; set(); }, function () { k = STEPS; set(); }), poster = free.querySelector('[data-field="headline"]'), best;
    for (; k > 0 && spills(free, texts); set()) k--;
    if (open(el)) for (; k > 0 && spills(free, texts); set()) k--;
    // A poster's headline runs across the page (D6.headline-width) and no title leaves a short word alone between its lines: a smaller step that gives fewer, wider
    // lines is taken; when none does, the size stays.
    function broken() { return poster && el.dataset.type === "poster" && across(poster) < 0.61 || titles.some(ragged); }
    var titles = Array.from(free.querySelectorAll("h2,h3"));
    if (broken()) {
      for (best = k; k > (poster ? 0 : LOW) && broken(); set()) k--;
      if (broken() || spills(free, texts)) { k = best; set(); }
    }
    drawings(free);
    C.freeze.visual.set(id, { type: [k, q] });
  }

  /** Does this post's cover show a person? The motion list leaves out the recipes that cross a face. */
  function person(spec, lookup) {
    var c = spec?.style?.identity?.cover, id = spec?.cover?.presenter?.assetId || (c?.photoKind === "person" && c.photo);
    return !!(id && lookup({ spec: spec, opts: {} }, id));
  }

  CS.identity = { ROWS: ROWS, resolve: resolve, finish: finish, chrome: chrome, decorate: decorate, fit: fit, open: open, person: person };
})();
