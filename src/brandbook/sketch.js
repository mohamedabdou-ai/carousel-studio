/* brandbook/sketch.js · the sketch before design (feature 10): every slide as a small wireframe, from the spec alone.
 *
 * Pure: arguments in, shapes out. No DOM, no fonts, no pictures, no slide render, no CS.ui._, so the Studio (Preview, mode «اسكتش») and the
 * chat image (render_contact.mjs --sketch) draw the same thing from the same code. The model says what is on each slide in plain shapes
 * (a headline block, list rows, a picture box, a person on the side, a number); sketchSvg draws those shapes. Colours are CSS variables
 * (--sk-*) with light fallbacks, so each surface sets its own. In a right-to-left post the whole slide is mirrored.
 *
 * A shape: {t:"r", x, y, w, h, rx, f, s} a rectangle, {t:"c", x, y, r, f, s} a circle (centre), {t:"l", x1, y1, x2, y2, w} a line.
 * f (fill) and s (stroke) are tones: strong, mid, faint, panel, accent, pic, none, line. */

var SK_W = 100;
var SK_PAD = 8;
var SK_TONES = { strong: "var(--sk-strong,#2b3a33)", mid: "var(--sk-mid,#6f8178)", faint: "var(--sk-faint,#c5d0ca)", panel: "var(--sk-panel,#eef3f0)", accent: "var(--sk-accent,#0a6b50)",
  pic: "var(--sk-pic,#dde7e2)", line: "var(--sk-line,#aebdb5)", none: "none" };
var SK_PICTURE_SLOTS = { photo: 1, plate: 1, screenshot: 1, ui: 1 };

function skLen(text) { return String(text == null ? "" : text).replace(/==/g, "").trim().length; }
function skClamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }
function skList(s) {
  var n = (s.items && s.items.length) || (s.bullets && s.bullets.length) || 0;
  return skClamp(n || 4, 2, 6);
}

/** The drawing board of one slide: logical x runs from the start edge (the right edge in a right-to-left post). */
function skBoard(H, rtl) {
  var shapes = [];
  function fx(x, w) { return rtl ? SK_W - x - (w || 0) : x; }
  var d = {
    H: H, W: SK_W, shapes: shapes,
    rect: function (x, y, w, h, f, o) { var r = Object.assign({ t: "r", x: fx(x, w), y: y, w: w, h: h, rx: Math.min(1.6, h / 2), f: f || "faint", s: "none" }, o || {}); shapes.push(r); return r; },
    circle: function (x, y, r, f, o) { shapes.push(Object.assign({ t: "c", x: rtl ? SK_W - x : x, y: y, r: r, f: f || "faint", s: "none" }, o || {})); },
    line: function (x1, y1, x2, y2, w, tone) { shapes.push({ t: "l", x1: rtl ? SK_W - x1 : x1, y1: y1, x2: rtl ? SK_W - x2 : x2, y2: y2, w: w || 0.9, s: tone || "mid" }); },
    /** n text bars from a text's length: all full width but the last, which is as long as the text left over. */
    text: function (x, y, w, text, h, gap, cpl, max, tone, o) {
      var len = skLen(text) || cpl * 0.8, n = skClamp(Math.ceil(len / cpl), 1, max), at = y;
      for (var i = 0; i < n; i++) {
        var last = i === n - 1, rest = len - i * cpl, bw = last && n > 1 ? Math.max(w * 0.35, w * Math.min(1, rest / cpl)) : last ? Math.max(w * 0.4, w * Math.min(1, len / cpl)) : w;
        var bx = o && o.center ? x + (w - bw) / 2 : x;
        d.rect(bx, at, bw, h, tone);
        at += h + gap;
      }
      return at - gap;
    },
    /** A picture box: a pale panel with the two diagonals, the way a placeholder frame reads. */
    pic: function (x, y, w, h, kind) {
      d.rect(x, y, w, h, "pic", { s: "line", rx: 1.6 });
      d.line(x, y, x + w, y + h, 0.5, "line");
      d.line(x, y + h, x + w, y, 0.5, "line");
      if (kind === "screenshot" || kind === "ui") d.rect(x, y, w, Math.min(5, h / 4), "faint", { rx: 1.6 });
    },
    /** A person: head and shoulders, standing on the bottom edge of the slide. */
    person: function (x, y, w) {
      var r = w * 0.2;
      d.rect(x, y + r * 2.6, w, w * 0.78, "mid", { rx: w * 0.3 });
      d.circle(x + w / 2, y + r * 1.4, r, "strong");
    },
    tick: function (x, y, s, tone) { d.line(x, y + s * 0.55, x + s * 0.4, y + s * 0.95, 1.1, tone || "accent"); d.line(x + s * 0.4, y + s * 0.95, x + s, y + s * 0.1, 1.1, tone || "accent"); },
    cross: function (x, y, s, tone) { d.line(x, y, x + s, y + s, 1.1, tone || "mid"); d.line(x, y + s, x + s, y, 1.1, tone || "mid"); },
    button: function (x, y, w, h) { d.rect(x, y, w, h, "accent", { rx: h / 2 }); d.rect(x + w * 0.28, y + h * 0.36, w * 0.44, h * 0.28, "pic", { rx: 0.6 }); }
  };
  return d;
}

/** The rows of a list-like slide: a marker on the start side and a bar (or two) next to it. */
function skRows(d, s, y, marker, count, rowH) {
  var items = s.items || [];
  for (var i = 0; i < count; i++) {
    var at = y + i * rowH;
    if (marker === "box") { d.rect(SK_PAD, at, 6, 6, "none", { s: "accent", rx: 1.2 }); if (i % 2 === 0) d.tick(SK_PAD + 0.8, at + 0.4, 4.6); }
    else if (marker === "dot") d.circle(SK_PAD + 3.5, at + 3, 3.5, "accent");
    else if (marker === "card") d.rect(SK_PAD, at - 1.5, 84, rowH - 2.2, "panel", { s: "line", rx: 1.6 });
    var indent = marker === "card" ? 4 : 11;
    if (marker === "card") d.rect(SK_PAD + indent, at + 1.2, 6, 6, "accent", { rx: 1.4 });
    var bx = SK_PAD + (marker === "card" ? indent + 9 : indent), bw = 100 - SK_PAD - bx;
    d.rect(bx, at + 0.2, bw * (items[i] && skLen(items[i].title) ? skClamp(skLen(items[i].title) / 22, 0.45, 1) : 0.62 + (i % 3) * 0.12), 3.8, "strong");
    if (marker === "card" || items[i] && items[i].text) d.rect(bx, at + 5.3, bw * 0.7, 2.6, "faint");
  }
}

function skPictureBelow(d, s, y) {
  var slot = s.media && s.media.slot;
  if (!slot || !SK_PICTURE_SLOTS[slot] || d.H - 18 - y < 22) return;
  d.pic(SK_PAD, y, 84, d.H - 18 - y, slot);
}

function skHeadlines(s) { return s.headline || s.title || s.kicker || ""; }

/** The shapes of one slide. Every slide type has its own composition; one with a picture, a number or a chat shows them. */
function skSlide(s, d) {
  var H = d.H, W = SK_W, P = SK_PAD, v = s.variant || "", type = s.type, hasNumber = !!(s.number && s.number.value != null && s.number.value !== "");
  var slot = s.media && s.media.slot, picture = slot && SK_PICTURE_SLOTS[slot], cutout = slot === "cutout";
  var y;
  function demo(at) {
    var lines = (s.demo && s.demo.lines) || [], row = at;
    lines.slice(0, 3).forEach(function (l) {
      var w = skClamp(skLen(l.text) * 1.2 + 18, 28, 66), mine = l.who === "me", mid = l.who === "sys";
      var x = mid ? (W - w) / 2 : mine ? P : W - P - w;
      d.rect(x, row, w, 9, mine ? "accent" : "panel", { s: mine ? "none" : "line", rx: 3 });
      d.rect(x + 3, row + 2.2, w - 9, 2.2, mine ? "pic" : "mid");
      d.rect(x + 3, row + 5.4, (w - 9) * 0.6, 2.2, mine ? "pic" : "faint");
      row += 12;
    });
    return row;
  }
  if (type === "cover") {
    if (v === "presenter" || cutout) {
      d.person(54, H - 52, 44);
      d.rect(P, 20, 28, 3, "accent");
      y = d.text(P, 32, 50, skHeadlines(s), 7.2, 3.4, 11, 4, "strong");
      if (s.sub) d.text(P, y + 6, 44, s.sub, 3, 2.4, 20, 2, "mid");
    } else if (v === "photo" || (picture && v !== "split")) {
      d.pic(0, 0, W, H * 0.52, slot);
      d.rect(P, H * 0.52 + 9, 28, 3, "accent");
      y = d.text(P, H * 0.52 + 17, 84, skHeadlines(s), 7.2, 3.4, 15, 3, "strong");
      if (s.sub) d.text(P, y + 5, 70, s.sub, 3, 2.4, 28, 2, "mid");
    } else if (v === "split") {
      d.pic(54, 0, 46, H, slot || "photo");
      d.rect(P, 22, 24, 3, "accent");
      y = d.text(P, 32, 42, skHeadlines(s), 7.2, 3.4, 9, 5, "strong");
      if (s.sub) d.text(P, y + 6, 38, s.sub, 3, 2.4, 16, 2, "mid");
    } else if (v === "number" || hasNumber) {
      d.rect(P, 18, 50, 28, "accent", { rx: 3 });
      d.rect(P + 56, 36, 20, 4, "mid");
      y = d.text(P, 56, 84, skHeadlines(s), 7.2, 3.4, 15, 3, "strong");
      if (s.sub) d.text(P, y + 5, 70, s.sub, 3, 2.4, 28, 2, "mid");
    } else {
      var center = v === "center";
      d.rect(center ? 36 : P, 22, 28, 3, "accent");
      y = d.text(P, 40, 84, skHeadlines(s), 8, 3.6, 14, 4, "strong", { center: center });
      if (s.sub) d.text(P, y + 6, 70, s.sub, 3.2, 2.4, 26, 2, "mid", { center: center });
    }
    return;
  }
  if (type === "poster") {
    if (picture) d.pic(P, P, 84, H * 0.42, slot);
    var top = picture ? H * 0.42 + 16 : 28;
    d.rect(P, top, 84, 22, "strong", { rx: 2.6 });
    y = d.text(P, top + 32, 70, s.headline || s.title || s.sub, 3.6, 2.6, 24, 3, "mid");
    d.rect(P, H - 16, 26, 3, "accent");
    return;
  }
  if (type === "rehook") {
    d.rect(P, 22, 22, 3, "accent");
    y = d.text(P, 34, 84, skHeadlines(s), 6.6, 3.2, 16, 3, "strong");
    y = d.text(P, y + 9, 74, s.sub || s.body, 3.2, 2.6, 28, 3, "mid");
    if (picture) skPictureBelow(d, s, y + 10);
    return;
  }
  if (type === "stat" || (hasNumber && type !== "proof" && type !== "offer")) {
    d.rect(P, 14, 40, 3, "faint");
    d.rect(P, 26, 60, 32, "accent", { rx: 3 });
    d.rect(P + 66, 48, 18, 4, "mid");
    y = d.text(P, 68, 84, s.title || s.headline, 5.4, 3, 18, 2, "strong");
    d.text(P, y + 7, 74, s.body || s.sub, 3.2, 2.4, 28, 3, "mid");
    return;
  }
  if (type === "compare" || type === "myth-fact") {
    var mf = type === "myth-fact", stacked = mf ? v !== "columns" : v === "stacked";
    d.rect(P, 14, 40, 5, "strong");
    var a = (s.sides || [])[0] || {}, b = (s.sides || [])[1] || {};
    if (stacked) {
      var ph = (H - 14 - 26 - P) / 2;
      [a, b].forEach(function (side, i) {
        var top2 = 26 + i * (ph + 6);
        d.rect(P, top2, 84, ph, "panel", { s: i && mf ? "accent" : "line", rx: 2 });
        if (mf) { if (i) d.tick(P + 5, top2 + 6, 8); else d.cross(P + 5, top2 + 6, 8); }
        d.rect(P + (mf ? 18 : 5), top2 + 6, 28, 3.6, i ? "accent" : "strong");
        d.text(P + (mf ? 18 : 5), top2 + 14, 60, side.text, 3, 2.4, 22, 3, "mid");
      });
      if (!mf) d.circle(W / 2, 26 + ph + 3, 5, "accent");
    } else {
      [a, b].forEach(function (side, i) {
        var x = P + i * 44;
        d.rect(x, 28, 40, H - 28 - 22, "panel", { s: i && mf ? "accent" : "line", rx: 2 });
        if (mf) { if (i) d.tick(x + 4, 33, 7); else d.cross(x + 4, 33, 7); }
        d.rect(x + 4, 44, 22, 3.6, i ? "accent" : "strong");
        d.text(x + 4, 52, 32, side.text, 3, 2.4, 11, 6, "mid");
      });
      if (!mf) d.circle(W / 2, 28 + (H - 50) / 2, 5, "accent");
    }
    return;
  }
  if (type === "quote" || type === "testimonial") {
    d.rect(P, 22, 3, 46, "accent", { rx: 1.5 });
    y = d.text(P + 9, 22, 75, s.body || s.headline || s.title, 5.2, 3, 16, 5, "strong");
    var avatar = type === "testimonial" || v === "photo" || cutout;
    if (avatar) d.circle(P + 6, y + 14, 6, "pic", { s: "line" });
    d.rect(P + (avatar ? 15 : 9), y + 11, 28, 3.4, "mid");
    d.rect(P + (avatar ? 15 : 9), y + 17, 18, 2.6, "faint");
    return;
  }
  if (type === "story-beat") {
    if ((s.demo && s.demo.lines && s.demo.lines.length)) {
      d.rect(P, 14, 40, 5, "strong");
      y = demo(28);
      d.text(P, y + 6, 70, s.body || (s.demo && s.demo.caption), 3.2, 2.4, 28, 3, "mid");
    } else {
      d.pic(P, P + 4, 84, H * 0.46, picture ? slot : "photo");
      y = d.text(P, H * 0.46 + 24, 80, s.title || s.headline, 5.2, 3, 18, 2, "strong");
      d.text(P, y + 6, 74, s.body, 3.2, 2.4, 28, 3, "mid");
    }
    return;
  }
  if (type === "checklist" || type === "summary" || type === "setup") {
    d.rect(P, 14, 46, 6, "strong");
    d.rect(P, 24, 22, 2.8, "faint");
    var rowH = type === "setup" ? 15 : 13, n = skClamp(skList(s), 2, Math.floor((H - 38 - P) / rowH));
    if (type === "summary" && v === "grid") {
      var cells = Math.min(n, 6), cw = 40;
      for (var g = 0; g < cells; g++) {
        d.rect(P + (g % 2) * 44, 34 + Math.floor(g / 2) * 28, cw, 24, "panel", { s: "line", rx: 2 });
        d.circle(P + (g % 2) * 44 + 7, 34 + Math.floor(g / 2) * 28 + 7, 3.4, "accent");
        d.rect(P + (g % 2) * 44 + 4, 34 + Math.floor(g / 2) * 28 + 15, 26, 3.4, "strong");
      }
    } else skRows(d, s, 36, type === "checklist" ? "box" : type === "setup" ? "card" : "dot", n, rowH);
    return;
  }
  if (type === "grid") {
    d.rect(P, 14, 46, 6, "strong");
    var count = skClamp((s.items && s.items.length) || 4, 2, 6), rows = Math.ceil(count / 2), ch = Math.min(30, (H - 38 - P) / rows - 4);
    for (var k = 0; k < count; k++) {
      var cx = P + (k % 2) * 44, cy = 30 + Math.floor(k / 2) * (ch + 4);
      d.rect(cx, cy, 40, ch, "panel", { s: "line", rx: 2 });
      d.circle(cx + 7, cy + 7, 3.4, "accent");
      d.rect(cx + 4, cy + ch - 9, 28, 3.4, "strong");
    }
    return;
  }
  if (type === "timeline") {
    d.rect(P, 14, 46, 6, "strong");
    var steps = skClamp(skList(s), 3, 5), gap = (H - 34 - P - 8) / steps;
    d.line(P + 3.5, 32, P + 3.5, 32 + gap * (steps - 1) + 3, 0.8, "line");
    for (var j = 0; j < steps; j++) {
      var ty = 32 + j * gap;
      d.circle(P + 3.5, ty + 2, 3.2, j === 0 ? "accent" : "strong");
      d.rect(P + 12, ty - 1.4, 22 + (j % 3) * 8, 3.6, "strong");
      d.rect(P + 12, ty + 4.4, 52, 2.6, "faint");
    }
    return;
  }
  if (type === "proof") {
    d.pic(P, 16, 84, H * 0.5, slot || "screenshot");
    if (hasNumber) d.rect(P, H * 0.5 + 24, 26, 12, "accent", { rx: 2 });
    y = d.text(hasNumber ? P + 32 : P, H * 0.5 + 24, hasNumber ? 52 : 70, s.title || s.body, 4.4, 2.6, 20, 2, "strong");
    d.text(hasNumber ? P + 32 : P, y + 5, hasNumber ? 46 : 60, s.body, 3, 2.2, 24, 2, "mid");
    return;
  }
  if (type === "share") {
    y = d.text(P, 34, 84, s.headline || s.title, 7, 3.4, 15, 3, "strong");
    for (var q = 0; q < 3; q++) d.circle(P + 6 + q * 17, y + 18, 6, q === 0 ? "accent" : "panel", { s: "line" });
    d.button(P, y + 32, 50, 9);
    return;
  }
  if (type === "cta") {
    d.rect(P, 22, 24, 3, "accent");
    y = d.text(P, 34, 84, s.headline || s.title || (s.cta && s.cta.text), 7, 3.4, 15, 3, "strong");
    d.text(P, y + 7, 66, s.body || s.sub, 3.2, 2.4, 28, 2, "mid");
    d.button(P, y + 32, 56, 10);
    return;
  }
  if (type === "offer") {
    d.rect(P, 18, 26, 3, "accent");
    y = d.text(P, 28, 84, s.title || s.headline, 6, 3.2, 17, 2, "strong");
    d.rect(P, y + 9, hasNumber ? 46 : 36, 20, "accent", { rx: 2.6 });
    d.rect(P + 52, y + 21, 16, 3.6, "mid");
    d.text(P, y + 38, 70, s.body || s.sub, 3.2, 2.4, 28, 2, "mid");
    d.button(P, H - 28, 52, 10);
    return;
  }
  /* item and step, and anything else: a title, its explanation, and the picture it came with */
  var numbered = type === "step" || v === "side-number" || v === "ghost-number" || v === "numeral" || v === "pill" || v === "track" || s.ord != null;
  if (numbered) d.circle(P + 6, 20, 6, "accent");
  y = d.text(P + (numbered ? 16 : 0), numbered ? 17 : 18, numbered ? 68 : 80, s.title || s.headline, 5.6, 3.2, numbered ? 14 : 17, 2, "strong");
  var after = (s.demo && s.demo.lines && s.demo.lines.length) ? demo(y + 9) : d.text(P, y + 9, 76, s.body || s.sub, 3.2, 2.6, 26, picture ? 3 : 5, "mid");
  if ((s.bullets || []).length && !picture) {
    var bl = skClamp(s.bullets.length, 1, 3);
    for (var m = 0; m < bl; m++) { d.circle(P + 2, after + 9 + m * 8, 1.6, "accent"); d.rect(P + 7, after + 7.6 + m * 8, 52 + (m % 2) * 14, 2.8, "mid"); }
  }
  if (picture || (type === "item" && v === "media")) skPictureBelow(d, Object.assign({}, s, { media: { slot: picture ? slot : "photo" } }), after + 10);
}

var SK_CENTERED = { rehook: 1, item: 1, step: 1, quote: 1, testimonial: 1, cta: 1, share: 1, offer: 1, stat: 1, checklist: 1, summary: 1, setup: 1, timeline: 1, "story-beat": 1 };

/** A text-only slide sits in the middle of its frame, the way the real one is laid out, not stuck to the top. */
function skCenter(shapes, H) {
  var top = Infinity, bottom = -Infinity;
  shapes.forEach(function (p) {
    var y0 = p.t === "c" ? p.y - p.r : p.t === "l" ? Math.min(p.y1, p.y2) : p.y, y1 = p.t === "c" ? p.y + p.r : p.t === "l" ? Math.max(p.y1, p.y2) : p.y + p.h;
    top = Math.min(top, y0); bottom = Math.max(bottom, y1);
  });
  if (!(bottom > top) || bottom - top > H * 0.68) return;
  var dy = H * 0.47 - (top + bottom) / 2;
  shapes.forEach(function (p) { if (p.t === "l") { p.y1 += dy; p.y2 += dy; } else p.y += dy; });
}

/** The chrome every real slide carries: the handle line at the foot and, on all but the last, the swipe arrow. */
function skFooter(d, last) {
  d.rect(SK_PAD, d.H - 11, 22, 2.4, "faint");
  if (!last) { d.line(SK_W - SK_PAD - 9, d.H - 9.8, SK_W - SK_PAD, d.H - 9.8, 1, "faint"); d.line(SK_W - SK_PAD - 2.6, d.H - 12, SK_W - SK_PAD, d.H - 9.8, 1, "faint"); d.line(SK_W - SK_PAD - 2.6, d.H - 7.6, SK_W - SK_PAD, d.H - 9.8, 1, "faint"); }
}

/** The model of the whole sketch: {w, h, rtl, slides: [{id, n, type, does, shapes}]}. does is a string key (sketch.does.<type>). */
function sketchModel(spec) {
  var canvas = spec.canvas || {}, H = Math.round(SK_W * (canvas.h || 1440) / (canvas.w || 1080));
  var rtl = !spec.locale || spec.locale.dialect !== "en";
  return {
    w: SK_W, h: H, rtl: rtl,
    slides: (spec.slides || []).filter(function (s) { return s && typeof s === "object"; }).map(function (s, i, all) {
      var d = skBoard(H, rtl);
      skSlide(s, d);
      if (SK_CENTERED[s.type]) skCenter(d.shapes, H);
      skFooter(d, i === all.length - 1);
      return { id: s.id, n: i + 1, type: s.type, does: "sketch.does." + s.type, shapes: d.shapes };
    })
  };
}

function skNum(n) { return String(Math.round(n * 100) / 100); }
function skFill(tone) { return SK_TONES[tone] || SK_TONES.none; }

/** One slide as an SVG string. */
function sketchSvg(slide, model) {
  var out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + model.w + " " + model.h + '" class="sk-svg" aria-hidden="true" focusable="false">',
    '<rect x="0.3" y="0.3" width="' + (model.w - 0.6) + '" height="' + (model.h - 0.6) + '" rx="2.4" fill="var(--sk-bg,#fff)" stroke="' + SK_TONES.line + '" stroke-width="0.6"/>',
    '<clipPath id="sk-c-' + slide.id + '"><rect x="0.3" y="0.3" width="' + (model.w - 0.6) + '" height="' + (model.h - 0.6) + '" rx="2.4"/></clipPath><g clip-path="url(#sk-c-' + slide.id + ')">'];
  slide.shapes.forEach(function (p) {
    if (p.t === "r") out.push('<rect x="' + skNum(p.x) + '" y="' + skNum(p.y) + '" width="' + skNum(p.w) + '" height="' + skNum(p.h) + '" rx="' + skNum(p.rx || 0) + '" fill="' + skFill(p.f) + '"' + (p.s && p.s !== "none" ? ' stroke="' + skFill(p.s) + '" stroke-width="0.6"' : "") + "/>");
    else if (p.t === "c") out.push('<circle cx="' + skNum(p.x) + '" cy="' + skNum(p.y) + '" r="' + skNum(p.r) + '" fill="' + skFill(p.f) + '"' + (p.s && p.s !== "none" ? ' stroke="' + skFill(p.s) + '" stroke-width="0.6"' : "") + "/>");
    else if (p.t === "l") out.push('<line x1="' + skNum(p.x1) + '" y1="' + skNum(p.y1) + '" x2="' + skNum(p.x2) + '" y2="' + skNum(p.y2) + '" stroke="' + skFill(p.s) + '" stroke-width="' + skNum(p.w) + '" stroke-linecap="round"/>');
  });
  out.push("</g></svg>");
  return out.join("");
}

/** True while the post has an approved script and no design yet: the creator is shown the sketch first. The design counts as built once a
 *  slide has its visual plan or a free design, the layout is frozen, or the design is approved. */
function needsSketch(spec) {
  if (!spec || !spec.approvals || !spec.approvals.script || spec.approvals.design || spec.frozen) return false;
  if (spec.style && spec.style.planV) return false;
  return !(spec.slides || []).some(function (s) { return s && (s.visual || s.free); });
}
