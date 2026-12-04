/* brandbook/covers.js · three covers to choose from: the chosen hook and the two alternates the hook step wrote into the spec.
 *
 * Choosing one is a change of spec.hook through ctx.commit with path "/hook". The hook workflow's wrapper (tools/hook-engine/studio.js) completes it:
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

/** The spec as it will be after choosing alternate `id`: the hook workflow's own swap (tools/hook-engine/studio.js), read-only. */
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
