/* week/change.js · a change of a post that the page can make by itself: the words that are there, and where a part stands. In the shape spec_edit.py apply
 * reads, {slides: {s01: {title, visual: {place}}}, post: {captionPack: {body}}}, so the chat makes the very same one. No DOM here. */

var WORD_LIMITS = { kicker: 120, headline: 240, sub: 240, title: 160, body: 400, bridge: 120, attribution: 80 };
var ROW_LIMITS = { items: { title: 40, text: 80 }, sides: { label: 40, text: 240 } }, ROW_NEEDS = { items: "title", sides: "text" };
var CAPTION_LIMITS = { firstLine: 2200, keywordLine: 2200, body: 2200, cta: 600 };
var PLACE_NAMES = ["kicker", "headline", "headline-2", "headline-3", "sub", "title", "title-2", "title-3", "body", "bullets", "items", "sides", "number", "bridge", "cta", "attribution", "media", "presenter", "anchor", "logo"];

function plainObject(v) { return !!v && typeof v === "object" && !Array.isArray(v); }

/** A copy of `a` with `b` on it: objects are joined, everything else is replaced. A null takes a field away, or stays to say so in a change. */
function laid(a, b, asChange) {
  var out = Object.assign({}, a);
  Object.keys(b).forEach(function (k) {
    if (b[k] === null && !asChange) delete out[k];
    else out[k] = plainObject(b[k]) && plainObject(out[k]) ? laid(out[k], b[k], asChange) : b[k];
  });
  return out;
}

/** All that was done to a post, [{key, change}] in order, as one change. */
function changeOf(made) { return made.reduce(function (all, m) { return laid(all, m.change, true); }, {}); }

function withChange(spec, change) {
  var out = laid(spec, change.post || {});
  out.slides = spec.slides.map(function (s) { return change.slides && change.slides[s.id] ? laid(s, change.slides[s.id]) : s; });
  delete out.frozen;
  return out;
}

/** The fields of a slide after moves on it, [{name, x, y}] or [{name, grow}]. */
function movedParts(slide, moves) {
  var now = slide.visual && slide.visual.place || {}, place = {};
  moves.forEach(function (m) {
    var was = Object.assign({}, now[m.name], place[m.name]), p = place[m.name] = place[m.name] || {};
    if (m.grow) p.scale = clamp(Math.round((was.scale || 1) * m.grow * 100) / 100, 0.4, 2);
    if (m.x) p.x = clamp((was.x || 0) + Math.round(m.x), -400, 400);
    if (m.y) p.y = clamp((was.y || 0) + Math.round(m.y), -400, 400);
  });
  return { visual: { place: place } };
}

/* ---- what Claude answers ---- */
function cleanWords(v, max) {
  if (typeof v !== "string") return null;
  var s = v.normalize("NFC").replace(/[\u200E\u200F\u202A-\u202E\u2066-\u2069]/g, "").replace(/[ \t\u00A0]+/g, " ").replace(/ ?\n ?/g, "\n").trim();
  return s && s.length <= max ? s : null;
}
function figures(v) { return CS.core.text.digits.convert(typeof v === "string" ? v : JSON.stringify(v), "western").match(/\d+(?:[.,]\d+)?/g) || []; }

/** The words of a slide that a note may change, in their own shape. */
function wordsOf(slide) {
  var out = {};
  Object.keys(WORD_LIMITS).forEach(function (k) { if (typeof slide[k] === "string") out[k] = slide[k]; });
  if (Array.isArray(slide.bullets)) out.bullets = slide.bullets;
  Object.keys(ROW_LIMITS).forEach(function (k) {
    if (Array.isArray(slide[k])) out[k] = slide[k].map(function (row) { var r = {}; Object.keys(ROW_LIMITS[k]).forEach(function (f) { if (row[f]) r[f] = row[f]; }); return r; });
  });
  if (slide.cta && slide.cta.text) out.cta = { text: slide.cta.text };
  return out;
}

/** One field as it may stand in the change, or undefined when it may not. */
function takeField(slide, k, v) {
  if (WORD_LIMITS[k]) return v === null ? (/^(?:headline|title)$/.test(k) || slide.free ? undefined : null) : cleanWords(v, WORD_LIMITS[k]) || undefined;
  if (k === "cta") return plainObject(v) && cleanWords(v.text, 160) ? Object.assign({}, slide.cta, { text: cleanWords(v.text, 160) }) : undefined;
  if (!Array.isArray(v) || v.length !== slide[k].length) return undefined;
  var rows = v.map(function (x, i) {
    if (k === "bullets") return cleanWords(x, 200);
    if (!plainObject(x) || !cleanWords(x[ROW_NEEDS[k]], 999)) return null;
    var row = Object.assign({}, slide[k][i]), fine = Object.keys(x).every(function (f) { return ROW_LIMITS[k][f]; });
    Object.keys(ROW_LIMITS[k]).forEach(function (f) {
      var s = x[f] ? cleanWords(x[f], ROW_LIMITS[k][f]) : "";
      if (s === null) fine = false; else if (s) row[f] = s; else delete row[f];
    });
    return fine ? row : null;
  });
  return rows.every(Boolean) ? rows : undefined;
}

function takePlace(raw, parts) {
  var place = {}, fine = plainObject(raw) && Object.keys(raw).every(function (name) {
    var p = raw[name], picture = READ_PICTURES.indexOf(name) >= 0 || name === "logo", row = place[name] = {};
    return PLACE_NAMES.indexOf(name) >= 0 && parts.indexOf(name) >= 0 && plainObject(p) && Object.keys(p).length > 0 && Object.keys(p).every(function (k) {
      if (typeof p[k] !== "number" || !isFinite(p[k])) return false;
      if (k === "scale") { row.scale = clamp(Math.round(p[k] * 100) / 100, 0.4, 2); return picture; }
      row[k] = clamp(Math.round(p[k]), -400, 400);
      return k === "x" || k === "y";
    });
  });
  return fine && Object.keys(place).length ? place : null;
}

/** Claude's answer to a note about one slide or the caption, {change: {title, place}} or {chat: true}, as a change of the post. Null for everything the
 *  page does not do itself, and for an answer that brings a figure nobody wrote: that note is for the chat. `parts` names what the slide has, and `right`
 *  puts the spelling of a text right. */
function readAnswer(raw, key, spec, parts, note, right) {
  var change = plainObject(raw) && plainObject(raw.change) ? raw.change : null, out = {}, known = figures(spec.slides.map(wordsOf)).concat(figures(spec.captionPack || {}), figures(String(note || "")));
  var slide = spec.slides.filter(function (s) { return s.id === key; })[0], words = slide ? wordsOf(slide) : {};
  if (!change || raw.chat) return null;
  if (right) change = JSON.parse(JSON.stringify(change), function (k, v) { return typeof v === "string" ? right(cleanWords(v, Infinity) || "") : v; });
  var fine = Object.keys(change).every(function (k) {
    var v = change[k];
    if (key === "caption") {
      if (k === "hashtags") v = Array.isArray(v) && v.length <= 5 && v.every(function (x, i) { return /^#[^\s\u00A0#]{1,60}$/.test(x) && v.indexOf(x) === i; }) ? v : null;
      else v = CAPTION_LIMITS[k] ? cleanWords(v, CAPTION_LIMITS[k]) : null;
      if (!v) return false;
      if (!same(v, (spec.captionPack || {})[k])) out[k] = v;
      return true;
    }
    if (k === "place" && slide) { v = takePlace(v, parts); if (v) out.visual = { place: v }; return !!v; }
    if (!(k in words)) return false;
    v = takeField(slide, k, v);
    if (v !== undefined && !same(v, slide[k])) out[k] = v;
    return v !== undefined;
  });
  if (!fine || !Object.keys(out).length || figures(slide ? wordsOf(out) : out).some(function (n) { return known.indexOf(n) < 0; })) return null;
  if (key === "caption") return { post: { captionPack: out } };
  var all = {};
  all[key] = out;
  return { slides: all };
}
