/*! Carousel Studio runtime chunk cs-brandbook.js · cs-3.0.0 · Apache-2.0 */
(function () {
  "use strict";
  var CS = (window.CS = window.CS || {});
  /* ---- file: shared.js ---- */
/* brandbook/shared.js · aliases for the helpers of cs-ui.js.
 *
 * This chunk carries every surface that is not the core editor: the Brand Book, Brand Home and the Studio's secondary screens
 * (Preview, Motion, Copy, Export, About). cs-ui.js has a 200 KiB budget, so those surfaces live here and register themselves in
 * CS.ui._.screens; the shell builds them on first use. All helpers come from CS.ui._ (cs-ui.js loads first). The Brand Book's stylesheet (about 9 KB) is
 * not in this chunk, which is at its size ceiling: it is src/bookcss in cs-export.js, loaded before this chunk, and brandbook/css.js reads it. */

CS.ui = CS.ui || {};
CS.ui._.screens = CS.ui._.screens || {};

var U = CS.ui._;
var h = U.h, icon = U.icon, clear = U.clear, bidi = U.bidi, clone = U.clone, same = U.same, uid = U.uid, isoNow = U.isoNow, pad2 = U.pad2;
var t = U.t, hasStr = U.hasStr, msgOf = U.msgOf, uiLang = U.uiLang, uiDir = U.uiDir;
var guard = U.guard, reportError = U.reportError, raf = U.raf, fmtDate = U.fmtDate, cleanText = U.cleanText, autosize = U.autosize;
var toast = U.toast, problemLink = U.problemLink, dialog = U.dialog, askText = U.askText, openMenu = U.openMenu, copyWithFeedback = U.copyWithFeedback;
var pill = U.pill, segmented = U.segmented, switchBox = U.switchBox, ltr = U.ltr, markSvg = U.markSvg;
var makeFrame = U.makeFrame, releaseFrames = U.releaseFrames, filmDirection = U.filmDirection, guidesLayer = U.guidesLayer, makeStageNav = U.makeStageNav;

  /* ---- file: firstrun.js ---- */
/* brandbook/firstrun.js · the first-run hint: three short steps, shown until the creator dismisses it, remembered on this device. */

var FIRST_RUN_KEY = "cs-hint-done";
var firstRunClosed = false;   // storage can be blocked: the hint still stays closed for the rest of this page

function FirstRunHint(ctx) {
  var store = CS.ui._.local;
  if (firstRunClosed || store.get(FIRST_RUN_KEY, "") === "1") return null;
  var steps = ["hint.1", "hint.2", "hint.3"];
  var headId = U.uid("hint");
  var el = h("aside", { class: "ui-firstrun", role: "region", "aria-labelledby": headId, dataset: { csHint: "first-run" } });
  function close() {
    var hadFocus = !!(el.contains && document.activeElement && el.contains(document.activeElement));
    firstRunClosed = true;
    store.set(FIRST_RUN_KEY, "1");
    el.className += " is-out";
    setTimeout(function () { if (el.remove) el.remove(); }, 180);
    if (hadFocus) {   // the button that had focus is going away: hand focus to the page heading
      var heading = document.querySelector(".ui-screen:not([hidden]) h1");
      if (heading) { heading.setAttribute("tabindex", "-1"); heading.focus({ preventScroll: true }); }
    }
  }
  el.appendChild(h("div", { class: "ui-firstrun-head" },
    h("h2", { class: "ui-h3", id: headId }, t("hint.title")),
    h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("common.close"), onclick: close }, icon("x"))));
  el.appendChild(h("ol", { class: "ui-firstrun-steps" }, steps.map(function (s, i) {
    return h("li", {}, h("span", { class: "ui-firstrun-n", "aria-hidden": "true", dir: "ltr" }, U.uiNumber(i + 1)), h("span", { html: bidi(t(s)) }));
  })));
  el.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { csAction: "dismiss-hint" }, onclick: close }, t("hint.done")));
  return el;
}

  /* ---- file: looks.js ---- */
/* brandbook/looks.js · the Style tab's looks: the shipped looks, the creator's personal look, the occasion switch.
 *
 * lookEntries() is the pure model (order, one-liner, what a look needs, which one is current); LooksSection() draws it as cards.
 * The phone's quick row reads the same entries, so both places always agree. No family or preset code reaches the creator. */

var LOOK_ORDER = ["creator", "notebook", "poster", "swiss", "interface", "heritage", "presence"];

function presetBase(id) { return String(id || "").split("@")[0]; }

/**
 * The personal look saved in the brand: { id: "personal", kind: "personal", name, presetId, overrides } or null.
 * Shape (the personal-style task): brand.ext.savedLook = { name, presetId, overrides }, a shipped look plus the style overrides it allows.
 * The older savedLook (palette, fonts and a note only) is a reference kept from an earlier skill, never a look.
 */
function personalLookOf(brand, hasPreset) {
  var look = brand && brand.ext && brand.ext.savedLook;
  if (!look || typeof look !== "object") return null;
  var base = presetBase(look.presetId || look.preset || look.base);
  var name = typeof look.name === "string" ? look.name.trim() : look.name ? msgOf(look.name).trim() : "";
  var all = look.overrides;
  if (!base || !name || !all || typeof all !== "object" || Array.isArray(all)) return null;
  if (hasPreset && !hasPreset(base)) return null;
  var overrides = {};
  Object.keys(all).forEach(function (k) { if (typeof all[k] === "string" && all[k]) overrides[k] = all[k]; });
  return { id: "personal", kind: "personal", name: name, presetId: base, overrides: overrides };
}

/** A look whose cover is a person's portrait asks for one. True when the brand or the post already holds a portrait. */
function presenterReady(spec, brand) {
  var cover = spec && spec.cover && spec.cover.presenter;
  if (cover && cover.assetId) return true;
  var lib = brand && brand.visual && brand.visual.presenter;
  return !!(lib && (lib.avatarAssetId || (lib.poses && Object.keys(lib.poses).length)));
}

function usesPresenter(preset) {
  var cover = preset && preset.variants && preset.variants.cover;
  return !!(cover && cover.indexOf("presenter") >= 0);
}

/** The one-line "best for" of a look: the string written for it, else the first sentence of its own description. */
function lookBest(preset) {
  var key = preset.id === "identity" ? "style.identity.description" : "look.best." + preset.id;
  if (hasStr(key)) return t(key);
  var text = msgOf(preset.description).trim();
  var cut = text.search(/[.。]/);
  return cut > 0 ? text.slice(0, cut + 1) : text;
}

function sameOverrides(have, want) {
  return Object.keys(want).every(function (k) { return have && have[k] === want[k]; });
}

/** A post in the creator's saved identity: its pages, sizes and fonts belong to that look alone, so the page offers no other one. */
function isIdentity(spec) { return presetBase(spec.style && spec.style.presetId) === "identity"; }

/** Every look for the Style tab, in display order: the personal look first, then the shipped looks. */
function lookEntries(input) {
  var spec = input.spec, brand = input.brand || null;
  var base = presetBase(spec.style && spec.style.presetId);
  var have = {};
  if (isIdentity(spec)) { brand = null; input = Object.assign({}, input, { presets: input.presets.filter(function (p) { return p.id === base; }) }); }
  input.presets.forEach(function (p) { have[p.id] = true; });
  var personal = personalLookOf(brand, function (id) { return !!have[id]; });
  var ready = presenterReady(spec, brand);
  var shown = input.presets.map(function (p, i) { return { p: p, i: i }; }).sort(function (a, b) {
    var x = LOOK_ORDER.indexOf(a.p.id), y = LOOK_ORDER.indexOf(b.p.id);
    return (x < 0 ? 99 : x) - (y < 0 ? 99 : y) || a.i - b.i;
  });
  var personalOn = !!personal && personal.presetId === base && sameOverrides(spec.style && spec.style.overrides, personal.overrides);
  var out = [];
  if (personal) {
    var host = input.presets.filter(function (p) { return p.id === personal.presetId; })[0];
    out.push(Object.assign({}, personal, { best: t("look.personal.sub"), needs: null, needsText: "", current: personalOn, version: host.version }));
  }
  shown.forEach(function (x) {
    var p = x.p, needs = usesPresenter(p) && !ready ? "photo" : null;
    out.push({ id: p.id, kind: "preset", name: msgOf(p.name), best: lookBest(p), presetId: p.id, version: p.version, needs: needs, needsText: needs ? t("look.needs." + needs) : "", current: !personalOn && p.id === base });
  });
  return out;
}

/** The post's own cover as it looks in `entry`: the shipped look plain, the personal look with its values; occasion and label carry over. */
function lookPreviewSpec(spec, entry, brand) {
  var style = { presetId: entry.presetId + "@" + (entry.version || "1.0") };
  if (spec.style.occasionId) style.occasionId = spec.style.occasionId;
  if (spec.style.metaLabel) style.metaLabel = spec.style.metaLabel;
  if (entry.kind === "personal" && Object.keys(entry.overrides).length) style.overrides = entry.overrides;
  if (entry.presetId === "identity") style.identity = spec.style.identity;
  return specWithLook(spec, style, brand);
}

function specWithLook(spec, style, brand) {
  var next = Object.assign({}, spec, { style: style }), motion = next.cover?.motion;
  var preset = presetBase(style.presetId), rules = CS.motion?.presenter;
  if (motion?.recipe && rules?.excluded(motion.recipe, preset) &&
      guard("look.presenter", function () { return CS.core.compose.presenterCover(next, brand); }, false)) {     // a page may carry the fonts of its own look only
    var recipe = rules.defaultRecipe(preset);
    next.cover = Object.assign({}, next.cover, { motion: Object.assign({}, motion, { recipe: recipe, feel: CS.motion.recipes[recipe].feel }) });
  }
  return next;
}

/** The style after choosing `entry`. The personal look's own values leave with it; the creator's other overrides stay. */
function styleForLook(style, entry, personal, version) {
  var next = Object.assign({}, style, { presetId: entry.presetId + "@" + version });
  var ov = Object.assign({}, style.overrides || {});
  if (personal) Object.keys(personal.overrides).forEach(function (k) { if (ov[k] === personal.overrides[k]) delete ov[k]; });
  if (entry.kind === "personal") Object.assign(ov, entry.overrides);
  if (Object.keys(ov).length) next.overrides = ov; else delete next.overrides;
  return next;
}

function applyLook(ctx, entry) {
  if (entry.current) return false;
  var personal = lookEntries({ presets: ctx.presets(), spec: ctx.spec, brand: ctx.brand }).filter(function (e) { return e.kind === "personal"; })[0] || null;
  var changed = ctx.commit(function (spec) {
    return specWithLook(spec, styleForLook(spec.style, entry, personal, entry.version || "1.0"), ctx.brand);
  }, { path: "/style" });
  if (changed) toast(t("style.preset.applied", { name: entry.name }), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  return changed;
}

/** The creator's own cover in one look, as a frame that fills itself once it is on screen. */
function lookFrame(ctx, entry, cls) {
  var variant = lookPreviewSpec(ctx.spec, entry, ctx.brand);
  return thumbFrame(ctx, thumbKey("look:" + entry.id, variant, entry.overrides || null), variant, cls);
}

function lookCard(ctx, entry) {
  var f = lookFrame(ctx, entry, "ui-preset-frame");
  var ids = U.uid("look");
  var kids = [f.frame, h("span", { class: "ui-look-body" },
    h("span", { class: "ui-preset-name" }, h("span", {}, entry.name), entry.current ? icon("check") : null),
    h("span", { class: "ui-look-best", id: ids + "-b" }, entry.best),
    entry.needs ? h("span", { class: "ui-look-needs", id: ids + "-n" }, icon("info"), h("span", {}, entry.needsText)) : null)];
  return h("button", {
    type: "button", class: "ui-preset ui-look" + (entry.kind === "personal" ? " ui-look--personal" : ""), dataset: { preset: entry.id, look: entry.kind },
    "aria-pressed": String(entry.current), "aria-describedby": ids + "-b" + (entry.needs ? " " + ids + "-n" : ""),
    onclick: function () { applyLook(ctx, entry); }
  }, kids);
}

/** One switch for each occasion pack the page carries (the occasion pack of the season). Only one can be on at a time. */
function occasionSwitches(ctx) {
  var packs = guard("occasions", function () { return CS.core.registry.listOccasions(); }, []);
  if (!packs.length) return null;
  var current = ctx.spec.style.occasionId || "";
  var base = presetBase(ctx.spec.style.presetId);
  var box = h("div", { class: "ui-toggles ui-occasions", role: "group", "aria-label": t("style.occasion") });
  packs.forEach(function (pack) {
    var allowed = !(pack.presetsAllowed && pack.presetsAllowed.length) || pack.presetsAllowed.indexOf(base) >= 0;
    var sw = switchBox(msgOf(pack.names), current === pack.id, function (on) { ctx.applyOccasion(on ? pack.id : ""); }, t("style.occasion.hint"));
    sw.dataset.csOccasion = pack.id;
    if (!allowed) sw.querySelector("input").disabled = true;
    box.appendChild(sw);
  });
  return box;
}

/** The Style tab's first section: the looks, then the occasion switch. */
function LooksSection(ctx) {
  var entries = lookEntries({ presets: ctx.presets(), spec: ctx.spec, brand: ctx.brand });
  var grid = h("div", { class: "ui-presets ui-looks" + (entries.length === 3 ? " ui-looks--3" : "") });
  entries.forEach(function (e) { grid.appendChild(lookCard(ctx, e)); });
  var body = [grid];
  var own = isIdentity(ctx.spec), occ = own ? null : occasionSwitches(ctx);
  if (own) body.push(h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t("look.identity.note")) })));
  if (occ) body.push(occ);
  return U.sec(t("style.presets"), null, body, "ui-preset-gallery");
}

  /* ---- file: covers.js ---- */
/* brandbook/covers.js · three covers to choose from: the chosen hook and the two alternates the hook step wrote into the spec.
 *
 * Choosing one is a change of spec.hook through ctx.commit with path "/hook". The hook workflow's wrapper (src/brandbook/hooks.js) completes it:
 * it carries the alternate's fitted fields onto the cover slide and keeps the old cover, with where it came from, as an alternate.
 * swapHookSpec() lives there, is the only place that knows how a cover is swapped, and coverPreviewSpec() calls it to draw what a choice will give. */

/** The chosen cover first, then the alternates, each with where it came from. */
function coverCandidates(spec) {
  var hook = spec && spec.hook;
  if (!hook || !hook.id) return [];
  var out = [Object.assign({ role: "chosen" }, hookInfo(hook))];
  (hook.alternates || []).forEach(function (a) { out.push(Object.assign({ role: "alternate" }, hookInfo(a))); });
  return out;
}

function hookInfo(h0) {
  return { id: h0.id, cover: String(h0.cover || h0.text || ""), source: h0.source || "", pack: h0.pack || "" };
}

/** Keep the cards where they were while the same three covers are on show; a new set starts with the chosen one first. */
function coverOrder(candidates, previous) {
  var ids = candidates.map(function (c) { return c.id; });
  if (previous && previous.length === ids.length && ids.every(function (id) { return previous.indexOf(id) >= 0; })) return previous.slice();
  var chosen = candidates.filter(function (c) { return c.role === "chosen"; }).map(function (c) { return c.id; });
  return chosen.concat(ids.filter(function (id) { return chosen.indexOf(id) < 0; }));
}

function swapOpts(ctx) { return { heroMax: ctx.plugin && ctx.plugin.cover && ctx.plugin.cover.heroMaxWords, words: ctx.words }; }

/** The spec as it will be after choosing alternate `id`: the hook workflow's own swap (src/brandbook/hooks.js), read-only. */
function coverPreviewSpec(spec, id, opts) { return swapHookSpec(spec, id, opts); }

/** Choose a cover: one change of the hook, undoable from the toast. True when something changed. */
function chooseCover(ctx, id) {
  var cur = ctx.spec.hook;
  if (!cur || cur.id === id || !(cur.alternates || []).some(function (a) { return a.id === id; })) return false;
  var first = ctx.slides()[0] || {};
  // The edit only names the cover; the hook workflow's wrapper on ctx.commit (path "/hook") does the swap.
  var changed = ctx.commit(function (spec) {
    return Object.assign({}, spec, { hook: Object.assign({}, spec.hook, { id: id }) });
  }, { path: "/hook", slides: [first.id] });
  if (!changed) return false;
  ctx.runTextQa();
  U.toast(t("script.hook.swapped"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  return true;
}

function sourceLine(c) {
  return c.source && hasStr("covers.src." + c.source) ? t("covers.src." + c.source) : "";
}

/** A frame that shows `variantSpec`'s cover. The render waits until the frame is on screen and is reused while the cover's own inputs are unchanged. */
function thumbFrame(ctx, key, variantSpec, cls) {
  var cache = ctx.thumbCache || (ctx.thumbCache = new Map());
  var c = ctx.canvas(), f = makeFrame(c.w, c.h, cls + " is-loading");
  function show(node) {
    if (!f.frame.isConnected) return;
    f.inner.appendChild(node.cloneNode(true));
    f.frame.classList.remove("is-loading");
  }
  function paint() {
    ctx.renderVariant(key, variantSpec, 0).then(function (node) {
      cache.set(key, node.cloneNode(true));
      if (cache.size > 64) cache.delete(cache.keys().next().value);
      show(node);
    }, function (e) { reportError("thumbnail", e); f.frame.classList.remove("is-loading"); f.frame.classList.add("is-failed"); });
  }
  if (cache.has(key)) { f.inner.appendChild(cache.get(key).cloneNode(true)); f.frame.classList.remove("is-loading"); }
  else if (typeof IntersectionObserver === "undefined") paint();
  else {
    var io = new IntersectionObserver(function (entries) {
      if (entries.some(function (e) { return e.isIntersecting; })) { io.disconnect(); paint(); }
    }, { rootMargin: "120px" });
    requestAnimationFrame(function () { io.observe(f.frame); });
  }
  return f;
}

/** What a cover thumbnail depends on: the cover slide, the style, the locale and the canvas (never the other slides or the revision). */
function thumbKey(prefix, spec, extra) {
  return prefix + "|" + JSON.stringify([spec.slides[0] || {}, spec.style, spec.locale, spec.canvas || null, extra || null]);
}

function coverFrame(ctx, c, cls) {
  var variant = c.role === "chosen" || c.pressed ? ctx.spec : coverPreviewSpec(ctx.spec, c.id, swapOpts(ctx));
  return thumbFrame(ctx, thumbKey("cover:" + c.id, variant), variant, cls);
}

/** Three real rendered covers side by side. Used on the Text screen and in the Slide tab of the cover. */
function CoverChooser(ctx) {
  var list = coverCandidates(ctx.spec);
  if (list.length < 2) return null;
  var order = coverOrder(list, ctx.coverOrder);
  ctx.coverOrder = order;
  var byId = {};
  list.forEach(function (c) { byId[c.id] = c; });
  var wrap = h("div", { class: "ui-covers", role: "radiogroup", "aria-label": t("covers.title"), dataset: { csCovers: "" } });
  order.forEach(function (id, i) {
    var c = byId[id], chosen = c.role === "chosen";
    var f = coverFrame(ctx, c, "ui-cover-frame");
    var src = sourceLine(c);
    wrap.appendChild(h("button", {
      type: "button", role: "radio", class: "ui-cover" + (chosen ? " is-chosen" : ""), "aria-checked": String(chosen), tabindex: chosen ? "0" : "-1", dataset: { coverId: id },
      "aria-label": t("covers.n", { n: i + 1 }) + " · " + (chosen ? t("covers.chosen") : t("covers.alt")) + " · " + c.cover.replace(/==/g, ""),
      onclick: function () {
        if (!chooseCover(ctx, id)) return;
        // The screens rebuild on the change: put focus back on the same cover's new card.
        var again = Array.prototype.filter.call(ctx.root.querySelectorAll('[data-cover-id="' + id + '"]'), function (n) { return n.offsetParent; })[0];
        if (again) again.focus({ preventScroll: true });
      }
    }, f.frame, h("span", { class: "ui-cover-meta" },
      h("span", { class: "ui-cover-state" }, chosen ? icon("check") : null, t(chosen ? "covers.chosen" : "covers.alt")),
      src ? h("span", { class: "ui-cover-src" }, src) : null)));
  });
  /* roving focus: the arrows move between the covers (in reading order), Space or Enter chooses */
  wrap.addEventListener("keydown", function (e) {
    var keys = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 1, ArrowUp: -1 };
    if (!keys[e.key]) return;
    var cards = Array.prototype.slice.call(wrap.querySelectorAll(".ui-cover"));
    var at = cards.indexOf(document.activeElement);
    if (at < 0) return;
    e.preventDefault();
    var step = keys[e.key] * (e.key.indexOf("Left") >= 0 || e.key.indexOf("Right") >= 0 ? (uiDir() === "rtl" ? -1 : 1) : 1);
    var to = cards[(at + step + cards.length) % cards.length];
    cards.forEach(function (n) { n.tabIndex = n === to ? 0 : -1; });
    to.focus();
  });
  return wrap;
}

  /* ---- file: facts.js ---- */
/* brandbook/facts.js · «فحص الحقايق»: every sentence of the post that could be wrong, where it is, and where it stands, in the creator's words.
 *
 * The model (factsModel) is a pure read of spec.claims and the findings of the figure gate; the panel on the Check screen draws it.
 * The creator's tap is the creator's own decision and is written by CS.core.approval.attest, the twin of `spec_edit.py claim attest --creator`;
 * nothing here writes a decision of the team. No id, kind, status or reason code is ever drawn: each has a sentence in the string files. */

var FACT_REASONS = { name: 1, count: 1, step: 1, "date-line": 1 };
var FACT_STATE_ICON = { official: "shield-check", other: "link", own: "badge-check", open: "circle" };

/** The words of a field as a reader sees them: highlight markers gone, whitespace collapsed. */
function factsPlain(text) {
  return String(text == null ? "" : text).replace(/==/g, "").split(/\s+/).filter(Boolean).join(" ");
}

/** The plain words of every place a claim can sit: {slideId: text, caption: text}. */
function factsTexts(spec) {
  var out = { caption: "" };
  function join(parts) { return parts.filter(function (x) { return typeof x === "string" && x; }).map(factsPlain).join(" \n "); }
  (spec.slides || []).forEach(function (s) {
    if (!s || typeof s !== "object") return;
    var parts = [s.kicker, s.headline, s.title, s.sub, s.body, s.attribution, s.cta && s.cta.text].concat(s.bullets || [], (s.sides || []).map(function (x) { return x && x.text; }),
      (s.items || []).reduce(function (a, i) { return a.concat([i && i.title, i && i.text]); }, []), ((s.demo && s.demo.lines) || []).map(function (l) { return l && l.text; }));
    if (s.number && s.number.value != null && s.number.value !== "") parts.push(s.number.value + (s.number.unit ? " " + s.number.unit : ""));
    out[s.id] = join(parts);
  });
  var pack = spec.captionPack;
  if (pack && typeof pack === "object") out.caption = join([pack.firstLine, pack.keywordLine, pack.body, pack.cta]);
  return out;
}

/** The place of a claim: {slide: id | null, caption: bool, n: slide number | 0}, or null when the place no longer exists. */
function factPlace(spec, where) {
  var m = /^(s\d+)\./.exec(String(where || ""));
  if (m) {
    var at = (spec.slides || []).findIndex(function (s) { return s && s.id === m[1]; });
    return at < 0 ? null : { slide: m[1], caption: false, n: at + 1 };
  }
  return /^caption\./.test(String(where || "")) ? { slide: null, caption: true, n: 0 } : null;
}

function factSafeUrl(url) { return /^https?:\/\/[^\s]+$/i.test(String(url || "")) ? String(url) : ""; }

/**
 * What the panel shows. figures: the open findings of the figure gate, [{slide, text, finding}] (figures no claim covers).
 * rows: every claim whose words are still on the post, in reading order; state is official | other | own | open.
 * quiet: the claims the team set aside as not claims. A decision made for an older post (reason "legacy") was never a decision and is not listed.
 */
function factsModel(spec, figures) {
  var texts = factsTexts(spec), rows = [], quiet = [];
  (spec.claims || []).forEach(function (c, index) {
    if (!c || typeof c !== "object" || !c.id) return;
    var place = factPlace(spec, c.where);
    var plain = factsPlain(c.text);
    if (!place || !plain || (place.caption ? texts.caption : texts[place.slide] || "").indexOf(plain) < 0) return;
    if (c.review === "dismissed") {
      if (c.decidedBy === "team" && c.reason !== "legacy") quiet.push({ id: c.id, text: plain, place: place, reason: FACT_REASONS[c.reason] ? c.reason : "other", order: index });
      return;
    }
    var src = c.source && typeof c.source === "object" ? c.source : {};
    var state = c.status === "official" ? "official" : c.status === "third-party" ? "other" : c.status === "creator-word" ? "own" : "open";
    rows.push({ id: c.id, key: c.id, text: plain, place: place, state: state, title: src.title ? String(src.title) : "", date: src.pageDate ? String(src.pageDate) : "",
      url: factSafeUrl(src.url), caveat: c.caveat ? String(c.caveat) : "", order: index });
  });
  var byPlace = function (a, b) { return (a.place.caption ? 1e4 : a.place.n) - (b.place.caption ? 1e4 : b.place.n) || a.order - b.order; };
  rows.sort(byPlace);
  quiet.sort(byPlace);
  var open = (figures || []).map(function (f, i) {
    var at = (spec.slides || []).findIndex(function (s) { return s && s.id === f.slide; });
    return { key: "figure:" + (f.slide || "") + ":" + i, figure: true, finding: f.finding, text: factsPlain(f.text), place: { slide: f.slide || null, caption: false, n: at + 1 }, state: "open", title: "", date: "", url: "", caveat: "" };
  });
  var all = rows.concat(open);
  return { rows: rows, figures: open, quiet: quiet, open: all.filter(function (r) { return r.state === "open"; }).length, done: all.filter(function (r) { return r.state !== "open"; }).length };
}

/** The sentence a figure finding quotes, the way «الرقم ده من عندي» records it. */
function figureText(ctx, finding) {
  var quoted = /«([^»]+)»|“([^”]+)”/.exec(msgOf(finding.msg) || "");
  return quoted ? quoted[1] || quoted[2] : ctx.findingText ? ctx.findingText(finding) : "";
}

function openFactTarget(ctx, place) {
  if (place.caption) { ctx.go("copy"); return; }
  if (place.slide && ctx.slide(place.slide)) { ctx.select(place.slide); ctx.go("design"); }
}

/** One creator's tap on «ده كلامي»: his own decision, written once for the Studio and the command line. Only a claim that is still open can be answered. */
function attestAsCreator(ctx, id) {
  var row = (ctx.spec.claims || []).filter(function (c) { return c && c.id === id; })[0];
  if (!row || row.status !== "not-checked" || row.review === "dismissed") return false;
  var words = "[Studio] " + t("facts.act.mine");
  var done = ctx.commit(function (spec) { return CS.core.approval.attest(spec, id, words, isoNow()); }, { layout: false, slides: [], path: "/claims" });
  if (!done) return false;
  ctx.runTextQa();
  U.toast(t("facts.done"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); ctx.runTextQa(); } } });
  return true;
}

function factShort(text) {
  var words = String(text).split(" "), out = "";
  for (var i = 0; i < words.length && out.length + words[i].length < 54; i++) out += (out ? " " : "") + words[i];
  return out + (out.length < text.length ? "…" : "");
}

/** The panel: what needs him first, as cards with their actions; what is settled after it, one compact line each in a closed group.
 *  It draws itself again on paint(); it keeps what he opened and the control that had focus. */
function FactsPanel(ctx) {
  var headId = uid("facts");
  var el = h("section", { class: "ui-fchk", dataset: { csFacts: "" }, "aria-labelledby": headId });
  var quietOpen = false, settledOpen = false;

  function key(node, k, act) { node.dataset.factKey = k; if (act) node.dataset.factAct = act; return node; }

  function sourceLine(r) {
    var parts = [];
    if (r.title) parts.push(h("span", { class: "ui-fact-src-title", dir: "auto" }, r.title));
    if (r.date) parts.push(h("span", { class: "ui-fact-src-date", dir: "ltr" }, r.date));
    if (!parts.length && !r.url) return null;
    var line = h("p", { class: "ui-fact-src" }, parts.reduce(function (a, p, i) { return i ? a.concat([h("span", { class: "ui-fact-dot", "aria-hidden": "true" }, "·"), p]) : [p]; }, []));
    if (r.url) line.appendChild(key(h("a", { class: "ui-fact-link", href: r.url, target: "_blank", rel: "noopener noreferrer" }, icon("external-link"), t("facts.act.open-source")), r.key, "link"));
    return line;
  }

  function placeButton(r) {
    var label = r.place.caption ? t("facts.where.caption") : t("slide.n", { n: r.place.n });
    var b = key(h("button", { type: "button", class: "ui-fact-where", "aria-label": label + " · " + t("facts.act.go") }, label, icon("arrow-right", "ui-i-dir")), r.key, "where");
    b.addEventListener("click", function () { openFactTarget(ctx, r.place); });
    return b;
  }

  function stateLine(r) { return h("span", { class: "ui-fact-state" }, icon(FACT_STATE_ICON[r.state]), t("facts.state." + r.state)); }
  function caveatLine(r) {
    return r.caveat ? h("p", { class: "ui-fact-caveat" }, icon("info"), h("span", {}, h("strong", {}, t("facts.caveat") + ": "), h("span", { dir: "auto" }, r.caveat))) : null;
  }
  function rowNode(r, cls, kids) {
    return key(h("li", { class: "ui-fact " + cls, tabindex: "-1", dataset: { fact: r.id || "", factState: r.state } }, kids), r.key);
  }

  /** An open item: the whole sentence, where it is, and what he can do about it. */
  function openCard(r) {
    var mine = key(h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm", dataset: { csAction: r.figure ? "attest-number" : "attest-claim" } }, icon("badge-check"), t(r.figure ? "check.attest" : "facts.act.mine")), r.key, "mine");
    mine.addEventListener("click", function () { if (r.figure) ctx.attestNumber(r.finding); else attestAsCreator(ctx, r.id); });
    var edit = key(h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm" }, icon("pencil"), t("facts.act.edit")), r.key, "edit");
    edit.addEventListener("click", function () { openFactTarget(ctx, r.place); });
    return rowNode(r, "ui-fact--open",
      [h("p", { class: "ui-fact-text", dir: "auto" }, "«" + r.text + "»"),
        h("div", { class: "ui-fact-meta" }, stateLine(r), placeButton(r)),
        r.figure ? h("p", { class: "ui-hint ui-fact-hint" }, t("facts.figure.hint")) : null,
        caveatLine(r), h("div", { class: "ui-fact-actions" }, mine, edit)]);
  }

  /** A settled item: one compact line, its source and caveat kept under it. */
  function settledLine(r) {
    return rowNode(r, "ui-fact--settled ui-fact--" + r.state,
      [h("div", { class: "ui-fact-line" }, h("span", { class: "ui-fact-line-text", dir: "auto" }, "«" + factShort(r.text) + "»"), stateLine(r), placeButton(r)), sourceLine(r), caveatLine(r)]);
  }

  function group(cls, summaryText, n, rows, build, isOpen, onToggle, attr) {
    if (!rows.length) return null;
    var box = h("details", { class: cls, dataset: attr }, h("summary", {}, icon("chevron-down"), h("span", {}, summaryText), h("span", { class: "ui-chip-count" }, U.uiNumber(n))), h("ul", { class: "ui-fact-quiet-list" }, rows.map(build)));
    box.open = isOpen;
    box.addEventListener("toggle", function () { onToggle(box.open); });
    return box;
  }

  function quietBlock(list) {
    return group("ui-fact-quiet", t("facts.quiet"), list.length, list, function (q) {
      return h("li", { class: "ui-fact-q", tabindex: "-1", dataset: { fact: q.id } },
        h("span", { class: "ui-fact-q-text", dir: "auto" }, "«" + q.text + "»"),
        h("span", { class: "ui-hint" }, t("facts.reason." + q.reason) + " · " + (q.place.caption ? t("facts.where.caption") : t("slide.n", { n: q.place.n }))));
    }, quietOpen, function (o) { quietOpen = o; }, { factQuiet: "" });
  }

  function paint() {
    var active = document.activeElement && el.contains(document.activeElement) ? document.activeElement : null;
    var focus = active && active.dataset.factKey ? [active.dataset.factKey, active.dataset.factAct || ""] : null;
    var figures = ctx.results().filter(function (r) { return (r.rule || r.gate) === "SRC1.missing" && !r.overridden; })
      .map(function (r) { return { slide: r.slide || null, text: figureText(ctx, r), finding: r }; });
    var model = factsModel(ctx.spec, figures);
    var all = model.rows.concat(model.figures), open = all.filter(function (r) { return r.state === "open"; }), settled = all.filter(function (r) { return r.state !== "open"; });
    clear(el);
    el.appendChild(h("header", { class: "ui-fchk-head" }, h("h2", { class: "ui-h2", id: headId }, t("facts.title")), h("p", { class: "ui-hint" }, t("facts.lede"))));
    if (!all.length && !model.quiet.length) { el.appendChild(h("p", { class: "ui-fchk-empty" }, icon("shield-check"), t("facts.empty"))); return; }
    if (open.length) {
      el.appendChild(h("div", { class: "ui-fchk-count", role: "status" }, h("span", { class: "ui-pill ui-pill--warn" }, icon("circle"), h("span", {}, t("facts.count.open")), h("b", { class: "ui-fchk-n" }, String(open.length)))));
      el.appendChild(h("ul", { class: "ui-fact-list" }, open.map(openCard)));
    } else if (all.length) {
      el.appendChild(h("p", { class: "ui-fchk-clear", role: "status" }, icon("circle-check"), t("facts.all-clear")));
    }
    var done = group("ui-fact-settled", t("facts.count.done"), settled.length, settled, settledLine, settledOpen, function (o) { settledOpen = o; }, { factSettled: "" });
    if (done) el.appendChild(done);
    var quiet = quietBlock(model.quiet);
    if (quiet) el.appendChild(quiet);
    if (focus) {
      var again = el.querySelector('[data-fact-key="' + focus[0].replace(/"/g, "") + '"][data-fact-act="' + focus[1] + '"]') || el.querySelector('li[data-fact-key="' + focus[0].replace(/"/g, "") + '"]') || el.querySelector(".ui-fact-list .ui-btn");
      if (again) again.focus({ preventScroll: true });
    }
  }
  return { el: el, paint: paint };
}

  /* ---- file: teamadds.js ---- */
/* brandbook/teamadds.js · what the team added to the creator's script, shown inside the script approval.
 *
 * When he presses approve and CS.core.approval.unpresented(spec) is not empty, he is shown the sentences the team added to his words, the
 * caveats that came with sources and the team's decisions on figures, each with its slide: a bottom sheet on a phone, a dialog on a desktop.
 * «شفتهم، اعتمد النص» resolves "go" (the approval then marks them presented in the same commit); «أراجع الأول» resolves "review". */

/** Where a sentence sits, in the creator's terms. */
function placeOfWhere(spec, where) {
  var place = factPlace(spec, where);
  return place || { slide: null, caption: false, n: 0 };
}

function placeLabel(place) {
  return place.caption ? t("facts.where.caption") : place.n ? t("slide.n", { n: place.n }) : "";
}

/** The three lists of the sheet, from what unpresented returned. Pure. */
function teamAddsModel(spec, pending) {
  var added = (pending.added || []).map(function (a) { return { text: a.text, place: placeOfWhere(spec, a.where) }; });
  var caveats = (pending.caveats || []).map(function (c) { return { id: c.id, text: factsPlain(c.text), note: String(c.caveat), place: placeOfWhere(spec, c.where) }; });
  var decided = (pending.decided || []).map(function (c) {
    var how = c.review === "dismissed" ? "set-aside" : c.status === "official" ? "official" : "other";
    return { id: c.id, text: factsPlain(c.text), how: how, reason: FACT_REASONS[c.reason] ? c.reason : "other", place: placeOfWhere(spec, c.where) };
  });
  return { added: added, caveats: caveats, decided: decided, count: added.length + caveats.length + decided.length };
}

function teamAddsBody(model) {
  function section(key, rows, build) {
    if (!rows.length) return null;
    return h("section", { class: "ui-adds-sec", dataset: { addsSection: key } },
      h("h3", { class: "ui-adds-h" }, t("team.adds." + key), h("span", { class: "ui-chip-count" }, String(rows.length))),
      h("ul", { class: "ui-adds-list" }, rows.map(build)));
  }
  function item(place, sentence, extra) {
    return h("li", { class: "ui-add", tabindex: "0" },
      h("p", { class: "ui-add-text", dir: "auto" }, "«" + sentence + "»"),
      extra || null,
      placeLabel(place) ? h("span", { class: "ui-add-where" }, placeLabel(place)) : null);
  }
  var body = h("div", { class: "ui-dialog-scroll ui-adds", tabindex: "0", dataset: { addsScroll: "" } }, h("p", { class: "ui-dialog-text" }, t("team.adds.lede")));
  [
    section("added", model.added, function (r) { return item(r.place, r.text); }),
    section("caveats", model.caveats, function (r) { return item(r.place, r.text, h("p", { class: "ui-fact-caveat" }, icon("info"), h("span", { dir: "auto" }, r.note))); }),
    section("decided", model.decided, function (r) {
      return item(r.place, r.text, h("p", { class: "ui-add-how" }, icon(r.how === "set-aside" ? "minus" : "shield-check"),
        t("team.decided." + r.how, { reason: t("facts.reason." + r.reason) })));
    })
  ].forEach(function (node) { if (node) body.appendChild(node); });
  return body;
}

/** True when a scroll box shows its end: scrolled down to it, or its whole content fits. */
function reachedEnd(box) { return box.scrollTop + box.clientHeight >= box.scrollHeight - 2; }

/** The sheet. It cannot be confirmed before its end is seen: the confirm button waits until the list has been scrolled to its end, or fits, or its
 *  last item has had focus (a keyboard or screen-reader user walks the items). Resolves "go", "review", or null when it was dismissed. */
function presentTeamAdds(ctx, pending) {
  var model = teamAddsModel(ctx.spec, pending), scroll = teamAddsBody(model), cueId = uid("adds-cue");
  var cue = h("p", { class: "ui-adds-cue", id: cueId, role: "status" }, icon("arrow-down"), t("team.adds.cue"));
  var wrap = h("div", { class: "ui-adds-wrap" }, scroll, cue);
  return dialog({
    title: t("team.adds.title", { n: model.count }), body: wrap, className: "ui-dialog--sheet",
    actions: [{ label: t("team.adds.review"), value: "review", kind: "ghost" }, { label: t("team.adds.go"), value: "go", kind: "primary" }],
    ready: function (dlg) {
      var go = dlg.buttons[1], items = scroll.querySelectorAll(".ui-add"), last = items[items.length - 1], seen = false;
      function open() { if (seen) return; seen = true; go.disabled = false; go.removeAttribute("aria-describedby"); cue.hidden = true; }
      function check() { if (!seen && reachedEnd(scroll)) open(); }
      go.disabled = true;
      go.setAttribute("aria-describedby", cueId);
      scroll.addEventListener("scroll", check, { passive: true });
      if (last) last.addEventListener("focus", open);
      setTimeout(check, 60);
      setTimeout(check, 400);
    }
  });
}

/** «أراجع الأول»: take him to the first thing he has not seen: a sentence on its slide, or a caveat or decision on the facts panel. */
function revealTeamAdds(ctx, pending) {
  var model = teamAddsModel(ctx.spec, pending);
  var first = model.added[0];
  if (first) {
    if (first.place.caption) { ctx.go("copy"); return; }
    if (first.place.slide && ctx.slide(first.place.slide)) {
      ctx.select(first.place.slide);
      ctx.go("script");
      raf().then(function () {
        var card = ctx.root.querySelector('[data-cs-screen="script"] [data-sid="' + first.place.slide + '"]');
        if (!card) return;
        card.scrollIntoView({ block: "center" });
        var field = card.querySelector("textarea, [contenteditable=true], input");
        if (field) field.focus({ preventScroll: true });
      });
      return;
    }
  }
  var claim = model.caveats[0] || model.decided[0];
  ctx.go("check");
  raf().then(function () {
    var row = claim && ctx.root.querySelector('[data-cs-screen="check"] [data-fact="' + claim.id + '"]');
    var group = row && row.closest("details");
    if (group) group.open = true;   // a settled or set-aside item lives in a closed group
    if (row) { row.scrollIntoView({ block: "center" }); row.focus({ preventScroll: true }); }
  });
}

  /* ---- file: editor.js ---- */
/* brandbook/editor.js · the phone editor: the tools sheet under the slide (its state, its quick row, the keyboard) and the choices each tool offers.
 *
 * The Design screen builds the panel (tabs and the full tool). On a phone this file turns it into a bottom sheet: a grip, the four tool tabs,
 * the current tool's main choices as one scrolling row, and a button that pulls the full tool up. From 760 px the sheet parts are hidden
 * by the stylesheet and the panel stays a side panel. Nothing here waits for a transition to finish, so reduced motion behaves the same. */

var PHONE_QUERY = "(max-width: 759px)";
var SHEET_FLICK = 0.5;      // px per ms: a flick decides by direction alone
var SHEET_SLIP = 24;        // px: a slower drag shorter than this is a slip of the thumb
var SLOT_ICONS = { none: "minus", icon: "sparkles", photo: "image", cutout: "scissors", plate: "frame", screenshot: "scan-line", ui: "layout-grid" };
var KEYBOARD_MIN = 80;      // px: a smaller gap is the browser's own bar moving, not a keyboard

/** The sheet's next state. open: current state; ev: {type: toggle|open|close|drag, dy, vy} (dy > 0 is down, vy in px per ms). */
function sheetNext(open, ev) {
  switch (ev.type) {
    case "toggle": return !open;
    case "open": return true;
    case "close": return false;
    case "drag":
      if (Math.abs(ev.vy || 0) > SHEET_FLICK) return ev.vy < 0;
      if (Math.abs(ev.dy || 0) < SHEET_SLIP) return open;
      return ev.dy < 0;
    default: return open;
  }
}

/** True for an element a keyboard types into. */
function isEditableEl(el) {
  if (!el) return false;
  var tag = el.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") return !/^(checkbox|radio|button|submit|range|color|file)$/i.test(el.type || "text");
  return !!el.isContentEditable;
}

/** Pixels of the layout viewport covered by the on-screen keyboard, from the visual viewport. */
function keyboardInset(layoutHeight, vv) {
  if (!vv) return 0;
  if ((vv.scale || 1) > 1.02) return 0;   // a pinch shrinks the visual viewport too: that is zoom, not a keyboard
  var gap = Math.round(layoutHeight - vv.height - (vv.offsetTop || 0));
  return gap > KEYBOARD_MIN ? gap : 0;
}

function firstEditable(ctx) { return ctx.root.querySelector('.ui-big [data-edit="text"]'); }

/** The main choices of each tool, as plain descriptors: {key, kind: look|cover|chip|action, label, icon, pressed, disabled, entry, run}. */
function quickChoices(ctx, tool) {
  var s = ctx.slide(), out = [];
  if (tool === "style") {
    var runLook = ctx.applyLook || function (e) { return applyLook(ctx, e); };
    lookEntries({ presets: ctx.presets(), spec: ctx.spec, brand: ctx.brand }).forEach(function (e) {
      out.push({ key: "look:" + e.id, kind: "look", label: e.name, pressed: e.current, entry: e, run: function () { runLook(e); } });
    });
  } else if (tool === "text") {
    out.push({ key: "edit", kind: "action", icon: "pencil", label: t("quick.text.edit"), run: function () {
      var n = firstEditable(ctx);
      if (n) { n.focus(); var r = document.createRange(); r.selectNodeContents(n); r.collapse(false); var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r); }
    } });
    ["western", "arabic-indic"].forEach(function (v) {
      out.push({ key: "digits:" + v, kind: "chip", icon: "hash", label: t("digits." + v), pressed: ctx.spec.locale.digits === v, run: function () { ctx.setDigits(v); } });
    });
    var rules = CS.core && CS.core.registry ? guard("rules", function () { return CS.core.registry.rules(); }, null) : null;
    var dialects = rules && rules.locale && rules.locale.dialects ? Object.keys(rules.locale.dialects) : [];
    dialects.forEach(function (d) {
      out.push({ key: "dialect:" + d, kind: "chip", icon: "languages", label: U.dialectLabel(d), pressed: ctx.spec.locale.dialect === d, run: function () { ctx.setDialect(d); } });
    });
  } else if (tool === "visual" && s) {
    var media = s.media || { slot: "none" };
    var person = CS.visual && CS.visual.person, pm = person && person.applies(ctx.spec, ctx.brand) && CS.vui && CS.vui.person ? CS.vui.person.modelFor(ctx, s) : null;
    if (pm && pm.ok && pm.library) {   /* Presence: the creator's own pose first. A tile that is off still answers a tap, with its reason. */
      var why = function (code) { return code ? t("person.why." + code) : ""; }, go = function (kind, value) { CS.vui.person.change(ctx, s, kind, value); };
      (pm.reason && !pm.shown ? [] : pm.poses.filter(function (p) { return p.state !== "missing"; })).forEach(function (p) {   /* no room for the person here: only the add tile, and it says why when tapped */
        var off = p.state === "blocked" || pm.checking;
        out.push({ key: "pose:" + p.key, kind: "pose", label: t("person.pose." + p.key), pressed: p.state === "current", off: off, reason: why(p.reason), assetId: p.assetId,
          run: function () { if (off) U.toast(t("person.pose." + p.key) + ": " + why(p.reason), "info"); else if (p.state !== "current") go("pose", p.key); } });
      });
      if (pm.shown) {
        pm.sides.forEach(function (o) {
          var off = o.state === "blocked";
          out.push({ key: "side:" + o.side, kind: "chip", icon: o.side === "left" ? "arrow-left" : "arrow-right", label: t("person.side." + o.side), pressed: o.state === "current", off: off, reason: why(o.reason),
            run: function () { if (off) U.toast(why(o.reason), "info"); else if (o.state !== "current") go("side", o.side); } });
        });
        out.push({ key: "person:remove", kind: "action", icon: "x", label: t("person.remove.short"), off: !pm.canRemove.ok, reason: why(pm.canRemove.reason),
          run: function () { if (pm.canRemove.ok) go("remove"); else U.toast(why(pm.canRemove.reason), "info"); } });
      } else out.push({ key: "person:add", kind: "action", icon: "plus", label: t("person.add.short"), off: !pm.canAdd.ok, reason: why(pm.canAdd.reason),
        run: function () { if (pm.canAdd.ok) go("add"); else U.toast(why(pm.canAdd.reason) || t("person.checking"), "info"); } });
      if (pm.choice) out.push({ key: "person:reset", kind: "action", icon: "rotate-ccw", label: t("person.auto.short"), run: function () { go("reset"); } });
    }
    U.MEDIA_SLOTS.forEach(function (v) {
      out.push({ key: "slot:" + v, kind: "chip", icon: SLOT_ICONS[v] || "image", label: t("media.slot." + v), pressed: media.slot === v, run: function () { ctx.setSlide(s.id, { media: Object.assign({}, s.media, { slot: v }) }); } });
    });
    out.push({ key: "upload", kind: "action", icon: "upload", label: t("visual.upload"), run: function () {
      var input = h("input", { type: "file", accept: "image/*,video/mp4,video/webm", hidden: true });
      input.addEventListener("change", function () {
        var f = input.files && input.files[0];
        if (f) ctx.attachFile(s.id, f, media.slot && media.slot !== "none" ? media.slot : "photo");
        input.remove();
      });
      ctx.root.appendChild(input);
      input.click();
    } });
  } else if (tool === "slide" && s) {
    if (ctx.index() === 0) {
      coverCandidates(ctx.spec).forEach(function (c) {
        out.push({ key: "cover:" + c.id, kind: "cover", id: c.id, label: t("covers.n", { n: out.length + 1 }), pressed: c.role === "chosen", cand: c, run: function () { chooseCover(ctx, c.id); } });
      });
    }
    var preset = ctx.preset(), variants = (!s.free && preset && preset.variants && preset.variants[s.type]) || [];
    if (variants.length > 1) variants.forEach(function (v) {
      out.push({ key: "variant:" + v, kind: "chip", icon: "layout-grid", label: t("variant." + v), pressed: (s.variant || variants[0]) === v, run: function () { ctx.setSlide(s.id, { variant: v === variants[0] ? undefined : v }, { origin: "variant" }); } });
    });
    var i = ctx.index(), n = ctx.slides().length;
    out.push({ key: "move:-1", kind: "action", icon: "arrow-up", label: t("slide.move-earlier"), disabled: i <= 0, run: function () { ctx.moveSlide(s.id, -1); } });
    out.push({ key: "move:1", kind: "action", icon: "arrow-down", label: t("slide.move-later"), disabled: i >= n - 1, run: function () { ctx.moveSlide(s.id, 1); } });
    out.push({ key: "duplicate", kind: "action", icon: "copy-plus", label: t("slide.duplicate"), run: function () { var id = ctx.duplicateSlide(s.id); if (id) ctx.select(id); } });
  }
  return out;
}

/** One item of the quick row. */
function quickItem(ctx, c) {
  var common = { type: "button", dataset: { quick: c.key }, onclick: c.run };
  if (c.kind === "look") {
    return h("button", Object.assign({}, common, { class: "ui-quick-item ui-quick-look", "aria-pressed": String(c.pressed), dataset: { quick: c.key, quickLook: c.entry.id } }),
      lookFrame(ctx, c.entry, "ui-quick-frame").frame, h("span", { class: "ui-quick-name" }, c.label));
  }
  if (c.kind === "cover") {
    return h("button", Object.assign({}, common, { class: "ui-quick-item ui-quick-cover", "aria-pressed": String(c.pressed), "aria-label": c.label + " · " + (c.pressed ? t("covers.chosen") : t("covers.alt")), dataset: { quick: c.key, coverId: c.id } }),
      coverFrame(ctx, c, "ui-quick-frame").frame, h("span", { class: "ui-quick-name" }, t(c.pressed ? "covers.chosen" : "covers.alt")));
  }
  if (c.kind === "pose") {
    var asset = c.assetId ? ctx.assets(c.assetId) : null;
    return h("button", Object.assign({}, common, { class: "ui-quick-item ui-quick-pose" + (c.off ? " is-off" : ""), "aria-pressed": String(c.pressed), "aria-disabled": c.off ? "true" : null,
      "aria-label": c.label + (c.reason ? ". " + c.reason : ""), dataset: { quick: c.key, pose: c.key.slice(5) } }),
      h("span", { class: "ui-quick-photo", "aria-hidden": "true" }, asset && asset.url ? h("img", { src: asset.url, alt: "", draggable: "false" }) : icon("image")), h("span", { class: "ui-quick-name" }, c.label));
  }
  var attrs = Object.assign({}, common, { class: "ui-quick-item ui-quick-tile" + (c.off ? " is-off" : ""), disabled: !!c.disabled, "aria-disabled": c.off ? "true" : null });
  if (c.kind === "chip") attrs["aria-pressed"] = String(!!c.pressed);
  return h("button", attrs, h("span", { class: "ui-quick-glyph", "aria-hidden": "true" }, icon(c.icon || "sparkles")), h("span", { class: "ui-quick-name" }, c.label));
}

/**
 * Turn the Design panel into the phone sheet. parts: { panel, tablist, body, tabs }.
 * Returns { refresh(), open(), close(), isOpen() }; refresh() redraws the quick row after the tool or the spec changed.
 */
function ToolSheet(ctx, parts) {
  var panel = parts.panel, host = panel.parentNode;
  var state = { open: false, tool: null };
  var bodyId = U.uid("tool");
  parts.body.id = bodyId;
  var grip = h("div", { class: "ui-sheet-grip", "aria-hidden": "true" }, h("span"));
  var toggle = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost ui-sheet-toggle", "aria-controls": bodyId, dataset: { csSheet: "toggle" },
    onclick: function () { set(sheetNext(state.open, { type: "toggle" })); } }, icon("chevron-up"));
  var bar = h("div", { class: "ui-sheet-bar" }, parts.tablist, toggle);
  var quick = h("div", { class: "ui-quick", role: "group", "aria-label": t("sheet.quick"), dataset: { csQuick: "" } });
  clear(panel);
  [grip, bar, quick, parts.body].forEach(function (n) { panel.appendChild(n); });
  var region = host && host.classList && host.classList.contains("ui-design") ? host : null;

  function paintState() {
    var v = state.open ? "expanded" : "collapsed";
    panel.dataset.sheet = v;
    if (region) region.dataset.sheet = v;
    toggle.setAttribute("aria-expanded", String(state.open));
    var label = t(state.open ? "sheet.close" : "sheet.open");
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
  }
  function set(open) {
    if (open === state.open) return;
    state.open = open;
    paintState();
    measure();
  }

  /** The stage leaves room for the sheet: its height, measured, becomes a variable the stylesheet reads. */
  function measure() {
    ctx.root.style.setProperty("--ui-sheet-h", Math.ceil(panel.getBoundingClientRect().height) + "px");
  }
  var sizeWatch = typeof ResizeObserver !== "undefined" ? new ResizeObserver(function () { if (panel.isConnected) measure(); else dispose(); }) : null;
  if (sizeWatch) sizeWatch.observe(panel);

  /* a thumb drag on the grip or the bar: its direction and speed decide */
  var drag = null;
  function dragStart(e) {
    if (e.target.closest && e.target.closest("button")) return;
    drag = { y: e.clientY, t: e.timeStamp, id: e.pointerId, node: e.currentTarget };
    if (drag.node.setPointerCapture) { try { drag.node.setPointerCapture(e.pointerId); } catch (x) { /* a synthetic pointer */ } }
  }
  function dragEnd(e) {
    if (!drag || drag.id !== e.pointerId) return;
    if (drag.node.releasePointerCapture) { try { drag.node.releasePointerCapture(e.pointerId); } catch (x) { /* already released */ } }
    var dy = e.clientY - drag.y, dt = Math.max(1, e.timeStamp - drag.t);
    drag = null;
    set(sheetNext(state.open, { type: "drag", dy: dy, vy: dy / dt }));
  }
  [grip, bar].forEach(function (n) {
    n.addEventListener("pointerdown", dragStart);
    n.addEventListener("pointerup", dragEnd);
    n.addEventListener("pointercancel", function (e) {
      if (drag && drag.node.releasePointerCapture) { try { drag.node.releasePointerCapture(e.pointerId); } catch (x) { /* already released */ } }
      drag = null;
    });
  });

  /* touching the tool that is already on pulls the full tool up or puts it away (phone only) */
  var before = null;
  parts.tablist.addEventListener("click", function (e) { before = ctx.tab; }, true);
  parts.tablist.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-cs-tab]");
    if (b && b.dataset.csTab === before && matchMedia(PHONE_QUERY).matches) set(sheetNext(state.open, { type: "toggle" }));
  });
  /* Escape puts the full tool away, wherever focus is (a choice rebuilds the tool and drops focus), unless a menu or dialog is open */
  function onEscape(e) {
    if (!panel.isConnected) { dispose(); return; }
    if (e.key !== "Escape" || !state.open || !matchMedia(PHONE_QUERY).matches) return;
    if (document.querySelector(".ui-menu, .ui-overlay")) return;
    set(false);
    toggle.focus();
  }
  function dispose() {
    document.removeEventListener("keydown", onEscape);
    if (sizeWatch) sizeWatch.disconnect();
  }
  document.addEventListener("keydown", onEscape);
  if (ctx.addDisposer) ctx.addDisposer(dispose);

  /** Redraw the quick row, keeping its scroll position and the focused item. */
  function refresh() {
    var tool = ctx.tab;
    var keep = quick.scrollLeft, focused = document.activeElement && quick.contains(document.activeElement) ? document.activeElement.dataset.quick : null;
    var firstOfTool = state.tool !== tool;
    state.tool = tool;
    clear(quick);
    var items = quickChoices(ctx, tool);
    items.forEach(function (c) { quick.appendChild(quickItem(ctx, c)); });
    quick.appendChild(h("button", { type: "button", class: "ui-quick-item ui-quick-tile ui-quick-more", onclick: function () { set(true); toggle.focus(); } },
      h("span", { class: "ui-quick-glyph", "aria-hidden": "true" }, icon("chevron-up")), h("span", { class: "ui-quick-name" }, t("sheet.more"))));
    if (firstOfTool) {
      var on = quick.querySelector('[aria-pressed="true"]');
      quick.scrollLeft = 0;
      if (on && quick.clientWidth) quick.scrollLeft += (on.getBoundingClientRect().left + on.getBoundingClientRect().right - quick.getBoundingClientRect().left - quick.getBoundingClientRect().right) / 2;
    } else quick.scrollLeft = keep;
    if (focused) { var again = quick.querySelector('[data-quick="' + focused.replace(/"/g, "") + '"]'); if (again) again.focus({ preventScroll: true }); }
    measure();
  }
  paintState();
  return { refresh: refresh, open: function () { set(true); }, close: function () { set(false); }, isOpen: function () { return state.open; } };
}

/** Follow the visual viewport: the on-screen keyboard lifts the editor and hides the rail, so the slide and the tools stay in view. */
function watchKeyboard(root) {
  var vv = window.visualViewport;
  if (!vv) return function () {};
  function apply() {
    var inset = isEditableEl(document.activeElement) ? keyboardInset(window.innerHeight, vv) : 0;
    root.style.setProperty("--ui-kb", inset + "px");
    root.classList.toggle("is-keyboard", inset > 0);
  }
  vv.addEventListener("resize", apply);
  vv.addEventListener("scroll", apply);
  document.addEventListener("focusin", apply);
  document.addEventListener("focusout", function () { setTimeout(apply, 0); });
  apply();
  return function () { vv.removeEventListener("resize", apply); vv.removeEventListener("scroll", apply); document.removeEventListener("focusin", apply); root.classList.remove("is-keyboard"); };
}

  /* ---- file: css.js ---- */
/* brandbook/css.js · the way to the Brand Book's stylesheet.
 *
 * The stylesheet itself (about 9 KB) is src/bookcss/bookcss.js, part of cs-export.js, which loads before this chunk: cs-brandbook.js has no room for it.
 * It is read once, at load. A page without cs-export.js gets a clear E_DEP_LOAD when the book is mounted or printed, never an unstyled book. */

var BB_CSS_TEXT = CS.export && CS.export._bookCss;

function bookCss() {
  var text = BB_CSS_TEXT || (CS.export && CS.export._bookCss);
  if (typeof text !== "string" || !text) throw new CS.CSError("E_DEP_LOAD", "The Brand Book styles are not loaded (cs-export.js).");
  return text;
}

  /* ---- file: book.js ---- */
/* brandbook/book.js · the Brand Book: identity, voice, visual identity and strategy of one brand, set in the brand's own look.
 * Mounted by Brand Home (CS.ui.mountBrandHome). The book is credit-free by construction: it never reads an about.* string. */

var BB_ROLES = ["bg", "surface", "ink", "inkMuted", "accent", "accent2"];
var TONE_AXES = [["formalFriendly", "bb.tone.formal", "bb.tone.friendly"], ["seriousPlayful", "bb.tone.serious", "bb.tone.playful"], ["calmEnergetic", "bb.tone.calm", "bb.tone.energetic"]];
var INTENT_KEYS = ["save", "send", "reach", "sell"];

function bbHex(v, fallback) { return /^#[0-9a-f]{6}$/i.test(v || "") ? v : fallback; }

function bbContrast(fg, bg) {
  return U.guard("color.contrast", function () { return CS.core.color.contrast(fg, bg); }, null);
}

function bbMix(a, b, tt) {
  return U.guard("color.mix", function () { return CS.core.color.mix(a, b, tt); }, a);
}

function bbOnColor(bg) {
  return U.guard("color.onColor", function () { return CS.core.color.onColor(bg); }, "#FFFFFF");
}

/** The nearest shade of `fg` that reads as text on `bg`. */
function bbRead(fg, bg) {
  return U.guard("color.ensureContrast", function () { return CS.core.color.ensureContrast(fg, bg, 4.5).hex; }, fg);
}

/** Resolve palette and fonts for the book from the brand, falling back to its preset. */
function bbTheme(brand) {
  var v = brand.visual || {};
  var preset = U.guard("getPreset", function () { return CS.core.registry.getPreset(v.presetId || CS.core.DEFAULT_PRESET); }, null);
  var pr = (preset && preset.roles) || {};
  var pal = v.palette || {};
  if (bbHex(pal.bg)) pr = {};   // as in the posts: a colour the brand did not choose follows the ones it did, never the preset's
  var bg = bbHex(pal.bg, bbHex(pr.bg, "#F4F4F2"));
  var ink = bbHex(pal.ink, bbHex(pr.ink, "#111111"));
  var accent = bbHex(pal.accent, bbHex(pr.accent, "#0B6B52"));
  var surface = bbHex(pal.surface, bbHex(pr.surface, bbMix(bg, ink, 0.04)));
  var inkMuted = bbRead(bbHex(pal.inkMuted, bbHex(pr.inkMuted, bbMix(ink, bg, 0.4))), bg);
  var accent2 = bbHex(pal.accent2, bbHex(pr.accent2, accent));
  var fonts = v.fonts || {};
  var tp = (preset && preset.type) || {};
  function fam(id, fallbackId) {
    var use = id || fallbackId;
    return use ? U.guard("fontCss", function () { return CS.core.registry.fontCss(use); }, null) : null;
  }
  return {
    roles: { bg: bg, surface: surface, ink: ink, inkMuted: inkMuted, accent: accent, accent2: accent2 },
    onAccent: bbOnColor(accent),
    display: fam(fonts.display, tp.display && tp.display.family), body: fam(fonts.body, tp.body && tp.body.family), latin: fam(fonts.latin, tp.latin && tp.latin.family),
    displayId: fonts.display || (tp.display && tp.display.family), bodyId: fonts.body || (tp.body && tp.body.family)
  };
}

function bbSection(id, title, kicker, children) {
  return U.h("section", { class: "bb-sec", id: "bb-" + id },
    U.h("header", { class: "bb-sec-head" }, kicker ? U.h("span", { class: "bb-kicker" }, kicker) : null, U.h("h2", { class: "bb-h2" }, title)),
    children);
}

function bbList(items, cls) {
  if (!items || !items.length) return U.h("p", { class: "bb-muted" }, U.t("bb.none"));
  return U.h("ul", { class: "bb-list " + (cls || "") }, items.map(function (x) { return U.h("li", { html: U.bidi(x) }); }));
}

function bbFact(label, value) {
  if (!value) return null;
  return U.h("div", { class: "bb-fact" }, U.h("dt", {}, label), U.h("dd", { html: U.bidi(value) }));
}

/* ---- sections --------------------------------------------------------------------------------------------------- */
function secCover(brand, theme) {
  var logo = brand.visual && brand.visual.logo && brand.visual.logo.dataUri;
  return U.h("header", { class: "bb-cover" },
    U.h("div", { class: "bb-cover-main" },
      U.h("span", { class: "bb-kicker" }, U.t("bb.cover.kicker")),
      U.h("h1", { class: "bb-title" }, brand.name),
      brand.handle ? U.h("p", { class: "bb-handle" }, U.ltr(brand.handle.charAt(0) === "@" ? brand.handle : "@" + brand.handle)) : null,
      U.h("p", { class: "bb-meta" }, U.t("bb.kind." + brand.kind), brand.approvedAt ? " · " + U.t("bb.version", { v: brand.version }) : " · " + U.t("bb.draft"))),
    logo ? U.h("img", { class: "bb-logo", src: logo, alt: "" }) : U.h("span", { class: "bb-logo bb-logo--mono", "aria-hidden": "true" }, String(brand.name || "?").charAt(0).toUpperCase()));
}

function secIdentity(brand) {
  var id = brand.identity || {}, au = brand.audience || {};
  var goalMap = { followers: "bb.goal.followers", clients: "bb.goal.clients", sales: "bb.goal.sales" };
  return bbSection("identity", U.t("bb.identity"), U.t("bb.n", { n: 1 }), [
    U.h("dl", { class: "bb-facts" }, bbFact(U.t("bb.who"), id.who), bbFact(U.t("bb.niche"), id.niche), bbFact(U.t("bb.offer"), id.offer), bbFact(U.t("bb.goal"), id.goal ? U.t(goalMap[id.goal]) : "")),
    id.proofPoints && id.proofPoints.length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.proof")), bbList(id.proofPoints.map(function (p) { return p.claim; }))) : null,
    U.h("div", { class: "bb-cols" },
      U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.persona")), au.persona ? U.h("p", { html: U.bidi(au.persona) }) : U.h("p", { class: "bb-muted" }, U.t("bb.none"))),
      U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.pains")), bbList(au.pains)),
      U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.desires")), bbList(au.desires)),
      U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.objections")), bbList(au.objections)))
  ]);
}

function bbCountry(code) {
  try { return new Intl.DisplayNames([U.uiLang()], { type: "region" }).of(code) || code; } catch (e) { return code; }
}

function secLocale(brand) {
  var l = brand.locale || {};
  var rules = U.guard("rules", function () { return CS.core.registry.rules(); }, null);
  var cueLabels = rules && rules.locale && rules.locale.swipeCue && rules.locale.swipeCue.labels && rules.locale.swipeCue.labels[l.swipeCue];
  var cueText = cueLabels ? (cueLabels[l.dialect] || cueLabels["msa-white"] || cueLabels.en) : U.t("bb.cue." + l.swipeCue);
  var reason = l.digitsReason || "";
  var evidence = rules && rules.locale && rules.locale.digits && rules.locale.digits.evidence;
  if (evidence && (Object.values(evidence).includes(reason) || /أغلفة الكاروسيل العربي|غلاف كاروسيل عربي ناجح/.test(reason))) {
    reason = l.digits === "western" ? evidence[U.dialect()] : "";
  }
  if (l.dialect === "en" || U.uiLang() === "en" && /[ء-ي]/.test(reason)) reason = "";
  return bbSection("locale", U.t("bb.locale"), U.t("bb.n", { n: 2 }), [
    U.h("dl", { class: "bb-facts" },
      bbFact(U.t("bb.dialect"), U.dialectLabel(l.dialect) + (l.subVariety ? " · " + l.subVariety : "")),
      /* Gulf and Levantine chrome is white MSA until a native speaker has reviewed it; say so where the dialect is shown */
      l.uiDialect === "gulf" || l.uiDialect === "levant" ? bbFact(U.t("bb.uidialect"), U.dialectLabel(l.uiDialect) + " — " + U.t("bb.uidialect.white")) : null,
      l.dialect === "en" ? null : bbFact(U.t("bb.register"), U.t("bb.register." + l.register)),
      bbFact(U.t("bb.digits"), U.t("digits." + l.digits) + (reason ? " — " + reason : "")),
      bbFact(U.t("bb.swipe"), cueText + " — " + U.t("cue.reason." + l.swipeCue)),
      bbFact(U.t("bb.applang"), U.t("applang." + l.appLanguage)),
      bbFact(U.t("bb.countries"), (l.countries || []).map(bbCountry).join(" · "))),
    l.latinTerms && l.latinTerms.length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.latin")), U.h("p", { class: "bb-chips" }, l.latinTerms.map(function (x) { return U.h("span", { class: "bb-chip" }, U.ltr(x)); }))) : null
  ]);
}

function toneBars(tone) {
  return U.h("div", { class: "bb-tone" }, TONE_AXES.map(function (a) {
    var v = tone && tone[a[0]];
    var dots = [1, 2, 3, 4, 5].map(function (i) { return U.h("span", { class: "bb-dot" + (v === i ? " is-on" : "") }); });
    return U.h("div", { class: "bb-tone-row" }, U.h("span", {}, U.t(a[1])), U.h("span", { class: "bb-dots", dir: "ltr", role: "img", "aria-label": v ? U.uiNumber(v + "/5") : "" }, dots), U.h("span", {}, U.t(a[2])));
  }));
}

function fingerprintChart(fp) {
  if (!fp) return U.h("p", { class: "bb-muted" }, U.t("bb.fp.none"));
  var s = fp.sentLen || {};
  var max = Math.max(30, s.p90 || 0) * 1.1;
  function pct(x) { return Math.round(100 * x / max * 10) / 10; }
  var box = s.p25 !== undefined ? U.h("div", { class: "bb-fp-range", dir: "ltr", role: "img", "aria-label": U.t("bb.fp.sentlen") + " " + s.p25 + "–" + s.p75 },
    U.h("span", { class: "bb-fp-whisker", style: { left: pct(s.p25) + "%", width: pct((s.p90 || s.p75) - s.p25) + "%" } }),
    U.h("span", { class: "bb-fp-box", style: { left: pct(s.p25) + "%", width: pct(s.p75 - s.p25) + "%" } }),
    U.h("span", { class: "bb-fp-med", style: { left: pct(s.p50) + "%" } })) : null;
  function meter(label, value, unit, scaleMax) {
    if (value === undefined) return null;
    return U.h("div", { class: "bb-fp-row" }, U.h("span", {}, label), U.h("span", { class: "bb-fp-bar", dir: "ltr" }, U.h("span", { style: { width: Math.min(100, 100 * value / scaleMax) + "%" } })), U.h("b", { dir: "ltr" }, value + unit));
  }
  return U.h("div", { class: "bb-fp" },
    box ? U.h("div", { class: "bb-fp-row bb-fp-row--range" }, U.h("span", {}, U.t("bb.fp.sentlen")), box, U.h("b", { dir: "ltr" }, s.p25 + " – " + s.p75)) : null,
    meter(U.t("bb.fp.emoji"), fp.emojiPer100w, "", 10), meter(U.t("bb.fp.latin"), fp.latinMixPct, "%", 50),
    meter(U.t("bb.fp.ellipsis"), fp.ellipsisRate, "", 1), meter(U.t("bb.fp.qbang"), fp.questionBangRate, "", 1),
    fp.person ? U.h("p", { class: "bb-muted" }, U.t("bb.fp.person." + fp.person)) : null,
    fp.signatures && fp.signatures.length ? U.h("p", { class: "bb-chips" }, U.h("span", { class: "bb-label" }, U.t("bb.fp.signatures")), fp.signatures.slice(0, 6).map(function (x) { return U.h("span", { class: "bb-chip" }, x); })) : null);
}

function secVoice(brand) {
  var v = brand.voice || {};
  var samples = (v.samples || []).slice(0, 3);
  return bbSection("voice", U.t("bb.voice"), U.t("bb.n", { n: 3 }), [
    toneBars(v.tone),
    U.h("div", { class: "bb-cols bb-cols--2" },
      U.h("div", { class: "bb-block bb-block--do" }, U.h("h3", { class: "bb-h3" }, U.t("bb.say")), bbList(v.use, "bb-list--chips")),
      U.h("div", { class: "bb-block bb-block--dont" }, U.h("h3", { class: "bb-h3" }, U.t("bb.avoid")), bbList(v.avoid, "bb-list--chips"))),
    v.ctaStyle ? U.h("dl", { class: "bb-facts" }, bbFact(U.t("bb.cta"), U.hasStr("cta.kind." + v.ctaStyle) ? U.t("cta.kind." + v.ctaStyle) : v.ctaStyle)) : null,
    U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.fingerprint")), fingerprintChart(v.fingerprint)),
    samples.length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.samples")), U.h("div", { class: "bb-quotes" }, samples.map(function (s) { return U.h("blockquote", { class: "bb-quote", html: U.bidi(s) }); }))) : null
  ]);
}

/** Show a rendered slide in its frame and keep a picture of it for the printable copy. */
function bbShot(host, el, state) {
  host.inner.appendChild(el);
  host.frame.classList.remove("is-loading");
  var rec = { frame: host.frame, uri: null };
  state.slides.push(rec);
  setTimeout(function () { capture(el, rec); }, 450);
}

function fixedLook(brand, state) {
  var block = document.getElementById("cs-identity");
  var data = block && JSON.parse(block.textContent);
  if (!data) return h("p", { class: "bb-muted bb-fixed-empty" }, t("bb.fixed.make"));
  var doc = data.identity, spec = data.preview;
  spec.assets.forEach(function (a) { a.ref = data.pictures[a.id]; });
  var colors = CS.core.resolve.post(spec, brand).roles;
  var marks = h("div", { class: "bb-chips" });
  ["bg", "ink", "accent", "accent2"].forEach(function (role) {
    if (!colors[role] || (role === "accent2" && colors.accent === colors.accent2)) return;
    marks.appendChild(h("span", { class: "bb-chip", dir: "ltr", style: {
      background: colors[role], color: bbOnColor(colors[role]), fontSize: "13px"
    } }, colors[role]));
  });
  doc.products.forEach(function (p) {
    marks.appendChild(h("span", { class: "bb-chip", style: { display: "inline-flex", gap: "8px", alignItems: "center", maxWidth: "100%", overflowWrap: "anywhere" } },
      h("img", { src: data.pictures[p.assetId], alt: p.name, width: "40", height: "40",
        style: { objectFit: "contain", background: p.ground === "dark" ? "#222" : "#fff", borderRadius: "6px" } }),
      h("bdi", {}, p.name)));
  });
  var pages = h("div", { style: { display: "grid", gap: "12px", justifyContent: "center",
    gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,240px),1fr))" } });
  spec.slides.forEach(function (slide, i) {
    var host = makeFrame(1080, 1440, "bb-frame is-loading");
    Object.assign(host.frame.style, { width: "100%", maxWidth: "360px", justifySelf: "center", borderRadius: "8px", boxShadow: "0 0 0 1px var(--bb-line)" });
    pages.appendChild(host.frame);
    CS.core.render.slide(spec, brand, i, { mode: "thumb" }).then(function (r) {
      if (host.frame.isConnected) bbShot(host, r.el, state);
    }, function () { host.frame.classList.replace("is-loading", "is-failed"); });
  });
  return h("div", { class: "bb-block bb-fixed", style: { gap: "14px", marginBlockEnd: "24px", overflowWrap: "anywhere" } },
    h("h3", { class: "bb-h3", style: { fontSize: "19px", color: "var(--bb-ink)" } }, h("bdi", {}, doc.name)),
    marks, pages, h("p", { class: "bb-muted", style: { margin: "0", fontSize: "15px" } }, t("bb.fixed.change")));
}

function secVisual(brand, theme, state) {
  var v = brand.visual || {};
  var swatches = U.h("div", { class: "bb-swatches" }, BB_ROLES.map(function (r) {
    var hex = theme.roles[r];
    if (!hex || (r === "accent2" && hex === theme.roles.accent && !(v.palette && v.palette.accent2))) return null;
    return U.h("div", { class: "bb-swatch" }, U.h("span", { class: "bb-swatch-chip", style: { background: hex } }), U.h("b", {}, U.t("bb.role." + r)), U.h("code", { dir: "ltr" }, hex.toUpperCase()));
  }));
  var pairs = [["ink", "bg", theme.roles.ink, theme.roles.bg], ["inkMuted", "bg", theme.roles.inkMuted, theme.roles.bg], ["accent", "bg", theme.roles.accent, theme.roles.bg], ["onAccent", "accent", theme.onAccent, theme.roles.accent]];
  var matrix = U.h("table", { class: "bb-matrix" },
    U.h("thead", {}, U.h("tr", {}, U.h("th", {}, U.t("bb.pair")), U.h("th", {}, U.t("bb.ratio")), U.h("th", {}, U.t("bb.wcag")))),
    U.h("tbody", {}, pairs.map(function (p) {
      var r = bbContrast(p[2], p[3]);
      var grade = r === null ? "" : r >= 7 ? "AAA" : r >= 4.5 ? "AA" : r >= 3 ? "AA-large" : "fail";
      return U.h("tr", {}, U.h("td", {}, U.h("span", { class: "bb-pairchip", style: { background: p[3], color: p[2] } }, U.uiLang() === "en" ? "Aa" : "أب"), " " + U.t("bb.role." + p[0]) + " / " + U.t("bb.role." + p[1])),
        U.h("td", { dir: "ltr" }, r === null ? "–" : U.uiNumber((Math.round(r * 10) / 10) + ":1")), U.h("td", {}, U.h("span", { class: "bb-grade bb-grade--" + (grade === "fail" ? "bad" : grade === "AA-large" ? "warn" : "ok") }, grade === "fail" ? U.t("bb.fail") : grade)));
    })));
  var fonts = document.getElementById("cs-identity") ? null : bbFontPicker(brand, theme, state);   // a saved look carries its own fonts
  return bbSection("visual", U.t("bb.visual"), U.t("bb.n", { n: 4 }), [
    document.getElementById("cs-identity") ? null : fixedLook(brand, state),
    U.h("div", { class: "bb-cols bb-cols--2" },
      U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.palette")), swatches),
      U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.contrast")), matrix)),
    fonts
  ]);
}

function bbFontPicker(brand, theme, state) {
  var reg = CS.core && CS.core.registry;
  var meta = U.readJsonBlock("cs-fonts-meta");
  var families = (meta && meta.registry && meta.registry.families) || [];
  if (!reg || families.length < 2) return null;
  var v = brand.visual || {};
  var cur = v.fonts || {};
  var preset = U.guard("getPreset", function () { return reg.getPreset(v.presetId || CS.core.DEFAULT_PRESET); }, null);
  var ty = (preset && preset.type) || {};
  var own = { display: ty.display && ty.display.family, body: ty.body && ty.body.family, latin: ty.latin && ty.latin.family };
  /* the brand picks from the stock faces too: a font the brand chose is never judged by D7 */
  var pairs = U.fontPairings(families, own, v.presetId || CS.core.DEFAULT_PRESET, true);
  if (!pairs.length) return null;
  var hook = state.sampleHook || brand.name;
  var bodyText = (brand.voice && brand.voice.samples && brand.voice.samples[0]) || U.t("bb.font.body-sample");
  var row = U.h("div", { class: "bb-fontrow bb-fontpairs", role: "radiogroup", "aria-label": U.t("bb.font.pick") });
  function fam(id) { var f = reg.fontEntry(id); return f ? f.family : id; }
  var picked = cur.display || own.display;
  pairs.forEach(function (p) {
    var btn = U.h("button", {
      type: "button", role: "radio", class: "bb-fontbtn bb-fontpair", "aria-checked": String(p.display === picked), dataset: { id: p.display },
      onclick: function () {
        Array.prototype.forEach.call(row.children, function (b) { b.setAttribute("aria-checked", "false"); });
        btn.setAttribute("aria-checked", "true");
        state.onChange({ visual: { fonts: { display: p.display, body: p.body, latin: p.latin } } });
      }
    }, U.h("span", { class: "bb-fontsample", style: { fontFamily: reg.fontCss(p.display) } }, hook),
    U.h("span", { class: "bb-fontbody", style: { fontFamily: reg.fontCss(p.body) } }, bodyText),
    U.h("span", { class: "bb-fontname" }, U.h("bdi", { dir: "ltr" }, fam(p.display) + " + " + fam(p.body))));
    row.appendChild(btn);
  });
  return U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.fonts")), U.h("p", { class: "bb-muted" }, U.t("bb.font.hint")), row);
}

/** Demo spec used to show the brand's preset as cover, slide 2 and CTA. */
function bbDemoSpec(brand, presetId, hook) {
  var base = U.guard("spec.blank", function () { return CS.core.spec.blank(brand, {}); }, null);
  if (!base) return null;
  var preset = U.guard("getPreset", function () { return CS.core.registry.getPreset(presetId); }, null);
  var spec = U.clone(base);
  spec.id = "brandbook-demo";
  spec.format = "carousel";
  spec.checkpoint = "design";
  spec.style = { presetId: presetId + "@" + ((preset && preset.version) || "1.0") };
  spec.slides = [
    { id: "s01", n: 1, type: "cover", headline: hook, media: { slot: "none" } },
    { id: "s02", n: 2, type: "rehook", headline: U.t("bb.demo.slide2"), bridge: U.t("bb.demo.bridge") },
    { id: "s03", n: 3, type: "cta", title: U.t("bb.demo.cta"), cta: { kind: "save", text: U.t("bb.demo.cta.text") } }
  ];
  return spec;
}

function secPreset(brand, theme, state) {
  if (document.getElementById("cs-identity")) return bbSection("preset", t("bb.fixed"), t("bb.n", { n: 5 }), [fixedLook(brand, state)]);
  var v = brand.visual || {};
  var presetId = v.presetId || CS.core.DEFAULT_PRESET;
  var alts = (v.presetAlternates || []).slice(0, 2);
  var row = U.h("div", { class: "bb-slides" });
  var altRow = U.h("div", { class: "bb-slides bb-slides--alts" });
  var hook = state.sampleHook || brand.name;
  var demo = bbDemoSpec(brand, presetId, hook);
  function slot(label, host) { return U.h("figure", { class: "bb-slidefig" }, host.frame, U.h("figcaption", {}, label)); }
  function show(spec, i, host) {
    U.guard("render", function () {
      CS.core.render.slide(spec, brand, i, { mode: "thumb" }).then(function (r) {
        if (host.frame.isConnected) bbShot(host, r.el, state);
      }, function () { host.frame.classList.remove("is-loading"); host.frame.classList.add("is-failed"); });
    });
  }
  if (demo) {
    [["bb.slide.cover", 0], ["bb.slide.second", 1], ["bb.slide.cta", 2]].forEach(function (d) {
      var host = U.makeFrame(1080, 1440, "bb-frame is-loading");
      row.appendChild(slot(U.t(d[0]), host));
      show(demo, d[1], host);
    });
    alts.forEach(function (a) {
      var spec = bbDemoSpec(brand, a, hook);
      var host = U.makeFrame(1080, 1440, "bb-frame is-loading");
      var altPreset = U.guard("getPreset", function () { return CS.core.registry.getPreset(a); }, null);
      altRow.appendChild(slot(altPreset ? U.msgOf(altPreset.name) : a, host));
      if (spec) show(spec, 0, host);
    });
  }
  var pr = U.guard("getPreset", function () { return CS.core.registry.getPreset(presetId); }, null);
  return bbSection("preset", U.t("bb.preset"), U.t("bb.n", { n: 5 }), [
    pr ? U.h("p", { class: "bb-lede" }, U.h("b", {}, U.msgOf(pr.name)), " — " + U.msgOf(pr.description)) : null,
    demo ? row : U.h("p", { class: "bb-muted" }, U.t("bb.preset.unavailable")),
    alts.length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.alternates")), altRow) : null
  ]);
}

function secStrategy(brand, n) {
  var s = brand.strategy || {};
  var pillars = s.pillars || [];
  var mix = s.intentMix || {};
  var tools = (brand.tools && brand.tools.caps) || {};
  var capKeys = Object.keys(tools).filter(function (k) { return tools[k] && tools[k].length; });
  var best = s.bestHours;
  return bbSection("strategy", U.t("bb.strategy"), U.t("bb.n", { n: n }), [
    pillars.length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.pillars")),
      U.h("div", { class: "bb-bars" }, pillars.map(function (p) {
        return U.h("div", { class: "bb-bar-row" }, U.h("span", {}, p.name), U.h("span", { class: "bb-bar", dir: "ltr" }, U.h("span", { style: { width: Math.round((p.share || 0) * 100) + "%" } })), U.h("b", { dir: "ltr" }, U.uiNumber(Math.round((p.share || 0) * 100)) + "%"));
      }))) : null,
    Object.keys(mix).length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.mix")),
      U.h("div", { class: "bb-stack", dir: "ltr", role: "img", "aria-label": U.t("bb.mix") }, INTENT_KEYS.filter(function (k) { return mix[k]; }).map(function (k, i) {
        return U.h("span", { class: "bb-stack-seg bb-stack-seg--" + i, style: { flexGrow: mix[k] } }, U.uiNumber(Math.round(mix[k] * 100)) + "%");
      })),
      U.h("p", { class: "bb-chips" }, INTENT_KEYS.filter(function (k) { return mix[k]; }).map(function (k, i) { return U.h("span", { class: "bb-chip bb-chip--k" + i }, U.t("intent." + k)); }))) : null,
    U.h("dl", { class: "bb-facts" },
      bbFact(U.t("bb.rhythm"), s.postsPerWeek ? U.t("bb.perweek", { n: s.postsPerWeek }) : ""),
      best ? bbFact(U.t("bb.hours"), best.tz + (best.slots && best.slots.length ? " · " + best.slots.map(function (x) { return (x.day === "any" ? "" : x.day + " ") + x.from + "-" + x.to; }).join("، ") : "")) : null,
      bbFact(U.t("bb.models"), (s.roleModels || []).join("، "))),
    capKeys.length ? U.h("div", { class: "bb-block" }, U.h("h3", { class: "bb-h3" }, U.t("bb.tools")), U.h("p", { class: "bb-chips" }, capKeys.map(function (k) { return U.h("span", { class: "bb-chip" }, U.ltr(k)); }))) : null
  ]);
}

/** Mount the Brand Book into `root`. opts: {sampleHook, onChange(patch)}. Returns {destroy, toPrintableHtml}. */
function mountBook(root, brand, opts) {
  opts = opts || {};
  var current = U.clone(brand);
  var state = { sampleHook: opts.sampleHook || brand.name, slides: [], onChange: function (patch) { current = bbMerge(current, patch); if (opts.onChange) opts.onChange(patch); } };
  var theme = bbTheme(current);
  U.clear(root);
  ensureStyle();
  var el = U.h("article", { class: "bb", dir: U.uiDir(), lang: U.uiLang() });
  bbApplyTheme(el, theme);
  el.appendChild(secCover(current, theme));
  var ready = secPreset(current, theme, state);
  [secIdentity(current), secLocale(current), secVoice(current), secVisual(current, theme, state), ready, secStrategy(current, 6)].forEach(function (s) { if (s) el.appendChild(s); });
  el.appendChild(U.h("footer", { class: "bb-foot" }, current.approvedAt ? U.t("bb.approved", { v: current.version, date: U.fmtDate(current.approvedAt, U.uiLang()) }) : U.t("bb.draft")));
  root.appendChild(el);
  return {
    destroy: function () { U.releaseFrames(el); U.clear(root); },
    toPrintableHtml: function () { return printableHtml(el, current, theme, state); }
  };
}

function bbMerge(base, patch) {
  if (!patch || typeof patch !== "object" || Array.isArray(patch)) return patch;
  var out = Object.assign({}, base);
  Object.keys(patch).forEach(function (k) {
    out[k] = patch[k] && typeof patch[k] === "object" && !Array.isArray(patch[k]) && base && base[k] && typeof base[k] === "object" ? bbMerge(base[k], patch[k]) : patch[k];
  });
  return out;
}

function bbApplyTheme(el, theme) {
  var r = theme.roles;
  var st = el.style;
  st.setProperty("--bb-bg", r.bg); st.setProperty("--bb-surface", r.surface); st.setProperty("--bb-ink", r.ink); st.setProperty("--bb-muted", r.inkMuted);
  st.setProperty("--bb-accent", r.accent); st.setProperty("--bb-accent2", r.accent2); st.setProperty("--bb-on-accent", theme.onAccent);
  st.setProperty("--bb-accent-text", bbRead(r.accent, r.bg)); st.setProperty("--bb-on-accent2", bbOnColor(r.accent2)); st.setProperty("--bb-on-muted", bbOnColor(r.inkMuted));
  st.setProperty("--bb-line", bbMix(r.ink, r.bg, 0.84));
  if (theme.display) st.setProperty("--bb-display", '"' + theme.display + '"'); else st.removeProperty("--bb-display");
  if (theme.body) st.setProperty("--bb-body", '"' + theme.body + '"'); else st.removeProperty("--bb-body");
  if (theme.latin) st.setProperty("--bb-latin", '"' + theme.latin + '"'); else st.removeProperty("--bb-latin");
}

function ensureStyle() {
  if (document.getElementById("cs-bb-css")) return;
  var s = document.createElement("style");
  s.id = "cs-bb-css";
  s.textContent = bookCss();
  document.head.appendChild(s);
}

  /* ---- file: printable.js ---- */
/* brandbook/printable.js · a standalone, credit-free HTML copy of the Brand Book (print it to PDF from any browser).
 * window.print() is blocked inside artifacts, so the book leaves the page as a file the user opens locally. */

function b64(bytes) {
  var s = "", step = 0x8000;
  for (var i = 0; i < bytes.length; i += step) s += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
  return btoa(s);
}

/** Paint a rendered demo slide to a PNG data URI so the printable copy can show it without the Studio runtime. */
function capture(slideEl, rec) {
  if (!(CS.paint && CS.paint.raster) || !slideEl) return;
  CS.paint.raster(slideEl, { type: "png", paintScale: 1 }).then(function (r) { rec.uri = "data:image/png;base64," + b64(r.bytes); }, function () { /* the slide stays a placeholder */ });
}

/** The @font-face rules of the families the book uses, taken from the page's embedded font block. */
function usedFontFaces(families) {
  var node = document.getElementById("cs-fonts");
  if (!node) return "";
  var wanted = families.filter(Boolean);
  var rules = node.textContent.match(/@font-face\s*\{[^}]*\}/g) || [];
  return rules.filter(function (r) {
    var m = /font-family:\s*["']?([^;"']+)["']?/.exec(r);
    return m && wanted.indexOf(m[1].trim()) >= 0;
  }).join("\n");
}

function printableHtml(el, brand, theme, state) {
  var copy = el.cloneNode(true);
  copy.querySelectorAll(".bb-fontrow,.bb-fixed>.bb-muted,.bb-fixed-empty").forEach(function (n) { n.remove(); });
  var live = el.querySelectorAll(".bb-frame");
  copy.querySelectorAll(".bb-frame").forEach(function (f, i) {
    var rec = state.slides.filter(function (s) { return s.frame === live[i]; })[0];
    if (rec && rec.uri) f.replaceWith(U.h("img", { class: "bb-slideimg", src: rec.uri, alt: "" }));
    else f.remove();
  });
  var faces = usedFontFaces([theme.display, theme.body, theme.latin]);
  var dir = U.uiDir(), lang = U.uiLang();
  return "<!doctype html><html lang=\"" + lang + "\" dir=\"" + dir + "\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\"><title>" +
    U.esc(brand.name) + "</title><style>" + faces + "\n" + bookCss() + "\nbody{margin:0;padding:clamp(12px,3vw,32px);background:" + theme.roles.bg + "}</style></head><body>" + copy.outerHTML + "</body></html>";
}

  /* ---- file: home.js ---- */
/* ui/brand-home.js · Brand Home: the long-lived page of one brand (Brand Book, Plan, Ideas, Posts). CONTRACT 8.7. */

var HOME_TABS = ["book", "plan", "ideas", "posts", "team"];
var STATUS_ORDER = ["idea", "angled", "scripted", "designed", "exported", "posted"];

/** A motion recipe shows by its name, never by its id; an unknown id shows nothing. */
function motionLabel(id) {
  var list = guard("motion.list", function () { return CS.motion.list({ shippedOnly: true }); }, []);
  var r = list.filter(function (x) { return x.id === id; })[0];
  return r && r.label ? (uiLang() === "en" ? r.label.en : r.label.ar) || "" : "";
}

function mountBrandHome(root, data) {
  if (!data || !data.brand) throw new CS.CSError("E_SCHEMA", "mountBrandHome needs a brand");
  U.captureBoot(root);
  U.loadUiStrings();
  var saved = U.local.get("cs-theme", null);
  if (saved && !document.documentElement.getAttribute("data-theme")) U.applyTheme(saved);
  var pref = U.local.get("cs-ui-dialect", null);
  U.setUiDigits(data.brand.locale && data.brand.locale.digits);
  var brandDialect = data.brand.locale && (data.brand.locale.uiDialect || data.brand.locale.dialect);
  U.setUiDialect(pref && U.UI_DIALECTS.indexOf(pref) >= 0 ? pref : (data.config && data.config.uiDialect) || brandDialect || "msa-white");

  var state = {
    brand: clone(data.brand), base: clone(data.brand), dirty: false, tab: U.local.get("cs-home-tab", "book"), writer: true,
    plan: data.plan || null, ideas: data.ideas || (data.plan && data.plan.ideaBank) || [], posts: data.posts || [],
    filter: { pillar: "", intent: "" }
  };
  if (HOME_TABS.indexOf(state.tab) < 0) state.tab = "book";
  var chrome = {};
  var book = null;

  function paintTop() {
    var b = state.brand;
    chrome.title.textContent = b.name;
    clear(chrome.state);
    chrome.state.appendChild(document.createTextNode(b.approvedAt ? t("home.approved", { v: b.version, date: fmtDate(b.approvedAt, uiLang()) }) : t("home.draft")));
    if (state.dirty) chrome.state.appendChild(h("span", { class: "ui-dirty" }, t("top.unsaved")));
    chrome.save.disabled = !state.dirty;
  }

  /* ---- publishing ------------------------------------------------------------------------------------------- */
  async function save() {
    var pub = await U.useCap("publish");
    var can = pub ? await U.canPublish() : false;
    var next = clone(state.brand);
    next.updatedAt = isoNow();
    if (pub && can && state.writer) {
      try {
        await pub.publish(U.serializeBrandHome(next));
        state.brand = next; state.base = clone(next); state.dirty = false; paintTop();
        toast(t("save.done"), "ok");
        return { ok: true, mode: "publish", rev: next.version };
      } catch (e) {
        if (e && e.code === "conflict") { toast(t("save.conflict.toast"), "warn"); return { ok: false, mode: "publish", rev: state.brand.version, conflict: true }; }
        if (["not_writer", "not_granted", "consent_required", "capability_disabled", "capability_removed", "not_declared"].indexOf(e && e.code) >= 0) state.writer = false;
        else { reportError("brand save", e); toast(t("save.failed"), "error"); return { ok: false, mode: "publish", rev: state.brand.version }; }
      }
    }
    await downloadBrand();
    return { ok: true, mode: "patch", rev: state.brand.version };
  }

  async function downloadBrand() {
    var dl = await U.useCap("downloads");
    var text = JSON.stringify(state.brand, null, 2) + "\n";
    if (!dl) { await copyWithFeedback(text, t("home.brand-json")); return; }
    try { await dl.save({ filename: (state.brand.slug || "brand") + ".brand.json", data: text }); toast(t("export.saved", { n: 1 }), "ok"); }
    catch (e) { if (!(e && e.code === "declined")) toast(t("export.failed", { n: 1 }), "error"); }
  }

  async function approveBook() {
    var ok = await dialog({
      title: t("home.approve.title"), body: t("home.approve.text"),
      actions: [{ label: t("common.cancel"), value: false, kind: "ghost" }, { label: t("home.approve"), value: true, kind: "primary" }]
    });
    if (!ok) return null;
    var now = isoNow();
    state.brand.version = (state.brand.version || 0) + 1;
    state.brand.approvedAt = now;
    state.brand.onboarding = Object.assign({}, state.brand.onboarding, { bookApprovedAt: now });
    state.dirty = true;
    paintTop();
    CS.emit("cs:approve", { checkpoint: "design", rev: state.brand.version });
    return save();
  }

  function capsule() {
    var b = state.brand, l = b.locale || {}, v = b.visual || {}, p = v.palette || {}, f = v.fonts || {};
    var use = ((b.voice && b.voice.use) || []).slice(0, 8).join("، ");
    var avoid = ((b.voice && b.voice.avoid) || []).slice(0, 8).join("، ");
    var lines = [
      "[Carousel Studio brand capsule v1]",
      "brand: " + b.name + " (" + b.slug + ") | dialect: " + l.dialect + " | register: " + l.register + " | digits: " + l.digits + " | swipe: " + l.swipeCue,
      ("voice: " + (use ? "use " + use : "") + (avoid ? " ; avoid " + avoid : "")).slice(0, 210),
      "palette: bg " + (p.bg || "-") + " ink " + (p.ink || "-") + " accent " + (p.accent || "-") + " | fonts: " + [f.display, f.body, f.latin].filter(Boolean).join(" / ") + " | preset: " + (v.presetId || "-"),
      "home: " + (b.homeUrl || "-")
    ];
    return lines.join("\n");
  }

  /* ---- tabs ------------------------------------------------------------------------------------------------- */
  function paintBook() {
    clear(chrome.panel);
    var host = h("div", { class: "ui-bookhost" });
    chrome.panel.appendChild(host);
    chrome.panel.appendChild(h("div", { class: "ui-actionbar" },
      h("div", { class: "ui-actionbar-info" }, state.brand.approvedAt ? pill(t("home.approved", { v: state.brand.version, date: fmtDate(state.brand.approvedAt, uiLang()) }), "ok", "circle-check") : pill(t("home.draft"), "mute")),
      h("div", { class: "ui-row ui-row--wrap" },
        h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-home-secondary", onclick: function () { copyWithFeedback(capsule(), t("home.capsule")); } }, icon("copy"), t("home.capsule.copy")),
        h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-home-secondary", onclick: printable }, icon("download"), t("home.print")),
        h("button", { type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "approve-brand" }, onclick: approveBook }, icon("badge-check"), t("home.approve")))));
    if (CS.ui.brandBook && CS.ui.brandBook.mount) {
      if (book) { try { book.destroy(); } catch (e) { /* ignore */ } }
      book = CS.ui.brandBook.mount(host, state.brand, {
        sampleHook: pickSampleHook(),
        onChange: function (patch) {
          state.brand = deepMerge(state.brand, patch);
          state.dirty = !same(state.brand, state.base);
          paintTop();
        }
      });
    } else host.appendChild(h("p", { class: "ui-empty" }, t("home.book.unavailable")));
  }

  function pickSampleHook() {
    var b = state.brand;
    return (b.voice && b.voice.samples && b.voice.samples[0] && String(b.voice.samples[0]).split(/[.\n؟?!]/)[0].trim().slice(0, 60)) || b.name;
  }

  async function printable() {
    if (!book) return;
    var html = book.toPrintableHtml();
    var dl = await U.useCap("downloads");
    if (!dl) { toast(t("export.no-downloads"), "warn"); return; }
    try { await dl.save({ filename: (state.brand.slug || "brand") + "-brand-book.html", data: html }); toast(t("home.print.saved"), "ok"); }
    catch (e) { if (!(e && e.code === "declined")) toast(t("export.failed", { n: 1 }), "error"); }
  }

  function statusPill(s) {
    var kind = s === "posted" || s === "exported" ? "ok" : s === "designed" || s === "scripted" ? "info" : "mute";
    return pill(t("status." + s), kind);
  }

  function paintPlan() {
    clear(chrome.panel);
    var plan = state.plan;
    if (!plan) { chrome.panel.appendChild(emptyState("calendar", t("home.plan.empty"), t("home.plan.empty.hint"))); return; }
    var slots = (plan.slots || []).slice().sort(function (a, b) { return (a.date + (a.time || "")).localeCompare(b.date + (b.time || "")); });
    var counts = {};
    slots.forEach(function (s) { counts[s.status] = (counts[s.status] || 0) + 1; });
    var head = h("div", { class: "ui-card ui-card--hero" },
      h("div", { class: "ui-eyebrow" }, t("home.plan.period")),
      h("p", { class: "ui-topic", dir: "ltr" }, plan.period),
      h("div", { class: "ui-chips" },
        h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("home.plan.goal")), h("span", { class: "ui-chip-v" }, t("goal." + plan.goal))),
        plan.cadence ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("home.plan.cadence")), h("span", { class: "ui-chip-v" }, t("home.plan.perweek", { n: plan.cadence.perWeek }))) : null,
        plan.cadence && plan.cadence.tz ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("home.plan.tz")), h("bdi", { class: "ui-chip-v", dir: "ltr" }, plan.cadence.tz)) : null),
      h("div", { class: "ui-chips" }, STATUS_ORDER.filter(function (s) { return counts[s]; }).map(function (s) { return h("span", { class: "ui-chip" }, statusPill(s), h("span", { class: "ui-chip-v", dir: "ltr" }, String(counts[s]))); })));
    chrome.panel.appendChild(head);
    if (!slots.length) { chrome.panel.appendChild(emptyState("calendar", t("home.plan.noslots"), "")); return; }
    var list = h("div", { class: "ui-slots" });
    slots.forEach(function (s) {
      var d = new Date(s.date + "T00:00:00");
      var wd = d.toLocaleDateString(uiLang() === "en" ? "en-GB" : "ar-EG-u-nu-latn", { weekday: "long" });
      var pillar = ((state.brand.strategy && state.brand.strategy.pillars) || []).filter(function (p) { return p.id === s.pillarId; })[0];
      list.appendChild(h("article", { class: "ui-slot" },
        h("div", { class: "ui-slot-date" }, h("strong", { dir: "ltr" }, s.date.slice(8)), h("small", {}, wd)),
        h("div", { class: "ui-slot-body" },
          h("p", { class: "ui-slot-title", html: bidi(s.title || (s.architecture ? t("arch." + s.architecture) : t("home.plan.untitled"))) }),
          h("div", { class: "ui-chips" },
            s.time ? h("span", { class: "ui-chip" }, h("bdi", { class: "ui-chip-v", dir: "ltr" }, s.time)) : null,
            pillar ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-v" }, pillar.name)) : null,
            h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-v" }, t("intent." + s.intent))),
            h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-v" }, t("format." + s.format))),
            statusPill(s.status)),
          s.note ? h("p", { class: "ui-hint", html: bidi(s.note) }) : null),
        s.studioUrl ? h("a", { class: "ui-btn ui-btn--secondary ui-btn--sm", href: s.studioUrl, target: "_blank", rel: "noopener noreferrer" }, icon("external-link"), t("home.open-studio")) : null));
    });
    chrome.panel.appendChild(list);
  }

  function emptyState(ic, title, text) {
    return h("div", { class: "ui-empty" }, icon(ic), h("strong", {}, title), text ? h("p", { class: "ui-hint" }, text) : null);
  }

  function paintIdeas() {
    clear(chrome.panel);
    var ideas = state.ideas || [];
    if (!ideas.length) { chrome.panel.appendChild(emptyState("lightbulb", t("home.ideas.empty"), t("home.ideas.empty.hint"))); return; }
    var pillars = (state.brand.strategy && state.brand.strategy.pillars) || [];
    var bar = h("div", { class: "ui-chips ui-chips--pick" });
    bar.appendChild(h("button", { type: "button", class: "ui-chip-btn", "aria-pressed": String(!state.filter.pillar), onclick: function () { state.filter.pillar = ""; paintIdeas(); } }, t("home.ideas.all")));
    pillars.forEach(function (p) {
      bar.appendChild(h("button", { type: "button", class: "ui-chip-btn", "aria-pressed": String(state.filter.pillar === p.id), onclick: function () { state.filter.pillar = p.id; paintIdeas(); } }, p.name));
    });
    chrome.panel.appendChild(bar);
    var shown = ideas.filter(function (i) { return !state.filter.pillar || i.pillarId === state.filter.pillar; });
    var list = h("div", { class: "ui-ideas" });
    shown.forEach(function (i) {
      var pillar = pillars.filter(function (p) { return p.id === i.pillarId; })[0];
      list.appendChild(h("article", { class: "ui-idea" },
        h("p", { class: "ui-idea-text", html: bidi(i.text) }),
        h("div", { class: "ui-chips" },
          pillar ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-v" }, pillar.name)) : null,
          (i.intents || []).map(function (n) { return h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-v" }, t("intent." + n))); }),
          i.source ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("home.ideas.source")), h("span", { class: "ui-chip-v" }, t("source." + i.source))) : null),
        h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", onclick: function () { copyWithFeedback(t("home.ideas.prompt", { idea: i.text }), t("home.ideas.copy")); } }, icon("copy"), t("home.ideas.start"))));
    });
    chrome.panel.appendChild(list);
  }

  function paintPosts() {
    clear(chrome.panel);
    var posts = state.posts || [];
    if (!posts.length) { chrome.panel.appendChild(emptyState("layout-grid", t("home.posts.empty"), t("home.posts.empty.hint"))); return; }
    var list = h("div", { class: "ui-slots" });
    posts.forEach(function (p) {
      list.appendChild(h("article", { class: "ui-slot" },
        h("div", { class: "ui-slot-date" }, p.date ? [h("strong", { dir: "ltr" }, p.date.slice(8)), h("small", {}, p.date.slice(0, 7))] : icon("layers")),
        h("div", { class: "ui-slot-body" }, h("p", { class: "ui-slot-title", html: bidi(p.title) }), h("div", { class: "ui-chips" }, statusPill(p.status))),
        p.studioUrl ? h("a", { class: "ui-btn ui-btn--secondary ui-btn--sm", href: p.studioUrl, target: "_blank", rel: "noopener noreferrer" }, icon("external-link"), t("home.open-studio")) : null));
    });
    chrome.panel.appendChild(list);
  }

  /** The values the last two posts shared: a third time would repeat the same family, move or recipe three posts running. */
  function teamRest(memory) {
    var out = [];
    if (memory.length < 2) return out;
    var a = memory[memory.length - 2], b = memory[memory.length - 1];
    [["move", "team.k.move", function (v) { return t("team.move." + v); }],
      ["motion", "team.k.motion", motionLabel], ["preset", "team.k.preset", function (v) { return v; }],
      ["intent", "team.k.intent", function (v) { return t("intent." + v); }]].forEach(function (k) {
      if (a[k[0]] && a[k[0]] === b[k[0]]) { var shown = k[2](b[k[0]]); if (shown) out.push(t(k[1]) + ": " + shown); }
    });
    return out;
  }

  function paintTeam() {
    clear(chrome.panel);
    var memory = (state.brand.creativeMemory || []).slice();
    chrome.panel.appendChild(h("div", { class: "ui-card ui-card--hero" },
      h("div", { class: "ui-eyebrow" }, t("home.team.title")),
      h("p", { class: "ui-hint" }, t("home.team.hint", { n: 30 }))));
    if (!memory.length) { chrome.panel.appendChild(emptyState("users", t("home.team.empty"), t("home.team.empty.hint"))); return; }
    var rest = teamRest(memory);
    if (rest.length) chrome.panel.appendChild(h("p", { class: "ui-note", dataset: { csTeamRest: "" } }, icon("info"), h("span", { html: bidi(t("home.team.rest") + " " + rest.join("، ")) })));
    var ctas = [];
    memory.slice(-2).forEach(function (e) { if (e.cta && ctas.indexOf(t("cta.kind." + e.cta)) < 0) ctas.push(t("cta.kind." + e.cta)); });
    if (ctas.length) chrome.panel.appendChild(h("p", { class: "ui-note", dataset: { csTeamCta: "" } }, icon("info"), h("span", { html: bidi(t("home.team.cta") + " " + ctas.join("، ")) })));
    var list = h("div", { class: "ui-slots" });
    memory.slice().reverse().forEach(function (e) {
      list.appendChild(h("article", { class: "ui-slot", dataset: { csMemory: e.postId } },
        h("div", { class: "ui-slot-date" }, e.date ? [h("strong", { dir: "ltr" }, e.date.slice(8)), h("small", {}, e.date.slice(0, 7))] : icon("users")),
        h("div", { class: "ui-slot-body" },
          h("p", { class: "ui-slot-title", html: bidi(e.idea) }),
          e.hook ? h("p", { class: "ui-hint" }, t("team.hook") + ": ", h("span", { html: bidi(e.hook) })) : null,
          h("div", { class: "ui-chips" },
            e.move ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("team.k.move")), h("span", { class: "ui-chip-v" }, t("team.move." + e.move))) : null,
            e.preset ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("team.k.preset")), h("bdi", { class: "ui-chip-v", dir: "ltr" }, e.preset)) : null,
            e.motion && motionLabel(e.motion) ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("team.k.motion")), h("span", { class: "ui-chip-v" }, motionLabel(e.motion))) : null,
            e.intent ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-v" }, t("intent." + e.intent))) : null,
            e.pitch ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("team.k.pitch")), h("span", { class: "ui-chip-v" }, t("team.pitch." + e.pitch))) : null,
            e.cta ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("team.k.cta")), h("span", { class: "ui-chip-v" }, t("cta.kind." + e.cta))) : null,
            e.series ? h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, t("team.k.series")), h("span", { class: "ui-chip-v", html: bidi(e.series) })) : null,
            e.panel ? h("span", { class: "ui-chip", dataset: { csPanel: "" } }, h("span", { class: "ui-chip-k" }, t("team.k.panel")), h("span", { class: "ui-chip-v" }, t("team.panel", { n: e.panel.stops }) + (e.panel.depth && e.panel.slides ? " · " + t("team.panel.depth", { d: e.panel.depth, n: e.panel.slides }) : ""))) : null,
            e.verdict ? statusChip(t("team.verdict." + e.verdict), e.verdict) : null),
          e.loved ? h("p", { class: "ui-hint" }, icon("heart"), " " + t("team.loved") + ": ", h("span", { html: bidi(e.loved) })) : null,
          e.rejected ? h("p", { class: "ui-hint" }, icon("x"), " " + t("team.rejected") + ": ", h("span", { html: bidi(e.rejected) })) : null)));
    });
    chrome.panel.appendChild(list);
  }

  function statusChip(label, verdict) {
    return pill(label, verdict === "ship" ? "ok" : verdict === "killed" ? "bad" : "info");
  }

  function paintTab() {
    HOME_TABS.forEach(function (n) {
      var b = chrome.tabs.querySelector('[data-cs-tab="' + n + '"]');
      b.setAttribute("aria-selected", String(n === state.tab));
    });
    if (state.tab === "book") paintBook(); else if (state.tab === "plan") paintPlan(); else if (state.tab === "ideas") paintIdeas(); else if (state.tab === "team") paintTeam(); else paintPosts();
  }

  function openMenu2() {
    var theme = U.currentTheme();
    var next = theme === "auto" ? "light" : theme === "light" ? "dark" : "auto";
    openMenu(chrome.menu, [
      { label: t("menu.theme", { mode: t("theme." + theme) }), hint: t("theme." + next), icon: theme === "dark" ? "moon" : "sun", onSelect: function () { U.applyTheme(next); } },
      { label: U.dialect() === "en" ? t("menu.lang.ar") : t("menu.lang.en"), icon: "languages", onSelect: function () {
        var target = U.dialect() === "en" ? ((data.config && data.config.uiDialect && data.config.uiDialect !== "en") ? data.config.uiDialect : "msa-white") : "en";
        U.local.set("cs-ui-dialect", target); U.setUiDialect(target); build();
      } },
      { divider: true },
      ...(window.matchMedia("(max-width:759px)").matches ? [
        { label: t("home.capsule.copy"), icon: "copy", onSelect: function () { copyWithFeedback(capsule(), t("home.capsule")); } },
        { label: t("home.print"), icon: "download", onSelect: printable }
      ] : []),
      { label: t("home.brand-json"), icon: "download", onSelect: downloadBrand }
    ]);
  }

  function build() {
    clear(root);
    root.className = "ui-app ui-app--home";
    root.setAttribute("dir", uiDir());
    root.setAttribute("lang", uiLang());
    chrome.title = h("span", { class: "ui-doc-title" });
    chrome.state = h("span", { class: "ui-doc-state" });
    chrome.save = h("button", { type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "save" }, onclick: save }, icon("save"), h("span", {}, t("top.save")));
    chrome.menu = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("top.menu"), "aria-haspopup": "menu", onclick: openMenu2 }, icon("ellipsis"));
    chrome.tabs = h("div", { class: "ui-tabs ui-tabs--page", role: "tablist", "aria-label": t("home.tabs") },
      HOME_TABS.map(function (n) {
        return h("button", { type: "button", role: "tab", class: "ui-tab", dataset: { csTab: n }, onclick: function () { state.tab = n; U.local.set("cs-home-tab", n); paintTab(); } },
          icon(n === "book" ? "book-open" : n === "plan" ? "calendar" : n === "ideas" ? "lightbulb" : n === "team" ? "users" : "layout-grid"), h("span", {}, t("home.tab." + n)));
      }));
    chrome.panel = h("section", { class: "ui-screen ui-home-panel", role: "tabpanel", style: { gridTemplateColumns: "minmax(0,1fr)" } });
    var foot = h("footer", { class: "ui-foot" }, hasStr("about.credit") ? h("span", { class: "ui-credit", dataset: { csCredit: "" } }, t("about.credit")) : null, problemLink("ui-credit"));
    var layer = h("div", { class: "ui-layer" });
    root.appendChild(h("header", { class: "ui-top" }, h("div", { class: "ui-top-in" },
      h("div", { class: "ui-wordmark" }, markSvg(), h("span", { class: "ui-wordmark-text" }, t("home.app"))),
      h("div", { class: "ui-doc" }, chrome.title, chrome.state),
      h("div", { class: "ui-top-actions" }, chrome.save, chrome.menu))));
    root.appendChild(h("main", { class: "ui-main ui-main--home", id: "ui-main" }, chrome.tabs, chrome.panel, foot));
    root.appendChild(layer);
    U.setLayer(layer);
    paintTop();
    paintTab();
  }

  build();
  window.__csReady = false;
  var fonts = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
  fonts.then(function () { return raf(); }).then(function () { return raf(); }).then(function () { window.__csReady = true; CS.emit("cs:ready", { ms: 0 }); });

  var controller = {
    getBrand: function () { return state.brand; },
    setBrand: function (brand) { state.brand = clone(brand); state.dirty = !same(state.brand, state.base); paintTop(); paintTab(); },
    setTab: function (n) { if (HOME_TABS.indexOf(n) >= 0) { state.tab = n; paintTab(); } },
    approveBook: approveBook,
    save: save,
    copyCapsule: async function () { var c = capsule(); await copyWithFeedback(c, t("home.capsule")); return c; },
    destroy: function () { if (book) { try { book.destroy(); } catch (e) { /* ignore */ } } clear(root); }
  };
  CS.ui.currentHome = controller;
  return controller;
}

/** Deep merge for plain JSON objects; arrays and scalars in `patch` replace. */
function deepMerge(base, patch) {
  if (!patch || typeof patch !== "object" || Array.isArray(patch)) return patch;
  var out = Object.assign({}, base);
  Object.keys(patch).forEach(function (k) {
    out[k] = patch[k] && typeof patch[k] === "object" && !Array.isArray(patch[k]) && base && typeof base[k] === "object" && base[k] ? deepMerge(base[k], patch[k]) : patch[k];
  });
  return out;
}

  /* ---- file: screens/preview.js ---- */
/* ui/screen-preview.js · how the post will look: the phone feed, the profile grid, the 130 px tile test and the guide overlays. */

/* The sketch lives in cs-visual-ui.js (it is pure, and render_contact.mjs loads it without a page); a page without that chunk simply has no sketch mode. */
function sketchPure() { return CS.ui._pure && typeof CS.ui._pure.sketchModel === "function" ? CS.ui._pure : null; }
function needsSketch(spec) { var k = sketchPure(); return !!k && k.needsSketch(spec); }
function previewViews() { return sketchPure() ? ["sketch", "feed", "grid", "tile", "guides"] : ["feed", "grid", "tile", "guides"]; }

function monogram(ctx) {
  var name = (ctx.brand && ctx.brand.name) || (ctx.brand && ctx.brand.handle) || "?";
  return String(name).replace(/^@/, "").trim().charAt(0).toUpperCase();
}

function brandAvatar(ctx) {
  var logo = ctx.assets("logo");
  if (logo) return h("img", { class: "ui-avatar", src: logo.url, alt: "" });
  return h("span", { class: "ui-avatar ui-avatar--mono", "aria-hidden": "true" }, monogram(ctx));
}

function handleOf(ctx) {
  var hnd = (ctx.brand && ctx.brand.handle) || "";
  return hnd ? (hnd.charAt(0) === "@" ? hnd : "@" + hnd) : "";
}

function PreviewScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--preview", dataset: { csScreen: "preview" }, "aria-labelledby": "ui-h-preview" });
  var chosen = false;                       // until he picks a mode, the sketch leads while the design is still to be built
  var view = needsSketch(ctx.spec) ? "sketch" : "feed";
  var body = h("div", { class: "ui-preview-body" });
  var switcher = segmented(previewViews().map(function (v) { return { value: v, label: t("preview." + v) }; }), view, function (v) { chosen = true; view = v; paint(); }, "ui-seg--wide ui-seg--five");
  var stale = true;
  var guideSel = null;
  var active = false, coverFrame = null, coverVisible = true, tileTimer = 0;
  var playback = coverStage(ctx);

  function refreshCover() {
    var poster = coverFrame && coverFrame.inner.querySelector(".cs-slide");
    playback.attach(poster, active && coverVisible);
  }

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-preview" }, t("preview.title")), h("p", { class: "ui-lede" }, t("preview.lede"))));
  el.appendChild(switcher);
  el.appendChild(body);

  /* ---- sketch ----------------------------------------------------------------------------------------------- */
  function sketchView() {
    var K = sketchPure(), model = K.sketchModel(ctx.spec, ctx.brand);
    var cells = model.slides.map(function (sl) {
      var tag = hasStr("type." + sl.type) ? t("type." + sl.type) : t("sketch.type.unknown"), role = sl.role && hasStr(sl.role) ? t(sl.role) : "";
      var label = t("slide.n", { n: sl.n }) + " · " + tag + (sl.title ? " · " + sl.title : "") + (role ? " · " + role : "");
      return h("li", { class: "ui-sk-item" }, h("button", { type: "button", class: "ui-sk-cell", dataset: { sketch: sl.id, sketchType: sl.type }, "aria-label": label, title: t("sketch.open"),
        onclick: function () { ctx.select(sl.id); ctx.go("script"); } },
        h("span", { class: "ui-sk-art", html: K.sketchSvg(sl, model) }),
        h("span", { class: "ui-sk-cap" }, h("span", { class: "ui-sk-head" }, h("b", { class: "ui-sk-n" }, String(sl.n)), h("span", { class: "ui-sk-type" }, tag)),
          sl.title ? h("span", { class: "ui-sk-title", dir: "auto" }, sl.title) : null,
          role ? h("span", { class: "ui-sk-does" }, role) : null)));
    });
    var next = needsSketch(ctx.spec);
    return h("div", { class: "ui-sketch" },
      h("div", { class: "ui-sketch-intro" }, h("p", { class: "ui-sketch-lede" }, t(next ? "sketch.lede.pre" : "sketch.lede")),
        next ? h("button", { type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "sketch-go" }, onclick: function () { ctx.go("design"); } }, t("sketch.go"), icon("arrow-right", "ui-i-dir")) : null),
      h("ol", { class: "ui-sk-grid", "aria-label": t("preview.sketch") }, cells));
  }

  /* ---- feed ------------------------------------------------------------------------------------------------- */
  function captionPreview() {
    var full = guard("assembleCaption", function () { return CS.core.spec.assembleCaption(ctx.spec); }, "");
    var fold = ctx.plugin ? ctx.plugin.caption.firstLineMaxChars : 125;
    var chars = Array.from(full);
    var head = chars.slice(0, fold).join("");
    var tail = chars.slice(fold).join("");
    var expanded = false;
    var cap = h("div", { class: "ui-phone-cap" });
    function paint() {
      clear(cap);
      var handle = handleOf(ctx);
      var line = h("p", { class: "ui-cap-text", dir: ctx.isEn() ? "ltr" : "rtl" });
      if (handle) line.appendChild(h("strong", { class: "ui-cap-handle" }, ltr(handle)));
      line.append(" ", h("span", { html: bidi(expanded ? full : head) }));
      if (!expanded && tail) {
        line.appendChild(document.createTextNode("… "));
        line.appendChild(h("button", { type: "button", class: "ui-cap-more", onclick: function () { expanded = true; paint(); } }, t("preview.more")));
      }
      cap.appendChild(line);
      if (tail && !expanded) cap.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("preview.fold", { n: fold })));
      if (!full) cap.appendChild(h("p", { class: "ui-hint" }, t("preview.nocaption")));
    }
    paint();
    return cap;
  }

  function feed() {
    var dir = filmDirection(ctx);
    var slides = ctx.slides();
    var scroller = h("div", { class: "ui-phone-scroll", dir: dir, tabindex: "0", "aria-label": t("preview.feed.scroll") });
    slides.forEach(function (s, index) {
      var f = ctx.slideFrame(s.id, "ui-phone-slide");
      if (index === 0) coverFrame = f;
      scroller.appendChild(h("div", { class: "ui-phone-cell" }, f.frame));
    });
    var dots = h("div", { class: "ui-dots", "aria-hidden": "true" }, slides.map(function () { return h("span", { class: "ui-dot" }); }));
    function paintDots() {
      if (!active || !body.contains(scroller)) return;
      var w = scroller.clientWidth || 1;
      var i = Math.round(Math.abs(scroller.scrollLeft) / w);
      Array.prototype.forEach.call(dots.children, function (d, k) { d.classList.toggle("is-on", k === i); });
      coverVisible = i === 0;
      playback.setVisible(coverVisible);
    }
    scroller.addEventListener("scroll", paintDots, { passive: true });
    requestAnimationFrame(paintDots);
    var phone = h("div", { class: "ui-phone" },
      h("div", { class: "ui-phone-head" }, brandAvatar(ctx), h("div", { class: "ui-phone-who" }, h("strong", {}, handleOf(ctx) ? ltr(handleOf(ctx)) : (ctx.brand && ctx.brand.name) || ""), h("small", {}, t("preview.sponsor")))),
      scroller, dots, playback.button,
      h("div", { class: "ui-phone-actions", "aria-hidden": "true" }, icon("heart"), icon("message-circle"), icon("send"), h("span", { class: "ui-grow" }), icon("bookmark")),
      captionPreview());
    return h("div", { class: "ui-preview-center" }, phone,
      h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t("preview.feed.note", { dir: dir === "rtl" ? t("preview.dir.rtl") : t("preview.dir.ltr") })) })));
  }

  /* ---- grid ------------------------------------------------------------------------------------------------- */
  function grid() {
    var first = ctx.slides()[0];
    var g = h("div", { class: "ui-grid3", dir: filmDirection(ctx) === "ltr" ? "ltr" : "rtl" });
    for (var i = 0; i < 9; i++) {
      if (i === 0 && first) { var f = ctx.slideFrame(first.id, "ui-grid-tile"); f.frame.classList.add("is-mine"); g.appendChild(f.frame); }
      else g.appendChild(h("div", { class: "ui-grid-ghost", "aria-hidden": "true" }, h("span", {})));
    }
    return h("div", { class: "ui-preview-center" },
      h("div", { class: "ui-phone ui-phone--grid" }, h("div", { class: "ui-phone-head" }, brandAvatar(ctx), h("div", { class: "ui-phone-who" }, h("strong", {}, handleOf(ctx) ? ltr(handleOf(ctx)) : ""), h("small", {}, t("preview.profile")))), g),
      h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t("preview.grid.note")) })));
  }

  /* ---- tile ------------------------------------------------------------------------------------------------- */
  function tile() {
    var first = ctx.slides()[0];
    var width = ctx.plugin ? ctx.plugin.thumbnail.widthPx : 130;
    var f = first ? ctx.slideFrame(first.id, "ui-tile-frame") : null;
    var verdict = h("div", { class: "ui-verdict" }, h("span", { class: "ui-spinner", "aria-hidden": "true" }), h("span", {}, t("preview.tile.checking")));
    var box = h("div", { class: "ui-tile-box" }, f ? h("div", { class: "ui-tile-slot", style: { width: width + "px" } }, f.frame) : null);
    if (f) {
      // the QA thumbnail test needs a laid-out slide, so wait for the clone to be in the frame
      tileTimer = setTimeout(function () { runTileTest(f, verdict); }, 120);
    }
    return h("div", { class: "ui-preview-center ui-tile-view" },
      h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("preview.tile.title")), h("p", { class: "ui-lede" }, t("preview.tile.lede", { px: width })), h("div", { class: "ui-tile-row" }, box, verdict)));
  }

  async function runTileTest(f, host) {
    var slideEl = f.inner.querySelector(".cs-slide");
    if (!slideEl) { clear(host); host.appendChild(h("p", { class: "ui-hint" }, t("preview.tile.unavailable"))); return; }
    var res = null;
    try { res = await CS.qa.thumbnail(slideEl); } catch (e) { reportError("qa.thumbnail", e); }
    if (!active || !body.contains(host)) return;
    clear(host);
    if (!res) { host.appendChild(h("p", { class: "ui-hint" }, t("preview.tile.unavailable"))); return; }
    var kind = res.pass ? "ok" : res.fix ? "warn" : "bad";
    host.appendChild(h("div", { class: "ui-verdict-main ui-verdict--" + kind },
      icon(kind === "ok" ? "circle-check" : kind === "warn" ? "triangle-alert" : "circle-alert"),
      h("div", {}, h("strong", {}, t("preview.tile.verdict." + kind)), h("p", { class: "ui-hint" }, t("preview.tile.verdict." + kind + ".text")))));
    host.appendChild(h("dl", { class: "ui-facts" },
      h("div", {}, h("dt", {}, t("preview.tile.hero")), h("dd", { dir: "ltr" }, (Math.round(res.heroPx * 10) / 10) + " px")),
      h("div", {}, h("dt", {}, t("preview.tile.contrast")), h("dd", { dir: "ltr" }, (Math.round(res.localContrast * 10) / 10) + ":1"))));
    if (!res.pass) host.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm", onclick: function () { ctx.select(ctx.slides()[0].id); ctx.go("design"); } }, icon("palette"), t("preview.tile.fix")));
  }

  /* ---- guides ----------------------------------------------------------------------------------------------- */
  function guideView() {
    if (!guideSel || !ctx.slide(guideSel)) guideSel = ctx.slides()[0] && ctx.slides()[0].id;
    var c = ctx.canvas();
    var f = ctx.slideFrame(guideSel, "ui-guide-frame");
    if (guideSel === ctx.slides()[0].id) coverFrame = f;
    var guideLayer = guidesLayer(ctx, ctx.guides);
    f.inner.appendChild(guideLayer);
    var toggles = h("div", { class: "ui-toggles" },
      [["safe", "guides.safe"], ["crop", "guides.crop"], ["content", "guides.content"], ["keepouts", "guides.keepouts"]].map(function (g) {
        return switchBox(t(g[1]), ctx.guides[g[0]], function (on) {
          ctx.guides[g[0]] = on;
          var next = guidesLayer(ctx, ctx.guides);
          guideLayer.replaceWith(next); guideLayer = next;
        });
      }));
    var idx = ctx.index(guideSel);
    var nav = makeStageNav(ctx, function (d) { var list = ctx.slides(); guideSel = list[Math.max(0, Math.min(list.length - 1, idx + d))].id; paint(); });
    nav.update(idx, ctx.slides().length);
    return h("div", { class: "ui-guides-view" },
      h("div", { class: "ui-guides-stage" }, nav.el, h("div", { class: "ui-guides-frame" }, f.frame), playback.button),
      h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("guides.title")), h("p", { class: "ui-hint" }, t("guides.lede", { w: c.w, h: c.h })), toggles));
  }

  function paint() {
    clearTimeout(tileTimer);
    playback.clear(); coverFrame = null; coverVisible = true;
    releaseFrames(body);
    clear(body);
    switcher.setValue(view);
    if (!ctx.slides().length) { body.appendChild(h("p", { class: "ui-empty" }, t("preview.empty"))); return; }
    body.appendChild(view === "sketch" ? sketchView() : view === "feed" ? feed() : view === "grid" ? grid() : view === "tile" ? tile() : guideView());
    refreshCover();
    stale = false;
  }

  ctx.bus.on("spec", function () { stale = true; if (active) paint(); });
  ctx.bus.on("thumbs", function (d) {
    if (active && coverFrame && (!d.ids || d.ids.indexOf(coverFrame.frame.dataset.sid) >= 0)) refreshCover();
  });

  return {
    el: el,
    show: function () {
      active = true;
      if (!chosen) { var lead = needsSketch(ctx.spec) ? "sketch" : "feed"; if (lead !== view) { view = lead; stale = true; } }
      if (stale || !body.firstChild) paint();
    },
    hide: function () { active = false; clearTimeout(tileTimer); playback.clear(); coverFrame = null; releaseFrames(body); stale = true; }
  };
}

  /* ---- file: screens/motion.js ---- */
/* ui/screen-motion.js · the animated cover: the gallery shows the creator's own cover in every motion it can use, one tap picks, the large player
 * shows the choice and checks that frame 0 equals the last frame. The live preview animates its own render of slide 1; it never touches the shared thumbs. */

function coverMotion(ctx) {
  return (!(ctx.config && ctx.config.stillCover) && ctx.spec.cover && ctx.spec.cover.motion) || { recipe: "none" };
}

function reducedCoverMotion() {
  return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

function mountCoverLoop(ctx, node, reduced, autoplay) {
  var motion = coverMotion(ctx);
  var rec = CS.motion.recommend(ctx.spec) || {};
  var timeline = CS.motion.build(node, {
    recipe: motion.recipe, seconds: motion.seconds || 6, fps: 30, feel: motion.feel,
    metaphor: motion.recipe === "story" ? rec.metaphor : undefined, topics: rec.tags, reducedMotion: reduced
  });
  return { timeline: timeline, player: CS.motion.mount(node, timeline, { loop: true, autoplay: autoplay }) };
}

/** Play on a private layer over the real poster, leaving its editor, thumbnail cache and guides intact. */
function coverStage(ctx) {
  var poster = null, layer = null, player = null, visible = false;
  var wanted = !reducedCoverMotion();
  var button = h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm ui-cover-play",
    hidden: true, dataset: { csAction: "cover-playback" }, onclick: function () {
      wanted = !player;
      if (wanted) play(); else stop();
    } });

  function label() {
    clear(button);
    var action = t(player ? "motion.pause-cover" : "motion.play-cover");
    button.setAttribute("aria-label", action);
    button.title = action;
    button.append(icon(player ? "pause" : "play"), h("span", { class: "ui-cover-play-label" }, action));
  }
  function stop() {
    if (player) player.destroy();
    if (layer) layer.remove();
    player = null; layer = null;
    label();
  }
  function play() {
    if (player || !visible || !poster || !poster.isConnected) return;
    var node = poster.cloneNode(true);
    layer = h("div", { class: "ui-cover-animation", inert: true, "aria-hidden": "true" }, node);
    poster.after(layer);
    try {
      player = mountCoverLoop(ctx, node, reducedCoverMotion(), true).player;
      label();
    } catch (e) {
      stop();
      reportError("cover playback", e);
      toast(t("motion.failed"), "warn");
    }
  }
  function setVisible(on) {
    visible = !!on;
    button.hidden = !visible || !poster;
    if (visible && wanted) play(); else if (player) stop();
  }
  function attach(node, on) {
    var m = coverMotion(ctx);
    if (!node || m.recipe === "none" || m.clip) node = null;
    if (poster !== node) { stop(); poster = node; }
    setVisible(on);
  }
  return { button: button, attach: attach, setVisible: setVisible, stop: stop, clear: function () { attach(null, false); } };
}

U.coverStage = coverStage;

/** A copy of the rendered slide that can sit in the page beside the original (every id of its own: see U.cloneUnique). */
function cloneUnique(node) { return U.cloneUnique(node); }

/* ------------------------------------------------------------------ the gallery's logic (pure) */

var TILE_LOOPS = { phone: 2, desktop: 6 };      // loops that play at once, each a render loop on a cover clone
var GALLERY_ORDER = ["highlight-sweep", "read-along", "tally", "counter", "stamp", "reorder", "split", "curtain", "notify", "arrive", "zoom", "story", "map-dots", "drop-clock", "calm"];

/**
 * What the gallery shows: every shipped recipe once. o = { recipes: [{ id, label, feel, requires }], allowed (the look's list or null), excluded (recipes that cross a face),
 * onPresenter, inspect: { number, presenter }, rec: { recipe, why } | null, current }. Available tiles come first (the suggestion on top, "none" last of them);
 * the ones the cover cannot use follow, each with its reason: look, face, number person or short.
 */
function galleryModel(o) {
  var inspect = o.inspect || {}, rank = function (id) { var i = GALLERY_ORDER.indexOf(id); return i < 0 ? 99 : i; };
  var tiles = o.recipes.map(function (r) {
    var reason = null;
    if (r.id !== "none") {
      if (o.allowed && o.allowed.indexOf(r.id) < 0) reason = "look";
      else if (o.onPresenter && (o.excluded || []).indexOf(r.id) >= 0) reason = "face";
      else if ((r.requires || []).indexOf("number") >= 0 && !inspect.number) reason = "number";
      else if ((r.requires || []).indexOf("presenter") >= 0 && !inspect.presenter) reason = "person";
      else if ((r.requires || []).indexOf("long") >= 0 && inspect.words !== undefined && inspect.words < 5) reason = "short";
    }
    var suggested = !reason && !!o.rec && o.rec.recipe === r.id;
    return { id: r.id, label: r.label, feel: r.feel, reason: reason, suggested: suggested, why: suggested ? o.rec.why : null, chosen: o.current === r.id };
  });
  tiles.sort(function (a, b) {
    var g = function (x) { return x.reason ? 2 : 0; };
    if (g(a) !== g(b)) return g(a) - g(b);
    if (a.suggested !== b.suggested) return a.suggested ? -1 : 1;
    if ((a.id === "none") !== (b.id === "none")) return a.id === "none" ? 1 : -1;
    return rank(a.id) - rank(b.id);
  });
  return { tiles: tiles, available: tiles.filter(function (x) { return !x.reason; }).length };
}

/** Who plays now: of the tiles in view, `max` hold a slot; a tile that has finished its loop goes to the back of the queue and the next one starts. */
function tileScheduler(max) {
  var playing = [], waiting = [];
  function fill() { while (playing.length < max && waiting.length) playing.push(waiting.shift()); }
  function drop(id) { playing = playing.filter(function (x) { return x !== id; }); waiting = waiting.filter(function (x) { return x !== id; }); }
  return {
    max: max,
    show: function (id) { if (playing.indexOf(id) < 0 && waiting.indexOf(id) < 0) { waiting.push(id); fill(); } },
    hide: function (id) { drop(id); fill(); },
    finish: function (id) { if (playing.indexOf(id) >= 0) { drop(id); waiting.push(id); fill(); } },
    reset: function () { playing = []; waiting = []; },
    playing: function () { return playing.slice(); },
    waiting: function () { return waiting.slice(); }
  };
}

/** A recipe's own loop on a copy of the cover (the large player, every tile and the loop check use it). */
function mountRecipeLoop(node, o) {
  var rec = o.rec || {};
  var timeline = CS.motion.build(node, { recipe: o.recipe, seconds: o.seconds || 6, fps: 30, feel: o.feel,
    metaphor: o.recipe === "story" ? rec.metaphor : undefined, topics: rec.tags, reducedMotion: o.reduced });
  return { timeline: timeline, player: CS.motion.mount(node, timeline, { loop: o.loop !== false, autoplay: !!o.autoplay }) };
}

function MotionScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--motion", dataset: { csScreen: "motion" }, "aria-labelledby": "ui-h-motion" });
  var stageHost = h("div", { class: "ui-motion-stage" });
  var controls = h("div", { class: "ui-motion-controls" });
  var badgeHost = h("div", { class: "ui-loopbadge" });
  var suggestHost = h("p", { class: "ui-note ui-motion-suggest", hidden: true, dataset: { csSuggest: "" } });
  var gridHost = h("div", { class: "ui-mtiles", role: "group", "aria-labelledby": "ui-h-gallery", dataset: { csGallery: "" } });
  var offHost = h("div", { class: "ui-mtiles-off" });
  var infoHost = h("div", { class: "ui-motion-info" });
  var panel = h("div", { class: "ui-motion-right", dataset: { sheet: "collapsed" } });
  var player = null, timeline = null, scrub = null, timeLabel = null, playBtn = null, loopTimer = 0;
  var gen = 0, stale = true, fullMotion = false, reduced = reducedCoverMotion();
  var pristine = null, tiles = [], watcher = null, scheduler = null, sheetOpen = false, painted = null, sheetSize = null;
  var quiet = function () { return reduced && !fullMotion; };    // the system asks for less motion and the creator has not turned the full motion on
  var phone = function () { return !!(window.matchMedia && window.matchMedia("(max-width: 759px)").matches); };
  var bodyId = U.uid("motion-tiles"), body = h("div", { class: "ui-motion-body", id: bodyId }, suggestHost, gridHost, offHost, infoHost);

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-motion" }, t("motion.title")), h("p", { class: "ui-lede" }, t("motion.lede"))));
  var grip = h("div", { class: "ui-sheet-grip", "aria-hidden": "true" }, h("span"));
  var toggle = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost ui-sheet-toggle", "aria-controls": bodyId, dataset: { csSheet: "toggle" }, onclick: function () { setSheet(sheetNext(sheetOpen, { type: "toggle" })); } }, icon("chevron-up"));
  var bar = h("div", { class: "ui-sheet-bar" }, h("h2", { class: "ui-h2", id: "ui-h-gallery" }, t("motion.recipes")), toggle);
  [grip, bar, body].forEach(function (n) { panel.appendChild(n); });
  el.appendChild(h("div", { class: "ui-motion" }, h("div", { class: "ui-motion-left", dataset: { csMotionReview: "" }, tabindex: "-1" }, stageHost, controls, badgeHost), panel));

  /* the phone's sheet: the tiles in one row, or pulled up into a grid */
  function setSheet(open) {
    sheetOpen = open;
    panel.dataset.sheet = open ? "expanded" : "collapsed";
    toggle.setAttribute("aria-expanded", String(open));
    var label = t(open ? "sheet.close" : "sheet.open");
    toggle.setAttribute("aria-label", label); toggle.title = label;
    measure(); retarget();
  }
  function measure() { ctx.root.style.setProperty("--ui-msheet-h", Math.ceil(panel.getBoundingClientRect().height) + "px"); }
  var drag = null;
  function dragStart(e) { if (e.target.closest && e.target.closest("button")) return; drag = { y: e.clientY, t: e.timeStamp, id: e.pointerId, node: e.currentTarget }; if (drag.node.setPointerCapture) { try { drag.node.setPointerCapture(e.pointerId); } catch (x) { /* a synthetic pointer */ } } }
  function dragEnd(e) {
    if (!drag || drag.id !== e.pointerId) return;
    if (drag.node.releasePointerCapture) { try { drag.node.releasePointerCapture(e.pointerId); } catch (x) { /* already released */ } }
    var dy = e.clientY - drag.y, dt = Math.max(1, e.timeStamp - drag.t); drag = null;
    setSheet(sheetNext(sheetOpen, { type: "drag", dy: dy, vy: dy / dt }));
  }
  [grip, bar].forEach(function (n) { n.addEventListener("pointerdown", dragStart); n.addEventListener("pointerup", dragEnd); n.addEventListener("pointercancel", function () { drag = null; }); });
  function onKey(e) { if (e.key === "Escape" && sheetOpen && !el.hidden && phone() && !document.querySelector(".ui-menu, .ui-overlay")) { setSheet(false); toggle.focus(); } }
  document.addEventListener("keydown", onKey);
  if (typeof ResizeObserver !== "undefined") { sheetSize = new ResizeObserver(function () { if (panel.isConnected && !el.hidden) measure(); }); sheetSize.observe(panel); }
  if (ctx.addDisposer) ctx.addDisposer(function () { document.removeEventListener("keydown", onKey); if (sheetSize) sheetSize.disconnect(); stopTiles(); });

  function fmtTime(t0) {
    return (Math.round(t0 * 10) / 10).toFixed(1) + " / " + t("motion.seconds.n", { n: (timeline ? timeline.duration : 6).toFixed(1) });
  }

  function teardown() {
    clearTimeout(loopTimer);
    if (player) { try { player.destroy(); } catch (e) { /* already gone */ } }
    player = null; timeline = null;
  }

  /* ---- the large player ---- */
  async function mountStage(my) {
    teardown();
    releaseFrames(stageHost);
    clear(stageHost); clear(controls); clear(badgeHost);
    var c = ctx.canvas(), f = makeFrame(c.w, c.h, "ui-motion-frame");
    stageHost.appendChild(f.frame);
    var m = coverMotion(ctx), node = cloneUnique(pristine);
    f.inner.appendChild(node);
    if (m.clip || m.recipe === "none") {
      var clipState = node.dataset.coverVideo;
      var note = clipState === "attached" ? "motion.clip.preview" : clipState === "failed" ? "motion.clip.failed" : "motion.clip.missing";
      controls.appendChild(h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t(m.clip ? note : "motion.static")) })));
      return;
    }
    var poster = cloneUnique(pristine), rec = guard("motion.recommend", function () { return CS.motion.recommend(ctx.spec); }, null) || {};
    try {
      var playback = mountRecipeLoop(node, { recipe: m.recipe, seconds: m.seconds, feel: m.feel, rec: rec, reduced: reduced && !fullMotion, autoplay: !(reduced && !fullMotion) });
      timeline = playback.timeline; player = playback.player;
    } catch (e) {
      reportError("motion build", e);
      stageHost.appendChild(h("p", { class: "ui-note ui-note--warn" }, icon("triangle-alert"), h("span", { html: bidi(t("motion.failed")) })));
      return;
    }
    playBtn = h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--icon", "aria-label": t("motion.play-pause"), onclick: function () { player.toggle(); paintPlay(); } });
    scrub = h("input", {
      type: "range", class: "ui-range", min: 0, max: timeline.duration, step: 1 / 30, value: 0, "aria-label": t("motion.scrub"),
      oninput: function () { player.pause(); player.seek(+scrub.value); paintPlay(); timeLabel.textContent = fmtTime(+scrub.value); }
    });
    timeLabel = h("span", { class: "ui-time", dir: "ltr" }, fmtTime(0));
    var replay = h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--icon", "aria-label": t("motion.restart"), onclick: function () { player.seek(0); player.play(); paintPlay(); } }, icon("rotate-ccw"));
    controls.appendChild(h("div", { class: "ui-transport", dir: "ltr" }, playBtn, replay, scrub, timeLabel));
    player.onframe = function (tm) { scrub.value = tm; timeLabel.textContent = fmtTime(tm); };
    paintPlay();
    if (reduced) controls.appendChild(switchBox(t("motion.reduced"), fullMotion, function (on) { fullMotion = on; start(); }, t("motion.reduced.hint")));
    loopTimer = setTimeout(function () { if (my === gen) checkLoop(my, poster); }, 500);
  }

  function paintPlay() {
    if (!playBtn || !player) return;
    clear(playBtn);
    playBtn.appendChild(icon(player.playing ? "pause" : "play"));
  }

  async function checkLoop(my, poster) {
    clear(badgeHost);
    if (!player) return;
    badgeHost.appendChild(h("div", { class: "ui-verdict" }, h("span", { class: "ui-spinner", "aria-hidden": "true" }), h("span", {}, t("motion.loop.checking"))));
    var slideEl = cloneUnique(poster), m = coverMotion(ctx), rec = guard("motion.recommend", function () { return CS.motion.recommend(ctx.spec); }, null) || {};
    var tmp = h("div", { class: "ui-offscreen", inert: true, "aria-hidden": "true" }, slideEl, poster);
    var res = null, proof = null;
    stageHost.appendChild(tmp);
    try {
      proof = mountRecipeLoop(slideEl, { recipe: m.recipe, seconds: m.seconds, feel: m.feel, rec: rec, reduced: reduced && !fullMotion, autoplay: false });
      proof.player.seekFrame(0);
      await raf();
      if (my !== gen) return;
      var c0 = await CS.paint.toCanvas(slideEl, { scale: 0.25 });
      if (my !== gen) return;
      proof.player.seekFrame(proof.timeline.frames - 1);
      await raf();
      if (my !== gen) return;
      var c1 = await CS.paint.toCanvas(slideEl, { scale: 0.25 });
      if (my !== gen) return;
      var cp = await CS.paint.toCanvas(poster, { scale: 0.25 });
      if (my !== gen) return;
      res = CS.qa.loopCheck(c0, c1, cp);
    } catch (e) { reportError("loop check", e); }
    finally { if (proof) proof.player.destroy(); tmp.remove(); }
    if (my !== gen) return;
    clear(badgeHost);
    if (!res) { badgeHost.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("motion.loop.unavailable"))); return; }
    var onFile = ctx.exp && ctx.exp.fileLoop, ok = onFile ? onFile.ok : res.ok;   // after an export the line is about the encoded file, before it only about the screen
    badgeHost.appendChild(h("div", { class: "ui-verdict-main ui-verdict--" + (ok ? "ok" : "bad") },
      icon(ok ? "circle-check" : "circle-alert"),
      h("strong", {}, onFile ? t(ok ? "motion.loop.file.ok" : "motion.loop.file.bad") : t(res.ok ? "motion.loop.ok" : "motion.loop.bad"))));
  }

  /* ---- the tiles: each plays its own recipe on a copy of the creator's cover, only while in view, a few at a time ---- */
  function stopTiles() {
    if (watcher) { watcher.disconnect(); watcher = null; }
    tiles.forEach(function (tile) { dropLoop(tile); });
    tiles = []; scheduler = null;
  }
  function dropLoop(tile) {
    if (tile.player) { try { tile.player.destroy(); } catch (e) { /* already gone */ } }
    tile.player = null; tile.timeline = null;
  }
  function pick(tile) {
    var motion = coverMotion(ctx);
    if (tile.off || tile.failed || motion.recipe === tile.id) return;       // a tile that cannot be used is still on the keyboard's path: it only says why
    var name = msgOf(tile.label);
    if (ctx.setMotion({ recipe: tile.id, feel: tile.feel || "calm", source: "internal" })) toast(t("motion.applied", { name: name }), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  }
  /** Build the tile's loop when it takes a turn to play. A recipe the engine cannot lay out on this cover quietly says so. */
  function ensureLoop(tile) {
    if (tile.player || tile.failed || tile.off || !pristine) return !!tile.player;
    var node = cloneUnique(pristine), rec = painted.rec;
    clear(tile.inner); tile.inner.appendChild(node);
    try {
      var run = mountRecipeLoop(node, { recipe: tile.id, seconds: painted.seconds, feel: tile.feel, rec: rec, reduced: quiet(), autoplay: false });
      tile.timeline = run.timeline; tile.player = run.player; tile.last = 0;
      tile.player.onframe = function (tm) {
        if (tile.player && tile.player.playing && tm < tile.last - 0.5 && (quiet() || (scheduler && scheduler.waiting().length))) {    // the loop is over and someone waits for the turn
          Promise.resolve().then(function () { if (scheduler) scheduler.finish(tile.id); showPoster(tile); sync(); });
        }
        tile.last = tm;
      };
      return true;
    } catch (e) {
      tile.failed = true; showPoster(tile);
      tile.wrap.classList.add("is-off"); tile.button.setAttribute("aria-disabled", "true"); tile.button.dataset.state = "fit";
      tile.reasonEl.textContent = t("motion.reason.fit"); tile.reasonEl.hidden = false; tile.fitEl.hidden = true;
      tile.button.setAttribute("aria-label", msgOf(tile.label) + " · " + t("motion.reason.fit"));
      return false;
    }
  }
  /** A tile that is not playing shows the poster, the finished cover, never a frame from the middle of its story; its loop is given back. */
  function showPoster(tile) {
    dropLoop(tile); tile.manual = false;
    clear(tile.inner);
    if (pristine) tile.inner.appendChild(cloneUnique(pristine));
  }
  function sync() {
    if (!scheduler) return;
    var live = scheduler.playing();
    tiles.forEach(function (tile) {
      var on = live.indexOf(tile.id) >= 0 && !document.hidden && !quiet();
      if (on) { if (ensureLoop(tile) && !tile.player.playing) { tile.player.seek(0); tile.last = 0; tile.player.play(); } }
      else if (tile.player && !tile.manual) showPoster(tile);
    });
  }
  function retarget() { if (scheduler) scheduler.reset(); tiles.forEach(function (tile) { if (tile.visible && scheduler) scheduler.show(tile.id); }); sync(); }
  function watch() {
    scheduler = tileScheduler(phone() ? TILE_LOOPS.phone : TILE_LOOPS.desktop);
    if (typeof IntersectionObserver === "undefined") { tiles.forEach(function (tile) { if (tile.off) return; tile.visible = true; scheduler.show(tile.id); }); sync(); return; }
    watcher = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        var tile = tiles.filter(function (x) { return x.wrap === entry.target; })[0];
        if (!tile) return;
        tile.visible = entry.isIntersecting;
        if (tile.visible) scheduler.show(tile.id); else scheduler.hide(tile.id);
      });
      sync();
    }, { threshold: 0.25 });
    tiles.forEach(function (tile) { if (!tile.off) watcher.observe(tile.wrap); });
  }
  function onVisibility() { if (!el.hidden) sync(); }
  document.addEventListener("visibilitychange", onVisibility);
  if (ctx.addDisposer) ctx.addDisposer(function () { document.removeEventListener("visibilitychange", onVisibility); });

  function tileFor(entry, model) {
    var name = msgOf(entry.label), c = ctx.canvas(), f = makeFrame(c.w, c.h, "ui-mtile-frame");
    var off = !!entry.reason;
    var fit = h("small", { class: "ui-mtile-fit" }, t("motion.fit." + entry.id));
    var why = entry.reason ? h("small", { class: "ui-mtile-reason" }, t("motion.reason." + entry.reason)) : h("small", { class: "ui-mtile-reason", hidden: true });
    var meta = h("span", { class: "ui-mtile-meta" }, h("span", { class: "ui-mtile-name" }, h("strong", {}, name), entry.suggested ? icon("sparkles", "ui-mtile-star") : null, entry.chosen ? icon("circle-check", "ui-mtile-check") : null),
      entry.suggested ? h("span", { class: "ui-mtile-why" }, pill(t("motion.recommended"), "ok", "sparkles")) : null, off ? null : fit, why);
    var button = h("button", { type: "button", class: "ui-mtile", "aria-pressed": String(entry.chosen), "aria-disabled": off ? "true" : null, dataset: { recipe: entry.id, state: off ? entry.reason : entry.suggested ? "suggested" : "ok" },
      "aria-label": name + (off ? " · " + t("motion.reason." + entry.reason) : (entry.suggested ? " · " + t("motion.recommended") : "") + " · " + t("motion.fit." + entry.id)), onclick: function () { pick(tile); } }, f.frame, meta);
    var wrap = h("div", { class: "ui-mtile-wrap" + (off ? " is-off" : "") + (entry.chosen ? " is-chosen" : "") }, button);
    var tile = { id: entry.id, off: off, label: entry.label, feel: entry.feel, wrap: wrap, button: button, inner: f.inner, reasonEl: why, fitEl: fit, player: null, timeline: null, visible: false, failed: false, last: 0 };
    if (!off) f.inner.appendChild(cloneUnique(pristine));            // the poster until the tile takes its turn
    if (quiet() && !off && entry.id !== "none") {
      wrap.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--icon ui-mtile-play", "aria-label": t("motion.tile.play", { name: name }), title: t("motion.tile.play", { name: name }), onclick: function () {
        if (!ensureLoop(tile)) return;
        tile.manual = true; tile.player.seek(0); tile.last = 0; tile.player.play();
      } }, icon("play")));
    }
    return tile;
  }

  function paintGallery() {
    stopTiles(); releaseFrames(gridHost); releaseFrames(offHost);
    clear(gridHost); clear(offHost); clear(infoHost); clear(suggestHost); suggestHost.hidden = true;
    var m = coverMotion(ctx);
    if (m.clip) {
      infoHost.appendChild(h("div", { class: "ui-label" }, t("motion.seconds")));
      infoHost.appendChild(h("p", { class: "ui-note" }, t("motion.seconds.n", { n: m.seconds })));
      return;
    }
    var preset = ctx.preset(), spec = ctx.spec, brand = ctx.brand;
    var compose = CS.core && CS.core.compose, motionApi = CS.motion || {};
    var onPresenter = !!(compose && compose.presenterCover && guard("motion.presenter", function () { return compose.presenterCover(spec, brand); }, false));
    var presetId = onPresenter && motionApi.presenter ? guard("motion.preset", function () { return motionApi.presenter.presetIdOf(spec, brand); }, "") : "";
    var engine = guard("motion.recommend", function () { return CS.motion.recommend(spec, brand); }, null);
    var recipes = guard("motion.list", function () { return CS.motion.list({ shippedOnly: true, all: true }); }, []).filter(function (r) { return r.id !== "none"; });
    recipes.push({ id: "none", label: { ar: "من غير حركة", en: "No motion" }, feel: "calm" });
    // A proposal names a shipped recipe (anything else is ignored: it is advice that cannot be followed).
    var proposal = m.proposal && m.proposal.why && m.proposal.recipe !== "none" && recipes.some(function (r) { return r.id === m.proposal.recipe; }) ? { recipe: m.proposal.recipe, why: { ar: m.proposal.why, en: m.proposal.why } } : null;
    var excluded = onPresenter ? guard("motion.excluded", function () { return CS.core.registry.getPreset(presetId).motion.presenterExcluded || []; }, []) : [];
    var inspect = motionApi.inspect ? guard("motion.inspect", function () { return motionApi.inspect(pristine); }, { number: true, presenter: true }) : { number: true, presenter: true };
    function modelFor(rec) { return galleryModel({ recipes: recipes, allowed: preset && preset.motion && preset.motion.allowed, onPresenter: onPresenter, excluded: excluded, inspect: inspect, rec: rec, current: m.recipe || "none" }); }
    // The designer's own proposal is what is marked; when the cover cannot use it, or there is none, the engine's suggestion for the cover.
    var model = modelFor(proposal || engine);
    if (proposal && !model.tiles.some(function (x) { return x.suggested; })) model = modelFor(engine);
    painted = { rec: engine || {}, seconds: m.seconds || 6, model: model, proposal: JSON.stringify(m.proposal || null) };
    var lead = model.tiles.filter(function (x) { return x.suggested; })[0];
    if (lead) { suggestHost.hidden = false; suggestHost.appendChild(icon("lightbulb")); suggestHost.appendChild(h("span", {}, h("strong", {}, t("motion.recommended") + " · " + msgOf(lead.label)), " — ", h("span", { html: bidi(msgOf(lead.why)) }))); }
    var first = true;
    model.tiles.forEach(function (entry) {
      var tile = tileFor(entry, model);
      if (entry.reason && first) { first = false; offHost.appendChild(h("h3", { class: "ui-h3 ui-mtiles-off-title" }, t("motion.off.title"))); offHost.appendChild(h("div", { class: "ui-mtiles ui-mtiles--off", role: "group" })); }
      (entry.reason ? offHost.lastChild : gridHost).appendChild(tile.wrap);
      tiles.push(tile);
    });
    if (m.recipe !== "none") {
      infoHost.appendChild(h("div", { class: "ui-label" }, t("motion.seconds")));
      infoHost.appendChild(segmented([{ value: "5", label: t("motion.seconds.n", { n: 5 }) }, { value: "6", label: t("motion.seconds.n", { n: 6 }) }], String(m.seconds || 6), function (v) { ctx.setMotion({ seconds: +v }); }));
      infoHost.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("motion.poster-first")));
    }
    watch();
  }

  /** A choice only moves the mark and the large player; the tiles keep their place, their scroll and their loops. */
  function markChosen() {
    var current = coverMotion(ctx).recipe || "none";
    tiles.forEach(function (tile) {
      var on = tile.id === current;
      tile.button.setAttribute("aria-pressed", String(on)); tile.wrap.classList.toggle("is-chosen", on);
      var nameEl = tile.button.querySelector(".ui-mtile-name"), mark = nameEl && nameEl.querySelector(".ui-mtile-check");
      if (on && !mark && nameEl) nameEl.appendChild(icon("circle-check", "ui-mtile-check")); else if (!on && mark) mark.remove();
    });
  }

  async function start() {
    var my = ++gen;
    teardown(); stopTiles();
    releaseFrames(stageHost); clear(stageHost); clear(controls); clear(badgeHost);
    if (coverMotion(ctx).clip) paintGallery();                // a clip cover has no recipes: its length is shown at once
    var first = ctx.slides()[0];
    if (!first) return;
    var c = ctx.canvas(), f = makeFrame(c.w, c.h, "ui-motion-frame is-loading");
    stageHost.appendChild(f.frame);
    var r;
    try { r = await ctx.renderFresh(0, "thumb"); }
    catch (e) { if (my === gen) { reportError("motion render", e); f.frame.classList.add("is-failed"); } return; }
    if (my !== gen) { r.el.remove(); return; }
    pristine = r.el;
    await mountStage(my);
    if (my !== gen) return;
    paintGallery();
    measure();
  }

  ctx.bus.on("spec", function (d) {
    var motionChanged = d.path === "/cover/motion" || d.slides === "all" || d.structure || (d.slides && d.slides.indexOf((ctx.slides()[0] || {}).id) >= 0);
    if (!motionChanged) return;
    if (el.hidden) { stale = true; return; }
    var m = coverMotion(ctx);
    if (d.path === "/cover/motion" && pristine && painted && painted.seconds === (m.seconds || 6) && !m.clip && !d.structure && d.slides !== "all") {
      ++gen; markChosen(); mountStage(gen);                    // only the recipe changed
      if (painted.proposal !== JSON.stringify(m.proposal || null)) paintGallery();    // a proposal that arrives now repaints the suggestion and its mark
      return;
    }
    stale = false; start();
  });

  return {
    el: el,
    show: function () { if (stale) { start(); stale = false; } else { retarget(); } },
    hide: function () { teardown(); gen++; if (scheduler) scheduler.reset(); tiles.forEach(function (tile) { dropLoop(tile); }); releaseFrames(stageHost); clear(stageHost); stale = true; }
  };
}

  /* ---- file: screens/copy.js ---- */
/* ui/screen-copy.js · the post caption (with the 125-character fold), hashtags, per-slide captions and alt text, each with Copy. */

// A native text control cannot contain <bdi>. Keep a Latin title's colon on the same side
// as the title, and leave the stored caption, counters and copied text free of display marks.
function captionDisplay(value) { return String(value || "").replace(/([A-Za-z0-9]):(?=\s*[\u0600-\u06ff])/g, "$1:\u200e"); }
function captionValue(value) { return String(value || "").replace(/:\u200e/g, ":"); }
function charCount(s) { return Array.from(captionValue(s)).length; }

function ensureLen(arr, n) {
  var out = (arr || []).slice(0, n);
  while (out.length < n) out.push("");
  return out;
}

function CopyScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--copy", dataset: { csScreen: "copy" }, "aria-labelledby": "ui-h-copy" });
  var host = h("div", { class: "ui-copy" });
  var stale = true;
  var foldView = null, totalMeter = null;

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-copy" }, t("copy.title")), h("p", { class: "ui-lede" }, t("copy.lede"))));
  el.appendChild(host);

  function cp() { return ctx.spec.captionPack || {}; }
  function plug() { return ctx.plugin || { caption: { defaultChars: [300, 900], firstLineMaxChars: 125 }, hashtags: { max: 5 }, perSlideCaption: { maxChars: 100 }, alt: { targetMaxChars: 300, hardMaxChars: 1000 } }; }

  function copyBtn(getText, label, cls) {
    return h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm" + (cls ? " " + cls : ""), onclick: function () { copyWithFeedback(getText(), label); } }, icon("copy"), t("common.copy"));
  }

  function counter(n, lo, hi, hard) {
    var kind = hard && n > hard ? "bad" : n < lo || n > hi ? "warn" : "ok";
    return h("span", { class: "ui-meter ui-meter--" + kind, dir: "ltr" }, h("span", { class: "ui-meter-n" }, U.uiNumber(n)), h("span", { class: "ui-meter-max" }, "/" + U.uiNumber(hi)));
  }

  /* ---- caption ---------------------------------------------------------------------------------------------- */
  function captionSection() {
    var p = plug().caption;
    var fields = [["firstLine", "copy.firstLine", 2200, 1], ["keywordLine", "copy.keywordLine", 2200, 1], ["body", "copy.body", 2200, 3], ["cta", "copy.cta", 600, 1]];
    var editors = fields.map(function (f) {
      var key = f[0];
      var id = uid("c");
      var ta = h("textarea", {
        class: "ui-input ui-text", id: id, rows: f[3], maxlength: f[2], dir: "auto", spellcheck: "false", dataset: { field: key },
        "aria-label": t(f[1])
      });
      ta.value = captionDisplay(cp()[key]);
      var meterHost = h("span", {});
      function paint() {
        clear(meterHost);
        var n = charCount(ta.value);
        if (key === "firstLine") meterHost.appendChild(counter(n, 0, p.firstLineMaxChars, 0));
        else meterHost.appendChild(h("span", { class: "ui-meter ui-meter--ok", dir: "ltr" }, h("span", { class: "ui-meter-n" }, U.uiNumber(n))));
      }
      ta.addEventListener("input", function () { autosize(ta); paint(); });
      ta.addEventListener("change", function () { var patch = {}; patch[key] = cleanText(ta.value); ctx.setCaption(patch); ta.value = captionDisplay(patch[key]); ctx.runTextQa(); paintFold(); });
      requestAnimationFrame(function () { autosize(ta); });
      paint();
      return h("div", { class: "ui-field" }, h("div", { class: "ui-field-head" }, h("label", { class: "ui-label", for: id }, t(f[1])), meterHost), ta,
        key === "firstLine" ? h("p", { class: "ui-hint" }, t("copy.firstLine.hint", { n: p.firstLineMaxChars })) : key === "keywordLine" ? h("p", { class: "ui-hint" }, t("copy.keywordLine.hint")) : null);
    });
    foldView = h("div", { class: "ui-foldview" });
    totalMeter = h("div", { class: "ui-copy-total" });
    var head = h("div", { class: "ui-row ui-row--between" }, h("h2", { class: "ui-h2" }, t("copy.caption")),
      h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { csAction: "copy-caption" }, onclick: function () { copyWithFeedback(assembled(), t("copy.caption")); } }, icon("copy"), t("copy.copy-all")));
    paintFold();
    return h("div", { class: "ui-card" }, head, editors, totalMeter, foldView);
  }

  function assembled() { return guard("assembleCaption", function () { return CS.core.spec.assembleCaption(ctx.spec); }, ""); }

  function paintFold() {
    if (!foldView) return;
    var p = plug().caption;
    var full = assembled();
    var chars = Array.from(full);
    var total = chars.length;
    clear(totalMeter);
    totalMeter.appendChild(h("span", { class: "ui-label" }, t("copy.total")));
    totalMeter.appendChild(counter(total, p.defaultChars[0], p.defaultChars[1], 2200));
    totalMeter.appendChild(h("span", { class: "ui-hint" }, t("copy.total.hint", { lo: p.defaultChars[0], hi: p.defaultChars[1] })));
    clear(foldView);
    if (!total) { foldView.appendChild(h("p", { class: "ui-hint" }, t("copy.empty"))); return; }
    var fold = p.firstLineMaxChars;
    var head = chars.slice(0, fold).join(""), tail = chars.slice(fold).join("");
    foldView.appendChild(h("div", { class: "ui-label" }, t("copy.fold.title")));
    foldView.appendChild(h("p", { class: "ui-fold-text", dir: "auto" },
      h("span", { class: "ui-fold-visible", html: bidi(head) }),
      tail ? [h("span", { class: "ui-fold-mark", title: t("copy.fold.mark") }, t("copy.fold.mark")), h("span", { class: "ui-fold-hidden", html: bidi(tail) })] : null));
  }

  /* ---- hashtags --------------------------------------------------------------------------------------------- */
  function hashtagSection() {
    var max = plug().hashtags.max;
    var tags = (cp().hashtags || []).slice();
    var chips = h("div", { class: "ui-chips ui-chips--tags" });
    var err = h("p", { class: "ui-hint ui-hint--bad", hidden: true }, "");
    var input = h("input", { class: "ui-input", type: "text", dir: "auto", maxlength: 61, placeholder: t("copy.tags.add"), "aria-label": t("copy.tags.add") });
    function add() {
      var v = input.value.trim().replace(/^#*/, "#");
      if (v === "#") return;
      if (!/^#[^ \t\n\r\u00A0#]{1,60}$/.test(v)) { err.textContent = t("copy.tags.invalid"); err.hidden = false; return; }
      if (tags.indexOf(v) >= 0) { err.textContent = t("copy.tags.duplicate"); err.hidden = false; return; }
      if (tags.length >= max) { err.textContent = t("copy.tags.max", { n: max }); err.hidden = false; return; }
      err.hidden = true;
      tags.push(v);
      input.value = "";
      commit();
    }
    function remove(i) { tags.splice(i, 1); commit(); }
    function commit() { ctx.setCaption({ hashtags: tags.slice() }); ctx.runTextQa(); paintTags(); paintFold(); }
    function paintTags() {
      clear(chips);
      tags.forEach(function (tg, i) {
        chips.appendChild(h("span", { class: "ui-tag" }, h("bdi", { dir: "auto" }, tg), h("button", { type: "button", "aria-label": t("common.delete") + " " + tg, onclick: function () { remove(i); } }, icon("x"))));
      });
      if (!tags.length) chips.appendChild(h("span", { class: "ui-hint" }, t("copy.tags.none")));
    }
    input.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); } });
    paintTags();
    return h("div", { class: "ui-card" },
      h("div", { class: "ui-row ui-row--between" }, h("h2", { class: "ui-h2" }, t("copy.tags")), h("span", { class: "ui-meter ui-meter--" + (tags.length > max ? "bad" : "ok"), dir: "ltr" }, U.uiNumber(tags.length + "/" + max))),
      h("p", { class: "ui-hint" }, t("copy.tags.hint")),
      chips,
      h("div", { class: "ui-row" }, input, h("button", { type: "button", class: "ui-btn ui-btn--secondary", onclick: add }, icon("plus"), t("common.add")), copyBtn(function () { return tags.join(" "); }, t("copy.tags"))),
      err);
  }

  /* ---- per slide --------------------------------------------------------------------------------------------- */
  function perSlideSection() {
    var n = ctx.slides().length;
    var per = ensureLen(cp().perSlide, n), alt = ensureLen(cp().alt, n);
    var p = plug();
    var rows = h("div", { class: "ui-persl" });
    ctx.slides().forEach(function (s, i) {
      var f = ctx.slideFrame(s.id, "ui-mini-frame");
      var cap = h("input", {
        class: "ui-input", type: "text", maxlength: 300, dir: "auto", "aria-label": t("copy.per") + " " + U.uiNumber(i + 1),
        onchange: function () { var a = ensureLen(cp().perSlide, n); a[i] = cleanText(cap.value); ctx.setCaption({ perSlide: a }); ctx.runTextQa(); paintCap(); }
      });
      cap.value = captionDisplay(per[i]);
      var capMeter = h("span", {});
      function paintCap() { clear(capMeter); capMeter.appendChild(counter(charCount(cap.value), 0, p.perSlideCaption.maxChars, 0)); }
      cap.addEventListener("input", paintCap);
      paintCap();
      var altEl = h("textarea", {
        class: "ui-input ui-text", rows: 2, maxlength: 1000, dir: "auto", "aria-label": t("copy.alt") + " " + U.uiNumber(i + 1),
        onchange: function () { var a = ensureLen(cp().alt, n); a[i] = cleanText(altEl.value); ctx.setCaption({ alt: a }); ctx.runTextQa(); paintAlt(); }
      });
      altEl.value = captionDisplay(alt[i]);
      var altMeter = h("span", {});
      function paintAlt() { clear(altMeter); altMeter.appendChild(counter(charCount(altEl.value), 0, p.alt.targetMaxChars, p.alt.hardMaxChars)); }
      altEl.addEventListener("input", function () { autosize(altEl); paintAlt(); });
      paintAlt();
      requestAnimationFrame(function () { autosize(altEl); });
      rows.appendChild(h("article", { class: "ui-persl-row", dataset: { sid: s.id } },
        h("div", { class: "ui-persl-thumb" }, f.frame, h("span", { class: "ui-persl-n", dir: "ltr" }, U.uiNumber(i + 1))),
        h("div", { class: "ui-persl-fields" },
          h("div", { class: "ui-field" }, h("div", { class: "ui-field-head" }, h("span", { class: "ui-label" }, t("copy.per")), capMeter, copyBtn(function () { return captionValue(cap.value); }, t("copy.per"))), cap),
          h("div", { class: "ui-field" }, h("div", { class: "ui-field-head" }, h("span", { class: "ui-label" }, t("copy.alt")), altMeter, copyBtn(function () { return captionValue(altEl.value); }, t("copy.alt"))), altEl))));
    });
    return h("div", { class: "ui-card" },
      h("div", { class: "ui-row ui-row--between" }, h("h2", { class: "ui-h2" }, t("copy.persl")),
        h("div", { class: "ui-row" },
          copyBtn(function () { return lines(cp().perSlide); }, t("copy.per-all")),
          copyBtn(function () { return lines(cp().alt); }, t("copy.alt-all")))),
      h("p", { class: "ui-hint" }, t("copy.persl.hint")),
      rows);
  }

  /** "NN: text" lines with Western digits, the same format as the kit's text files. */
  function lines(list) {
    return (list || []).map(function (x, i) { return pad2(i + 1) + ": " + (x || ""); }).join("\n");
  }

  function build() {
    releaseFrames(host);
    clear(host);
    var final = ctx.config && ctx.config.finalAlt;
    if (final && !ctx.dirty) {
      host.appendChild(h("details", { class: "ui-card" }, h("summary", {}, t("copy.finalAlt")),
        h("p", {}, final.whole), final.slides.map(function (line, i) {
          return h("p", {}, t("slide.n", { n: i + 1 }) + " · " + line);
        })));
    }
    [captionSection(), hashtagSection(), perSlideSection()].forEach(function (s) { host.appendChild(s); });
    stale = false;
  }

  ctx.bus.on("spec", function (d) {
    if (d.path && d.path.indexOf("/captionPack") === 0) return;      // our own edits: leave the form alone
    stale = true;
    if (!el.hidden) build();
  });

  return {
    el: el,
    show: function () { if (stale) build(); paintFold(); },
    hide: function () { releaseFrames(host); stale = true; }
  };
}

  /* ---- file: exportflow.js ---- */
(function () {
var U = CS.ui._;
var guardAsync = U.guardAsync;
var serializeSource = CS.ui.serializeSource;
/* brandbook/exportflow.js · the export operations behind the Export screen: publishing kit, single files and the progress state.
 * Everything is derived from the spec by CS.export; the Studio only gates, reports progress and saves. */

var EXPORT_ERRORS = ["E_ENCODER_UNSUPPORTED", "E_DEP_LOAD", "E_PAINT_TAINTED", "E_PAINT_UNSUPPORTED", "E_FONT_MISSING", "E_FIT_OVERFLOW"];
var PROGRESS_KEYS = { prepare: "prepare", frames: "mp4", video: "documents", mp4: "mp4", slides: "png", pdf: "documents", qa: "checks", zip: "archive", kit: "kit" };


/**
 * What the kit holds, in plain words and judged only by what the export itself measured (no check of its own): the slides, the cover video, the caption and the alt text.
 * Wording and order follow the pre-publish card (data/publish-card.json: slides-count, video-missing, video-bad, caption-missing, alt-missing). A failed item
 * carries what to do; a cover video that does not loop also carries the one-tap way out, the still cover.
 * -> { ok, items: [{ id, ok, text, fix, action }] }
 */
function kitSummary(spec, kit, o) {
  o = o || {};
  var files = (kit && kit.files) || [], skipped = (kit && kit.skipped) || [], results = (kit && kit.report && kit.report.results) || [], items = [];
  var motion = spec.cover && spec.cover.motion, wantsVideo = o.video !== false && !!(motion && (motion.clip || motion.recipe !== "none") && spec.format !== "single" && spec.compat?.mp4 !== "off");
  var pngs = files.filter(function (f) { return /^3x4\/.+\.png$/.test(f.path); }), crops = files.filter(function (f) { return /^4x5\/.+\.jpe?g$/.test(f.path); });
  var want = (spec.slides || []).length, size = function (f) { return f && f.w ? f.w + "×" + f.h : ""; };
  var slidesOk = pngs.length === want && want > 0;
  items.push({ id: "slides", ok: slidesOk, text: slidesOk ? t("export.made.slides", { n: want, size: size(pngs[0]) }) + (crops.length ? t("export.made.slides.crop", { size: size(crops[0]) }) : "") :
    t("export.made.slides.bad", { want: want, have: pngs.length }), fix: slidesOk ? "" : t("export.made.fix.redo") });
  var video = files.filter(function (f) { return f.path === "3x4/01-cover.mp4"; })[0];
  var bad = results.filter(function (r) { return /^V1\./.test(r.rule || "") && r.sev === "BLOCK" && !r.overridden; });
  if (!wantsVideo) items.push({ id: "video", ok: true, off: true, text: t("export.made.video.off") });
  else if (!video || skipped.some(function (k) { return k.path === "3x4/01-cover.mp4"; })) items.push({ id: "video", ok: false, text: t("export.made.video.missing"), fix: t("export.made.fix.video"), action: "still" });
  else if (bad.length) items.push({ id: "video", ok: false, text: t("export.made.video.bad", { why: o.finding ? o.finding(bad[0]) : msgOf(bad[0].msg) }), fix: t("export.made.fix.video"), action: "still" });
  else items.push({ id: "video", ok: true, caution: unmeasured(kit), text: t(fileChecked(kit) ? "export.made.video.ok" : "export.made.video.made") });   // a file that could not be read back is drawn as a caution, not as a green line
  var caption = kitText("caption", spec), alt = kitText("alt", spec).replace(/^\d+:/gm, "").trim();   // the text the kit writes into caption.txt and alt-text.txt (alt-text.txt labels each line)
  items.push({ id: "caption", ok: !!caption, text: caption ? t("export.made.caption", { chars: Array.from(caption).length }) : t("export.made.caption.bad"), fix: caption ? "" : t("export.made.fix.caption") });
  items.push({ id: "alt", ok: !!alt, text: alt ? t("export.made.alt") : t("export.made.alt.bad"), fix: alt ? "" : t("export.made.fix.alt") });
  var ok = items.every(function (x) { return x.ok; });
  return { ok: ok, caution: ok && items.some(function (x) { return x.caution; }), items: items };   // caution: the kit is fit to download, but a line could not be proven (the header says so instead of the green tick)
}

/** The text of one of the kit's text files (CS.export.text.caption or .alt), exactly as the kit writes it; empty when it is empty or cannot be made. */
function kitText(name, spec) {
  try { return new TextDecoder().decode(CS.export.text[name](spec).bytes).trim(); } catch (e) { return ""; }
}

/** Was the cover video measured from the encoded file itself (its first frame decoded and compared with the poster)? Only then may the card say it was checked. */
function fileChecked(kit) {
  var infos = (kit && kit.video) || [];
  return infos.length > 0 && infos.every(function (v) { return v.loop && v.loop.source === "file" && !v.loop.jpegUnread; });
}

/** Did the exporter try to measure the encoded file and fail (it fell back to the numbers of the painted canvas, or the 4:5 file's reading against its JPEG failed)? */
function unmeasured(kit) {
  return ((kit && kit.video) || []).some(function (v) { return v.loop && (v.loop.source === "canvas" || v.loop.jpegUnread); });
}

function attachExport(ctx) {
  var videoChosen = false;
  function wantsVideo() {
    var spec = ctx.spec, motion = spec.cover?.motion;
    return !(ctx.config && ctx.config.stillCover) && !!(motion && (motion.clip || motion.recipe !== "none") && spec.format !== "single" && spec.compat?.mp4 !== "off");
  }
  ctx.exp = { running: false, done: 0, total: 0, label: "", ctrl: null, last: null, caps: null,
    options: { video: wantsVideo(), variants4x5: true, pdf: true, source: false } };
  function note(progress) { ctx.bus.emit("export", { progress: !!progress }); }
  function outcome(extra) { return Object.assign({ at: Date.now(), saved: [], declined: [], failed: [], skipped: [] }, extra); }
  function refused(reason) { return { mode: "downloads", saved: [], declined: [], failed: [{ name: "kit", error: reason }] }; }

  function exportCtx(signal) {
    return {
      brand: ctx.brand, assets: ctx.assets, dialect: U.dialect(), signal: signal,
      sourceHtml: function () { return serializeSource(); },
      onProgress: function (p) {
        ctx.exp.done = p.done; ctx.exp.total = p.total;
        ctx.exp.label = t("export.job." + (PROGRESS_KEYS[p.label] || PROGRESS_KEYS[p.job] || "kit"));
        note(true);
      }
    };
  }

  ctx.exportCaps = function () {
    if (!ctx.exp.caps) ctx.exp.caps = guardAsync("export.capabilities", function () { return CS.export.capabilities(); }, null).then(function (c) {
      ctx.exp.capsValue = c; ctx.exp.capsChecked = true; note(); return c;
    });
    return ctx.exp.caps;
  };

  ctx.deliveryMode = function () {
    if (ctx.caps.downloads) return "host";
    var anchor = "download" in document.createElement("a") && typeof URL !== "undefined" && typeof URL.createObjectURL === "function";
    try {
      var frame = window.frameElement;
      if (frame && frame.hasAttribute("sandbox") && !frame.sandbox.contains("allow-downloads")) anchor = false;
    } catch (e) { /* An isolated host may hide its frame. The browser handles the download request. */ }
    if (anchor) return "browser";
    if (ctx.exp.capsValue?.webShareFiles) return "share";
    return !ctx.exp.capsChecked || (ctx.caps.downloads === null && window.claude) ? "pending" : "none";
  };

  ctx.videoIssue = function () {
    var sp = ctx.spec, m = sp.cover && sp.cover.motion, caps = ctx.exp.capsValue;
    if (m?.clip && !CS.export.mp4?.clip?.hasFile(m.clip.file)) return "clip";
    if (ctx.config && ctx.config.stillCover || sp.format === "single" || !m || (!m.clip && m.recipe === "none") || sp.compat?.mp4 === "off") return "motion";
    if (!m.clip && m.source === "external") return "external";
    if (caps && (caps.videoEncoder === false || caps.h264 === false)) return m.clip ? "clip-encoder" : "encoder";
    return "";
  };

  ctx.exportReadiness = function (options) {
    var sp = ctx.spec, approvals = sp.approvals || {}, opts = options || ctx.exp.options;
    var script = !!approvals.script;
    var design = U.designApproval(ctx).ok;
    var blockers = ctx.blockers().filter(function (r) { return opts.video !== false || !(/^V1\./.test(r.rule || "") || /\.mp4$/.test(r.el || "")); }), delivery = ctx.deliveryMode(), video = ctx.videoIssue();
    var pending = ctx.qa.running || ctx.qa.stale || !ctx.qa.all;
    var reason = !script ? "script" : !design ? "design" : blockers.length ? "blocked" : ctx.qa.failed ? "qa-failed" :
      pending || !ctx.exp.capsChecked || delivery === "pending" ? "checking" : delivery === "none" ? "delivery" :
      (opts.video || sp.cover?.motion?.clip) && video ? video : "";
    return { ok: !reason, reason: reason, script: script, design: design, blockers: blockers, delivery: delivery, pending: pending, video: video };
  };

  function clearFiles() {
    ctx.qa.fileFindings = [];
    ctx.exp.prepared = null; ctx.exp.made = null; ctx.exp.fileLoop = null;
    if (ctx.exp.last?.reason === "ready-to-share") ctx.exp.last = null;
  }

  ctx.setExportOption = function (key, on) {
    if (ctx.exp.running || ctx.exp.options[key] === on) return;
    if (key === "video") videoChosen = true;
    ctx.exp.options[key] = on; clearFiles(); ctx.bus.emit("qa", { kind: "options" }); note();
  };
  ctx.bus.on("spec", function (d) {
    if (!videoChosen) ctx.exp.options.video = wantsVideo();
    if ((d.origin === "qa" && !d.layout) || d.origin === "export" || d.origin === "save") return;
    clearFiles();
  });

  /** Retain the last refusal, error or cancellation when the progress indicator disappears. */
  async function job(label, fn) {
    if (ctx.exp.running) return null;
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    ctx.exp.running = true; ctx.exp.ctrl = ctrl; ctx.exp.done = 0; ctx.exp.total = 0; ctx.exp.label = label;
    ctx.exp.last = null; ctx.exp.prepared = null; ctx.exp.made = null; ctx.exp.fileLoop = null; note();
    try {
      return await fn(exportCtx(ctrl && ctrl.signal), ctrl && ctrl.signal);
    } catch (e) {
      var code = e && e.code;
      ctx.exp.last = outcome({ reason: code === "E_ABORTED" ? "cancelled" : EXPORT_ERRORS.indexOf(code) >= 0 ? code : "error", code: code });
      if (code !== "E_ABORTED") { reportError("export", e); CS.emit("cs:export-error", { code: code || "E_USAGE", message: String((e && e.message) || e) }); }
      return null;
    } finally {
      ctx.exp.running = false; ctx.exp.ctrl = null; note();
    }
  }

  ctx.cancelExport = function () { if (ctx.exp.ctrl) ctx.exp.ctrl.abort(); };

  async function saveFiles(files, mode, skipped, onSaved) {
    var res = await CS.export.save(files, { mode: mode, onStatus: function () { ctx.exp.label = t("export.job.save"); note(true); } });
    ctx.exp.last = outcome(Object.assign({}, res, { skipped: skipped || [] }));
    if ((res.saved || []).length) {
      toast(t(res.mode === "anchor" ? "export.download-requested" : "export.saved", { n: res.saved.length }), "ok");
      if (onSaved) onSaved();
    }
    CS.emit("cs:export-done", { files: files.map(function (f) { return { path: f.path || f.name, bytes: f.bytes ? f.bytes.length : 0 }; }) });
    note(); return res;
  }

  async function deliver(files, saveOpts, skipped, onSaved) {
    var list = Array.isArray(files) ? files : [files], mode = saveOpts?.mode || "auto";
    if (ctx.deliveryMode() === "share" || (mode === "share" && ctx.exp.capsValue?.webShareFiles)) {
      // Encoding can outlast a user gesture. The share sheet opens on a fresh tap after the files are ready.
      ctx.exp.prepared = { list: list, skipped: skipped, onSaved: onSaved };
      ctx.exp.last = outcome({ reason: "ready-to-share" }); note();
      return { mode: "share", saved: [], declined: [], failed: [] };
    }
    return saveFiles(list, mode, skipped, onSaved);
  }
  ctx.sharePrepared = function () {
    var p = ctx.exp.prepared;
    if (p) return job(t("export.job.save"), function () { return saveFiles(p.list, "share", p.skipped, p.onSaved); });
  };

  /** The public controller and the button use exactly the same explicit approvals and findings. */
  ctx.exportKit = async function (options) {
    var opts = Object.assign({}, ctx.exp.options, options || {});
    if (ctx.exp.running) return refused("busy");
    return await job(t("export.job.kit"), async function (ectx, signal) {
      var state = ctx.exportReadiness(opts);
      if (state.script && state.design) {
        await ctx.exportCaps();
        if (state.pending) await ctx.runQa();
        state = ctx.exportReadiness(opts);
      }
      if (!state.ok) {
        ctx.exp.last = outcome({ reason: "preflight" });
        return refused(state.reason);
      }
      var spec = ctx.spec, generation = ctx.qa.generation;
      var kit = await CS.export.kit(spec, ectx, Object.assign({}, opts, { zip: true, dialect: U.dialect(), onProgress: ectx.onProgress, signal: signal }));
      if (signal?.aborted) throw new CS.CSError("E_ABORTED", "cancelled");
      if (ctx.qa.generation !== generation) { ctx.exp.last = outcome({ reason: "changed" }); return refused("changed"); }
      if (!kit?.report || !Array.isArray(kit.report.results)) {
        ctx.exp.last = outcome({ reason: "qa-failed" }); return refused("qa-failed");
      }
      var blocks = kit.report.results.filter(function (r) { return r.sev === "BLOCK" && !r.overridden; });
      if (kit.report.status === "block" && !blocks.length) { ctx.exp.last = outcome({ reason: "qa-failed" }); return refused("qa-failed"); }
      ctx.qa.fileFindings = kit.report.results;
      ctx.exp.made = kitSummary(spec, kit, { video: opts.video, finding: ctx.findingText });
      ctx.exp.fileLoop = fileChecked(kit) ? { ok: !kit.report.results.some(function (r) { return r.rule === "V1.loop" && r.sev === "BLOCK" && !r.overridden; }), at: Date.now() } : null;   // what the Motion screen says about the loop after an export
      ctx.bus.emit("qa", { kind: "files" });
      if (blocks.length) {
        ctx.exp.last = outcome({ reason: "pack", blockers: blocks, skipped: kit.skipped || [] });
        return refused("export-qa");
      }
      ctx.exp.done = 0; ctx.exp.total = 0; ctx.exp.label = t("export.job.save"); note(true);
      return deliver(kit.zip ? [kit.zip] : kit.files, null, kit.skipped, function () {
        if (ctx.qa.generation !== generation) return;
        ctx.commit(function (sp) {
          return Object.assign({}, sp, { checkpoint: "exported", qa: { status: kit.report.status, runAt: kit.report.createdAt || isoNow(),
            engine: kit.report.engine || CS.version, results: kit.report.results.slice(0, 400) } });
        }, { layout: false, slides: [], origin: "export" });
      });
    }) || refused("export-failed");
  };

  /** Rerender a previously refused set of files, for example after reconnecting the video library. */
  ctx.retryFileChecks = function () {
    if (!ctx.exp.running && ctx.qa.fileFindings?.some(function (r) { return r.sev === "BLOCK" && !r.overridden; })) {
      clearFiles(); ctx.bus.emit("qa", { kind: "retry" }); return ctx.exportKit();
    }
  };

  /** Single-file exports: png | png-one | jpeg | mp4 | mp4-4x5 | pdf | source | text:<name> | photos. */
  ctx.exportFiles = async function (kind, o) {
    o = o || {};
    var spec = ctx.spec;
    return job(t("export.job." + kind.split(":")[0]), async function (ectx, signal) {
      await ctx.exportCaps();
      if (ctx.deliveryMode() === "none") { ctx.exp.last = outcome({ reason: "delivery" }); return null; }
      var files, saveOpts;
      if (kind === "png" || kind === "photos") {
        files = await CS.export.slides(spec, ectx, { format: "png", onProgress: ectx.onProgress, signal: signal });
        if (kind === "photos") {
          if (spec.cover && spec.cover.motion && spec.cover.motion.recipe !== "none" && o.video !== false) {
            try { files.unshift(await CS.export.cover(spec, ectx, { variant: "3x4", onProgress: ectx.onProgress, signal: signal })); }
            catch (e) { if (e && e.code === "E_ABORTED") throw e; toast(t("export.video.skipped"), "warn"); }
          }
          saveOpts = { mode: ctx.exp.capsValue?.webShareFiles ? "share" : "auto" };
        }
      } else if (kind === "png-one") files = await CS.export.slides(spec, ectx, { format: "png", only: [o.slideId || ctx.sel], onProgress: ectx.onProgress, signal: signal });
      else if (kind === "jpeg") files = await CS.export.slides(spec, ectx, { format: "jpeg4x5", onProgress: ectx.onProgress, signal: signal });
      else if (kind === "mp4") files = [await CS.export.cover(spec, ectx, { variant: "3x4", onProgress: ectx.onProgress, signal: signal })];
      else if (kind === "mp4-4x5") files = [await CS.export.cover(spec, ectx, { variant: "4x5", onProgress: ectx.onProgress, signal: signal })];
      else if (kind === "pdf") {
        var pages = await CS.export.slides(spec, ectx, { format: "png", onProgress: ectx.onProgress, signal: signal });
        files = [await CS.export.pdf(pages, { title: U.postTitle(spec) || "carousel" })];
      } else if (kind === "source") {
        var src = await CS.export.source(spec, ectx, { signal: signal, check: true });
        files = [CS.export.zip(src.files, { name: spec.id + "-source.zip", root: "carousel-source" })];
        if (src.skipped.length) toast(t("export.source.partial"), "warn");
      } else if (kind.indexOf("text:") === 0) {
        var name = kind.slice(5);
        var tx = CS.export.text;
        if (name === "caption") files = [tx.caption(spec)];
        else if (name === "hashtags") files = [tx.hashtags(spec)];
        else if (name === "slideCaptions") files = [tx.slideCaptions(spec)];
        else if (name === "alt") files = [tx.alt(spec)];
        else if (name === "postingGuide") files = [guideFile()];
        else throw new CS.CSError("E_USAGE", "unknown text export " + name);
      } else throw new CS.CSError("E_USAGE", "unknown export " + kind);
      return deliver(files, saveOpts);
    });
  };

  function guideFile() {
    var present = CS.export.kitFiles ? CS.export.kitFiles(ctx.spec, ctx.exp.options) : undefined;
    return CS.export.text.postingGuide(U.dialect(), { anyAi: ctx.anyAi(), present: present });
  }

  /** The posting guide as Markdown text (the Export screen renders it as cards). */
  ctx.postingGuideText = function () {
    var f = guard("export.text.postingGuide", guideFile, null);
    if (!f || !f.bytes) return "";
    try { return new TextDecoder("utf-8").decode(f.bytes); } catch (e) { return ""; }
  };
}

U.attachExport = attachExport;
U.kitSummary = kitSummary;
})();

  /* ---- file: screens/export.js ---- */
/* ui/screen-export.js · «حزمة النشر» (the publishing kit), single files, save-to-photos on phones and the posting guide. */

var SINGLE_EXPORTS = [
  ["png", "image", "export.single.png"], ["png-one", "image", "export.single.png-one"], ["mp4", "film", "export.single.mp4"], ["mp4-4x5", "film", "export.single.mp4-4x5"],
  ["jpeg", "crop", "export.single.jpeg"], ["pdf", "file-text", "export.single.pdf"], ["source", "square-pen", "export.single.source"],
  ["text:caption", "message-square-text", "export.single.caption"], ["text:hashtags", "hash", "export.single.hashtags"],
  ["text:slideCaptions", "list-checks", "export.single.slideCaptions"], ["text:alt", "eye", "export.single.alt"], ["text:postingGuide", "book-open", "export.single.postingGuide"]
];

function isTouchDevice() {
  var viaUtil = guard("util.isTouch", function () { return CS.util.isTouch(); }, null);
  if (viaUtil !== null) return !!viaUtil;
  return !!(window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
}

/** The generated guide has numbered steps followed by a separate list of real file paths. */
function renderGuide(md, options) {
  var cards = h("div", { class: "ui-guide-cards" }), files = h("ul", { class: "ui-guide-files" });
  var cur = null, number = 0, title = "";
  md.split(/\r?\n/).forEach(function (line) {
    var m;
    if ((m = /^#\s+(.+)$/.exec(line))) { title = m[1]; return; }
    if ((m = /^##\s+(\d+)\.\s+(.+)$/.exec(line))) {
      number = Number(m[1]);
      cur = h("div", { class: "ui-gcard-body" }, h("h3", { class: "ui-h3" }, number === 2 ? t("export.guide.ratio") : m[2]));
      cards.appendChild(h("article", { class: "ui-gcard" + (number === 5 ? " ui-gcard--ai" : "") },
        h("span", { class: "ui-gcard-n", dir: "ltr" }, number === 5 ? icon("sparkles") : m[1]), cur));
    } else if (/^##\s/.test(line)) {
      cur = null;
    } else if ((m = /^- \x60([^\x60]+)\x60\s+—\s+(.+)$/.exec(line))) {
      files.appendChild(h("li", {}, h("bdi", { dir: "ltr" }, m[1]), " — ", m[2]));
    } else if (cur && line.trim()) {
      var text = line.trim();
      if (number === 1 && (options.single || !options.video)) text = t(options.single ? "export.guide.single" : "export.guide.stills");
      if (number === 2) text = t("export.guide.original") + (options.crop ? " " + t("export.guide.scheduler") : "");
      cur.appendChild(h("p", { class: "ui-gcard-text", html: bidi(text) }));
    }
  });
  return { title: title, cards: cards, files: files.children.length ? files : null };
}

function ExportScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--export", dataset: { csScreen: "export" }, "aria-labelledby": "ui-h-export" });
  var readyHost = h("div"), kitHost = h("div"), progressHost = h("div"), resultHost = h("div");
  var singlesHost = h("div"), guideHost = h("div");
  var progress = null;
  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-export" }, t("export.title")), h("p", { class: "ui-lede" }, t("export.lede"))));
  [readyHost, kitHost, progressHost, resultHost, singlesHost, guideHost].forEach(function (node) { el.appendChild(node); });

  function button(label, action, hook) {
    return h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", dataset: { csAction: hook }, onclick: action }, label);
  }
  function openChecks() { ctx.pendingCheckFilter = "BLOCK"; ctx.go("check", { findings: true }); }
  function step(ok, title, detail, action) {
    return h("li", { class: "ui-step" + (ok ? " is-ok" : "") },
      h("span", { class: "ui-step-mark", "aria-hidden": "true" }, ok ? icon("check") : null),
      h("div", { class: "ui-step-body" }, h("strong", {}, title), h("small", {}, detail), action || null));
  }
  function paintReady(state) {
    clear(readyHost);
    var blocks = state.blockers, counts = ctx.summary().counts, notes = counts.fix + counts.note;
    var checked = !state.pending && !blocks.length;
    var qaLabel = blocks.length ? t("export.step.qa.todo", { n: blocks.length }) : ctx.qa.failed ? t("check.run.failed") :
      state.pending ? t("export.reason.checking") : notes ? t("check.status.notes", { n: notes }) : t("check.empty.title");
    var row = h("ol", { class: "ui-steps-list" },
      step(state.script, t("export.step.script"), state.script ? t("export.step.done") : t("export.step.script.todo"),
        state.script ? null : button(t("nav.script"), function () { ctx.go("script"); })),
      step(state.design, t("export.step.design"), state.design ? t("export.step.done") : t("export.step.design.todo"),
        state.design ? null : button(t("nav.design"), function () { ctx.go("design"); })),
      step(checked, t("export.step.qa"), qaLabel, blocks.length ? button(t("export.review-blockers"), openChecks) :
        ctx.qa.failed ? button(t("check.run"), function () { ctx.runQa(); }) : null));
    var card = h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("export.ready")), row);
    if (blocks.length) {
      card.appendChild(h("ul", { class: "ui-blocker-list" }, blocks.map(function (r) {
        var label = (r.slide ? t("slide.n", { n: ctx.index(r.slide) + 1 }) + " · " : "") + ctx.findingText(r);
        return h("li", {}, button(label, function () { ctx.jumpFinding(r); }));
      })));
      if (!state.pending && blocks.every(function (r) { return ctx.isOverridable(r); })) card.appendChild(button(t("export.review-overrides"), reviewOverrides, "review-overrides"));
    }
    readyHost.appendChild(card);
  }

  async function reviewOverrides() {
    var blocks = ctx.blockers();
    if (!blocks.length || !blocks.every(function (r) { return ctx.isOverridable(r); })) return;
    var generation = ctx.qa.generation;
    var reason = await askText({ title: t("check.override.title"), text: t("export.override.hint"), placeholder: t("check.override.ph"), confirm: t("check.override.confirm") });
    if (reason === null || ctx.qa.generation !== generation) return;
    if (!reason.trim()) { toast(t("check.override.need-reason"), "warn"); return; }
    blocks.forEach(function (r) { if (ctx.blockers().includes(r)) ctx.override(r, reason.trim()); });
    await ctx.runQa();
  }

  function paintKit(state) {
    clear(kitHost);
    var opts = ctx.exp.options, running = ctx.exp.running;
    function option(key, label, hint, disabled) {
      var sw = switchBox(t(label), opts[key], function (on) { ctx.setExportOption(key, on); }, hint ? t(hint) : "");
      sw.querySelector("input").disabled = !!disabled || running;
      return sw;
    }
    var files = [["export.kit.f.slides", true], ["export.kit.f.video", opts.video], ["export.kit.f.crop", opts.variants4x5], ["export.kit.f.pdf", opts.pdf], ["export.kit.f.text", true], ["export.kit.f.guide", true]];
    if (opts.source) files.push(["export.kit.f.source", true]);
    kitHost.appendChild(h("div", { class: "ui-card ui-card--kit" },
      h("h2", { class: "ui-h2" }, t("export.kit.title")),
      h("ul", { class: "ui-kit-files" }, files.map(function (f) { return h("li", { class: f[1] ? "" : "is-off" }, icon(f[1] ? "check" : "x"), t(f[0])); })),
      h("div", { class: "ui-toggles", tabindex: "-1", dataset: { csExportOptions: "" } },
        option("video", "export.opt.video", state.video ? "export.reason." + state.video : "export.opt.video.hint", !opts.video && !!state.video),
        option("variants4x5", "export.opt.crop", "export.opt.crop.hint"),
        option("pdf", "export.opt.pdf"), option("source", "export.opt.source", "export.opt.source.hint")),
      ctx.spec.cover?.motion?.clip && !opts.video ? h("p", { class: "ui-hint" }, t("export.clip.poster")) : null,
      h("p", { class: "ui-hint" }, t("export.pack-check")),
      state.reason ? h("p", { class: "ui-note ui-note--warn", id: "ui-export-reason", dataset: { csExportReason: state.reason } }, icon("circle-alert"), t("export.reason." + state.reason)) : null,
      h("button", { type: "button", class: "ui-btn ui-btn--primary ui-btn--lg", disabled: running || !state.ok, "aria-busy": String(!!running), "aria-describedby": state.reason ? "ui-export-reason" : null, dataset: { csAction: "export-kit" }, onclick: function () { ctx.exportKit(); } }, running ? h("span", { class: "ui-spinner", "aria-hidden": "true" }) : icon("package-open"), t("export.kit.button")),
      h("p", { class: "ui-hint", dataset: { csDeliveryMode: state.delivery } }, t("export.delivery." + state.delivery))));
    if (isTouchDevice() && ctx.exp.capsValue?.webShareFiles) {
      kitHost.appendChild(h("div", { class: "ui-card ui-card--quiet" }, h("p", { class: "ui-hint" }, t("export.photos.text")),
        button(t("export.photos.button"), function () { if (!running) ctx.exportFiles("photos"); })));
    }
  }

  function paintProgress() {
    if (!ctx.exp.running) { clear(progressHost); progress = null; return; }
    if (!progress) {
      var title = h("strong", { role: "status" }), number = h("span", { class: "ui-time" });
      var fill = h("span"), track = h("div", { class: "ui-progress", role: "progressbar", "aria-label": t("export.working"), "aria-valuemin": "0", "aria-valuemax": "100" }, fill);
      progress = { title: title, number: number, track: track, fill: fill };
      progressHost.appendChild(h("div", { class: "ui-card ui-card--progress" }, h("div", { class: "ui-row ui-row--between" }, title, number), track,
        button(t("common.cancel"), function () { ctx.cancelExport(); })));
    }
    var pct = ctx.exp.total ? Math.max(0, Math.min(100, Math.round(100 * ctx.exp.done / ctx.exp.total))) : null;
    var label = ctx.exp.label || t("export.working");
    if (progress.title.textContent !== label) progress.title.textContent = label;
    var locale = uiLang() === "en" ? "en" : ctx.spec.locale?.digits === "arabic-indic" ? "ar-EG" : "ar-EG-u-nu-latn";
    progress.number.textContent = pct === null ? "" : new Intl.NumberFormat(locale).format(pct) + (uiLang() === "en" ? "%" : "٪");
    progress.track.classList.toggle("is-indeterminate", pct === null);
    if (pct === null) progress.track.removeAttribute("aria-valuenow"); else progress.track.setAttribute("aria-valuenow", pct);
    progress.fill.style.width = pct === null ? "" : pct + "%";
  }

  /** What the kit holds and whether it is fit to post: one line per thing, a failed one says what to do (the cover video also offers the still cover). */
  function madeCard(made) {
    var state = !made.ok ? "todo" : made.caution ? "caution" : "ok";   // caution: made and fit to download, but one line could not be checked
    var card = h("div", { class: "ui-card ui-made", role: "status", dataset: { csMade: state } },
      h("h2", { class: "ui-h2" }, t("export.made.title")),
      h("p", { class: "ui-made-verdict ui-made-verdict--" + (state === "ok" ? "ok" : "todo") }, icon(state === "ok" ? "circle-check" : "circle-alert"), h("strong", {}, t(state === "ok" ? "export.made.green" : state === "caution" ? "export.made.caution" : "export.made.red"))));
    card.appendChild(h("ul", { class: "ui-made-list" }, made.items.map(function (it) {
      var caution = it.ok && it.caution;                  // made, but not proven: the card's own warning state with an alert mark, not the green tick
      return h("li", { class: "ui-made-item" + (it.ok && !caution ? " is-ok" : " is-bad"), dataset: { made: it.id } },
        h("span", { class: "ui-made-mark", "aria-hidden": "true" }, icon(caution ? "circle-alert" : it.ok ? "check" : "x")),
        h("div", { class: "ui-made-body" }, h("span", { html: bidi(it.text) }), it.fix ? h("small", {}, it.fix) : null,
          it.action === "still" ? h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm", disabled: ctx.exp.running, dataset: { csAction: "export-still" }, onclick: function () { ctx.exportKit({ video: false }); } }, icon("image"), t("export.made.still")) : null));
    })));
    return card;
  }

  function paintResult() {
    clear(resultHost);
    var last = ctx.exp.last;
    if (!last) return;
    if (ctx.exp.made && (last.saved.length || last.reason === "pack" || last.reason === "ready-to-share")) resultHost.appendChild(madeCard(ctx.exp.made));
    var card = h("div", { class: "ui-card", role: "status", dataset: { csExportResult: last.reason || last.mode || "done" } }, h("h2", { class: "ui-h2" }, t("export.result")));
    if (last.reason) {
      var key = last.reason.indexOf("E_") === 0 ? "export.err." + last.reason : "export.result." + last.reason;
      card.appendChild(h("p", {}, t(key)));
      var ask = last.reason === "error" || last.reason.indexOf("E_") === 0 ? problemLink("ui-link", "export", last.code) : null;
      if (ask) card.appendChild(ask);
      if (last.reason === "ready-to-share") card.appendChild(button(t("export.share-files"), ctx.sharePrepared));
      if (last.reason === "pack") {
        if (ctx.qa.fileFindings?.some(function (r) { return r.sev === "BLOCK" && !r.overridden; })) {
          card.appendChild(button(t("export.review-blockers"), openChecks));
          card.appendChild(button(t("export.retry-files"), ctx.retryFileChecks));
        } else {
          card.appendChild(h("ul", { class: "ui-blocker-list" }, last.blockers.map(function (r) {
            return h("li", {}, button(ctx.findingText(r), function () { ctx.jumpFinding(r); }));
          })));
        }
      }
      if (last.reason === "qa-failed") card.appendChild(button(t("check.run"), function () { ctx.go("check"); }));
      if (last.reason !== "ready-to-share") card.appendChild(button(t("common.close"), function () { ctx.exp.last = null; paintResult(); }));
    }
    var ul = h("ul", { class: "ui-result" });
    function fileLine(name, status, cls) { ul.appendChild(h("li", { class: cls }, h("bdi", { dir: "ltr" }, name), h("small", {}, status))); }
    last.saved.forEach(function (n) { fileLine(n, t(last.mode === "anchor" ? "export.result.requested" : "export.step.done"), "is-ok"); });
    last.declined.forEach(function (n) { fileLine(n, t("export.result.declined"), "is-mute"); });
    last.failed.forEach(function (f) { fileLine(f.name, t("export.result.save-failed"), "is-bad"); });
    last.skipped.forEach(function (s) {
      var why = /writer could not be loaded/i.test(s.reason) ? "export.err.E_DEP_LOAD" : /H\.264 encoder/i.test(s.reason) ? "export.err.E_ENCODER_UNSUPPORTED" :
        /external motion/i.test(s.reason) ? "export.reason.external" : /mp4$/i.test(s.path) ? "export.result.video-failed" : "export.result.skipped";
      fileLine(s.path, t(why), "is-warn");
    });
    if (ul.children.length) card.appendChild(ul);
    if (last.saved.length) card.appendChild(h("p", { class: "ui-hint" }, t("export.result.next")));
    resultHost.appendChild(card);
  }

  function paintSingles(state) {
    clear(singlesHost);
    var grid = h("div", { class: "ui-singles" });
    SINGLE_EXPORTS.forEach(function (s) {
      var reason = state.delivery === "none" ? "delivery" : /^mp4/.test(s[0]) ? state.video : "";
      grid.appendChild(h("button", {
        type: "button", class: "ui-single", disabled: ctx.exp.running || !!reason, title: reason ? t("export.reason." + reason) : "", dataset: { kind: s[0] },
        onclick: function () { ctx.exportFiles(s[0]); }
      }, icon(s[1]), h("span", {}, t(s[2]))));
    });
    singlesHost.appendChild(h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("export.singles")), h("p", { class: "ui-hint" }, t("export.singles.hint")), grid));
  }

  function paintGuide(state) {
    clear(guideHost);
    var md = ctx.postingGuideText();
    if (!md) return;
    var opts = ctx.exp.options;
    var g = renderGuide(md, { video: opts.video, crop: opts.variants4x5, single: ctx.spec.format === "single" });
    guideHost.appendChild(h("div", { class: "ui-card" },
      h("div", { class: "ui-guide-heading" }, h("h2", { class: "ui-h2" }, g.title || t("export.guide")),
        h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", disabled: ctx.exp.running || state.delivery === "none", onclick: function () { ctx.exportFiles("text:postingGuide"); } }, icon("download"), t("export.guide.save"))),
      g.cards, g.files ? h("details", { class: "ui-details" }, h("summary", {}, t("export.guide.files")), g.files) : null));
  }

  function paint() {
    var state = ctx.exportReadiness();
    paintReady(state); paintKit(state); paintProgress(); paintResult(); paintSingles(state); paintGuide(state);
  }
  ctx.bus.on("export", function (d) { if (!el.hidden) { if (d && d.progress) paintProgress(); else paint(); } });
  function refreshCheck() { if (ctx.qa.stale && !ctx.qa.running && !ctx.qa.failed) ctx.runQa(); }
  ctx.bus.on("qa", function (d) { if (!el.hidden) { paint(); if (d && d.kind === "done") refreshCheck(); } });
  ctx.bus.on("caps", function () { if (!el.hidden) paint(); });
  ctx.bus.on("spec", function () { if (!el.hidden) { paint(); refreshCheck(); } });
  return {
    el: el,
    show: function () { paint(); ctx.exportCaps(); if (ctx.qa.stale || !ctx.qa.all) ctx.runQa(); },
    hide: function () {}
  };
}

  /* ---- file: screens/about.js ---- */
/* ui/screen-about.js · what this tool is, who made it, the licence and the privacy promise.
 * The credit block and the social links come only from the about.* strings, which are compiled out of credit-free builds
 * (the studio-source.html inside the kit), so nothing here can leak into an export. */

var SOCIALS = ["instagram", "tiktok", "youtube", "linkedin", "facebook", "store"];
var SOCIAL_ICON = { instagram: "image", tiktok: "film", youtube: "play", linkedin: "users", facebook: "message-circle", store: "globe" };

function AboutScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--about", dataset: { csScreen: "about" }, "aria-labelledby": "ui-h-about" });
  var built = false;

  function row(label, value, dir) { return h("div", {}, h("dt", {}, label), h("dd", { dir: dir || "ltr" }, value)); }

  function build() {
    clear(el);
    var cfg = ctx.config || {};
    el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-about" }, t("legal.title")), h("p", { class: "ui-lede" }, t("legal.lede"))));

    var info = h("dl", { class: "ui-facts" }, row(t("legal.version"), CS.version || "cs-3.0.0"));
    if (cfg.buildId) info.appendChild(row(t("legal.build"), cfg.buildId));
    if (cfg.builtAt) info.appendChild(row(t("legal.built"), fmtDate(cfg.builtAt, uiLang()), uiDir()));
    var painter = window.__csPainter || null;
    if (painter) info.appendChild(row(t("legal.painter"), painter));
    el.appendChild(h("div", { class: "ui-card ui-about-hero" }, h("div", { class: "ui-about-mark" }, markSvg()), h("div", {}, h("h2", { class: "ui-h2" }, t("app.name")), h("p", { class: "ui-hint" }, t("legal.tagline"))), info));

    el.appendChild(h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("legal.own.title")), h("p", { class: "ui-p", html: bidi(t("legal.own")) })));

    if (hasStr("about.credit")) {
      var links = h("ul", { class: "ui-socials" });
      SOCIALS.forEach(function (k) {
        if (!hasStr("about.social." + k) || !hasStr("about.url." + k)) return;
        links.appendChild(h("li", {}, h("a", { class: "ui-social", href: t("about.url." + k), target: "_blank", rel: "noopener noreferrer" },
          icon(SOCIAL_ICON[k] || "link"), h("span", { class: "ui-social-k" }, t("social." + k)), h("bdi", { dir: "ltr", class: "ui-social-v" }, t("about.social." + k)))));
      });
      el.appendChild(h("div", { class: "ui-card", dataset: { csCredit: "" } },
        h("p", { class: "ui-credit-line" }, t("about.credit")),
        hasStr("about.thanks") ? h("p", { class: "ui-p" }, t("about.thanks")) : null,
        links.children.length ? links : null,
        problemLink("ui-link")));
    }

    el.appendChild(h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("legal.privacy.title")), h("p", { class: "ui-p", html: bidi(t("legal.privacy")) })));
    el.appendChild(h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("legal.license.title")),
      h("p", { class: "ui-p", html: bidi(t("legal.license")) }),
      h("ul", { class: "ui-bullets" }, ["legal.third.fonts", "legal.third.icons", "legal.third.mp4"].map(function (k) { return h("li", { html: bidi(t(k)) }); }))));

    el.appendChild(h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("legal.keys.title")),
      h("dl", { class: "ui-facts ui-facts--keys" }, [
        ["Ctrl / ⌘ + S", t("legal.keys.save")], ["Ctrl / ⌘ + Z", t("legal.keys.undo")], ["Ctrl / ⌘ + Shift + Z", t("legal.keys.redo")], ["Esc", t("legal.keys.esc")]
      ].map(function (k) { return h("div", {}, h("dt", {}, k[1]), h("dd", { dir: "ltr" }, k[0])); }))));
    built = true;
  }

  return {
    el: el,
    show: function () { if (!built) build(); },
    hide: function () { },
    rebuild: function () { built = false; if (!el.hidden) build(); }
  };
}

  /* ---- file: index.js ---- */
/* brandbook/index.js · CS.ui.brandBook (CONTRACT 4.8). */

CS.ui.brandBook = { mount: mountBook };
CS.ui.mountBrandHome = mountBrandHome;
CS.ui._.firstRunHint = FirstRunHint;
CS.ui._pure = CS.ui._pure || {};
CS.ui._pure.motionLabel = motionLabel;
Object.assign(CS.ui._, { looksSection: LooksSection, coverChooser: CoverChooser, chooseCover: chooseCover, toolSheet: ToolSheet, watchKeyboard: watchKeyboard });
Object.assign(CS.ui._pure, {
  sheetNext: sheetNext, keyboardInset: keyboardInset, isEditableEl: isEditableEl, swapHookSpec: swapHookSpec, thumbKey: thumbKey, lookFrame: lookFrame, quickChoices: quickChoices, lookEntries: lookEntries, personalLookOf: personalLookOf, styleForLook: styleForLook,
  galleryModel: galleryModel, tileScheduler: tileScheduler, TILE_LOOPS: TILE_LOOPS,
  lookPreviewSpec: lookPreviewSpec, coverCandidates: coverCandidates, coverOrder: coverOrder, coverPreviewSpec: coverPreviewSpec
});
Object.assign(CS.ui._.screens, { preview: PreviewScreen, motion: MotionScreen, copy: CopyScreen, export: ExportScreen, about: AboutScreen });

Object.assign(CS.ui._, { factsPanel: FactsPanel, presentTeamAdds: presentTeamAdds, revealTeamAdds: revealTeamAdds });
Object.assign(CS.ui._pure, { factsModel: factsModel, factsTexts: factsTexts, teamAddsModel: teamAddsModel });

  /* ---- file: hooks.js ---- */
// The Script screen can choose an alternate again after a save. Carry its scored record
// and measured fields through the same commit that changes the visible cover.
// swapHookSpec is the one place that knows how a cover is swapped: the commit below and the Studio's cover previews both call it.
const COVER_FIELDS = ["headline", "sub", "kicker"];
function swapHookSpec(spec, altId, opts) {
  const cur = spec.hook, alt = cur?.alternates?.find(a => a.id === altId);
  if (!alt) return spec;
  const rest = cur.alternates.filter(a => a !== alt);
  const slides = spec.slides.slice(), first = slides[0] && { ...slides[0] };
  if (alt.source && alt.fitted) {
    const { alternates, ...old } = cur;
    if (first) { for (const field of COVER_FIELDS) delete first[field]; slides[0] = Object.assign(first, alt.fitted); }
    return { ...spec, slides, hook: { ...alt, alternates: [old, ...rest] } };
  }
  // an older alternate has no fitted record: place its cover text with the shared cover rule
  const old = { id: cur.id, family: cur.family, cover: cur.cover };
  for (const k of ["text", "score", "slide2", "source", "candidateId", "templateId", "pack", "freeReason", "fitted"]) if (cur[k] !== undefined) old[k] = cur[k];
  if (first && (first.type === "cover" || first.type === "poster") && alt.cover) {
    const place = CS.ui._pure.placeCover(alt.cover, opts?.heroMax, opts?.words);
    first.headline = place.headline;
    if (place.sub) first.sub = place.sub;
    slides[0] = first;
  }
  return { ...spec, slides, hook: { ...alt, alternates: [old, ...rest].slice(0, 2) } };
}
const mountHookStudio = CS.ui.mountStudio;
CS.ui.mountStudio = function (...args) {
  const controller = mountHookStudio.apply(this, args);
  const ctx = controller._ctx, commit = ctx.commit;
  ctx.commit = function (edit, options) {
    if (options?.path !== "/hook") return commit.call(this, edit, options);
    return commit.call(this, previous => {
      const next = edit(previous);
      const id = next.hook?.id;
      if (!id || id === previous.hook?.id || !previous.hook?.alternates?.some(a => a.id === id)) return next;
      return swapHookSpec(previous, id, { heroMax: ctx.plugin?.cover?.heroMaxWords, words: ctx.words });
    }, options);
  };
  return controller;
};
})();
