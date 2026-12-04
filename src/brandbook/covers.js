/* brandbook/covers.js · three covers to choose from: the chosen hook and the two alternates the hook step wrote into the spec.
 *
 * Choosing one is a change of spec.hook through ctx.commit with path "/hook". The hook workflow's wrapper (tools/hook-engine/studio.js) completes it:
 * it carries the alternate's fitted fields onto the cover slide and keeps the old cover, with where it came from, as an alternate.
 * coverPreviewSpec() only reads that same rule to draw what a choice will give; the choice itself never goes through it. */

var COVER_FIELDS = ["headline", "sub", "kicker"];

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

function plainRef(hook) {
  var out = Object.assign({}, hook);
  delete out.alternates;
  return out;
}

/** The spec after choosing alternate `altId`, as the commit will leave it. opts: { heroMax, words }. */
function coverPreviewSpec(spec, altId, opts) {
  var cur = spec.hook, alt = (cur.alternates || []).filter(function (a) { return a.id === altId; })[0];
  if (!alt) return spec;
  var rest = (cur.alternates || []).filter(function (a) { return a.id !== altId; });
  var old = plainRef(cur);
  var slides = spec.slides.slice();
  var first = slides[0] && Object.assign({}, slides[0]);
  var isCover = first && (first.type === "cover" || first.type === "poster");
  var next;
  if (alt.source && alt.fitted) {
    next = Object.assign({}, alt, { alternates: [old].concat(rest) });
    if (first) {
      COVER_FIELDS.forEach(function (k) { delete first[k]; });
      slides[0] = Object.assign(first, alt.fitted);
    }
  } else {
    var oldRef = { id: cur.id, family: cur.family, cover: cur.cover };
    ["text", "score", "slide2", "source", "candidateId", "templateId", "pack", "freeReason", "fitted"].forEach(function (k) { if (cur[k] !== undefined) oldRef[k] = cur[k]; });
    next = Object.assign({}, alt, { alternates: [oldRef].concat(rest).slice(0, 2) });
    if (isCover && alt.cover) {
      var place = CS.ui._pure.placeCover(alt.cover, opts && opts.heroMax, opts && opts.words);
      first.headline = place.headline;
      if (place.sub) first.sub = place.sub;
      slides[0] = first;
    }
  }
  return Object.assign({}, spec, { hook: next, slides: slides });
}

/** Choose a cover: one change of the hook, undoable from the toast. True when something changed. */
function chooseCover(ctx, id) {
  var cur = ctx.spec.hook;
  if (!cur || cur.id === id || !(cur.alternates || []).some(function (a) { return a.id === id; })) return false;
  var first = ctx.slides()[0] || {};
  var changed = ctx.commit(function (spec) {
    return coverPreviewSpec(spec, id, { heroMax: ctx.plugin && ctx.plugin.cover && ctx.plugin.cover.heroMaxWords, words: ctx.words });
  }, { path: "/hook", slides: [first.id] });
  if (!changed) return false;
  ctx.runTextQa();
  U.toast(t("script.hook.swapped"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  return true;
}

function sourceLine(c) {
  return c.source && hasStr("covers.src." + c.source) ? t("covers.src." + c.source) : "";
}

var coverMemory = { ids: null };

/** Three real rendered covers side by side. Used on the Text screen and in the Slide tab of the cover. */
function CoverChooser(ctx, opts) {
  var list = coverCandidates(ctx.spec);
  if (list.length < 2) return null;
  var order = coverOrder(list, coverMemory.ids);
  coverMemory.ids = order;
  var byId = {};
  list.forEach(function (c) { byId[c.id] = c; });
  var c0 = ctx.canvas();
  var wrap = h("div", { class: "ui-covers" + (opts && opts.compact ? " ui-covers--compact" : ""), role: "radiogroup", "aria-label": t("covers.title"), dataset: { csCovers: "" } });
  order.forEach(function (id, i) {
    var c = byId[id], chosen = c.role === "chosen";
    var variant = chosen ? ctx.spec : coverPreviewSpec(ctx.spec, id, { heroMax: ctx.plugin && ctx.plugin.cover && ctx.plugin.cover.heroMaxWords, words: ctx.words });
    var f = makeFrame(c0.w, c0.h, "ui-cover-frame is-loading");
    var slide = variant.slides[0] || {};
    var key = "cover|" + id + "|" + JSON.stringify([slide, variant.style, variant.locale, variant.hook && variant.hook.id]);
    ctx.renderVariant(key, variant, 0).then(function (node) {
      if (!f.frame.isConnected) return;
      f.inner.appendChild(node.cloneNode(true));
      f.frame.classList.remove("is-loading");
    }, function (e) { reportError("cover preview", e); f.frame.classList.remove("is-loading"); f.frame.classList.add("is-failed"); });
    var src = sourceLine(c);
    wrap.appendChild(h("button", {
      type: "button", role: "radio", class: "ui-cover" + (chosen ? " is-chosen" : ""), "aria-checked": String(chosen), dataset: { coverId: id },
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
  return wrap;
}
