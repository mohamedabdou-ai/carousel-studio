/* Presence reads portraits from the post's local assets. A directional cutout fades toward the copy. */
(function () {
  var core = CS.core;

  function freePicture(slide) {
    if (!slide.free?.html || !CS.visual?.free || !slide.free.html.includes("cs-presence-pose")) return null;
    function find(node) {
      if (node.attrs?.["data-picture"] && (node.attrs.class || "").split(/\s+/).includes("cs-presence-pose")) return node.attrs["data-picture"];
      for (var child of node.children || []) {
        var picture = find(child);
        if (picture) return picture;
      }
      return null;
    }
    return find(CS.visual.free.parse(slide.free.html));
  }

  function candidates(slide, closing, spec, freeId) {
    if (slide.free?.html && !freeId) return [];
    if (["step", "grid", "timeline"].includes(slide.type) || slide.variant === "table" || slide.demo?.lines?.length) return [];
    if (slide.type !== "cover" && (slide.media?.assetId || (slide.visual?.anchor?.kind && slide.visual.anchor.kind !== "none"))) return [];
    // A fourth row already needs the person's column. Free layouts with three rows can use their authored widths.
    if ((slide.bullets || slide.items || []).length > 3 || core.spec.wordCounts(slide).total > (freeId ? 45 : 32)) return [];
    var groups = [slide.kicker, slide.headline || slide.title, slide.sub || slide.body, slide.bullets?.length || slide.items?.length || slide.sides?.length,
      slide.number, slide.cta?.text, slide.bridge, slide.media?.assetId];
    if (groups.filter(Boolean).length > 3) return [];
    if (slide.type === "cover") return ["presenting", "arms-crossed"];
    if (closing && ["cta", "share", "offer", "summary"].includes(slide.type)) return ["talking"];
    if (["compare", "myth-fact"].includes(slide.type) || /[؟?]/.test([slide.headline, slide.title, slide.cta?.text].join(" "))) return ["thinking"];
    if (slide.type === "stat" || slide.number || slide.type === "quote") return ["arms-crossed"];
    var listed = slide.bullets?.length || slide.items?.length, opinion = ["opinion", "hot-take"].includes(spec.contentType) || spec.architecture === "opinion";
    if (opinion && !listed) return ["arms-crossed"];   // an unnumbered opinion does not point at an imaginary list
    if (["item", "checklist", "summary"].includes(slide.type) || listed) return ["pointing"];
    return [];
  }

  function select(cx, lookup) {
    var lib = cx.brand?.visual?.presenter, edge = cx.dir === "rtl" ? "right" : "left";
    var explicitCover = cx.spec.cover?.presenter;
    function image(key, id, treatment, face) {
      var a = id && lookup(cx, id);
      return a && (a.mime ? /^image\//.test(a.mime) : /^(image|svg)$/.test(a.kind)) ? { key, assetId: id, treatment, face, url: a.url } : null;
    }
    function fromLibrary(key) {
      var pose = lib?.poses?.[key];
      return pose && (image(key, pose.cutoutByFadeEdge?.[edge], "cutout", pose.face) || image(key, pose.portraitAssetId, "framed", pose.face));
    }
    function choose(slide, index, previous) {
      var cover = slide.type === "cover", last = index === cx.total - 1;
      if (cover && core.resolve.variantFor(cx.tokens, slide).variant !== "presenter") return null;
      if (cover && explicitCover?.assetId) return image(explicitCover.assetId, explicitCover.assetId, explicitCover.treatment === "cutout" ? "cutout" : "framed");
      if (!lib || lib.version !== 1) return null;
      var authored = cover ? null : freePicture(slide);
      if (!cover && (lib.frequency === "cover-only" || (lib.frequency === "cover-closing" && !last))) return null;
      if (authored && authored !== "presenter") return image(authored, authored, null);
      for (var key of candidates(slide, last, cx.spec, authored)) {
        var pose = fromLibrary(key);
        if (pose && (!previous || previous.key !== key && previous.assetId !== pose.assetId && previous.url !== pose.url)) return pose;
      }
      return null;
    }
    if (!lib && cx.type !== "cover") return null;
    var previous = null;
    for (var i = 0; i <= cx.index; i++) previous = choose(i === cx.index ? cx.slide : cx.spec.slides[i], i, previous);
    return previous;
  }

  function mark(node, pose) {
    node.dataset.presenterPose = pose.key;
    if (pose.treatment) node.dataset.treatment = pose.treatment;
    if (pose.face) node.dataset.presenterFace = [pose.face.x, pose.face.y, pose.face.w, pose.face.h].join(",");
  }

  function coverSpec(spec, brand, lookup) {
    var slide = spec?.slides?.[0];
    if (slide?.type !== "cover" || (spec.style?.presetId || brand?.visual?.presetId || "").split("@")[0] !== "presence") return false;
    if (!core.registry.hasPreset("presence")) return false;
    var tokens = core.resolve.slide(core.resolve.post(spec, brand), slide);
    if (core.resolve.variantFor(tokens, slide).variant !== "presenter") return false;
    return !!select(core.compose.context(spec, slide, tokens, brand), lookup);
  }
  // These recipes move text or overlays across the photographed face. Every other recipe stays available.
  var EXCLUDED = ["story", "map-dots", "drop-clock", "zoom"];
  function recipes() {
    var ids = Object.keys(CS.motion?.recipes || {});
    if (!ids.length) ids = core.registry.getPreset("presence").motion.allowed;
    if (ids.indexOf("none") < 0) ids = ids.concat("none");
    var first = ["highlight-sweep", "calm"], rest = ids.filter(id => EXCLUDED.indexOf(id) < 0 && first.indexOf(id) < 0).sort();
    return first.concat(rest);
  }
  function checkMotion(id) {
    id = (CS.motion?.alias || {})[id] || id;
    if (id && EXCLUDED.indexOf(id) >= 0) {
      var ids = recipes();
      throw new CS.CSError("E_USAGE", 'Motion "' + id + '" covers the face of the presenter. Choose ' + ids.slice(0, -1).join(", ") + " or " + ids[ids.length - 1] + ".");
    }
  }

  function credit(cx, main) {
    var s = cx.slide, values = [s.headline, s.sub, s.title, s.body, s.cta?.text, ...(s.bullets || []),
      ...(s.sides || []).map(x => x.text), ...(s.items || []).flatMap(x => [x.title, x.text, x.value])];
    if (!s.number?.value && !values.some(x => /[0-9٠-٩۰-۹]/.test(x || ""))) return "";
    var attribution = s.attribution?.trim(), existing = main.querySelector('[data-slot="attribution"]')?.textContent.trim();
    if (attribution && !existing) return attribution;
    var ids = [s.number?.sourceId, ...(s.sourceIds || [])], sources = cx.spec.sources || [];
    for (var id of ids) {
      var source = id && sources.find(x => x.id === id);
      if (!source?.accessed) continue;
      var name = source.location;
      if (!name && /^https?:\/\//i.test(source.ref || "")) {
        try { name = new URL(source.ref).hostname; } catch (_) { /* no readable source label */ }
      }
      if (name) {
        if (existing?.includes(name) && existing.includes(source.accessed)) return "";
        return name + " · " + source.accessed;
      }
    }
    return "";
  }

  core.presenter = { select, mark, coverSpec, recipes, checkMotion, credit, excluded: EXCLUDED };
})();
