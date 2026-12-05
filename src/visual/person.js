/* src/visual/person.js - Presence part 3. CS.visual.person: what validation and the QA notes need around slide.visual.person (the picker's own model is
 * cs-visual-ui, src/visual-ui/person-model.js). Everything here reads the engine's own core.presenter.select (with the library lookup answering "present"), so the picker, the QA notes and the
 * render can never disagree. Pure: no DOM, no network, no image tool. */
(function () {
  var V = CS.visual, POSES = ["presenting", "pointing", "thinking", "arms-crossed", "talking"];
  // One name per pose per dialect: the picker's strings (person.pose.*), the QA notes and brand setup (question-bank VI-12) all say these words.
  var NAMES = {
    eg: { presenting: "بتعرض", pointing: "بتشاور", thinking: "بتفكّر", "arms-crossed": "إيدك مكتّفة", talking: "بتتكلم" },
    gulf: { presenting: "تعرض", pointing: "تشير", thinking: "تفكر", "arms-crossed": "يدينك مكتفة", talking: "تتكلم" },
    levant: { presenting: "بتعرض", pointing: "بتشير", thinking: "بتفكّر", "arms-crossed": "إيديك مكتّفة", talking: "بتحكي" },
    "msa-white": { presenting: "عرض", pointing: "إشارة", thinking: "تفكير", "arms-crossed": "ذراعان متقاطعتان", talking: "حديث" },
    en: { presenting: "presenting", pointing: "pointing", thinking: "thinking", "arms-crossed": "arms crossed", talking: "talking" }
  };
  function name(key, dialect) { return (NAMES[dialect] || NAMES["msa-white"])[key] || key; }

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
  function handmade(slide) { return !!slide.free && typeof slide.free.html === "string" && slide.type !== "cover"; }
  function hasHost(slide) { return handmade(slide) && slide.free.html.indexOf("cs-presence-pose") >= 0 && /data-picture=["']presenter["']/.test(slide.free.html); }

  function defaultSide(spec) { return (spec.locale && spec.locale.dialect) === "en" ? "right" : "left"; }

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
      if (handmade(s) && p.side) out.push({ path: at, message: "a hand-designed slide fixes the person's side in its own layout" });
    });
    return out;
  }

  V._.register("person", { POSES: POSES, NAMES: NAMES, name: name, pick: pick, library: library, handmade: handmade, hasHost: hasHost, cleanPerson: cleanPerson,
    gaps: gaps, check: check, applies: capable, defaultSide: defaultSide });
})();
