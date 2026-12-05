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
