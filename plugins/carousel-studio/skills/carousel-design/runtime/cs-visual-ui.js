/*! Carousel Studio runtime chunk cs-visual-ui.js · cs-3.0.0 · Apache-2.0 */
(function () {
  "use strict";
  var CS = (window.CS = window.CS || {});
  /* ---- file: panel.js ---- */
/* U2a: Visual plan controls and editor helpers. */
CS.vui = CS.vui || {};
(function () {
  var U = CS.ui && CS.ui._;
  if (!U) return;
  var V = CS.vui, h = U.h, t = U.t, icon = U.icon;
  var KINDS = ["auto", "none", "icon", "numeral", "chart", "mock", "rows", "word", "field"];
  /* Builder payloads: anchor-icon, numeral/chart, rows, field. */
  var GLYPH = "icon object size treatment badge mirror captions";
  var OWN = { icon: GLYPH, numeral: "value unit companion of filled treatment icon object", chart: "chart", mock: "mock", rows: "icons treatment captions", word: "word wordStyle", field: "word wordStyle value unit icons " + GLYPH };
  function fieldType(a) { return a.value ? "numeral" : a.word ? "word" : a.icon || a.object ? "icon" : "panel"; }

  function planner() { return CS.visual && typeof CS.visual.plan === "function" ? CS.visual.plan : null; }

  function kinds() {
    var art = (CS.visual && CS.visual.art && CS.visual.art.caps && CS.visual.art.caps().art) || {};
    return KINDS.filter(function (k) { return k === "auto" || k === "none" || art[k]; });
  }

  /** `o` with `p` over it; undefined or "" drops a key (except `keep`). */
  function merge(o, p, keep) {
    var r = Object.assign({}, o, p);
    Object.keys(p).forEach(function (k) { if ((p[k] === undefined || p[k] === "") && k !== keep) delete r[k]; });
    return r;
  }

  /** Form edits preserve the caret and run text QA. */
  function put(ctx, id, patch) {
    ctx.setSlide(id, patch, { origin: "form" });
    if (ctx.runTextQa) ctx.runTextQa();
  }

  function anchor(ctx, id, patch) {
    var v = (ctx.slide(id) || {}).visual || {};
    put(ctx, id, { visual: merge(v, { anchor: merge(v.anchor, patch) }) });
  }

  function box(label, value, max, ltr, onChange) {
    var el = h("input", {
      class: "ui-input", type: "text", maxlength: max, dir: ltr ? "ltr" : null, placeholder: label, "aria-label": label,
      onchange: function () { onChange(el, U.cleanText(el.value)); }
    });
    el.value = value == null ? "" : String(value);
    return el;
  }

  function digits(x) {
    return String(x).replace(/[٠-٩٫٬]/g, function (d) { return d === "٫" ? "." : d === "٬" ? "," : d.charCodeAt(0) - 0x660; }).trim();
  }

  function cfg(ctx) { return (ctx.plugin && ctx.plugin.visual) || {}; }

  /** limit = [group, key] into plugin.visual.words. */
  function text(ctx, label, field, i, max, limit, get, commit) {
    var n = limit && ((cfg(ctx).words || {})[limit[0]] || {})[limit[1]];
    return U.textEditor(ctx, { label: label, field: field, index: i, max: max, rows: 1, limit: n ? { soft: n } : null, getValue: get, commit: commit });
  }

  /** Invalid number: show err and preserve the value. */
  function numBox(label, value, max, err, commit) {
    return box(label, value, max, true, function (el, x) {
      x = digits(x);
      err.hidden = !x || /^(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$/.test(x);
      if (err.hidden) { el.value = x; commit(x); }
    });
  }

  function source(ctx, s) {
    var list = (ctx.spec.sources || []).map(function (x) { return { value: x.id, label: x.id + (x.excerpt ? " · " + String(x.excerpt).slice(0, 36) : "") }; });
    return U.selectBox([{ value: "", label: t("edit.source.none") }].concat(list), (s.sourceIds || [])[0] || "",
      function (v) { put(ctx, s.id, { sourceIds: v ? [v] : undefined }); }, t("edit.source"));
  }

  /** Plan seeds; other slides stay locked. Pin keeps the chosen kind. */
  function plan(ctx, seeds, pin) {
    var P = planner(), ids = Object.keys(seeds), out = {}, res = null;
    if (!ids.length) return 0;
    if (P) {
      var work = Object.assign({}, ctx.spec, { slides: ctx.spec.slides.map(function (s) {
        var w = Object.assign({}, s), k = seeds[s.id];
        if (k === undefined) w.visual = Object.assign({}, s.visual, { lock: true });
        else if (k) w.visual = k; else if (s.visual?.person) w.visual = { person: s.visual.person }; else delete w.visual;
        return w;
      }) });
      res = U.guard("plan", function () { return P(work, ctx.brand, ctx.preset(), null, { caps: CS.visual.caps && CS.visual.caps() }); }, null);
    }
    ((res && res.slides) || []).forEach(function (r) { if (r.visual && seeds[r.id] !== undefined) out[r.id] = r.visual; });
    ids.forEach(function (id) {
      var v = out[id], seed = seeds[id];
      if (pin && seed && (!v || !v.anchor || v.anchor.kind !== seed.anchor.kind)) out[id] = seed;
    });
    var done = Object.keys(out), planV = res && res.style && res.style.planV;
    if (!done.length) return 0;
    ctx.commit(function (sp) {
      var next = Object.assign({}, sp, { slides: sp.slides.map(function (s) { return out[s.id] ? Object.assign({}, s, { visual: out[s.id] }) : s; }) });
      if (planV) next.style = Object.assign({}, sp.style, { planV: planV });
      return next;
    }, { origin: "visual", path: "/slides", slides: done });
    return done.length;
  }

  /** A level-2 pick preserves recipe, tone and marks (spec 5.6). */
  function choose(ctx, id, kind) {
    var s = ctx.slide(id), v = (s && s.visual) || {}, a = v.anchor || {}, n = { kind: kind }, seeds = {};
    if (!s || kind === a.kind || (kind === "auto" && !v.anchor)) return 0;
    (OWN[kind] || "").split(" ").forEach(function (k) { if (a[k] !== undefined) n[k] = a[k]; });
    seeds[id] = merge(v, { anchor: kind === "auto" ? "" : n, why: "", alt: "", relax: "", rowIcons: kind === "rows" ? v.rowIcons : "" });
    return plan(ctx, seeds, kind !== "auto");
  }

  function button(label, ic, action, disabled, onclick) {
    return h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { visAction: action }, disabled: disabled, onclick: onclick }, icon(ic), label);
  }

  function section(ctx, s) {
    if (!planner() || s.type === "cover" || CS.visual.free?.active(s)) return null;
    var id = s.id, v = s.visual || {}, a = v.anchor || {}, locked = !!v.lock, cur = a.kind || "auto";
    var held = locked || !!(s.media && s.media.assetId);   /* an own file or a lock wins */
    function run(seeds) {
      if (plan(ctx, seeds)) U.toast(t("vis.note.planned"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
    }
    var chips = h("div", { class: "ui-chips ui-chips--pick", role: "group", "aria-label": t("vis.tab.kind") }, kinds().map(function (k) {
      return h("button", {
        type: "button", class: "ui-chip-btn", dataset: { kind: k }, "aria-pressed": String(k === cur), disabled: held,
        onclick: function () { choose(ctx, id, k); }
      }, t("vis.tab.kind." + k));
    }));
    /** Plan unanchored slides, or all unlocked slides. */
    function deck(again) {
      var d = {};
      ctx.slides().forEach(function (x) {
        var w = x.visual || {};
        if (x.type !== "cover" && !CS.visual.free?.active(x) && !(x.media && x.media.assetId) && !(again ? w.lock : w.anchor || w.lock)) d[x.id] = again ? null : x.visual || null;
      });
      run(d);
    }
    var actions = h("div", { class: "ui-actions-grid" },
      button(t("vis.tab.plan.slide"), "wand-sparkles", "plan-slide", held, function () { var d = {}; d[id] = null; run(d); }),
      button(t("vis.tab.plan"), "sparkles", "plan-deck", false, function () { deck(false); }),
      button(t("vis.tab.replan"), "refresh-cw", "replan", false, function () { deck(true); }));
    return U.sec(t("vis.tab.kind"), ctx.spec.style.planV ? t("vis.note.planned") + ". " + t("vis.note.planned.hint") : null, [
      chips,
      a.kind === "word" || (a.kind === "field" && /^(word|panel)$/.test(fieldType(a)))
        ? U.field(t("vis.tab.word"), box(t("vis.tab.word"), a.word, 40, ctx.isEn(), function (el, x) { anchor(ctx, id, { word: x }); })) : null,
      actions,
      h("p", { class: "ui-hint" }, t("vis.tab.replan.hint")),
      a.kind ? U.switchBox(t("vis.tab.lock"), locked, function (on) { ctx.setSlide(id, { visual: merge(ctx.slide(id).visual, { lock: on || "" }) }, { origin: "visual" }); }, t("vis.tab.lock.hint")) : null,
      locked ? U.pill(t("vis.tab.locked"), "info", "lock") : null
    ]);
  }

  V.fieldType = fieldType;
  V.merge = merge; V.put = put; V.anchor = anchor; V.box = box; V.cfg = cfg; V.text = text; V.numBox = numBox;
  V.source = source; V.plan = plan;
  (U.panels.visual = U.panels.visual || {}).plan = section;
})();

  /* ---- file: editors.js ---- */
/* src/visual-ui/editors.js - owned by U2a - items and demo editors (text surfaces; `items` unlocks grid and timeline in the Studio),
 * numeral and chart editors (Visual tab). Helpers come from panel.js. */
(function () {
  var V = CS.vui, U = CS.ui && CS.ui._;
  if (!U || !V || !V.merge) return;
  var h = U.h, t = U.t, icon = U.icon, merge = V.merge, put = V.put, box = V.box, text = V.text, numBox = V.numBox, conf = V.cfg;
  function narrow(el) { el.style.flex = "0 0 30%"; return el; }
  function errNode() { return h("p", { class: "ui-hint ui-hint--bad", hidden: true }, t("edit.number.invalid")); }
  var DEMO_TYPES = ["step", "story-beat", "setup", "share", "testimonial", "cta", "quote"];

  /** The icon for what was typed: a pack name, else the best lookup hit, else null. */
  function iconName(ctx, x) {
    var I = CS.visual && CS.visual.icons, d = ctx.spec.locale.dialect;
    x = String(x || "").trim().toLowerCase();
    if (!x) return "";
    if (!I) return /^[a-z0-9-]+$/.test(x) ? x : null;
    return U.guard("icon lookup", function () {
      var hit = I.has(x) ? { name: x } : I.find(x, { dialect: d.replace(/^(lev|msa).*/, "$1"), k: 1 })[0];
      return hit ? hit.name : null;
    }, null);
  }

  /** Rows with add, remove and reorder; a row edits through edit(patch), structure changes rebuild. cfg.req: the key a row keeps. */
  function listEditor(cfg) {
    var wrap = h("div", { class: "ui-field ui-field--group" });
    function commit(list) { cfg.set(list); build(); }
    function ctl(ic, label, disabled, fn) {
      return h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost ui-btn--xs", "aria-label": t(label), disabled: disabled, onclick: fn }, icon(ic));
    }
    function build() {
      var list = cfg.get(), n = list.length, tail = cfg.after && cfg.after();
      U.clear(wrap);
      wrap.appendChild(h("div", { class: "ui-field-head" }, h("span", { class: "ui-label" }, cfg.title),
        h("span", { class: "ui-hint" + (n < cfg.min || n > cfg.max ? " ui-hint--bad" : ""), html: U.bidi(t(cfg.count, { n: n, max: cfg.max })) })));
      if (cfg.hint) wrap.appendChild(h("p", { class: "ui-hint" }, cfg.hint));
      list.forEach(function (item, i) {
        function edit(patch) {
          var l = cfg.get().slice();
          l[i] = merge(l[i], patch, cfg.req);
          cfg.set(l);
        }
        function move(d) { var l = cfg.get().slice(), x = l[i]; l[i] = l[i + d]; l[i + d] = x; commit(l); }
        wrap.appendChild(h("div", { class: "ui-bullet-edit" }, cfg.row(item, i, edit), h("div", { class: "ui-bullet-ctl" },
          ctl("arrow-up", "common.move-up", i === 0, function () { move(-1); }),
          ctl("arrow-down", "common.move-down", i === n - 1, function () { move(1); }),
          ctl("trash-2", "common.delete", false, function () { var l = cfg.get().slice(); l.splice(i, 1); commit(l); }))));
      });
      wrap.appendChild(h("button", {
        type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", dataset: { visAction: "add" }, disabled: n >= cfg.max,
        onclick: function () { var l = cfg.get(); commit(l.concat([cfg.blank(l)])); }
      }, icon("plus"), cfg.add));
      if (tail) wrap.appendChild(tail);
    }
    build();
    return wrap;
  }

  /** grid, timeline and rows read slide.items. */
  function items(ctx, s) {
    var id = s.id, a = s.visual && s.visual.anchor, valid = (conf(ctx).plan || {}).valid || {}, range = (valid.itemsByType || {})[s.type] || [0, valid.itemsMax || 6];
    if (s.type !== "grid" && s.type !== "timeline" && !(s.items || []).length && !(a && a.kind === "rows")) return null;
    function cur() { return (ctx.slide(id) || {}).items || []; }
    function field(i, k) { return function () { return (cur()[i] || {})[k]; }; }
    return listEditor({
      title: t("vis.items.title"), add: t("vis.items.add"), count: "vis.items.count", min: range[0], max: range[1], req: "title",
      get: cur, set: function (l) { put(ctx, id, { items: l.length ? l : undefined }); }, blank: function () { return { title: "" }; },
      row: function (it, i, edit) {
        return h("div", { class: "ui-side-edit" },
          text(ctx, t("vis.items.item", { n: i + 1 }), "items", i, 40, ["art", "cardTitle"], field(i, "title"), function (x) { edit({ title: x }); }),
          text(ctx, t("field.side-text"), "items-text", i, 80, ["art", "cardText"], field(i, "text"), function (x) { edit({ text: x }); }),
          h("div", { class: "ui-row" },
            narrow(box(t("vis.items.value"), it.value, 12, true, function (el, x) { edit({ value: x }); })),
            box(t("vis.items.icon"), it.icon, 48, true, function (el, x) {
              var n = iconName(ctx, x);
              el.setAttribute("aria-invalid", String(n === null));
              if (n !== null) { el.value = n; edit({ icon: n }); }
            })));
      }
    });
  }

  /** The words of a chat or notes mock: up to three lines, me or them, and a caption. */
  function demo(ctx, s) {
    var id = s.id, a = s.visual && s.visual.anchor, dm = (conf(ctx).words || {}).demo || {};
    if (DEMO_TYPES.indexOf(s.type) < 0 && !s.demo && !(a && a.kind === "mock")) return null;
    function cur() { return (ctx.slide(id) || {}).demo || {}; }
    function set(patch) {
      var d = merge(cur(), patch);
      put(ctx, id, { demo: d.lines && d.lines.length ? d : undefined });
    }
    return listEditor({
      title: t("vis.demo.title"), hint: t("vis.demo.hint"), add: t("vis.demo.add"), count: "vis.demo.count", min: 1, max: dm.lines || 3, req: "text",
      get: function () { return cur().lines || []; }, set: function (l) { set({ lines: l }); },
      blank: function (l) { return { who: l.length && l[l.length - 1].who === "me" ? "them" : "me", text: "" }; },
      row: function (ln, i, edit) {
        return h("div", { class: "ui-side-edit" },
          U.segmented([{ value: "me", label: t("vis.demo.me") }, { value: "them", label: t("vis.demo.them") }], ln.who || "", function (w) { edit({ who: w }); }),
          text(ctx, t("vis.demo.title") + " " + (i + 1), "demo", i, 90, ["demo", "lineWords"], function () { return ((cur().lines || [])[i] || {}).text; }, function (x) { edit({ text: x }); }));
      },
      after: function () {
        return (cur().lines || []).length
          ? text(ctx, t("vis.demo.caption"), "demo-caption", undefined, 60, ["demo", "captionWords"], function () { return cur().caption; }, function (x) { set({ caption: x }); })
          : null;
      }
    });
  }

  /** The big figure (anchor.value and unit; empty falls back to slide.number) and its source. */
  function numeral(ctx, s) {
    var id = s.id, a = (s.visual && s.visual.anchor) || {};
    if (a.kind !== "numeral" && !(a.kind === "field" && V.fieldType(a) === "numeral")) return null;
    var err = errNode(), n = s.number || {};
    var value = numBox(t("field.number"), a.value, 10, err, function (x) { V.anchor(ctx, id, { value: x }); });
    var unit = box(t("field.unit"), a.unit, 16, false, function (el, x) { V.anchor(ctx, id, { unit: x }); });
    value.placeholder = n.value || value.placeholder;
    unit.placeholder = n.unit || unit.placeholder;
    return U.sec(t("vis.numeral.title"), t("vis.numeral.hint"), [h("div", { class: "ui-row" }, value, unit), err, U.field(t("edit.source"), V.source(ctx, s))]);
  }

  /** Chart values, source, and the illustrative switch for figures without one. */
  function chart(ctx, s) {
    var id = s.id, a = (s.visual && s.visual.anchor) || {};
    if (a.kind !== "chart") return null;
    var err = errNode(), range = ((((conf(ctx).plan || {}).valid || {}).chartValues) || {})["bars-h"] || [1, 7];
    function cur() { return (((ctx.slide(id) || {}).visual || {}).anchor || {}).chart || {}; }
    function set(patch) {
      var c = merge(Object.assign({ kind: "bars-h" }, cur()), patch);
      V.anchor(ctx, id, { chart: c.values && c.values.length ? c : undefined });
    }
    return listEditor({
      title: t("vis.chart.title"), add: t("vis.chart.add"), count: "vis.chart.count", min: range[0], max: range[1], req: "label",
      get: function () { return cur().values || []; }, set: function (l) { set({ values: l }); }, blank: function () { return { label: "", value: 0 }; },
      row: function (v, i, edit) {
        return h("div", { class: "ui-side-edit" },
          text(ctx, t("vis.chart.label"), "chart", i, 24, ["art", "chartLabel"], function () { return ((cur().values || [])[i] || {}).label; }, function (x) { edit({ label: x }); }),
          numBox(t("vis.chart.value"), v.value, 12, err, function (x) { edit({ value: Number(x.replace(/,/g, "")) || 0 }); }));
      },
      after: function () {
        return h("div", { class: "ui-side-edit" }, err,
          U.field(t("vis.chart.source"), V.source(ctx, ctx.slide(id)), t("vis.chart.source.hint")),
          (cur().values || []).length ? U.switchBox(t("vis.chart.illustrative"), !!cur().illustrative, function (on) { set({ illustrative: on ? true : undefined }); }) : null);
      }
    });
  }

  U.editors.items = items;
  U.editors.demo = demo;
  U.panels.visual = U.panels.visual || {};
  U.panels.visual.numeral = numeral;
  U.panels.visual.chart = chart;
})();

  /* ---- file: picker.js ---- */
/* src/visual-ui/picker.js - owned by U2 - stub */

  /* ---- file: bake.js ---- */
/* src/visual-ui/bake.js - owned by U2 - stub */

  /* ---- file: remix-ui.js ---- */
/* src/visual-ui/remix-ui.js - owned by U4 - stub */

  /* ---- file: strip.js ---- */
/* src/visual-ui/strip.js - owned by U4 - stub */

  /* ---- file: free.js ---- */
/* Free slides reuse the Studio slot editors; literal edits rewrite the sanitized source tree. */
(function () {
  var U = CS.ui?._; if (!U) return;
  var V = CS.vui = CS.vui || {};
  V.commitFree = function (ctx, slide, slot, text) {
    var F = CS.visual.free, field = slot.field || "", path = field.split(".");
    if (field.startsWith("free-edit.")) {
      var html = F.edit(slide.free.html, path[1], text);
      if (html === slide.free.html) return false;
      ctx.setSlide(slide.id, { free: Object.assign({}, slide.free, { html: html }) }, { origin: "inplace" });
    } else {
      if (!F.field(field) || F.value(slide, field) === text) return false;
      // number is the established value/unit block; editing the displayed value keeps the unit separate.
      if (field === "number" && typeof slide.number === "object") {
        var unit = slide.number.unit || "", val = unit && text.endsWith(" " + unit) ? text.slice(0, -unit.length - 1) : text;
        ctx.setSlide(slide.id, { number: Object.assign({}, slide.number, { value: val }) }, { origin: "inplace" });
      } else {
        var key = path.shift(), patch = {};
        patch[key] = path.length ? U.setPath(slide[key], path.map(function (p) { return /^\d+$/.test(p) ? +p : p; }), text) : text;
        ctx.setSlide(slide.id, patch, { origin: "inplace" });
      }
    }
    ctx.runTextQa(); return true;
  };
  (U.panels.slide = U.panels.slide || []).push(function (ctx, s) {
    if (!CS.visual.free.active(s)) return null;
    return U.sec("تصميم حر", null, U.h("button", { type: "button", class: "ui-btn ui-btn--secondary", "data-free-reset": "", onclick: function () {
      ctx.setSlide(s.id, { free: undefined }, { origin: "visual" }); ctx.runTextQa();
    } }, "رجّع للتصميم التلقائي"));
  });
})();

  /* ---- file: person-model.js ---- */
/* src/visual-ui/person-model.js - Presence part 3: the state the creator's pose picker shows, and the change it writes. Studio only: validation and the QA notes
 * live in cs-visual (src/visual/person.js). The engine's own select() decides what a pose does (CS.visual.person.pick); what the slide was actually drawn
 * with, and whether the person still fits once drawn, come in as `seen` (the rendered slide's marker; a trial render for "add"). Pure: no DOM. */
(function () {
  if (!(CS.ui && CS.ui._)) return;   // like the rest of the chunk: nothing without the Studio
  var V = CS.vui = CS.vui || {}, FIXED = { step: 1, grid: 1, timeline: 1 };
  function P() { return CS.visual.person; }
  function other(side) { return side === "left" ? "right" : "left"; }

  /** Why a slide has no room for the person, as a code the Studio words: cover-layout, hand-none, layout, picture, long. */
  function whyNot(slide) {
    if (slide.type === "cover") return "cover-layout";
    if (P().handmade(slide) && !P().hasHost(slide)) return "hand-none";
    if (FIXED[slide.type] || slide.variant === "table" || (slide.demo && slide.demo.lines && slide.demo.lines.length)) return "layout";
    if ((slide.media && slide.media.assetId) || (slide.visual && slide.visual.anchor && slide.visual.anchor.kind && slide.visual.anchor.kind !== "none")) return "picture";
    return "long";
  }

  /** The picker's state for one slide. `ok` false: no Presence look. seen: { rendered: {pose|null} of the slide as drawn, fits: true|false for adding the person, waiting: a trial render is running }. */
  function model(spec, brand, id, seen) {
    seen = seen || {};
    var i = spec.slides.findIndex(function (s) { return s.id === id; }), slide = spec.slides[i], lib = P().library(brand);
    var out = { ok: false, library: false, poses: [], sides: [], count: 0 };
    if (!slide || !P().applies(spec, brand)) return out;
    var names = lib ? Object.keys(lib.poses || {}) : [];
    out.ok = true; out.library = names.length > 0; out.count = names.length;
    out.cover = slide.type === "cover"; out.hand = P().handmade(slide); out.index = i;
    out.choice = P().cleanPerson(slide.visual && slide.visual.person);
    out.defaultSide = P().defaultSide(spec);
    if (!out.library) return out;
    var predicted = P().pick(spec, brand, i), prev = i > 0 ? P().pick(spec, brand, i - 1) : null, drawn = seen.rendered, shown = predicted, removed = false;
    if (drawn) {   // the drawn slide has the last word: the measured fit may take the person away
      if (predicted && !drawn.pose) { removed = true; shown = null; }
      else if (drawn.pose) shown = Object.assign({}, predicted, { key: drawn.pose });
    }
    var coverFile = out.cover && spec.cover && spec.cover.presenter && spec.cover.presenter.assetId;
    var placeable = !!(predicted || P().pick(spec, brand, i, { show: true }));
    var reason = coverFile ? "cover-picture" : removed ? "removed" : !placeable ? whyNot(slide) : !shown && seen.fits === false ? "long" : null;
    out.checking = !shown && !reason && seen.fits === undefined && seen.waiting === true;
    out.removed = removed;
    out.shown = shown ? { pose: shown.key, treatment: shown.treatment, flipped: !!shown.flip } : null;
    out.side = shown && !out.cover && !out.hand ? (shown.flip ? other(out.defaultSide) : out.defaultSide) : out.defaultSide;
    out.reason = reason;
    var base = out.choice && out.choice.show === false ? null : out.choice, edge = spec.locale && spec.locale.dialect === "en" ? "left" : "right";
    P().POSES.forEach(function (key) {
      var o = { key: key, state: "available", reason: null, assetId: null, framedOnly: false };
      var p = lib.poses && lib.poses[key];
      if (p) {   // the cut-out is what the inner slides show: the thumbnail and the choice prefer it, and a pose that only has a framed portrait says so
        o.framedOnly = !p.cutoutByFadeEdge;
        o.assetId = (p.cutoutByFadeEdge && (p.cutoutByFadeEdge[edge] || p.cutoutByFadeEdge.left || p.cutoutByFadeEdge.right)) || p.portraitAssetId || null;
      }
      if (!p) { o.state = "missing"; o.reason = "missing"; }
      else if (reason) { o.state = "blocked"; o.reason = reason; }
      else {
        var chosen = P().pick(spec, brand, i, Object.assign({}, base && base.side && !out.cover && !out.hand ? { side: base.side } : null, { pose: key }));
        if (!chosen || chosen.key !== key) { o.state = "blocked"; o.reason = "no-cutout"; }
        else if (shown && shown.key === key) o.state = "current";
        else if (prev && prev.key === key) { o.state = "blocked"; o.reason = "repeat"; }
      }
      out.poses.push(o);
    });
    ["left", "right"].forEach(function (side) {
      var o = { side: side, state: out.side === side ? "current" : "available", reason: null };
      if (!shown) o.state = "blocked";
      else if (out.cover) { o.reason = "cover-side"; if (out.side !== side) o.state = "blocked"; }
      else if (out.hand) { o.reason = "hand-side"; if (out.side !== side) o.state = "blocked"; }
      else if (out.side !== side) {
        var chosen = P().pick(spec, brand, i, Object.assign({}, base, { side: side }));
        if (!chosen || chosen.key !== shown.key) { o.state = "blocked"; o.reason = "no-cutout"; }
      }
      out.sides.push(o);
    });
    out.canRemove = shown ? (out.cover ? { ok: false, reason: "cover-remove" } : { ok: true, confirm: out.hand }) : { ok: false, reason: null };
    out.canAdd = shown ? { ok: false, reason: null } : reason ? { ok: false, reason: reason } : { ok: !out.checking, reason: null };
    return out;
  }

  /** The visual object after the creator's change. kind: pose (value key), side (value left|right), remove, add, reset. Returns undefined when nothing is left. */
  function next(visual, kind, value, spec) {
    var v = Object.assign({}, visual), p = Object.assign({}, v.person);
    if (kind === "pose") { p = Object.assign({}, p.show === false ? null : p, { pose: value }); delete p.show; }
    else if (kind === "side") { if (value === P().defaultSide(spec)) delete p.side; else p.side = value; if (p.show === false) delete p.side; }
    else if (kind === "remove") p = { show: false };
    else if (kind === "add") p = { show: true };
    else p = null;
    p = P().cleanPerson(p);
    if (p) v.person = p; else delete v.person;
    return Object.keys(v).length ? v : undefined;
  }

  V.personModel = { model: model, next: next, whyNot: whyNot };
})();

  /* ---- file: person.js ---- */
/* Presence part 3: the creator's pose picker, in the Image tab (and its phone sheet). Presence posts with a pose library only.
 * State comes from CS.vui.personModel; what the slide was drawn with comes from the rendered slide itself, and whether adding the person fits from a trial render.
 * Every change goes through ctx.setSlide, so it is one undo step and moves the design approval. */
(function () {
  var U = CS.ui && CS.ui._;
  if (!U) return;
  var h = U.h, t = U.t, icon = U.icon;
  var probes = new WeakMap();   // spec -> { slideId: "waiting" | { fits } }: one trial render per slide and spec
  var left = {};                // slides whose "the engine removed your photo" note the creator chose to leave
  var asking = null;            // the hand-designed slide whose removal waits for the creator's yes

  function reason(code) { return code ? t("person.why." + code) : ""; }
  function M() { return CS.vui.personModel; }

  /** The marker of the slide as the stage drew it, when that drawing is of this slide and of the spec as it is now. */
  function renderedOf(ctx, id) {
    var r = ctx.editRender;
    if (!r || !r.el || r.spec !== ctx.spec || r.el.getAttribute("data-cs-slide") !== id) return undefined;
    var host = r.el.querySelector("[data-presenter-pose]");
    return { pose: host ? host.dataset.presenterPose || null : null };
  }

  function lines(ctx, spec, id) {
    return CS.core.render.deck(spec, ctx.brand, { mode: "export", useFrozen: false, assets: ctx.assets, slideIds: [id] }).then(function (deck) {
      var el = deck.slides[0].el, person = !!el.querySelector("[data-presenter-pose]");
      var found = CS.qa ? CS.qa.runRendered({ spec: spec, brand: ctx.brand, tokens: deck.tokens || CS.core.resolve.post(spec, ctx.brand), deck: deck }) : Promise.resolve([]);
      return found.then(function (list) { return { person: person, lines: list.some(function (r) { return r.rule === "D6.lines" && r.slide === id; }) }; })
        .then(function (r) { deck.dispose(); return r; }, function (e) { deck.dispose(); throw e; });
    });
  }
  /** Would the person fit if added? The same measured limits as the export: drawn at all, and no line limit passed that was not passed without it. */
  function probe(ctx, id, map) {
    var spec = ctx.spec, work = Object.assign({}, spec, { slides: spec.slides.map(function (s) {
      return s.id === id ? Object.assign({}, s, { visual: Object.assign({}, s.visual, { person: { show: true } }) }) : s;
    }) });
    Promise.all([lines(ctx, work, id), lines(ctx, spec, id)]).then(function (r) { map[id] = { fits: r[0].person && !(r[0].lines && !r[1].lines) }; },
      function () { map[id] = { fits: true }; })   // a trial that fails never blocks the creator
      .then(function () { if (ctx.sel === id && ctx.tab === "visual" && ctx.spec === spec) ctx.bus.emit("person-probe", { slide: id }); });
  }
  function fitsOf(ctx, s) {
    var map = probes.get(ctx.spec);
    if (!map) probes.set(ctx.spec, map = {});
    if (!(s.id in map)) { map[s.id] = "waiting"; probe(ctx, s.id, map); }
    return map[s.id];
  }
  /** The picker's state for a slide, for the panel and the phone sheet alike. */
  function modelFor(ctx, s) {
    var seen = { rendered: renderedOf(ctx, s.id) }, m = M().model(ctx.spec, ctx.brand, s.id, seen);
    if (m.ok && m.library && !m.shown && !m.reason) {
      var f = fitsOf(ctx, s);
      if (f === "waiting") seen.waiting = true; else seen.fits = f.fits;
      m = M().model(ctx.spec, ctx.brand, s.id, seen);
    }
    return m;
  }

  function openSheet(ctx) {
    var toggle = ctx.root && ctx.root.querySelector('[data-cs-sheet="toggle"]');
    if (toggle && toggle.getAttribute("aria-expanded") === "false" && window.matchMedia("(max-width: 759px)").matches) toggle.click();
  }
  function rebuild(ctx) { ctx.setTab(ctx.tab); }

  function change(ctx, s, kind, value, confirmed) {
    var cur = ctx.slide(s.id) || s;
    if (kind === "remove" && !confirmed && CS.visual.person.handmade(cur) && CS.visual.person.hasHost(cur)) {   // a hand-designed slide is built around the person: ask first
      asking = s.id; openSheet(ctx); rebuild(ctx); return false;
    }
    asking = null;
    var visual = M().next(cur.visual, kind, value, ctx.spec);
    var done = ctx.setSlide(s.id, { visual: visual }, { origin: "visual" });
    if (done) U.toast(kind === "reset" ? t("person.auto.done") : confirmed ? t("person.confirm.done", { n: cur.n }) : t("person.done"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
    return done;
  }

  function poseCard(ctx, s, p, same, wait) {
    var a = p.assetId ? ctx.assets(p.assetId) : null, current = p.state === "current", off = p.state === "blocked" || wait;
    var thumb = h("span", { class: "ui-pose-thumb", "aria-hidden": "true" }, a && a.url ? h("img", { src: a.url, alt: "", draggable: "false" }) : icon("image"));
    var name = t("person.pose." + p.key), note = p.reason && p.reason !== same ? reason(p.reason) : p.framedOnly ? t("person.framed") : "";
    return h("button", {
      type: "button", class: "ui-preset ui-pose" + (off ? " is-off" : ""), dataset: { pose: p.key, state: p.state, reason: p.reason || "" },
      "aria-pressed": String(current), disabled: off, "aria-label": name + (note ? ". " + note : ""),
      onclick: function () { if (!current) change(ctx, s, "pose", p.key); }
    }, thumb, h("span", { class: "ui-preset-name" }, current ? icon("check") : null, name), note ? h("small", { class: "ui-pose-why" }, note) : null);
  }

  function sideRow(ctx, s, m) {
    var why = [];
    var chips = h("div", { class: "ui-chips ui-chips--pick", role: "group", "aria-label": t("person.side") }, m.sides.map(function (o) {
      var off = o.state === "blocked";
      if (off && o.reason && why.indexOf(o.reason) < 0) why.push(o.reason);
      return h("button", {
        type: "button", class: "ui-chip-btn", dataset: { side: o.side, state: o.state }, "aria-pressed": String(o.state === "current"), disabled: off,
        onclick: function () { if (o.state !== "current") change(ctx, s, "side", o.side); }
      }, t("person.side." + o.side));
    }));
    var fixed = m.cover || m.hand;
    return U.field(t("person.side"), chips, fixed ? reason(m.cover ? "cover-side" : "hand-side") : why.length ? reason(why[0]) : null);
  }

  function section(ctx, s) {
    var P = CS.visual && CS.visual.person;
    if (!P || !P.applies(ctx.spec, ctx.brand)) return null;
    if (asking && asking !== s.id) asking = null;
    var m = modelFor(ctx, s);
    if (!m.ok) return null;
    var title = t("person.title");
    if (!m.library) return U.sec(title, null, h("p", { class: "ui-note", dataset: { personState: "empty" } }, icon("info"), h("span", null, t("person.nolib"))));
    var kids = [];
    if (m.reason) kids.push(h("p", { class: "ui-note", dataset: { personState: m.removed ? "removed" : "blocked" } }, icon("info"), h("span", null, reason(m.reason))));
    if (m.removed && !left[s.id]) kids.push(h("div", { class: "ui-actions-grid" },
      h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "shorten" }, onclick: function () { ctx.setTab("text"); } }, icon("pencil"), t("person.removed.edit")),
      h("button", { type: "button", class: "ui-btn ui-btn--ghost", dataset: { personAction: "leave" }, onclick: function () { left[s.id] = true; rebuild(ctx); } }, t("person.removed.leave"))));
    if (m.reason && !m.shown) return U.sec(title, null, kids, "ui-person");   /* no room for the person here: the reason is the whole answer */
    var shownPoses = m.poses.filter(function (p) { return p.state !== "missing"; });
    kids.push(h("div", { class: "ui-poses", role: "group", "aria-label": t("person.pose"), dataset: { personState: m.shown ? "shown" : m.checking ? "checking" : "none", n: String(shownPoses.length) } },
      shownPoses.map(function (p) { return poseCard(ctx, s, p, m.reason, m.checking); })));
    if (m.poses.some(function (p) { return p.state === "missing"; })) kids.push(h("p", { class: "ui-hint", dataset: { personHint: "make" } }, t("person.make")));
    if (m.checking) kids.push(h("p", { class: "ui-hint", dataset: { personHint: "checking" } }, t("person.checking")));
    if (m.shown) kids.push(sideRow(ctx, s, m));
    if (asking === s.id && m.shown && m.canRemove.ok) {   // the confirm step: say what will happen, two ways out
      kids.push(h("div", { class: "ui-note ui-note--warn ui-person-confirm", role: "alertdialog", dataset: { personState: "confirm" } }, icon("triangle-alert"), h("span", null, t("person.confirm.text"))));
      kids.push(h("div", { class: "ui-actions-grid" },
        h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "keep" }, onclick: function () { asking = null; rebuild(ctx); } }, icon("check"), t("person.confirm.keep")),
        h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "confirm-remove" }, onclick: function () { change(ctx, s, "remove", null, true); } }, icon("x"), t("person.confirm.remove"))));
      return U.sec(title, t("person.hint"), kids, "ui-person");
    }
    var acts = [];
    if (m.shown) acts.push(h("button", {
      type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "remove" }, disabled: !m.canRemove.ok, title: m.canRemove.ok ? null : reason(m.canRemove.reason),
      onclick: function () { change(ctx, s, "remove"); }
    }, icon("x"), t("person.remove")));
    else acts.push(h("button", {
      type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "add" }, disabled: !m.canAdd.ok,
      onclick: function () { change(ctx, s, "add"); }
    }, icon("plus"), t("person.add")));
    if (m.choice) acts.push(h("button", { type: "button", class: "ui-btn ui-btn--ghost", dataset: { personAction: "reset" }, onclick: function () { change(ctx, s, "reset"); } }, icon("rotate-ccw"), t("person.auto")));
    kids.push(h("div", { class: "ui-actions-grid" }, acts));
    if (m.shown && !m.canRemove.ok && m.canRemove.reason) kids.push(h("p", { class: "ui-hint" }, reason(m.canRemove.reason)));
    return U.sec(title, t("person.hint"), kids, "ui-person");
  }

  (U.panels.visual = U.panels.visual || {}).person = section;   /* the Image tab runs it before its own sections */
  CS.vui = CS.vui || {};
  CS.vui.person = { section: section, change: change, modelFor: modelFor };
})();

  /* ---- file: sketch.js ---- */
/* visual-ui/sketch.js · the sketch before design (feature 10): every slide as a small wireframe, from the spec alone.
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
function skRows(d, rows, y, marker, count, rowH) {
  var items = rows;
  for (var i = 0; i < count; i++) {
    var at = y + i * rowH;
    if (marker === "box") { d.rect(SK_PAD, at, 6, 6, "none", { s: "accent", rx: 1.2 }); if (i % 2 === 0) d.tick(SK_PAD + 0.8, at + 0.4, 4.6); }
    else if (marker === "dot") d.circle(SK_PAD + 3.5, at + 3, 3.5, "accent");
    else if (marker === "card") d.rect(SK_PAD, at - 1.5, 84, rowH - 2.2, "panel", { s: "line", rx: 1.6 });
    var indent = marker === "card" ? 4 : 11;
    if (marker === "card") d.rect(SK_PAD + indent, at + 1.2, 6, 6, "accent", { rx: 1.4 });
    var bx = SK_PAD + (marker === "card" ? indent + 9 : indent), bw = 100 - SK_PAD - bx;
    d.rect(bx, at + 0.2, bw * (items[i] && skLen(items[i].title) ? skClamp(skLen(items[i].title) / 24, 0.3, 1) : 0.62 + (i % 3) * 0.12), 3.8, "strong");
    if (marker === "card" || items[i] && items[i].text) d.rect(bx, at + 5.3, bw * 0.7, 2.6, "faint");
  }
}

function skPictureBelow(d, s, y) {
  var slot = s.media && s.media.slot;
  if (!slot || !SK_PICTURE_SLOTS[slot] || d.H - 18 - y < 22) return;
  d.pic(SK_PAD, y, 84, d.H - 18 - y, slot);
}

function skHeadlines(s) { return s.headline || s.title || s.kicker || ""; }

/* ---- what the slide itself says and shows ---------------------------------------------------------------------------------------------------- */

function skPlain(text) { return String(text == null ? "" : text).replace(/==/g, "").split(/\s+/).filter(Boolean).join(" "); }

/** The words of one named field of a slide ("title", "bullets.1", "cta.text", "items.0.title"), as the free designs bind them. */
function skField(s, name) {
  var path = String(name || "").split("."), v = s;
  for (var i = 0; i < path.length && v != null; i++) v = v[path[i]];
  return typeof v === "string" ? v : "";
}

/** The card's title: the slide's own first words, trimmed, never invented. */
function skTitle(s) {
  var first = [s.headline, s.title, s.kicker, s.sub, s.body, s.cta && s.cta.text, s.bullets && s.bullets[0], s.items && s.items[0] && s.items[0].title, s.sides && s.sides[0] && s.sides[0].text, s.attribution]
    .map(skPlain).filter(Boolean)[0] || "";
  if (!first && s.number && s.number.value != null) first = skPlain(s.number.value + (s.number.unit ? " " + s.number.unit : ""));
  var words = first.split(" "), out = "";
  for (var i = 0; i < words.length && out.length + words[i].length < 64; i++) out += (out ? " " : "") + words[i];
  return out + (out.length < first.length ? "…" : "");
}

function skSafeId(id) { return String(id == null ? "s" : id).replace(/[^A-Za-z0-9_-]/g, "_"); }

function skRealRows(s) {
  var rows = (s.items || []).filter(Boolean).map(function (i) { return { title: skPlain(i.title), text: skPlain(i.text) }; });
  if (!rows.length) rows = (s.bullets || []).map(function (b) { return { title: skPlain(b), text: "" }; });
  return rows;
}

/** The anchor a design plan chose for the slide, when one is saved: a chart, a mock-up, a photo, a number, an icon. */
function skAnchor(d, s, y) {
  var a = s.visual && s.visual.anchor, kind = a && a.kind, room = d.H - 18 - y;
  if (!kind || kind === "none" || kind === "rows" || room < 18) return false;
  if (kind === "photo" || kind === "mock") { d.pic(SK_PAD, y, 84, room, kind === "mock" ? "screenshot" : "photo"); return true; }
  if (kind === "chart") { for (var i = 0; i < 4; i++) d.rect(SK_PAD + 6 + i * 20, y + room - (8 + i * 6) - 2, 14, 8 + i * 6, i === 3 ? "accent" : "faint"); d.line(SK_PAD, y + room, SK_W - SK_PAD, y + room, 0.8, "line"); return true; }
  d.circle(SK_W / 2, y + room / 2, Math.min(14, room / 2.4), "faint");
  d.circle(SK_W / 2, y + room / 2, Math.min(7, room / 4.8), "accent");
  return true;
}

/** A free design carries its layout in markup. Only its structure is read here (the order of the fields and pictures and how they group), never its CSS. */
function skFreeTree(html) {
  var re = /<(\/?)([a-zA-Z][a-zA-Z0-9]*)([^>]*)>/g, stack = [], leaves = [], id = 0, m;
  while ((m = re.exec(html)) !== null) {
    var tag = m[2].toLowerCase();
    if (/^(br|hr|img|input)$/.test(tag)) continue;
    if (m[1]) { for (var k = stack.length - 1; k >= 0; k--) if (stack[k].tag === tag) { stack.length = k; break; } continue; }
    var attrs = m[3], pic = /data-picture="([^"]*)"/.exec(attrs), fld = /data-field="([^"]*)"/.exec(attrs);
    var node = { tag: tag, id: ++id };
    stack.push(node);
    if (pic) leaves.push({ kind: "pic", fit: (/data-fit="([^"]*)"/.exec(attrs) || [])[1] || "cover", chain: stack.map(function (n) { return n.id; }) });
    else if (fld) leaves.push({ kind: "field", field: fld[1], chain: stack.map(function (n) { return n.id; }) });
  }
  return leaves;
}

/** Lay a free slide out from its markup: the title and text as bars, each picture as a box, pictures that share a parent side by side,
 *  a picture with its caption as a card row. Returns false when the markup holds nothing to draw. */
function skFree(d, s) {
  var leaves = skFreeTree(String(s.free && s.free.html || ""));
  if (!leaves.length) return false;
  var groups = [], byKey = {};
  leaves.forEach(function (l) {
    var key = l.chain.length > 2 ? l.chain[1] : "L" + groups.length;
    if (!byKey[key]) { byKey[key] = { leaves: [] }; groups.push(byKey[key]); }
    byKey[key].leaves.push(l);
  });
  var P = SK_PAD, y = 15, flex = [], plan = groups.map(function (g) {
    var pics = g.leaves.filter(function (l) { return l.kind === "pic"; }), fields = g.leaves.filter(function (l) { return l.kind === "field"; });
    var subs = {}; g.leaves.forEach(function (l) { if (l.chain.length > 3) (subs[l.chain[2]] = subs[l.chain[2]] || []).push(l); });
    var cards = Object.keys(subs).filter(function (k) { return subs[k].some(function (l) { return l.kind === "pic"; }) && subs[k].some(function (l) { return l.kind === "field"; }); });
    var item = { pics: pics.length, fields: fields, cards: cards.length ? cards.map(function (k) { return subs[k]; }) : null };
    item.kind = item.cards ? "cards" : pics.length && !fields.length ? "pics" : pics.length === 1 && fields.length ? "cardrow" : pics.length ? "panel" : "text";
    return item;
  });
  var fixed = 0;
  plan.forEach(function (it) {
    if (it.kind === "text") it.h = it.fields.reduce(function (sum, f) {
      var big = /^(title|headline|kicker)$/.test(f.field), cta = /^cta/.test(f.field), n = skClamp(Math.ceil((skLen(skField(s, f.field)) || 20) / (big ? 17 : 27)), 1, 3);
      return sum + (cta ? 12 : big ? n * 8.8 + 6 : n * 5.1 + 4);
    }, 0);
    else if (it.kind === "cards") it.h = it.cards.length * 19 + 4;
    else if (it.kind === "cardrow") it.h = 19;
    else { it.h = 0; flex.push(it); }
    fixed += it.h || 0;
  });
  var avail = d.H - 15 - 22 - fixed, share = flex.length ? skClamp(avail / flex.length - 4, 16, 64) : 0;
  plan.forEach(function (it) {
    if (it.kind === "pics" || it.kind === "panel") it.h = share;
  });
  var shown = 0;
  plan.forEach(function (it) {
    shown++;
    if (it.kind === "text") {
      it.fields.forEach(function (f, i) {
        var name = f.field, text = skField(s, name), big = /^(title|headline|kicker)$/.test(name), cta = /^cta/.test(name);
        if (cta) { d.button(P, y, 52, 9); y += 12; return; }
        y = d.text(P, y, big ? 78 : 76, text, big ? 5.6 : 3.2, big ? 3.2 : 2.5, big ? 17 : 27, big ? 3 : 3, big ? "strong" : "mid") + (big ? 6 : 4);
      });
    } else if (it.kind === "pics") {
      var n = skClamp(it.pics, 1, 3), w = (84 - (n - 1) * 3) / n;
      for (var i = 0; i < n; i++) d.pic(P + i * (w + 3), y, w, it.h, "screenshot");
      y += it.h + 5;
    } else if (it.kind === "cardrow") {
      var cf = it.fields[0], ctext = cf ? skField(s, cf.field) : "";
      d.rect(P, y, 84, 16, "panel", { s: "line", rx: 1.8 });
      d.pic(P + 2.5, y + 2.5, 22, 11, "screenshot");
      d.text(P + 29, y + 4.2, 52, ctext, 3.2, 2.4, 22, 2, "strong");
      y += 19;
    } else if (it.kind === "cards") {
      it.cards.forEach(function (card, ci) {
        d.rect(P, y, 84, 16, "panel", { s: "line", rx: 1.8 });
        d.pic(P + 2.5, y + 2.5, 22, 11, "screenshot");
        var f = card.filter(function (l) { return l.kind === "field"; })[0], text = f ? skField(s, f.field) : "";
        d.text(P + 29, y + 4.2, 52, text, 3.2, 2.4, 22, 2, "strong");
        y += 19;
      });
      y += 2;
    } else {
      d.rect(P, y, 84, it.h, "panel", { s: "line", rx: 2 });
      var n2 = skClamp(it.pics, 1, 3), w2 = (84 - 6 - (n2 - 1) * 3) / n2;
      for (var j = 0; j < n2; j++) d.pic(P + 3 + j * (w2 + 3), y + 3, w2, it.h - 6, "screenshot");
      y += it.h + 5;
    }
  });
  return shown > 0;
}

/** The shapes of one slide. Every slide type has its own composition; one with a picture, a number or a chat shows them. */
function skSlide(s, d, o) {
  var H = d.H, W = SK_W, P = SK_PAD, v = s.variant || "", type = s.type, hasNumber = !!(s.number && s.number.value != null && s.number.value !== "");
  var slot = s.media && s.media.slot, picture = slot && SK_PICTURE_SLOTS[slot], cutout = slot === "cutout";
  var y;
  if (s.free && s.free.html && type !== "cover" && skFree(d, s)) return;
  function demo(at) {
    var lines = ((s.demo && s.demo.lines) || []).filter(Boolean), row = at;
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
    if (v === "presenter" || cutout || (o && o.person)) {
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
    if (!mf && v === "table") {
      d.rect(P, 14, 40, 5, "strong");
      var tr = skClamp((s.items && s.items.length) || 4, 3, 6), th = (H - 40 - P - 8) / tr;
      d.rect(P, 26, 84, 7, "panel", { s: "line", rx: 1.6 });
      d.rect(P + 4, 28.2, 24, 2.6, "strong"); d.rect(P + 52, 28.2, 24, 2.6, "accent");
      for (var r = 0; r < tr; r++) { d.rect(P, 35 + r * th, 84, th - 1.6, r % 2 ? "none" : "panel", { s: "line", rx: 1.2 }); d.rect(P + 4, 35 + r * th + th / 2 - 1.3, 20 + (r % 3) * 6, 2.6, "mid"); d.rect(P + 52, 35 + r * th + th / 2 - 1.3, 16 + ((r + 1) % 3) * 6, 2.6, "mid"); }
      return;
    }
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
    var rows = skRealRows(s), want = skClamp(rows.length || 4, 2, 8), rowH = Math.min(type === "setup" ? 15 : 13, (H - 38 - P - 8) / want), n = want;
    if (type === "summary" && v === "grid") {
      var cells = Math.min(n, 6), cw = 40;
      for (var g = 0; g < cells; g++) {
        d.rect(P + (g % 2) * 44, 34 + Math.floor(g / 2) * 28, cw, 24, "panel", { s: "line", rx: 2 });
        d.circle(P + (g % 2) * 44 + 7, 34 + Math.floor(g / 2) * 28 + 7, 3.4, "accent");
        d.rect(P + (g % 2) * 44 + 4, 34 + Math.floor(g / 2) * 28 + 15, 26, 3.4, "strong");
      }
    } else skRows(d, rows, 36, type === "checklist" ? "box" : type === "setup" ? "card" : "dot", n, rowH);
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
    if (o && o.person) d.person(60, H - 50, 38);
    y = d.text(P, 34, o && o.person ? 50 : 84, s.headline || s.title, 7, 3.4, 15, 3, "strong");
    for (var q = 0; q < 3; q++) d.circle(P + 6 + q * 17, y + 18, 6, q === 0 ? "accent" : "panel", { s: "line" });
    d.button(P, y + 32, 50, 9);
    return;
  }
  if (type === "cta") {
    var who = o && o.person;
    if (who) d.person(60, H - 50, 38);
    d.rect(P, 22, 24, 3, "accent");
    y = d.text(P, 34, who ? 50 : 84, s.headline || s.title || (s.cta && s.cta.text), 7, 3.4, 15, 3, "strong");
    d.text(P, y + 7, who ? 50 : 66, s.body || s.sub, 3.2, 2.4, who ? 16 : 28, 2, "mid");
    d.button(P, y + 32, who ? 46 : 56, 10);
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
  /* item and step, and anything else: a title, its explanation, and the picture, number, person or chat it came with */
  var person = (o && o.person) || cutout, wide = person ? 50 : 80, top = 18;
  if (person) d.person(60, H - 50, 38);
  if (hasNumber && (type === "item" || type === "step")) { d.rect(P, 14, 26, 14, "accent", { rx: 2 }); d.rect(P + 30, 22, 10, 3, "mid"); top = 33; }
  var numbered = !hasNumber && (type === "step" || v === "side-number" || v === "ghost-number" || v === "numeral" || v === "pill" || v === "track" || s.ord != null);
  if (numbered) d.circle(P + 6, 20, 6, "accent");
  y = d.text(P + (numbered ? 16 : 0), numbered ? 17 : top, (numbered ? 68 : wide) - (person ? 0 : 0), s.title || s.headline || s.sub, 5.6, 3.2, numbered ? 14 : person ? 10 : 17, person ? 4 : 2, "strong");
  var after = (s.demo && s.demo.lines && s.demo.lines.length) ? demo(y + 9) : d.text(P, y + 9, person ? 50 : 76, s.body || s.sub, 3.2, 2.6, person ? 16 : 26, picture ? 3 : 5, "mid");
  if ((s.bullets || []).length && !picture) {
    var bl = skClamp(s.bullets.length, 1, 3);
    for (var m = 0; m < bl; m++) { d.circle(P + 2, after + 9 + m * 8, 1.6, "accent"); d.rect(P + 7, after + 7.6 + m * 8, skClamp(skLen(s.bullets[m]) * 2.2, 24, person ? 40 : 66), 2.8, "mid"); }
  }
  if (picture || (type === "item" && v === "media")) skPictureBelow(d, Object.assign({}, s, { media: { slot: picture ? slot : "photo" } }), after + 10);
  else if (!person) skAnchor(d, s, after + 10);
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

/** Who stands on a slide beside the words. The cover takes the person its look and its portrait give it (a presenter variant, a portrait on the cover, or a Presence look
 *  with poses in the brand); an inner slide takes one only from the brand's frequency, never on a dense slide (steps, lists, tables, grids). */
var SK_DENSE = { checklist: 1, summary: 1, setup: 1, compare: 1, "myth-fact": 1, grid: 1, timeline: 1, stat: 1, proof: 1, offer: 1 };
function skPerson(spec, brand, s, i, count) {
  var lib = brand && brand.visual && brand.visual.presenter && brand.visual.presenter.version === 1 ? brand.visual.presenter : null;
  var presence = /^presence/.test(String(spec.style && spec.style.presetId || ""));
  var want = s.visual && s.visual.person;   // the creator's own choice for this slide comes first
  if (want && want.show === false) return false;
  if (want && (want.show || want.pose) && presence && lib && s.type !== "cover") return !(s.type === "step" || s.type === "grid" || s.type === "timeline");
  if (s.type === "cover") return s.variant === "presenter" || !!(spec.cover && spec.cover.presenter && spec.cover.presenter.assetId) || (presence && !!lib);
  if (!presence || !lib || SK_DENSE[s.type] || (s.free && s.free.html)) return false;
  var last = i === count - 1;
  return lib.frequency === "cover-only" ? false : lib.frequency === "cover-closing" ? last : i % 2 === 1;
}

/** The model of the whole sketch: {w, h, rtl, slides: [{id, n, type, title, role, shapes}]}. title is the slide's own first words; role is a string key
 *  (sketch.does.<type>) only for the types whose job the type name does not already say. spec.slides entries and fields may be missing: nothing here throws. */
var SK_ROLES = { rehook: 1, setup: 1, share: 1, proof: 1, "story-beat": 1 };
function sketchModel(spec, brand) {
  spec = spec || {};
  var canvas = spec.canvas || {}, H = Math.round(SK_W * (canvas.h || 1440) / (canvas.w || 1080));
  var rtl = !spec.locale || spec.locale.dialect !== "en";
  var list = (Array.isArray(spec.slides) ? spec.slides : []).filter(function (s) { return s && typeof s === "object"; });
  return {
    w: SK_W, h: H, rtl: rtl,
    slides: list.map(function (s, i) {
      var d = skBoard(H, rtl), person = skPerson(spec, brand, s, i, list.length);
      try { skSlide(s, d, { person: person }); if (SK_CENTERED[s.type] && !person) skCenter(d.shapes, H); }
      catch (e) { d = skBoard(H, rtl); skSlide({ type: "item", title: skTitle(s) }, d, {}); }
      skFooter(d, i === list.length - 1);
      return { id: s.id == null ? "s" + (i + 1) : String(s.id), n: i + 1, type: String(s.type || "item"), title: skTitle(s), role: SK_ROLES[s.type] ? "sketch.does." + s.type : "", shapes: d.shapes };
    })
  };
}

function skNum(n) { return String(Math.round(n * 100) / 100); }
function skFill(tone) { return SK_TONES[tone] || SK_TONES.none; }

/** One slide as an SVG string. */
function sketchSvg(slide, model) {
  var out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + model.w + " " + model.h + '" class="sk-svg" aria-hidden="true" focusable="false">',
    '<rect x="0.3" y="0.3" width="' + (model.w - 0.6) + '" height="' + (model.h - 0.6) + '" rx="2.4" fill="var(--sk-bg,#fff)" stroke="' + SK_TONES.line + '" stroke-width="0.6"/>',
    '<clipPath id="sk-c-' + skSafeId(slide.id) + '"><rect x="0.3" y="0.3" width="' + (model.w - 0.6) + '" height="' + (model.h - 0.6) + '" rx="2.4"/></clipPath><g clip-path="url(#sk-c-' + skSafeId(slide.id) + ')">'];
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
  return !(spec.slides || []).some(function (s) { return s && ((s.visual && !/^(person|place)(,(person|place))?$/.test(Object.keys(s.visual))) || s.free); });   // a visual holding only what the creator chose by hand is not a plan
}

/* Published for the Studio's Preview (cs-brandbook.js) and for render_contact.mjs, which loads this chunk without a page. */
if (CS.ui && CS.ui._) { CS.ui._pure = CS.ui._pure || {}; Object.assign(CS.ui._pure, { sketchModel: sketchModel, sketchSvg: sketchSvg, needsSketch: needsSketch }); }
})();
