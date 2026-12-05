/* src/visual/person.js - Presence part 3. CS.visual.person: the model behind the creator's pose picker and the checks around slide.visual.person.
 * Everything here reads the engine's own core.presenter.select (with the library lookup answering "present"), so the picker, the QA notes and the
 * render can never disagree. Pure: no DOM, no network, no image tool. */
(function () {
  var V = CS.visual, POSES = ["presenting", "pointing", "thinking", "arms-crossed", "talking"];
  var FIXED = { step: 1, grid: 1, timeline: 1 };

  function presetOf(spec, brand) { return String((spec.style && spec.style.presetId) || (brand && brand.visual && brand.visual.presetId) || "").split("@")[0]; }
  function library(brand) { var l = brand && brand.visual && brand.visual.presenter; return l && l.version === 1 ? l : null; }
  function capable(spec, brand) { return CS.core.presenter.capable(presetOf(spec, brand)); }
  function cleanPerson(p) {
    var o = {};
    if (p && p.pose) o.pose = p.pose;
    if (p && p.side) o.side = p.side;
    if (p && typeof p.show === "boolean") o.show = p.show;
    return Object.keys(o).length ? o : null;
  }
  function look(asset) { return asset ? { url: "cs-person:" + asset, mime: "image/webp" } : null; }
  function lookup(cx, id) { return look(id); }

  /** What select() answers for slide `i` of `spec`, with `person` standing in for that slide's own choice when given (null removes it). */
  function pick(spec, brand, i, person) {
    var slides = spec.slides.slice(), s = slides[i];
    if (person !== undefined) {
      var visual = Object.assign({}, s.visual);
      if (person) visual.person = person; else delete visual.person;
      slides[i] = Object.assign({}, s, { visual: visual });
    }
    var work = Object.assign({}, spec, { slides: slides }), slide = slides[i];
    var tokens = CS.core.resolve.slide(CS.core.resolve.post(work, brand), slide);
    return CS.core.presenter.select(CS.core.compose.context(work, slide, tokens, brand, {}), lookup);
  }
  function hostless(slide) { return !!slide.free && typeof slide.free.html === "string" && slide.type !== "cover"; }
  function hasHost(slide) { return hostless(slide) && slide.free.html.indexOf("cs-presence-pose") >= 0 && /data-picture=["']presenter["']/.test(slide.free.html); }

  /** Why a slide has no room for the person, as a code the Studio words: cover-layout, hand-none, layout, picture, long. */
  function whyNot(spec, slide) {
    if (slide.type === "cover") return "cover-layout";
    if (hostless(slide) && !hasHost(slide)) return "hand-none";
    if (FIXED[slide.type] || slide.variant === "table" || (slide.demo && slide.demo.lines && slide.demo.lines.length)) return "layout";
    if ((slide.media && slide.media.assetId) || (slide.visual && slide.visual.anchor && slide.visual.anchor.kind && slide.visual.anchor.kind !== "none")) return "picture";
    return "long";
  }

  function defaultSide(spec) { return (spec.locale && spec.locale.dialect) === "en" ? "right" : "left"; }
  function other(side) { return side === "left" ? "right" : "left"; }

  /** The picker's state for one slide. `ok` false: the post has no Presence look or no pose library, the Studio shows nothing or a one-line note. */
  function model(spec, brand, id) {
    var i = spec.slides.findIndex(function (s) { return s.id === id; }), slide = spec.slides[i];
    var out = { ok: false, library: false, poses: [], sides: [], count: 0 };
    if (!slide || !capable(spec, brand)) return out;
    var lib = library(brand);
    out.ok = true; out.library = !!lib && Object.keys(lib.poses || {}).length > 0; out.count = lib ? Object.keys(lib.poses || {}).length : 0;
    out.cover = slide.type === "cover"; out.hand = hostless(slide); out.index = i;
    out.choice = cleanPerson(slide.visual && slide.visual.person);
    out.defaultSide = defaultSide(spec);
    if (!out.library) return out;
    var shown = pick(spec, brand, i), prev = i > 0 ? pick(spec, brand, i - 1) : null;
    var coverFile = out.cover && spec.cover && spec.cover.presenter && spec.cover.presenter.assetId;
    var placeable = !!(shown || pick(spec, brand, i, { show: true }));
    var reason = coverFile ? "cover-picture" : placeable ? null : whyNot(spec, slide);
    out.shown = shown ? { pose: shown.key, treatment: shown.treatment, flipped: !!shown.flip } : null;
    out.side = shown && !out.cover && !out.hand ? (shown.flip ? other(out.defaultSide) : out.defaultSide) : out.defaultSide;
    out.reason = reason;
    var base = out.choice && out.choice.show === false ? null : out.choice;
    POSES.forEach(function (key) {
      var o = { key: key, state: "available", reason: null, assetId: null };
      var p = lib.poses && lib.poses[key];
      if (p) o.assetId = p.portraitAssetId || (p.cutoutByFadeEdge && (p.cutoutByFadeEdge.right || p.cutoutByFadeEdge.left)) || null;
      if (!p) { o.state = "missing"; o.reason = "missing"; }
      else if (reason) { o.state = "blocked"; o.reason = reason; }
      else {
        var chosen = pick(spec, brand, i, Object.assign({}, base && base.side && !out.cover && !out.hand ? { side: base.side } : null, { pose: key }));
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
        var chosen = pick(spec, brand, i, Object.assign({}, base, { side: side }));
        if (!chosen || chosen.key !== shown.key) { o.state = "blocked"; o.reason = "no-cutout"; }
      }
      out.sides.push(o);
    });
    out.canRemove = shown ? (out.cover ? { ok: false, reason: "cover-remove" } : { ok: true }) : { ok: false, reason: null };
    out.canAdd = shown ? { ok: false, reason: null } : reason ? { ok: false, reason: reason } : { ok: true };
    return out;
  }

  /** The visual object after the creator's change. kind: pose (value key), side (value left|right), remove, add, reset. Returns undefined when nothing is left. */
  function next(visual, kind, value, spec) {
    var v = Object.assign({}, visual), p = Object.assign({}, v.person);
    if (kind === "pose") p = Object.assign({}, p.show === false ? null : p, { pose: value }), delete p.show;
    else if (kind === "side") { if (value === defaultSide(spec)) delete p.side; else p.side = value; if (p.show === false) delete p.side; }
    else if (kind === "remove") p = { show: false };
    else if (kind === "add") p = { show: true };
    else p = null;
    p = cleanPerson(p);
    if (p) v.person = p; else delete v.person;
    return Object.keys(v).length ? v : undefined;
  }

  /** Slides whose person differs from what was asked: an explicit pose the library lacks, or the pose the rules wanted and the library lacks. */
  function gaps(spec, brand) {
    var out = [], lib = library(brand);
    if (!lib || !capable(spec, brand) || !spec.slides) return out;
    var full = { poses: {} };
    POSES.forEach(function (k) { full.poses[k] = { portraitAssetId: "gap-" + k }; });
    var all = Object.assign({}, brand, { visual: Object.assign({}, brand.visual, { presenter: Object.assign({}, lib, full) }) });
    spec.slides.forEach(function (s, i) {
      var want = s.visual && s.visual.person, asked = want && want.pose, shown = pick(spec, brand, i);
      if (!shown || (want && want.show === false)) return;
      if (asked) { if (shown.key !== asked && !(lib.poses && lib.poses[asked])) out.push({ slide: s.id, want: asked, shown: shown.key, explicit: true }); return; }
      var ideal = pick(spec, all, i);
      if (ideal && ideal.key !== shown.key && !(lib.poses && lib.poses[ideal.key])) out.push({ slide: s.id, want: ideal.key, shown: shown.key, explicit: false });
    });
    return out;
  }

  /** The structural promises of a person choice, shared word for word with validate.py. [{path, message}] */
  function check(spec) {
    var out = [];
    (spec && spec.slides || []).forEach(function (s, i) {
      var p = s && s.visual && s.visual.person, at = "/slides/" + i + "/visual/person";
      if (!p || typeof p !== "object") return;
      if (p.show === false && (p.pose || p.side)) out.push({ path: at, message: "a slide without the person cannot also choose a pose or a side" });
      if (s.type === "cover" && p.show === false) out.push({ path: at, message: "the cover keeps its person; choose another cover layout to drop it" });
      if (s.type === "cover" && p.side) out.push({ path: at, message: "the cover's layout fixes the person's side" });
      if (hostless(s) && p.side) out.push({ path: at, message: "a hand-designed slide fixes the person's side in its own layout" });
    });
    return out;
  }

  V._.register("person", { POSES: POSES, model: model, next: next, gaps: gaps, check: check, applies: capable, defaultSide: defaultSide, whyNot: whyNot });
})();
