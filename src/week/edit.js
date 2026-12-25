/* week/edit.js · a change is drawn and measured before anybody is told it is done. What the page may do by itself is little, and it must hold: every part is
 * still there, the export has nothing against it, no picture covers more words than before or leaves the page, and what was asked to move did move. */

var SLIDE_PARTS = ["kicker", "headline", "title", "sub", "body", "bullets", "items", "sides", "number", "bridge", "cta", "attribution", "media", "presenter", "anchor", "logo"];
var inkKept = {};

/** Where a picture has something on it: a grid of 96 by 96, true for each cell that is not see-through. A photo is all of it. */
function inkOf(img) {
  var key = img.currentSrc || img.src, n = 96;
  if (inkKept[key]) return inkKept[key];
  return (inkKept[key] = guard("picture outline", function () {
    var c = document.createElement("canvas"), g;
    c.width = c.height = n;
    g = c.getContext("2d", { willReadFrequently: true });
    g.drawImage(img, 0, 0, n, n);
    var px = g.getImageData(0, 0, n, n).data, out = [];
    for (var i = 3; i < px.length; i += 4) out.push(px[i] > 40);
    return out;
  }, null));
}

/** The rectangles of a picture that have something on them, in px of the canvas. */
function inkBoxes(node, rect) {
  var img = node.matches("img") ? node : node.querySelector("img"), r = rect(img || node), n = 96, ink = img && img.naturalWidth ? inkOf(img) : null;
  if (!ink) return [r];
  var cs = getComputedStyle(img), nw = img.naturalWidth, nh = img.naturalHeight, at = cs.objectPosition.split(" ").map(function (v) { return /%$/.test(v) ? parseFloat(v) / 100 : 0.5; });
  var k = cs.objectFit === "contain" || cs.objectFit === "scale-down" ? Math.min(r.w / nw, r.h / nh) : cs.objectFit === "cover" ? Math.max(r.w / nw, r.h / nh) : 0;
  var w = k ? nw * k : r.w, high = k ? nh * k : r.h, x = r.x + (r.w - w) * at[0], y = r.y + (r.h - high) * (at.length > 1 ? at[1] : 0.5), out = [];
  for (var row = 0; row < n; row++) {
    for (var from = -1, col = 0; col <= n; col++) {
      var on = col < n && ink[row * n + col];
      if (on && from < 0) from = col;
      if (!on && from >= 0) { out.push({ x: x + from * w / n, y: y + row * high / n, w: (col - from) * w / n, h: high / n }); from = -1; }
    }
  }
  return out;
}

function shared(a, b) { return Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y)); }
function around(boxes) {
  var x = Math.min.apply(null, boxes.map(function (b) { return b.x; })), y = Math.min.apply(null, boxes.map(function (b) { return b.y; }));
  return { x: x, y: y, w: Math.max.apply(null, boxes.map(function (b) { return b.x + b.w; })) - x, h: Math.max.apply(null, boxes.map(function (b) { return b.y + b.h; })) - y };
}

/** What a drawn slide has, and where: {parts: {name: {x, y, w, h, text}}, lines: every line of text, ink: {picture: boxes}, ok: the text fits}. */
function seenOn(r, size) {
  var root = r.el, base = root.getBoundingClientRect(), parts = {}, ink = {}, lines = [];
  function rect(n) { var b = n.getBoundingClientRect(); return { x: b.left - base.left, y: b.top - base.top, w: b.width, h: b.height }; }
  function linesOf(n) { var m = CS.core.fit.measureLines(n); return m.rects.map(function (b, i) { return { x: b.x, y: b.y, w: b.w, h: b.h, text: m.text[i] }; }); }
  SLIDE_PARTS.forEach(function (name) {
    var node = CS.visual.place.find(root, name), box = node && rect(node);
    if (!box || box.w < 1 || box.h < 1 || getComputedStyle(node).visibility === "hidden") return;
    if (CS.visual.place.PICTURES.indexOf(name) >= 0) { ink[name] = inkBoxes(node, rect); parts[name] = ink[name].length ? around(ink[name]) : box; return; }
    var own = node.querySelector(".w") ? linesOf(node) : [];
    if (!own.length) return;
    parts[name] = Object.assign(around(own), { text: own.map(function (l) { return l.text; }).join(" ") });
    if (/^(?:headline|title)$/.test(name)) own.slice(1, 3).forEach(function (l, i) { parts[name + "-" + (i + 2)] = l; });
  });
  root.querySelectorAll("[data-slot], [data-field]").forEach(function (n) {
    if (n.querySelector(".w") && !n.querySelector(":scope [data-slot] .w, :scope [data-field] .w")) lines = lines.concat(linesOf(n));
  });
  // The name, the arrow and the number above and below the slide stay readable too.
  root.querySelectorAll(":scope > .cs-header *, :scope > .cs-footer *").forEach(function (n) {
    var b = !n.childElementCount && !n.closest("svg") || n.localName === "svg" ? rect(n) : null;
    if (b && b.w > 1 && b.h > 1) lines.push(b);
  });
  var sizes = {};
  Object.keys(r.fit.slots).forEach(function (k) { sizes[k] = r.fit.slots[k].fontPx; });
  return { parts: parts, lines: lines, ink: ink, sizes: sizes, ok: r.fit.ok, w: size.w, h: size.h };
}

function sum(list, fn) { return list.reduce(function (n, x) { return n + fn(x); }, 0); }
/** Words with a picture on them, px² of the canvas; a picture may be another one than the slide has now. */
function covered(seen, ink) { return sum(Object.keys(ink), function (k) { return sum(ink[k], function (b) { return sum(seen.lines, function (l) { return shared(b, l); }); }); }); }
/** How much of some boxes is off the page. A person may stand lower than its edge, as they do in a photo. */
function outside(seen, boxes, name) { return sum(boxes, function (b) { return b.w * b.h - shared(b, { x: 0, y: 0, w: seen.w, h: seen.h + (name === "presenter" ? 200 : 0) }); }); }
/** Lines of text that stand on each other. The letters do not fill the height of their line. */
function crowded(seen) {
  var lines = seen.lines.map(function (l) { return { x: l.x, y: l.y + l.h * 0.1, w: l.w, h: l.h * 0.8 }; });
  return sum(lines, function (a) { return sum(lines, function (b) { return a === b ? 0 : shared(a, b) / 2; }); });
}

/** What is wrong with a slide after a change that was not wrong before it, or "". Other words may make the letters smaller, as far as they still fit; a move may not. */
function spoiled(was, now, words) {
  if (Object.keys(was.parts).some(function (k) { return !/-\d$/.test(k) && !now.parts[k]; })) return "gone";
  if (was.ok && !now.ok || now.stops.some(function (s) { return was.stops.indexOf(s) < 0; }) || !words && Object.keys(was.sizes).some(function (k) { return now.sizes[k] < was.sizes[k] * 0.9; })) return "room";
  if (covered(now, now.ink) > covered(was, was.ink) + 900 || crowded(now) > crowded(was) + 1500) return "room";
  if (Object.keys(now.ink).some(function (k) { return outside(now, now.ink[k], k) > outside(was, was.ink[k] || [], k) + 900; })) return "room";
  return "";
}

/** A picture's boxes after a move, before it is drawn: it moves alone, from its middle, a person from their feet. */
function shifted(boxes, name, m, part) {
  var g = m.grow || 1, x = m.x || 0, y = m.y || 0, cx = part.x + part.w / 2, cy = part.y + part.h * (name === "presenter" ? 1 : 0.5);
  return boxes.map(function (b) { return { x: cx + (b.x - cx) * g + x, y: cy + (b.y - cy) * g + y, w: b.w * g, h: b.h * g }; });
}
function lessOf(m, t) { return m.grow ? { name: m.name, grow: 1 + (m.grow - 1) * t } : { name: m.name, x: m.x * t, y: m.y * t }; }
/** The most of a picture's move that leaves the words readable and the picture on the page: 1 is all of it, 0 is not worth making. */
function roomFor(seen, m) {
  var ink = seen.ink[m.name], was = covered(seen, seen.ink), out = outside(seen, ink, m.name);
  return [1, 0.85, 0.7, 0.55, 0.4, 0.25].filter(function (t) {
    var less = lessOf(m, t), after = Object.assign({}, seen.ink);
    after[m.name] = shifted(ink, m.name, less, seen.parts[m.name]);
    return visible(m, t) && covered(seen, after) <= was + 600 && outside(seen, after[m.name], m.name) <= out + 600;
  })[0] || 0;
}
/** How much of a move a part made: 1 is all, 0 is none. */
function madeOf(was, now, m) {
  var a = was.parts[m.name], b = now.parts[m.name];
  return !b ? 0 : m.grow ? 1 : m.y ? (b.y - a.y) / m.y : (b.x - a.x) / m.x;
}
/** A step the eye can see. */
function visible(m, share) { return !!m.grow || share * Math.abs(m.x || m.y) >= 12; }

/** Changes of a post's slides, each tried on the slide itself. `pages` is liveSlides. */
function slideEdits(pages) {
  function draw(slot, spec, id) { return pages.draw(slot, spec, id, function (r) { return seenOn(r, spec.canvas); }); }
  function asChange(id, fields) { var slides = {}; slides[id] = fields; return { slides: slides }; }
  function slideIn(spec, id) { return spec.slides.filter(function (s) { return s.id === id; })[0]; }

  /** One move on a slide: {spec, seen, change, less}, or {no: why}. */
  async function step(slot, spec, id, was, m) {
    async function tried(share) {
      var fields = movedParts(slideIn(spec, id), [lessOf(m, share)]), next = withChange(spec, asChange(id, fields)), now = (await draw(slot, next, id)).seen, made = madeOf(was, now, m);
      return { spec: next, seen: now, change: asChange(id, fields), made: made, less: Math.min(share, made) < 0.7, why: spoiled(was, now) || (visible(m, made) ? "" : "fixed") };
    }
    if (!was.parts[m.name]) return { no: "gone" };
    var t = was.ink[m.name] ? roomFor(was, m) : 1, got = t ? await tried(t) : { why: "room" };
    for (var i = 0; i < 2 && t && got.why === "room"; i++) got = await tried(t *= 0.55);
    if (got.why) return { no: t < 1 ? "room" : got.why };
    if (got.made >= Math.min(1, t) * 0.6) return got;
    // A column that stands in the middle takes half of it back: ask for more. What stops at an edge keeps what it really made, so that the next note starts there.
    var more = await tried(Math.min(2.5, t / got.made));
    if (!more.why && more.made > got.made * 1.2) return more;
    more = await tried(got.made);
    return !more.why && more.made > got.made * 0.8 ? more : got;
  }

  return {
    /** What a note can name on a slide, in reading order: [{name, text}]. */
    parts: async function (slot, spec, id) {
      var seen = (await draw(slot, spec, id)).seen;
      return Object.keys(seen.parts).sort(function (a, b) { return seen.parts[a].y - seen.parts[b].y; }).map(function (k) { return { name: k, text: seen.parts[k].text, box: seen.parts[k] }; });
    },
    /** Carry out moves one after another: {change, less: it went only as far as there was room}, or {no: "room" | "fixed" | "gone"}. */
    move: async function (slot, spec, id, moves) {
      var out = {}, seen = (await draw(slot, spec, id)).seen, less = false;
      for (var i = 0; i < moves.length; i++) {
        var one = await step(slot, spec, id, seen, moves[i]);
        if (one.no) return one;
        out = laid(out, one.change, true);
        spec = one.spec; seen = one.seen; less = less || one.less;
      }
      return { change: out, less: less };
    },
    /** Whether a change of a slide holds: "" or what is wrong with it. */
    check: async function (slot, spec, id, change) {
      var was = (await draw(slot, spec, id)).seen;
      return spoiled(was, (await draw(slot, withChange(spec, change), id)).seen, Object.keys(change.slides[id]).some(function (k) { return k !== "visual"; }));
    }
  };
}
