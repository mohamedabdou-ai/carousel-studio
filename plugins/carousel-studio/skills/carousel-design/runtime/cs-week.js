/*! Carousel Studio runtime chunk cs-week.js · cs-2.1.0 · Apache-2.0 */
(function () {
  "use strict";
  var CS = (window.CS = window.CS || {});
  /* ---- file: base.js ---- */
/* week/base.js · the week page shares the Studio's helpers (../ui) but not its engine: the two things they ask of the engine, when it is not on the page. */

if (!CS.emit) CS.emit = function () {};
if (!CS.core) {
  CS.core = { text: { digits: { convert: function (s, to) {
    var latin = String(s).replace(/[٠-٩]/g, function (d) { return String(d.charCodeAt(0) - 0x660); });
    return to === "arabic-indic" ? latin.replace(/[0-9]/g, function (d) { return String.fromCharCode(0x660 + +d); }) : latin;
  } } } };
}

  /* ---- file: ../ui/util.js ---- */
/* ui/util.js · DOM, text and storage helpers shared by the Studio and Brand Home shells.
 * Plain ES2020, no modules: every file of this chunk shares one IIFE scope (CONTRACT 4.0). */

CS.ui = CS.ui || {};

var SVGNS = "http://www.w3.org/2000/svg";
var FORM_PROPS = { value: 1, checked: 1, disabled: 1, selected: 1, hidden: 1, indeterminate: 1, readOnly: 1 };

/** Create an element: h("button", {class: "ui-btn", onclick: fn}, child, [children], "text"). */
function h(tag, attrs) {
  var el = document.createElement(tag);
  var i = 2;
  if (attrs !== undefined && attrs !== null && (typeof attrs !== "object" || attrs.nodeType || Array.isArray(attrs))) {
    i = 1;
    attrs = null;
  }
  if (attrs) {
    Object.keys(attrs).forEach(function (k) {
      var v = attrs[k];
      if (v === undefined || v === null || v === false) return;
      if (k === "class") el.className = Array.isArray(v) ? v.filter(Boolean).join(" ") : v;
      else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
      else if (k === "dataset") Object.keys(v).forEach(function (d) { if (v[d] !== null && v[d] !== undefined) el.dataset[d] = v[d]; });
      else if (k === "html") el.innerHTML = v;
      else if (k === "text") el.textContent = v;
      else if (FORM_PROPS[k]) el[k] = v;
      else if (k.slice(0, 2) === "on" && typeof v === "function") el.addEventListener(k.slice(2).toLowerCase(), v);
      else if (v === true) el.setAttribute(k, "");
      else el.setAttribute(k, v);
    });
  }
  for (; i < arguments.length; i++) appendTo(el, arguments[i]);
  return el;
}

function appendTo(el, c) {
  if (c === undefined || c === null || c === false) return;
  if (Array.isArray(c)) c.forEach(function (x) { appendTo(el, x); });
  else el.appendChild(c.nodeType ? c : document.createTextNode(String(c)));
}

/** Isolate optional UI extensions so one failed panel cannot disable the editor. */
function runExtensions(host, factories, ctx, slide, opts) {
  Object.keys(factories || {}).forEach(function (key) {
    var build = factories[key];
    if (typeof build !== "function") return;
    var result = guard("ui-extension:" + key, function () { return build(ctx, slide, opts); }, null);
    function append(part) {
      if (Array.isArray(part)) part.forEach(append);
      else if (part && (part.el || part).nodeType) host.appendChild(part.el || part);
    }
    append(result);
  });
}

function clear(el) {
  while (el.firstChild) el.removeChild(el.firstChild);
  return el;
}

/** Icon from the inlined sprite (runtime/icons.svg). Directional icons mirror in RTL via CSS (.ui-i-dir). */
function icon(name, cls) {
  var s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("class", "ui-i" + (cls ? " " + cls : ""));
  s.setAttribute("aria-hidden", "true");
  var u = document.createElementNS(SVGNS, "use");
  u.setAttribute("href", "#i-" + name);
  s.appendChild(u);
  return s;
}

/** The product mark (symbol #cs-mark in the page's icon block). */
function markSvg(cls) {
  var s = document.createElementNS(SVGNS, "svg");
  s.setAttribute("class", "ui-mark" + (cls ? " " + cls : ""));
  s.setAttribute("viewBox", "0 0 32 32");
  s.setAttribute("aria-hidden", "true");
  var u = document.createElementNS(SVGNS, "use");
  u.setAttribute("href", "#cs-mark");
  s.appendChild(u);
  return s;
}

function esc(s) {
  return String(s === undefined || s === null ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

var LTR_RUN = /[@#]?[A-Za-z0-9][A-Za-z0-9._+\-\/%:@#'&×]*(?: [A-Za-z0-9][A-Za-z0-9._+\-\/%:@#'&×]*)*/g;

/** Escape text and isolate every LTR run (Latin words, numbers, handles with their @, Latin hashtags) with <bdi dir="ltr">. */
function bidi(s) {
  s = String(s === undefined || s === null ? "" : s);
  var out = "", last = 0, m;
  LTR_RUN.lastIndex = 0;
  while ((m = LTR_RUN.exec(s))) {
    var run = m[0];
    // Keep a Latin title's colon inside its directional isolate.
    var tail = /[._+\-\/'&]+$/.exec(run);
    if (tail) run = run.slice(0, run.length - tail[0].length);
    if (!run) continue;
    out += esc(s.slice(last, m.index)) + '<bdi dir="ltr">' + esc(run) + "</bdi>";
    last = m.index + run.length;
    LTR_RUN.lastIndex = last;
  }
  return out + esc(s.slice(last));
}

var CLONES = 0;
/** A copy of a rendered slide that can sit in the page beside the original: every id in it gets a suffix of its own and the references to it follow (url(#id), href, for, aria-*, the text of a style element). */
function cloneUnique(node) {
  var copy = node.cloneNode(true), tag = "-m" + (++CLONES), ids = {};
  Array.prototype.forEach.call(copy.querySelectorAll("[id]"), function (n) { ids[n.id] = 1; });
  if (copy.id) ids[copy.id] = 1;
  var names = Object.keys(ids);
  if (!names.length) return copy;
  // one pass, the longest id first: "#vS-10" is never read as "#vS-1" followed by a 0
  var hit = new RegExp("#(" + names.sort(function (a, b) { return b.length - a.length; }).map(function (id) { return id.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }).join("|") + ")(?![\\w-])", "g");
  function fix(text) { return text.replace(hit, function (m, id) { return "#" + id + tag; }); }
  var all = Array.prototype.slice.call(copy.querySelectorAll("*")); all.unshift(copy);
  all.forEach(function (n) {
    if (n.id && ids[n.id]) n.id = n.id + tag;
    Array.prototype.forEach.call(n.attributes, function (a) {
      if (a.name === "id") return;
      if (/^(for|aria-labelledby|aria-describedby|aria-controls|list)$/.test(a.name)) { n.setAttribute(a.name, a.value.split(/\s+/).map(function (v) { return ids[v] ? v + tag : v; }).join(" ")); return; }
      if (a.value.indexOf("#") >= 0) { var v = fix(a.value); if (v !== a.value) n.setAttribute(a.name, v); }
    });
    if (n.tagName && n.tagName.toLowerCase() === "style" && n.textContent.indexOf("#") >= 0) n.textContent = fix(n.textContent);
  });
  return copy;
}

/** A <bdi dir="ltr"> element holding text that must never be reordered (handles, file names, hex codes). */
function ltr(text, cls) {
  return h("bdi", { dir: "ltr", class: cls || null }, text);
}

function clone(v) { return v === undefined ? v : JSON.parse(JSON.stringify(v)); }
function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
function clamp(n, a, b) { return Math.min(b, Math.max(a, n)); }
function raf() { return new Promise(function (r) { requestAnimationFrame(function () { r(); }); }); }
function uid(prefix) { return (prefix || "u") + Math.random().toString(36).slice(2, 9); }
function isoNow() { return new Date().toISOString().replace(/\.\d{3}Z$/, "Z"); }
function pad2(n) { return (n < 10 ? "0" : "") + n; }

function debounce(fn, ms) {
  var timer = null;
  function wrapped() {
    var args = arguments, self = this;
    clearTimeout(timer);
    timer = setTimeout(function () { timer = null; fn.apply(self, args); }, ms);
  }
  wrapped.flush = function () { if (timer) { clearTimeout(timer); timer = null; fn(); } };
  wrapped.cancel = function () { clearTimeout(timer); timer = null; };
  return wrapped;
}

/** Run fn; on a throw report through cs:error and return fallback. Keeps one broken engine call from freezing the UI. */
/**
 * Up to three font pairings {display, body, latin} (registry ids) from the families embedded in the page: the preset's own first,
 * then display faces that list this preset, then the rest, one pairing per display face. `allowDefault` lets the Brand Book offer
 * the stock faces (D7 never fires on a font the brand chose); the Style tab leaves them out.
 */
function fontPairings(families, own, presetId, allowDefault) {
  var by = {}, out = [], seen = {};
  families.forEach(function (f) { by[f.id] = f; });
  function can(id, role, script) { var f = by[id]; return !!f && (f.roles || []).indexOf(role) >= 0 && (f.scripts || []).indexOf(script) >= 0; }
  function pick(f, role, script) { return can(f.id, role, script) ? f.id : ((f.pairsWith || []).filter(function (id) { return can(id, role, script); })[0] || null); }
  function add(p) { if (p.display && p.body && p.latin && !seen[p.display] && out.length < 3) { seen[p.display] = 1; out.push(p); } }
  function rank(f) { return (f.presets || []).indexOf(presetId) >= 0 ? 0 : 1; }
  if (own && by[own.display] && by[own.body] && by[own.latin]) add({ display: own.display, body: own.body, latin: own.latin });
  families.filter(function (f) { return can(f.id, "display", "arabic") && (allowDefault || !f.defaultLook); })
    .map(function (f, i) { return { f: f, k: rank(f) * 100 + i }; }).sort(function (a, b) { return a.k - b.k; })
    .forEach(function (x) { add({ display: x.f.id, body: pick(x.f, "body", "arabic"), latin: pick(x.f, "latin", "latin") }); });
  return out;
}

function guard(label, fn, fallback) {
  try { return fn(); } catch (e) { reportError(label, e); return fallback; }
}
async function guardAsync(label, fn, fallback) {
  try { return await fn(); } catch (e) { reportError(label, e); return fallback; }
}
var lastFault = { label: "", code: "", t: 0 };
function reportError(label, e) {
  lastFault = { label: label, code: e && e.code, t: Date.now() };
  try { console.error("[carousel-studio] " + label, e); } catch (x) { /* no console */ }
  try { CS.emit("cs:error", { code: (e && e.code) || "E_USAGE", message: String((e && e.message) || e), detail: label }); } catch (x) { /* ignore */ }
}

/** Per-viewer convenience storage. Both stores can be missing or throw in a framed page. */
function makeStore(kind) {
  function area() { try { return window[kind]; } catch (e) { return null; } }
  return {
    get: function (k, d) { try { var a = area(); var v = a ? a.getItem(k) : null; return v === null || v === undefined ? d : v; } catch (e) { return d; } },
    set: function (k, v) { try { var a = area(); if (!a) return false; a.setItem(k, v); return true; } catch (e) { return false; } },
    del: function (k) { try { var a = area(); if (a) a.removeItem(k); } catch (e) { /* ignore */ } }
  };
}
var local = makeStore("localStorage");
var session = makeStore("sessionStorage");

/** Copy text. Falls back to selecting the text when the clipboard API is refused. Resolves true when copied. */
async function copyText(text) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) { await navigator.clipboard.writeText(text); return true; }
  } catch (e) { /* refused in some frames: fall through */ }
  var ta = h("textarea", { readonly: true, "aria-hidden": "true", style: { position: "fixed", top: "0", left: "-9999px", opacity: "0" } });
  ta.value = text;
  document.body.appendChild(ta);
  ta.select();
  var ok = false;
  try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
  ta.remove();
  return ok;
}

function fmtDate(iso, lang) {
  if (!iso) return "";
  try { return new Date(iso).toLocaleDateString(lang === "en" ? "en-GB" : "ar-EG-u-nu-latn", { year: "numeric", month: "short", day: "numeric" }); }
  catch (e) { return String(iso).slice(0, 10); }
}

/** Immutable path update: setPath(obj, ["slides", 2, "title"], "x") returns a new object sharing untouched branches. */
function setPath(obj, path, value) {
  if (!path.length) return value;
  var k = path[0];
  var base = obj === undefined || obj === null ? (typeof k === "number" ? [] : {}) : obj;
  var copy = Array.isArray(base) ? base.slice() : Object.assign({}, base);
  if (path.length === 1 && value === undefined) { if (Array.isArray(copy)) copy.splice(k, 1); else delete copy[k]; return copy; }
  copy[k] = setPath(base[k], path.slice(1), value);
  return copy;
}

/** Keep a list of elements' scaled children in sync with their frame width. */
var frameObserver = typeof ResizeObserver !== "undefined"
  ? new ResizeObserver(function (entries) { entries.forEach(function (e) { fitFrame(e.target); }); })
  : null;

function fitFrame(frame) {
  var inner = frame.firstElementChild;
  var w = frame.clientWidth;
  var cw = +frame.dataset.cw || 1080;
  if (inner && w) inner.style.transform = "scale(" + (w / cw) + ")";
}

/** A box that shows a 1080-wide slide scaled to its own width. Physical left/top are intentional: the slide is a fixed pixel canvas. */
function makeFrame(cw, ch, cls) {
  var inner = h("div", { class: "ui-frame-in", style: { width: cw + "px", height: ch + "px" } });
  var frame = h("div", { class: "ui-frame" + (cls ? " " + cls : ""), dataset: { cw: cw, failed: t("frame.failed") }, style: { aspectRatio: cw + " / " + ch } }, inner);
  if (frameObserver) frameObserver.observe(frame);
  requestAnimationFrame(function () { fitFrame(frame); });
  return { frame: frame, inner: inner };
}

function releaseFrames(root) {
  if (!frameObserver || !root) return;
  root.querySelectorAll(".ui-frame").forEach(function (f) { frameObserver.unobserve(f); });
}

/** Minimal event bus used inside one Studio instance. */
function makeBus() {
  var map = {};
  var group = null;
  return {
    /** Handlers registered while a group is set can be dropped together (the shell rebuilds its screens on a language change). */
    group: function (name) { group = name; },
    drop: function (name) { Object.keys(map).forEach(function (k) { map[k] = map[k].filter(function (e) { return e.group !== name; }); }); },
    on: function (type, fn) {
      var entry = { fn: fn, group: group };
      (map[type] = map[type] || []).push(entry);
      return function () { map[type] = (map[type] || []).filter(function (e) { return e !== entry; }); };
    },
    emit: function (type, detail) {
      (map[type] || []).slice().forEach(function (e) { try { e.fn(detail); } catch (err) { reportError("bus:" + type, err); } });
    }
  };
}

  /* ---- file: ../ui/strings.js ---- */
/* ui/strings.js · user-interface strings and the UI dialect (CONTRACT 3.6, 6.7).
 * Lookup order for dialect d: d -> msa-white -> en -> key. */

var UI_DIALECTS = ["eg", "gulf", "levant", "msa-white", "en"];
var slideLimitStrings = { "slide.limit": { "msa-white": "الحد الأقصى {max} شرائح بما فيها الغلاف. احذف شريحة قبل الإضافة أو النسخ أو التقسيم.", "en": "A carousel allows {max} slides including the cover. Remove a slide before adding, duplicating or splitting." } };
var uiStrings = {};
var uiDialect = "msa-white";
var uiDigits = "western";
function setUiDigits(system) { uiDigits = system || "western"; }
function uiNumber(n) { return CS.core.text.digits.convert(String(n), uiDigits); }
function postTitle(spec) {
  var cover = spec.slides && spec.slides[0];
  return String((cover && cover.headline) || (spec.brief && spec.brief.topic) || "").replace(/==/g, "").replace(/\s+/g, " ").trim();
}

function loadUiStrings(doc) {
  ["cs-ui-strings", "cs-ui-strings-visual"].forEach(function (id) {
    var node = (doc || document).getElementById(id);
    if (!node) return;
    try {
      var strings = JSON.parse(node.textContent).strings || {};
      if (id === "cs-ui-strings") uiStrings = {};
      mergeUiStrings(strings);
      mergeUiStrings(slideLimitStrings);
    } catch (e) { reportError("ui-strings", e); }
  });
}

/** Merge per dialect so partial extension bundles retain the base language fallbacks. */
function mergeUiStrings(strings) {
  Object.keys(strings || {}).forEach(function (key) {
    if (key === "__proto__" || key === "constructor" || key === "prototype") return;
    uiStrings[key] = Object.assign({}, uiStrings[key], strings[key]);
  });
}

function fillTemplate(template, params) {
  if (!params) return template;
  return String(template).replace(/\{([A-Za-z0-9_]+)\}/g, function (m, k) { return params[k] === undefined || params[k] === null ? m : typeof params[k] === "number" ? uiNumber(params[k]) : String(params[k]); });
}

/** The plural category of a count (CLDR): Arabic has zero, one, two, few (3-10), many (11-99) and other; English has one and other. */
function pluralCategory(n) {
  var x = Math.abs(Number(n));
  if (!isFinite(x)) return "other";
  if (uiLang() === "en") return x === 1 ? "one" : "other";
  if (x === 0) return "zero";
  if (x === 1) return "one";
  if (x === 2) return "two";
  var m = x % 100;
  if (m >= 3 && m <= 10) return "few";
  if (m >= 11 && m <= 99) return "many";
  return "other";
}

/** A dialect entry is a string, or an object of plural forms (one, two, few, many, other) chosen by params.n. */
function pickForm(form, params) {
  if (form === undefined || form === null || typeof form === "string") return form;
  var cat = params && params.n !== undefined && params.n !== null ? pluralCategory(params.n) : "other";
  return form[cat] !== undefined ? form[cat] : form.other;
}

/** Translate a key. Missing keys render as the key itself so a gap is visible, never a blank. */
function t(key, params) {
  var e = uiStrings[key];
  var s = pickForm(e && (e[uiDialect] || e["msa-white"] || e.en), params);
  return s === undefined ? key : fillTemplate(s, params);
}

/** True when a key exists (credit-free builds drop the about.* keys). */
function hasStr(key) { return !!uiStrings[key]; }

function uiLang() { return uiDialect === "en" ? "en" : "ar"; }
function uiDir() { return uiDialect === "en" ? "ltr" : "rtl"; }

/** Pick the right language of a bilingual message {ar, en} (QA findings, adjustments, locale labels). */
function msgOf(m) {
  if (m === undefined || m === null) return "";
  if (typeof m === "string") return m;
  return (uiLang() === "en" ? m.en || m.ar : m.ar || m.en) || "";
}

function setUiDialect(d) {
  if (UI_DIALECTS.indexOf(d) < 0) d = "msa-white";
  uiDialect = d;
  var root = document.documentElement;
  root.setAttribute("lang", uiLang());
  root.setAttribute("dir", uiDir());
  var app = document.getElementById("cs-app");
  if (app) { app.setAttribute("lang", uiLang()); app.setAttribute("dir", uiDir()); }
  CS.emit("cs:ui-dialect", { dialect: d });
}

/** Dialect labels for pickers, from locale-defaults.json when the rules bundle is loaded. */
function dialectLabel(code) {
  var rules = guard("rules", function () { return CS.core.registry.rules(); }, null);
  var d = rules && rules.locale && rules.locale.dialects && rules.locale.dialects[code];
  return d ? msgOf(d.label) : code;
}

  /* ---- file: ../ui/overlay.js ---- */
/* ui/overlay.js · toasts, modal dialogs and popover menus.
 * The viewer frame never shows alert()/confirm()/prompt(), so every confirmation is built into the page. */

var layerEl = null;

function setLayer(el) { layerEl = el; }
function getLayer() { return layerEl || document.body; }

var TOAST_ICON = { ok: "circle-check", warn: "triangle-alert", error: "circle-alert", info: "info" };

/** Show a short message. opts: {ttl, action: {label, fn}}. Returns a dismiss function. */
/** The form where a creator tells the author what went wrong. Its address carries the version, the code and the part of the tool, nothing of the
 * post. A credit-free build has no such address, so it has no link. */
function problemLink(cls, label, code) {
  if (!hasStr("about.url.problem")) return null;
  var at = label ? ("studio_" + label).toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 40) : "studio";
  return h("a", { class: cls, target: "_blank", rel: "noopener noreferrer", dataset: { csProblem: at }, href: t("about.url.problem") +
    "?v=" + String(CS.version || "").replace(/^cs-/, "") + (/^E_[A-Z0-9_]{2,30}$/.test(code || "") ? "&c=" + code : "") + "&at=" + at + (uiLang() === "en" ? "&l=en" : "") }, t("about.report"));
}

function toast(message, kind, opts) {
  kind = kind || "info";
  opts = opts || {};
  var layer = getLayer();
  var host = document.querySelector(".ui-top .ui-toasts") || layer.querySelector(".ui-toasts");
  if (!host) {
    host = h("div", { class: "ui-toasts", "aria-live": "polite" });
    layer.appendChild(host);
  }
  var timer = null, fault = Date.now() - lastFault.t < 3000 ? lastFault : {};
  var node = h("div", { class: "ui-toast ui-toast--" + kind, role: kind === "error" ? "alert" : "status" },
    icon(TOAST_ICON[kind] || "info"),
    h("span", { class: "ui-toast-msg", html: bidi(message) }),
    opts.action ? h("button", { class: "ui-toast-act", type: "button", onclick: function () { dismiss(); opts.action.fn(); } }, opts.action.label)
      : kind === "error" ? problemLink("ui-toast-act", fault.label, fault.code) : null,
    h("button", { class: "ui-toast-x", type: "button", "aria-label": t("common.close"), onclick: function () { dismiss(); } }, icon("x")));
  function dismiss() {
    clearTimeout(timer);
    node.classList.add("is-out");
    setTimeout(function () { node.remove(); }, 200);
  }
  host.appendChild(node);
  while (host.children.length > 1) host.firstElementChild.remove();
  timer = setTimeout(dismiss, opts.ttl || (kind === "error" ? 9000 : kind === "warn" ? 6500 : 3600));
  return dismiss;
}

var FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';

/**
 * Modal dialog. opts: {title, body: Node|string, actions: [{label, value, kind: "primary"|"danger"|"ghost"}], dismissible, className}.
 * ready({box, buttons}) runs once the dialog is on the page. className "ui-dialog--sheet" makes it a bottom sheet on a phone, with its actions kept in view while the body scrolls.
 * Resolves with the chosen action's value, or null when dismissed.
 */
function dialog(opts) {
  return new Promise(function (resolve) {
    var prev = document.activeElement;
    var id = uid("dlg");
    var done = false;
    var body = typeof opts.body === "string" ? h("p", { class: "ui-dialog-text", html: bidi(opts.body) }) : opts.body;
    var actions = (opts.actions || [{ label: t("common.ok"), value: true, kind: "primary" }]).map(function (a) {
      return h("button", {
        type: "button", class: "ui-btn" + (a.kind === "primary" ? " ui-btn--primary" : a.kind === "danger" ? " ui-btn--danger" : " ui-btn--ghost"),
        onclick: function () { close(a.value); }
      }, a.label);
    });
    var box = h("div", { class: "ui-dialog" + (opts.className ? " " + opts.className : ""), role: "dialog", "aria-modal": "true", "aria-labelledby": id },
      h("h2", { class: "ui-dialog-title", id: id }, opts.title || ""),
      body,
      h("div", { class: "ui-dialog-actions" }, actions));
    var overlay = h("div", { class: "ui-overlay", onmousedown: function (e) { if (e.target === overlay && opts.dismissible !== false) close(null); } }, box);
    function close(v) {
      if (done) return;
      done = true;
      document.removeEventListener("keydown", onKey, true);
      overlay.classList.add("is-out");
      setTimeout(function () { overlay.remove(); }, 160);
      if (prev && prev.focus) { try { prev.focus(); } catch (e) { /* element gone */ } }
      resolve(v);
    }
    function onKey(e) {
      if (e.key === "Escape" && opts.dismissible !== false) { e.stopPropagation(); close(null); }
      if (e.key === "Tab") {
        var f = Array.prototype.filter.call(box.querySelectorAll(FOCUSABLE), function (n) { return n.offsetParent !== null; });
        if (!f.length) return;
        var first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    }
    document.addEventListener("keydown", onKey, true);
    getLayer().appendChild(overlay);
    if (opts.ready) opts.ready({ box: box, buttons: actions });
    var focusTarget = box.querySelector("[data-autofocus]") || actions[actions.length - 1] || box;
    setTimeout(function () { if (focusTarget.focus) focusTarget.focus(); }, 30);
  });
}

/** Ask for a one-line reason (used by "export anyway"). Resolves with the text or null. */
function askText(opts) {
  var input = h("input", { class: "ui-input", type: "text", maxlength: opts.max || 300, placeholder: opts.placeholder || "", dataset: { autofocus: "1" }, "aria-label": opts.title });
  input.setAttribute("data-autofocus", "1");
  return dialog({
    title: opts.title,
    body: h("div", { class: "ui-dialog-body" }, opts.text ? h("p", { class: "ui-dialog-text", html: bidi(opts.text) }) : null, input),
    actions: [{ label: t("common.cancel"), value: null, kind: "ghost" }, { label: opts.confirm || t("common.ok"), value: "__ok", kind: opts.danger ? "danger" : "primary" }]
  }).then(function (v) { return v === "__ok" ? input.value.trim() : null; });
}

/** Show text the clipboard refused to take, selected and ready to copy by hand. */
function showManualCopy(title, text, instruction) {
  var ta = h("textarea", { class: "ui-input ui-code", readonly: true, rows: 7, dir: "ltr", "aria-label": title });
  ta.value = text;
  setTimeout(function () { ta.focus(); ta.select(); }, 40);
  return dialog({ title: title, body: h("div", { class: "ui-dialog-body" }, h("p", { class: "ui-dialog-text" }, instruction || t("common.copy-manual")), ta), actions: [{ label: t("common.close"), value: true, kind: "primary" }] });
}

/** Copy and tell the user; fall back to a selectable box when the clipboard is blocked. */
async function copyWithFeedback(text, label) {
  var ok = await copyText(text);
  if (ok) toast(t("common.copied", { what: label || "" }), "ok");
  else await showManualCopy(label || t("common.copy"), text);
  return ok;
}

/**
 * Popover menu anchored to an element. items: [{label, icon, onSelect, danger, disabled, divider, hint}].
 * The menu opens toward the inline-start of the anchor so it stays on screen in RTL.
 */
function openMenu(anchor, items, opts) {
  opts = opts || {};
  closeMenus();
  var menu = h("div", { class: "ui-menu", role: "menu" });
  items.forEach(function (it) {
    if (it.divider) { menu.appendChild(h("div", { class: "ui-menu-sep", role: "separator" })); return; }
    menu.appendChild(h("button", {
      type: "button", role: "menuitem", class: "ui-menu-item" + (it.danger ? " is-danger" : ""), disabled: !!it.disabled,
      dataset: it.action ? { csAction: it.action } : null,
      onclick: function () { closeMenus(); if (it.onSelect) it.onSelect(); }
    }, it.icon ? icon(it.icon) : h("span", { class: "ui-i" }), h("span", { class: "ui-menu-label" }, it.label), it.hint ? h("span", { class: "ui-menu-hint" }, it.hint) : null));
  });
  var layer = getLayer();
  layer.appendChild(menu);
  var r = anchor.getBoundingClientRect();
  var mw = menu.offsetWidth, mh = menu.offsetHeight;
  var vw = document.documentElement.clientWidth, vh = window.innerHeight;
  var rtl = document.documentElement.getAttribute("dir") === "rtl";
  var x = rtl ? r.right - mw : r.left;
  x = clamp(x, 8, Math.max(8, vw - mw - 8));
  var y = r.bottom + 6;
  if (y + mh > vh - 8 || opts.up) y = Math.max(8, r.top - mh - 6);
  menu.style.left = x + "px";
  menu.style.top = y + "px";
  var first = menu.querySelector(".ui-menu-item:not([disabled])");
  if (first) first.focus();
  function onDoc(e) { if (!menu.contains(e.target)) closeMenus(); }
  function onKey(e) {
    if (e.key === "Escape") { closeMenus(); if (anchor.focus) anchor.focus(); }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      var list = Array.prototype.slice.call(menu.querySelectorAll(".ui-menu-item:not([disabled])"));
      var i = list.indexOf(document.activeElement);
      i = (i + (e.key === "ArrowDown" ? 1 : -1) + list.length) % list.length;
      list[i].focus();
    }
  }
  setTimeout(function () { document.addEventListener("mousedown", onDoc, true); document.addEventListener("keydown", onKey, true); }, 0);
  menu._cleanup = function () { document.removeEventListener("mousedown", onDoc, true); document.removeEventListener("keydown", onKey, true); };
  return menu;
}

function closeMenus() {
  getLayer().querySelectorAll(".ui-menu").forEach(function (m) { if (m._cleanup) m._cleanup(); m.remove(); });
}

/** Segmented control: options [{value, label, icon?, hint?}] -> element with aria-pressed buttons. */
function segmented(options, value, onChange, cls) {
  var wrap = h("div", { class: "ui-seg" + (cls ? " " + cls : ""), role: "group" });
  function paint(v) {
    Array.prototype.forEach.call(wrap.children, function (b) { b.setAttribute("aria-pressed", String(b.dataset.value === String(v))); });
  }
  options.forEach(function (o) {
    wrap.appendChild(h("button", {
      type: "button", class: "ui-seg-btn", dataset: { value: o.value }, title: o.hint || null,
      onclick: function () { paint(o.value); onChange(o.value); }
    }, o.icon ? icon(o.icon) : null, h("span", { html: bidi(o.label) })));
  });
  paint(value);
  wrap.setValue = paint;
  return wrap;
}

/** Labelled form field wrapper. */
function field(label, control, hint, id) {
  var lab = h("label", { class: "ui-label" }, label);
  if (id) { lab.setAttribute("for", id); control.id = id; }
  return h("div", { class: "ui-field" }, lab, control, hint ? h("p", { class: "ui-hint", html: bidi(hint) }) : null);
}

/** Switch (checkbox styled as a toggle). */
function switchBox(label, checked, onChange, hint) {
  var id = uid("sw"), hintId = hint ? id + "h" : null;   // the hint is also the switch's accessible description, so a screen that hides it keeps it for a screen reader
  var state = h("small", { class: "ui-switch-value", "aria-hidden": "true" }, t(checked ? "switch.on" : "switch.off"));
  var input = h("input", { type: "checkbox", id: id, class: "ui-switch-in", "aria-describedby": hintId, checked: !!checked, onchange: function () {
    state.textContent = t(input.checked ? "switch.on" : "switch.off");
    onChange(input.checked);
  } });
  return h("label", { class: "ui-switch", for: id },
    input, h("span", { class: "ui-switch-text" }, h("span", { html: bidi(label) }), hint ? h("small", { class: "ui-hint", id: hintId, html: bidi(hint) }) : null),
    h("span", { class: "ui-switch-ctl" }, state, h("span", { class: "ui-switch-track", "aria-hidden": "true" }, h("span", { class: "ui-switch-thumb" }))));
}

/** Small status pill. kind: ok | warn | bad | info | mute. */
function pill(text, kind, iconName) {
  return h("span", { class: "ui-pill ui-pill--" + (kind || "mute") }, iconName ? icon(iconName) : null, h("span", { html: bidi(text) }));
}

/** Word-count meter: soft limit warns, hard limit blocks. */
function meter(count, soft, hard) {
  var state = hard && count > hard ? "bad" : soft && count > soft ? "warn" : "ok";
  var limit = hard && count > soft ? hard : soft;
  return h("span", { class: "ui-meter ui-meter--" + state, dir: "ltr", title: t("meter.words", { n: count, max: limit || "" }) },
    h("span", { class: "ui-meter-n" }, uiNumber(count)), limit ? h("span", { class: "ui-meter-max" }, "/" + uiNumber(limit)) : null);
}

  /* ---- file: model.js ---- */
/* week/model.js · what the creator answered about each post, and the text they paste back into the chat. No DOM here. */

function tidy(text) { return String(text || "").replace(/\r\n?/g, "\n").replace(/[ \t]+/g, " ").replace(/ ?\n ?/g, "\n").replace(/\n{2,}/g, "\n").trim(); }

/** The things of a post a note can be about: each of its slides, then its caption. */
function noteKeys(post) { return post.slides.map(function (s) { return s.id; }).concat("caption"); }

/** Where the page starts: a post approved earlier stays approved, and what this browser kept comes back on every post that still looks the same.
    `told` is what the chat last heard about a post's approval, "ok" or "back": copied from this page, or known to the page itself. On a later page
    only what this browser did after that still counts, for the chat may have taken an approval back since, or been given one. */
function startAnswers(week, kept) {
  var out = {};
  week.posts.forEach(function (post) {
    var old = kept && kept[post.slot] || {}, notes = {};
    if (old.v !== post.v) old = {};
    noteKeys(post).forEach(function (key) { if (old.notes && tidy(old.notes[key])) notes[key] = String(old.notes[key]); });
    var ticked = old.ok === true, here = old.round === week.round, unheard = ticked !== (old.told === "ok");
    out[post.slot] = { ok: !old.told ? ticked || !!post.ok : here || unheard ? ticked : !!post.ok, notes: notes };
    var told = here && old.told || post.ok && "ok";
    if (told) out[post.slot].told = told;
  });
  return out;
}

function keptAnswers(week, answers) {
  var out = {};
  week.posts.forEach(function (post) {
    var a = answers[post.slot];
    out[post.slot] = { v: post.v, ok: a.ok, notes: a.notes };
    if (a.told) { out[post.slot].told = a.told; out[post.slot].round = week.round; }
  });
  return out;
}

/** "ok", "edit" (at least one note is written) or "" (nothing said yet). */
function answerOf(answer) {
  if (answer.ok) return "ok";
  return Object.keys(answer.notes).some(function (key) { return tidy(answer.notes[key]); }) ? "edit" : "";
}

/** An approval the chat may have, taken off here: the answer has to say so, or that post would still go out. */
function takenBack(answer) { return !!answer.told && !answerOf(answer); }

/** The answer was copied: from here on the chat has it. */
function heard(week, answers) {
  week.posts.forEach(function (post) { var a = answers[post.slot]; if (a.ok || a.told) a.told = a.ok ? "ok" : "back"; });
}

function tally(week, answers) {
  var out = { ok: 0, edit: 0, back: week.posts.some(function (post) { return takenBack(answers[post.slot]); }), open: [] };
  week.posts.forEach(function (post) {
    var a = answerOf(answers[post.slot]);
    if (a) out[a]++;
    else out.open.push(post);
  });
  return out;
}

/** «3 تمام، وتعديل واحد», or that an approval is taken back when there is nothing else to send. */
function summary(count) {
  var parts = [];
  if (count.ok) parts.push(t("week.count.ok", { n: count.ok }));
  if (count.edit) parts.push(t("week.count.edit", { n: count.edit }));
  return parts.length > 1 ? t("week.and", { a: parts[0], b: parts[1] }) : parts[0] || (count.back ? t("week.reply.back") : "");
}

/** The answer as plain text. The last line names the page it answers, so an old page is never taken for the new one. */
function replyText(week, answers) {
  var lines = [t("week.reply.head", { dates: week.dates }), ""], marks = [];
  week.posts.forEach(function (post) {
    var a = answers[post.slot], said = takenBack(a) ? "back" : answerOf(a);
    lines.push(post.day + ": " + t("week.reply." + (said || "open")));
    if (said === "edit") noteKeys(post).forEach(function (key, i) {
      var note = tidy(a.notes[key]);
      if (note) lines.push("- " + (key === "caption" ? t("week.caption") : t("week.slide", { n: i + 1 })) + ": " + note.replace(/\n/g, "\n  "));
    });
    marks.push(post.slot + "=" + (said || "?"));
  });
  return lines.concat("", "[" + week.week + " #" + week.round + "] " + marks.join(" ")).join("\n");
}

/** What is new in a post since the creator last saw it; null when nothing is. */
function changesOf(post) {
  var slides = [], gone = post.gone || [];
  post.slides.forEach(function (s, i) { if (s.was || s.fresh || s.changed) slides.push({ slide: s, n: i + 1 }); });
  var caption = !!(post.caption && typeof post.caption.was === "string");
  return slides.length || gone.length || caption ? { slides: slides, gone: gone, caption: caption } : null;
}

/** The new text in pieces [text, isNew], word by word, so the page can show what the change touched. */
function newWords(was, now) {
  function words(s) { return String(s).split(/(\s+)/).filter(Boolean); }
  var a = words(was).filter(function (w) { return w.trim(); }), b = words(now), i, j;
  var c = b.filter(function (w) { return w.trim(); }), table = [];
  for (i = a.length; i >= 0; i--) {
    table[i] = [];
    for (j = c.length; j >= 0; j--) table[i][j] = i === a.length || j === c.length ? 0 : a[i] === c[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
  }
  var kept = [];
  for (i = 0, j = 0; j < c.length;) {
    if (i < a.length && a[i] === c[j]) { kept.push(true); i++; j++; }
    else if (i < a.length && table[i + 1][j] >= table[i][j + 1]) i++;
    else { kept.push(false); j++; }
  }
  var out = [], at = 0, gap = "";
  b.forEach(function (w) {
    if (!w.trim()) { gap += w; return; }
    var fresh = !kept[at++], last = out[out.length - 1];
    if (last && last[1] === fresh) last[0] += gap + w;
    else { if (gap && last && !last[1]) { last[0] += gap; gap = ""; } out.push([gap + w, fresh]); }
    gap = "";
  });
  return out;
}

  /* ---- file: live.js ---- */
/* week/live.js · a post without ready pictures: the Claude app and Cowork have no browser to make them in, so the page draws its slides itself, with
 * the engine the Studio draws them with. */

/** `live` is the page's cs-week-live block: {brands, pictures: {name: data URI}, posts: {slot: {brand, spec, old}}}, `old` being the post as the
 *  creator saw it before. Returns slide(post, slide, alt, old) -> element; a post that has pictures goes on to `ready`. */
function liveSlides(live, ready) {
  var kept = {}, last = Promise.resolve();
  CS.core.registry.loadPage(document);
  Object.keys(live.posts).forEach(function (slot) {
    [live.posts[slot].spec, live.posts[slot].old].forEach(function (spec) {
      (spec && spec.assets || []).forEach(function (a) { a.ref = live.pictures[a.ref] || a.ref; });
    });
  });

  function resolver(spec, brand) {
    return function (id) {
      var logo = brand && brand.visual && brand.visual.logo, row = (spec.assets || []).filter(function (a) { return a.id === id; })[0];
      var url = id === "logo" ? logo && logo.dataUri : row && row.ref;
      return /^data:/.test(url || "") ? { url: url, mime: row && row.mime || /^data:([^;,]*)/.exec(url)[1], w: row && row.width, h: row && row.height } : null;
    };
  }
  /** A slide designed by hand brings css under its own number, and every post here has a slide 5, a changed one even two: each gets a name of its own. */
  function apart(el, name) {
    var scope = function (id) { return '[data-cs-slide="' + id + '"]'; }, id = el.getAttribute("data-cs-slide");
    el.setAttribute("data-cs-slide", name);
    el.querySelectorAll("style").forEach(function (s) { s.textContent = s.textContent.split(scope(id)).join(scope(name)); });
    return el;
  }
  /** One slide as its export will draw it, once, after the ones asked for before it. */
  function drawn(slot, id, old) {
    var key = slot + " " + id + (old ? " old" : ""), post = live.posts[slot], spec = old ? post.old : post.spec, brand = live.brands[post.brand];
    if (!kept[key]) {
      kept[key] = last.then(function () {
        var i = spec.slides.findIndex(function (s) { return s.id === id; });
        return CS.core.render.slide(spec, brand, i, { mode: "export", assets: resolver(spec, brand) });
      }).then(function (r) { r.el.remove(); return apart(r.el, key.replace(/ /g, "-")); });
      last = kept[key].catch(function (e) { reportError("slide " + key, e); });
    }
    return kept[key];
  }

  return function (post, slide, alt, old) {
    var own = live.posts[post.slot];
    if (!own) return ready(post, slide, alt, old);
    var size = own.spec.canvas || {}, box = makeFrame(size.w || 1080, size.h || 1440, "wk-pic is-loading"), frame = box.frame;
    if (alt) { frame.setAttribute("role", "img"); frame.setAttribute("aria-label", alt); } else frame.setAttribute("aria-hidden", "true");
    drawn(post.slot, slide.id, old).then(function (el) { box.inner.append(el.cloneNode(true)); frame.classList.remove("is-loading"); },
      function () { frame.classList.replace("is-loading", "is-failed"); });
    return frame;
  };
}

  /* ---- file: view.js ---- */
/* week/view.js · what the creator sees: every cover with «تمام» and «عدّل», one post with its slides and notes, and, after a change, what is new. */

function mountWeek(app, data) {
  var week = data.week, brand = data.brand || {}, store = "cs-week:" + week.week;
  var kept = guard("kept answers", function () { return JSON.parse(local.get(store, "null")); }, null);
  var answers = startAnswers(week, kept), view = { name: "all" }, copied = false, gridTop = 0;
  /** A slide as it is now or, with `old`, as the creator saw it before: its picture, or drawn here when the post has none. */
  var slideOf = function (post, slide, alt, old) { return picture(old ? slide.was : slide.pic, alt); };
  if (data.live) slideOf = liveSlides(data.live, slideOf);
  var head = h("header", { class: "wk-head" }), main = h("main", { class: "wk-main" }), bar = h("footer", { class: "wk-bar" });

  function keep() { local.set(store, JSON.stringify(keptAnswers(week, answers))); copied = false; }
  function postOf(slot) { return week.posts.filter(function (p) { return p.slot === slot; })[0]; }
  function said(slot) { return answerOf(answers[slot]); }
  function text(tag, cls, words) { return h(tag, { class: cls, html: bidi(words) }); }
  function button(label, kind, fn, glyph) {
    return h("button", { type: "button", class: "ui-btn ui-btn--" + kind + " ui-btn--lg", onclick: fn }, glyph ? icon(glyph) : null, h("span", { html: bidi(label) }));
  }
  function picture(id, alt) { return h("img", { class: "wk-pic", src: data.pictures[id], alt: alt || "", draggable: "false" }); }
  function still() { return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); }
  /** The cover as it will be posted: it moves. Its picture stands in wherever it may not play. */
  function moving(slide) {
    var film = h("video", { class: "wk-pic", poster: data.pictures[slide.pic], src: data.pictures[slide.clip], loop: "", playsinline: "", "aria-label": slide.alt || "" });
    film.muted = true;
    film.autoplay = true;
    guard("cover", function () { var going = film.play(); if (going && going.catch) going.catch(function () {}); });
    return film;
  }

  /* ---- answers ---- */
  function approve(slot, on) {
    var a = answers[slot], notes = a.notes;
    a.ok = on;
    if (on && noteKeys(postOf(slot)).some(function (k) { return tidy(notes[k]); })) toast(t("week.unsent"), "info");
    keep();
  }
  function writeNote(slot, key, value) {
    var a = answers[slot];
    if (tidy(value)) { a.notes[key] = value; a.ok = false; } else delete a.notes[key];
    keep();
  }

  /* ---- moving between the pages: the address keeps the post, so the phone's back button returns to the covers ---- */
  function go(next, focus) {
    if (view.name === "all") gridTop = window.scrollY || 0;
    view = next;
    draw();
    try { if (location.hash.slice(1) !== (next.slot || "all") && (next.slot || location.hash)) location.hash = next.slot || "all"; } catch (e) { /* a frame without an address */ }
    window.scrollTo(0, next.name === "all" ? gridTop : 0);
    var to = focus && app.querySelector(focus) || app.querySelector("h1");
    if (to) to.focus({ preventScroll: !focus });
  }
  window.addEventListener("hashchange", function () {
    var slot = location.hash.slice(1);
    if (slot === (view.slot || "all") || !slot && view.name === "all") return;
    if (postOf(slot)) go({ name: "post", slot: slot, i: 0 }); else go({ name: "all" });
  });
  function openPost(slot, i, note) { go({ name: "post", slot: slot, i: i || 0 }, note ? ".wk-note textarea" : ""); }
  function onward() {
    var next = week.posts.filter(function (p) { return changesOf(p) && !said(p.slot); })[0];
    go(view.name === "change" && next ? { name: "change", slot: next.slot } : { name: "all" });
  }
  function postHead(post, side) {
    head.append(
      h("button", { type: "button", class: "wk-back", onclick: function () { go({ name: "all" }); } }, icon("arrow-left", "ui-i-dir"), h("span", null, t("week.back"))),
      h("div", { class: "wk-title" }, h("h1", { tabindex: "-1", html: bidi(t("week.post", { day: post.day })) }), text("p", "wk-side", side)),
      text("p", "wk-line", post.title));
  }

  /* ---- all the covers ---- */
  function choice(post, value, label, glyph, fn) {
    return h("button", { type: "button", class: "wk-choice", dataset: { v: value }, "aria-pressed": String(said(post.slot) === value), onclick: fn }, icon(glyph), h("span", null, label));
  }
  function card(post) {
    var slot = post.slot, box = h("li", { class: "wk-card", dataset: { slot: slot } });
    (function fill() {
      clear(box).append(
        h("button", { type: "button", class: "wk-cover", "aria-label": t("week.open", { day: post.day }) + ": " + post.title, onclick: function () { openPost(slot); } },
          slideOf(post, post.slides[0], "")),
        h("div", { class: "wk-foot" }, h("h2", { class: "wk-day" }, h("span", { html: bidi(post.day) }), changesOf(post) ? h("span", { class: "wk-tag" }, t("week.edited")) : null), post.when ? text("p", "wk-when", post.when) : null, h("div", { class: "wk-acts" },
          choice(post, "ok", t("week.ok"), "check", function () { approve(slot, said(slot) !== "ok"); again("ok"); }),
          choice(post, "edit", t("week.edit"), "pencil", function () { answers[slot].ok = false; keep(); openPost(slot, 0, true); }))));
      function again(v) { fill(); drawBar(); box.querySelector('[data-v="' + v + '"]').focus(); }
    })();
    return box;
  }
  function drawAll() {
    head.append(h("div", { class: "wk-brand" }, brand.logo ? h("img", { src: brand.logo, alt: "" }) : null, h("h1", { tabindex: "-1", html: bidi(brand.name || t("week.title")) })), text("p", "wk-side", week.dates), text("p", "wk-hint", t("week.hint")));
    main.append(h("ul", { class: "wk-grid", dataset: { n: week.posts.length } }, week.posts.map(card)));
  }

  /* ---- one post ---- */
  function noteBox(post, key, label) {
    var id = uid("note"), area = h("textarea", { class: "ui-input", id: id, rows: 2, maxlength: 600, placeholder: t("week.note.hint"), value: answers[post.slot].notes[key] || "" });
    area.addEventListener("input", function () { grow(area); writeNote(post.slot, key, area.value); drawNotes(post); drawBar(); });
    requestAnimationFrame(function () { grow(area); });
    return h("div", { class: "wk-note" }, h("label", { for: id, html: bidi(label) }), area);
  }
  function grow(area) { area.style.height = "auto"; area.style.height = area.scrollHeight + 2 + "px"; }
  function drawNotes(post) {
    var list = main.querySelector(".wk-notes"), notes = answers[post.slot].notes;
    if (!list) return;
    clear(list);
    noteKeys(post).forEach(function (key, i) {
      if (!tidy(notes[key])) return;
      var name = key === "caption" ? t("week.caption") : t("week.slide", { n: i + 1 });
      list.append(h("li", null,
        h("button", { type: "button", class: "wk-jump", onclick: function () { if (key === "caption") main.querySelector(".wk-words textarea").focus(); else show(i); } }, text("b", "", name), text("span", "", tidy(notes[key]))),
        h("button", { type: "button", class: "wk-drop", "aria-label": t("week.note.remove", { what: name }), onclick: function () { writeNote(post.slot, key, ""); go(view); } }, icon("x"))));
    });
  }
  function show(i, now) {
    var strip = main.querySelector(".wk-strip"), to = strip && strip.children[i];
    if (!to) return;
    var a = strip.getBoundingClientRect(), b = to.getBoundingClientRect(), calm = now || still();
    strip.scrollBy({ left: b.left + b.width / 2 - a.left - a.width / 2, behavior: calm ? "auto" : "smooth" });
  }
  function drawPost(post) {
    var total = post.slides.length, count = h("p", { class: "wk-count", "aria-live": "polite" }), box = h("div", { class: "wk-ask" });
    var strip = h("div", { class: "wk-strip", tabindex: "0", role: "group", "aria-label": post.title }, post.slides.map(function (s) { return h("figure", null, s.clip && !still() ? moving(s) : slideOf(post, s, s.alt)); }));
    function step(by) { return function () { show(clamp(view.i + by, 0, total - 1)); }; }
    var before = h("button", { type: "button", class: "wk-step", "aria-label": t("week.prev"), onclick: step(-1) }, icon("chevron-left", "ui-i-dir"));
    var after = h("button", { type: "button", class: "wk-step", "aria-label": t("week.next"), onclick: step(1) }, icon("chevron-right", "ui-i-dir"));
    function at(i) {
      view.i = i;
      count.innerHTML = bidi(t("week.slide-of", { n: i + 1, total: total }));
      before.disabled = i === 0; after.disabled = i === total - 1;
      clear(box).append(noteBox(post, post.slides[i].id, t("week.note.slide", { n: i + 1 })));
    }
    var waiting = false;
    strip.addEventListener("scroll", function () {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(function () {
        waiting = false;
        var a = strip.getBoundingClientRect(), mid = a.left + a.width / 2, best = 0, far = Infinity;
        Array.prototype.forEach.call(strip.children, function (f, i) { var b = f.getBoundingClientRect(), d = Math.abs(b.left + b.width / 2 - mid); if (d < far) { far = d; best = i; } });
        if (best !== view.i) at(best);
      });
    }, { passive: true });
    strip.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      step((e.key === "ArrowLeft") === (uiDir() === "rtl") ? 1 : -1)();
    });
    postHead(post, post.when || "");
    var words = post.caption || {};
    main.append(h("div", { class: "wk-post" },
      h("section", { class: "wk-slides" }, strip, h("div", { class: "wk-steps" }, before, count, after)),
      h("div", { class: "wk-talk" }, box, h("ul", { class: "wk-notes", "aria-label": t("week.notes") }),
        (post.check || []).length ? h("section", { class: "wk-check" }, h("h2", null, t("week.check")), h("ul", null, post.check.map(function (n) { return text("li", "", n); }))) : null,
        h("section", { class: "wk-words" }, h("h2", null, t("week.words")),
          words.before ? text("p", "wk-small", words.before) : null, text("p", "wk-caption", words.text || ""), words.after ? text("p", "wk-small", words.after) : null,
          noteBox(post, "caption", t("week.note.caption"))))));
    var start = view.i;
    at(start);
    drawNotes(post);
    if (start) requestAnimationFrame(function () { show(start, true); });
  }

  /* ---- after a change ---- */
  function bubble(words) { return words ? text("p", "wk-asked", words) : text("p", "wk-with", t("week.with")); }
  function drawChange(post) {
    var what = changesOf(post), total = post.slides.length, changed = what.slides.map(function (c) { return c.slide.id; });
    var many = what.slides.length + what.gone.length;
    postHead(post, many > 1 ? t("week.changed", { n: many }) : what.slides.length ? t("week.slide-of", { n: what.slides[0].n, total: total }) : "");
    var same = post.slides.filter(function (s) { return changed.indexOf(s.id) < 0; });
    main.append(h("div", { class: "wk-new" },
      what.slides.map(function (c) {
        return h("section", { class: "wk-pair" },
          h("div", { class: "wk-was" }, bubble(c.slide.note), c.slide.was ? [h("h2", null, t("week.was")), slideOf(post, c.slide, "", true)] : null),
          h("div", { class: "wk-now" }, h("h2", { html: bidi(t(c.slide.fresh ? "week.new" : "week.now") + (many > 1 ? " · " + t("week.slide", { n: c.n }) : "")) }), slideOf(post, c.slide, c.slide.alt)));
      }),
      what.gone.map(function (s) {
        return h("section", { class: "wk-pair" }, s.was ? h("div", { class: "wk-was" }, slideOf(post, s, "", true)) : null,
          h("div", { class: "wk-gone" }, bubble(s.note), h("h2", { html: bidi(t("week.gone", { n: s.n })) })));
      }),
      what.caption ? h("section", { class: "wk-retold" }, bubble(post.caption.note), h("h2", null, t("week.caption.now")),
        h("p", { class: "wk-caption" }, newWords(post.caption.was, post.caption.text).map(function (p) { return h(p[1] ? "mark" : "span", { html: bidi(p[0]) }); }))) : null,
      many && same.length ? h("section", { class: "wk-same" }, h("h2", null, icon("check"), h("span", null, t("week.rest"))), h("ul", null, same.map(function (s) {
        var i = post.slides.indexOf(s);
        return h("li", null, h("button", { type: "button", "aria-label": t("week.slide", { n: i + 1 }), onclick: function () { openPost(post.slot, i); } }, slideOf(post, s, "")));
      }))) : null));
  }

  /* ---- the bar at the bottom: one thing to do next ---- */
  async function send() {
    var words = replyText(week, answers);
    heard(week, answers);
    keep();
    if (await copyText(words)) { copied = true; drawBar(); } else await showManualCopy(t("week.answer"), words);
  }
  function drawBar() {
    clear(bar);
    if (view.name === "all") {
      var count = tally(week, answers), what = summary(count);
      if (copied) bar.append(h("p", { class: "wk-said", role: "status" }, icon("circle-check"), h("span", null, t("week.copied"))), button(t("week.copy-again"), "secondary", send, "copy"));
      else {
        if (what && count.open.length) bar.append(text("p", "wk-side", t("week.left", { days: count.open.map(function (p) { return p.day; }).join(uiLang() === "en" ? ", " : "، ") })));
        var act = button(what ? t("week.copy", { what: what }) : t("week.start"), "primary", send);
        act.disabled = !what;
        bar.append(act);
      }
      return;
    }
    var slot = view.slot, post = postOf(slot);
    if (view.name === "change") {
      bar.append(button(t("week.fine"), "primary", function () { approve(slot, true); onward(); }),
        button(t("week.again"), "secondary", function () { answers[slot].ok = false; keep(); var c = changesOf(post).slides[0]; openPost(slot, c ? c.n - 1 : 0, true); }));
    } else if (said(slot)) bar.append(button(t("week.keep"), "primary", onward));
    else bar.append(button(t("week.ok"), "primary", function () { approve(slot, true); onward(); }, "check"));
  }

  function draw() {
    app.dataset.view = view.name;
    releaseFrames(main);
    clear(head); clear(main); clear(bar);
    if (view.name === "all") drawAll(); else (view.name === "change" ? drawChange : drawPost)(postOf(view.slot));
    drawBar();
  }

  clear(app).append(head, main, bar);
  app.classList.add("wk");
  setLayer(app);
  var asked = location.hash.slice(1), first = week.posts.filter(function (p) { return changesOf(p) && !said(p.slot); })[0];
  if (postOf(asked)) view = { name: "post", slot: asked, i: 0 };
  else if (first && asked !== "all") view = { name: "change", slot: first.slot };
  draw();
}

  /* ---- file: index.js ---- */
/* week/index.js · the public surface of CS.week, and how its page starts. */

function weekBlock(id) {
  var node = document.getElementById(id);
  return node ? JSON.parse(node.textContent) : null;
}

/** Read the page's own blocks and draw. */
function startWeek(app) {
  var brand = weekBlock("cs-brand") || {}, config = weekBlock("cs-config") || {};
  loadUiStrings();
  setUiDigits(config.digits);
  setUiDialect(config.uiDialect);
  mountWeek(app, { week: weekBlock("cs-week"), pictures: weekBlock("cs-week-pictures") || {}, live: weekBlock("cs-week-live"), brand: brand });
}

CS.week = {
  start: startWeek,
  _pure: { startAnswers: startAnswers, keptAnswers: keptAnswers, heard: heard, answerOf: answerOf, tally: tally, summary: summary, replyText: replyText, changesOf: changesOf, newWords: newWords, loadUiStrings: loadUiStrings, setUiDialect: setUiDialect }
};
})();
