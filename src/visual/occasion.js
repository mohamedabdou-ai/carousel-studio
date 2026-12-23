/* src/visual/occasion.js - the seasonal treatment of an occasion pack (carousel-design/occasions).
 * CS.occasion.prepare(cx, pack) writes the greeting into the slide copy; CS.occasion.decorate(root, cx, pack) gives the cover and the closing slide the pack's
 * night-and-gold palette (through the same custom properties a tone uses), reserves a band on the cover for one composed ornament and adds one quiet mark to inner slides.
 * Every ornament is a real element with data-occasion-box, drawn with token colours only (var(--cs-accent), var(--cs-ink-muted), var(--cs-line)), so it can be
 * measured against the chrome and recoloured with the look. Nothing here touches a slide when no pack is on (compose calls it only with an occasion id). */
(function () {
  var NS = "http://www.w3.org/2000/svg", BAND_TOP = 270, BAND_H = 140, ART_W = 382, MARK = 44;
  /* the stroke character of each look: solid or line, outline, a hard shadow, a pen wobble, a glow */
  var CHAR = {
    swiss: { solid: 1, sw: 0 }, heritage: { sw: 2.6 }, creator: { solid: 1, sw: 4, shadow: 7 }, notebook: { sw: 3, pen: 1 },
    interface: { solid: 1, sw: 2, round: 1 }, poster: { solid: 1, sw: 2.2, grain: 1 }, presence: { solid: 1, sw: 0, glow: 1 }
  };
  var PALETTE = ["bg", "surface", "ink", "ink-muted", "accent", "accent-2", "on-accent", "line"];

  function star8(cx, cy, R, r) {
    var p = [], i, a, d;
    for (i = 0; i < 16; i++) { a = Math.PI / 8 * i - Math.PI / 2; d = i % 2 ? r : R; p.push((cx + d * Math.cos(a)).toFixed(1) + " " + (cy + d * Math.sin(a)).toFixed(1)); }
    return "M" + p.join("L") + "Z";
  }
  function star4(cx, cy, R) { var r = R * .32; return "M" + cx + " " + (cy - R) + "L" + (cx + r) + " " + (cy - r) + "L" + (cx + R) + " " + cy + "L" + (cx + r) + " " + (cy + r) + "L" + cx + " " + (cy + R) + "L" + (cx - r) + " " + (cy + r) + "L" + (cx - R) + " " + cy + "L" + (cx - r) + " " + (cy - r) + "Z"; }
  function crescent(cx, cy, R, flip) {
    var r = R * 1.32, s = flip ? -1 : 1;
    return "M" + cx + " " + (cy - R) + "A" + R + " " + R + " 0 0 " + (flip ? 1 : 0) + " " + cx + " " + (cy + R) + "A" + r + " " + r + " 0 0 " + (flip ? 0 : 1) + " " + cx + " " + (cy - R) + "Z";
  }
  function lantern(x, y, w, h) {   // hangs from (x, y): string, cap, bulged body, base
    var c = w / 2, t = h * .18, b = h * .82;
    return { line: "M" + x + " " + y + "V" + (y + t * .6) + "M" + (x - c * .5) + " " + (y + t) + "H" + (x + c * .5) + "M" + x + " " + (y + t) + "V" + (y + b),
      body: "M" + (x - c * .5) + " " + (y + t) + "C" + (x - c * 1.3) + " " + (y + h * .4) + " " + (x - c * 1.3) + " " + (y + h * .62) + " " + (x - c * .5) + " " + (y + b) + "H" + (x + c * .5) + "C" + (x + c * 1.3) + " " + (y + h * .62) + " " + (x + c * 1.3) + " " + (y + h * .4) + " " + (x + c * .5) + " " + (y + t) + "Z",
      base: "M" + (x - c * .55) + " " + (y + b) + "L" + (x + c * .55) + " " + (y + b) + "L" + (x + c * .3) + " " + (y + h) + "L" + (x - c * .3) + " " + (y + h) + "Z" };
  }

  /** The cover's composed ornament, 852 x 312: a garland, two lanterns, a crescent with a star, a few small stars. Returns the SVG body and the boxes it draws in. */
  function compose(ch) {
    var d = [], ACC = "var(--cs-accent)", MUT = "var(--cs-ink-muted)", INK = "var(--cs-ink)", LINE = "var(--cs-line)", L1 = lantern(170, 18, 70, 150), L2 = lantern(682, 18, 70, 150);
    var sw = ch.sw, fill = ch.solid ? ACC : "none", stroke = ch.solid && !sw ? "none" : (ch.solid ? INK : ACC);
    function shape(path, o) {
      o = o || {};
      var f = o.fill === undefined ? fill : o.fill, out = "";
      if (ch.shadow && f !== "none") out += '<path d="' + path + '" transform="translate(' + ch.shadow + " " + ch.shadow + ')" fill="' + LINE + '" stroke="none"/>';
      return out + '<path d="' + path + '" fill="' + f + '" stroke="' + (o.stroke || stroke) + '" stroke-width="' + (o.sw === undefined ? sw : o.sw) + '" stroke-linecap="round" stroke-linejoin="' + (ch.round ? "round" : "miter") + '"' + (ch.pen ? ' transform="rotate(-1.2 426 156)"' : "") + "/>";
    }
    if (ch.glow) d.push('<circle cx="426" cy="150" r="150" fill="' + ACC + '" fill-opacity=".14"/><circle cx="426" cy="150" r="96" fill="' + ACC + '" fill-opacity=".14"/>');
    d.push('<path d="M20 8C220 70 632 70 832 8" fill="none" stroke="' + ACC + '" stroke-width="' + Math.max(sw, 2.4) + '" stroke-linecap="round"/>');
    [L1, L2].forEach(function (L) { d.push(shape(L.body, { fill: ch.solid ? ACC : "none" }), shape(L.base, { fill: ch.solid ? ACC : "none" }), '<path d="' + L.line + '" fill="none" stroke="' + (ch.solid ? INK : ACC) + '" stroke-width="2.2" stroke-linecap="round"/>'); });
    d.push(shape(crescent(426, 168, 96, 0)), shape(star8(488, 150, 26, 15), { sw: sw ? Math.min(sw, 3) : 0 }));
    [[300, 96, 12], [560, 60, 9], [610, 236, 11], [250, 250, 9], [770, 150, 8]].forEach(function (s) { d.push('<path d="' + star4(s[0], s[1], s[2]) + '" fill="' + MUT + '" stroke="none"/>'); });
    if (ch.lattice) { var i, p = ""; for (i = 0; i < 12; i++) p += star8(66 + i * 66, 296, 20, 12.5); d.push('<path d="' + p + '" fill="none" stroke="' + ACC + '" stroke-width="1.8" stroke-linejoin="round"/>'); }
    if (ch.grain) d.push('<path d="M0 304H852M0 308H852" stroke="' + ACC + '" stroke-width="1.5" fill="none"/>');
    return d.join("");
  }
  /** The large ground motif, 560 x 760: a crescent arc, two hanging lanterns and a scatter of stars, in one flat shade of the night ground. */
  function ground(ch, c) {
    var L1 = lantern(150, 0, 64, 150), L2 = lantern(330, 0, 52, 120), d = [], sw = ch.sw ? 5 : 0, st = ch.solid ? "none" : c, f = ch.solid ? c : "none";
    function shape(path) { return '<path d="' + path + '" fill="' + f + '" stroke="' + st + '" stroke-width="' + (ch.solid ? 0 : 5) + '" stroke-linejoin="round" stroke-linecap="round"/>'; }
    d.push(shape(crescent(250, 430, 250, 0)), shape(star8(430, 400, 46, 27)), shape(L1.body), shape(L1.base), shape(L2.body), shape(L2.base));
    d.push('<path d="' + L1.line + L2.line + '" fill="none" stroke="' + c + '" stroke-width="4" stroke-linecap="round"/>');
    [[90, 230, 16], [520, 250, 20], [470, 620, 16], [60, 640, 14], [310, 700, 12], [520, 460, 12]].forEach(function (q) { d.push('<path d="' + star4(q[0], q[1], q[2]) + '" fill="' + c + '"/>'); });
    return d.join("");
  }
  function markBody(ch) {
    var ACC = "var(--cs-accent)";
    return '<path d="' + crescent(20, 26, 15, 0) + '" fill="' + (ch.solid ? ACC : "none") + '" stroke="' + ACC + '" stroke-width="' + (ch.sw ? Math.min(ch.sw, 2.4) : 1.6) + '" stroke-linejoin="round"/><path d="' + star8(35, 22, 8, 4.6) + '" fill="' + ACC + '"/>';
  }
  function svg(cls, w, h, body, box) {
    var n = document.createElementNS(NS, "svg");
    n.setAttribute("class", cls); n.setAttribute("viewBox", "0 0 " + w + " " + h); n.setAttribute("width", w); n.setAttribute("height", h); n.setAttribute("aria-hidden", "true");
    n.setAttribute("data-occasion-box", box); n.setAttribute("data-decor", "1");
    n.style.cssText = "position:absolute;z-index:3;display:block;overflow:visible;pointer-events:none";
    n.innerHTML = body;
    return n;
  }
  function greetingOf(pack, cx) {
    var st = cx.spec.style || {};
    if (st.occasionGreeting === false || !pack.copyKit) return "";
    var kit = st.occasionMoment === "eid-al-fitr" && pack.copyKit.eidGreetings ? pack.copyKit.eidGreetings : pack.copyKit.greetings;
    var list = kit && (kit[cx.dialect] || kit["msa-white"] || kit.en);
    return list && list[0] || "";
  }

  var occ = CS.occasion = {
    /** The greeting line a slide carries though its spec does not: an approved layout is checked against it. */
    greets: function (spec, slide, field) {
      var pack = field === { cover: "kicker", cta: "bridge" }[slide.type] && CS.core.registry.getOccasion((spec.style || {}).occasionId);
      return pack ? greetingOf(pack, { spec: spec, dialect: (spec.locale || {}).dialect || "eg" }) : null;
    },
    /** Greeting as the cover's kicker (when the creator wrote none) and as the closing slide's bridge line. */
    prepare: function (cx, pack) {
      var g = greetingOf(pack, cx), s = cx.slide, patch, pal = pack.palette;
      if (pal && (cx.type === "cta" || cx.type === "cover" && s.visual && s.visual.anchor) && cx.tokens.tones) {   // the art kit reads the tone bundle: give every tone the pack's night-and-gold bundle on the closing slide and on a cover with a drawing
        var t = Object.assign({}, cx.tokens), b = { bg: pal.ground, surface: pal.surface, ink: pal.ink, inkMuted: pal.inkMuted, accent: pal.accent, accent2: pal.accent, onAccent: pal.onAccent, line: pal.line };
        t.tones = {}; Object.keys(cx.tokens.tones).forEach(function (k) { t.tones[k] = Object.assign({}, cx.tokens.tones[k], b); });
        cx.tokens = t;
      }
      if (!g) return;
      if (cx.type === "cover" && !s.kicker) patch = { kicker: g };
      else if (cx.type === "cta" && !s.bridge) patch = { bridge: g };
      if (patch) cx.slide = Object.assign({}, s, patch);
    },
    decorate: function (root, cx, pack) {
      var ch = CHAR[cx.tokens.presetId] || CHAR.swiss, H = parseInt(root.style.height, 10) || 1440, W = parseInt(root.style.width, 10) || 1080, rtl = cx.dir === "rtl", pal = pack.palette;
      if (pal && (cx.type === "cover" || cx.type === "cta")) {
        var v = { bg: pal.ground, surface: pal.surface, ink: pal.ink, "ink-muted": pal.inkMuted, accent: pal.accent, "accent-2": pal.accent, "on-accent": pal.onAccent, line: pal.line };
        if (cx.type === "cta") { root.dataset.tone = "invert"; PALETTE.forEach(function (k) { root.style.setProperty("--cs-tone-invert-" + k, v[k]); }); }
        PALETTE.forEach(function (k) { root.style.setProperty("--cs-" + k, v[k]); });
        root.style.setProperty("--cs-bg-image", "none");
        root.dataset.occasionGround = "1";
      }
      if (pal && pal.motif && (cx.type === "cover" || cx.type === "cta")) {   // ground decoration: under the text, above the card; at the end side of the slide, mirrored in English
        var gm = svg("cs-occasion-ground", 560, 760, ground(ch, pal.motif), "ground"), pr = cx.tokens.presetId === "presence";
        gm.removeAttribute("data-occasion-box"); gm.setAttribute("data-occasion-ground", "1");
        gm.style.zIndex = "1"; var pc = pr && cx.type === "cover";   // Presence cover: above the portrait, whose box starts at y 642
        gm.style.top = (pc ? 100 : 330) + "px"; gm.style.width = (pc ? 310 : 560) + "px"; gm.style.height = (pc ? 420 : 760) + "px";
        gm.style[rtl ? "left" : "right"] = (pc ? "-40px" : "-150px");
        var dec = root.querySelector(".cs-decor"); if (dec && dec.nextSibling) root.insertBefore(gm, dec.nextSibling); else root.appendChild(gm);
      }
      var counter = root.querySelector(".cs-counter");
      if (pal && counter && (cx.type === "cta" || cx.type === "cover" && counter.style.color)) counter.style.color = pal.ink;   // on a cover only where the drawing kit has coloured it
      if (cx.type === "cover" && cx.variant !== "presenter") {
        var content = root.querySelector(".cs-content");
        if (content) content.style.paddingBlockStart = (BAND_H + 16) + "px";
        var a = svg("cs-occasion cs-occasion-cover", 852, 312, compose(ch), "cover");
        a.style.top = BAND_TOP + "px"; a.style.left = ((W - ART_W) / 2) + "px"; a.style.width = ART_W + "px"; a.style.height = BAND_H + "px";
        root.appendChild(a);
      } else if (cx.type === "cover") {   // the portrait owns the whole cover: palette and greeting only, no ornament that could touch the person
      } else {   // one quiet mark in the footer's free gap: the end side of the row (the start side in English); Presence's row is the middle of its footer
        var m = svg("cs-occasion cs-occasion-mark", 52, 52, markBody(ch), "mark"), pres = cx.tokens.presetId === "presence", pill = root.querySelector(".cs-savepill"), x = pres ? 610 : pill ? (rtl ? 290 : 747) : 747, left = pill && !pres ? x : rtl ? x : W - x - MARK;
        m.style.width = m.style.height = MARK + "px"; m.style.top = (pres ? 1324 : 1277) + "px"; m.style.left = left + "px";
        root.appendChild(m);
      }
    }
  };
})();
