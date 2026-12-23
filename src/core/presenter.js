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

  // The asked-for pose first, then the nearest by meaning.
  var NEAREST = {
    presenting: ["presenting", "arms-crossed", "talking", "pointing", "thinking"],
    pointing: ["pointing", "talking", "presenting", "arms-crossed", "thinking"],
    thinking: ["thinking", "arms-crossed", "talking", "presenting", "pointing"],
    "arms-crossed": ["arms-crossed", "thinking", "presenting", "talking", "pointing"],
    talking: ["talking", "presenting", "pointing", "arms-crossed", "thinking"]
  };

  function candidates(slide, closing, spec, freeId, force) {
    if (slide.free?.html && !freeId) return [];
    if (["step", "grid", "timeline"].includes(slide.type) || slide.variant === "table" || slide.demo?.lines?.length) return [];
    if (slide.type !== "cover" && (slide.media?.assetId || (slide.visual?.anchor?.kind && slide.visual.anchor.kind !== "none"))) return [];
    // A fourth row already needs the person's column. Free layouts with three rows can use their authored widths.
    if ((slide.bullets || slide.items || []).length > 3 || !beside(slide, freeId)) return [];
    var groups = [slide.kicker, slide.headline || slide.title, slide.sub || slide.body, slide.bullets?.length || slide.items?.length || slide.sides?.length,
      slide.number, slide.cta?.text, slide.bridge, slide.media?.assetId];
    if (groups.filter(Boolean).length > 3) return [];
    var listed = slide.bullets?.length || slide.items?.length, opinion = ["opinion", "hot-take"].includes(spec.contentType) || spec.architecture === "opinion";
    var question = /[؟?]/.test([slide.headline, slide.title, slide.cta?.text].join(" "));
    if (slide.type === "cover") return NEAREST.presenting;
    if (["compare", "myth-fact"].includes(slide.type) || question) return NEAREST.thinking;
    if (closing && ["cta", "share", "offer", "summary"].includes(slide.type)) return NEAREST.talking;
    if (slide.type === "stat" || slide.number || slide.type === "quote") return NEAREST["arms-crossed"];
    if (opinion && !listed) return NEAREST["arms-crossed"];
    if (["item", "checklist", "summary"].includes(slide.type) || listed) return NEAREST.pointing;
    return force ? NEAREST.talking : [];   // the creator asked for a person where the rules give none
  }

  // Whether the copy fits beside the person, decided on the text alone (so selection never depends on what was rendered).
  // The column holds about 10 title characters or 20 body characters a line; a closing call allows 3 lines (D6.lines), other slides 6.
  function beside(s, free) {
    if (core.spec.wordCounts(s).total > (free ? 45 : 32)) return false;
    if (free || s.type === "cover") return true;
    var lines = Math.ceil(((s.headline || s.title || "").length) / 10) + Math.ceil(((s.sub || s.body || "").length) / 20);
    return lines <= (s.type === "cta" ? 3 : 6) &&
      ![s.headline, s.title, s.sub, s.body, ...(s.bullets || [])].join(" ").split(/\s+/).some(w => w.length > 12);
  }
  function capable(id) { try { return !!core.registry.getPreset(id).capabilities?.presenterCover; } catch (e) { return false; } }

  function select(cx, lookup) {
    var lib = cx.brand?.visual?.presenter, rtl = cx.dir === "rtl", edge;
    var explicitCover = cx.spec.cover?.presenter;
    function image(key, id, treatment, face) {
      var a = id && lookup(cx, id);
      return a && (a.mime ? /^image\//.test(a.mime) : /^(image|svg)$/.test(a.kind)) ? { key, assetId: id, treatment, face, url: a.url } : null;
    }
    function fromLibrary(key) {   // `edge`: the side of the cut-out that fades into the copy
      var pose = lib?.poses?.[key];
      return pose && (image(key, pose.cutoutByFadeEdge?.[edge], "cutout", pose.face) || image(key, pose.portraitAssetId, "framed", pose.face));
    }
    function choose(slide, index, previous) {
      var cover = slide.type === "cover", last = index === cx.total - 1, want = slide.visual?.person || {}, asked = want.pose, force = want.show || asked;
      if (cover && (cx.spec.cover?.motion?.clip || core.resolve.variantFor(cx.tokens, slide).variant !== "presenter")) return null;
      if (cover && explicitCover?.assetId) return image(explicitCover.assetId, explicitCover.assetId, explicitCover.treatment === "cutout" ? "cutout" : "framed");
      if (!lib || lib.version !== 1 || want.show === false) return null;
      var authored = cover ? null : freePicture(slide);
      if (!cover && !force && (lib.frequency === "cover-only" || (lib.frequency === "cover-closing" && !last))) return null;
      if (authored && authored !== "presenter") return image(authored, authored, null);
      // The creator's side only moves a slide laid out by the engine; the cover and a hand-designed slide keep their own edge.
      var flip = !cover && !authored && want.side === (rtl ? "right" : "left");
      edge = rtl !== flip ? "right" : "left";
      var keys = candidates(slide, last, cx.spec, authored, force), fits = key => {
        var pose = fromLibrary(key);
        return pose && (!previous || previous.key !== key && previous.assetId !== pose.assetId && !(previous.url && previous.url === pose.url)) ? pose : null;
      };
      if (asked && keys.length) keys = NEAREST[asked] || keys;   // an asked-for pose may repeat the previous one
      var exact = keys.length && (asked ? fromLibrary(keys[0]) : fits(keys[0])), got = exact;
      if (!got) {   // fallback: a cut-out first
        var rest = keys.slice(1).map(fits).filter(Boolean);
        got = rest.find(p => p.treatment === "cutout") || rest[0] || (asked && keys.slice(1).map(fromLibrary).find(Boolean)) || null;
      }
      return got && flip ? Object.assign({}, got, { flip: true }) : got;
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
    if (slide?.type === "cover" && /^identity@/.test(spec.style?.presetId) && CS.identity) return CS.identity.person(spec, lookup);
    if (slide?.type !== "cover" || !capable((spec.style?.presetId || brand?.visual?.presetId || "").split("@")[0])) return false;
    var tokens = core.resolve.slide(core.resolve.post(spec, brand), slide);
    if (core.resolve.variantFor(tokens, slide).variant !== "presenter") return false;
    return !!select(core.compose.context(spec, slide, tokens, brand), lookup);
  }
  core.presenter = { select, mark, coverSpec, capable };
})();
