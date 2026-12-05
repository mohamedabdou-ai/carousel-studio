/* Presence part 3: the creator's own choice for the person on a slide (slide.visual.person) is honoured first by select(),
 * deterministically and in any render order. Synthetic library; nothing from a real brand. */
(function () {
  var test = CST.test, eq = CST.eq, assert = CST.assert;

  async function registerPresence() {
    await FX.setup();
    var style = "/plugins/carousel-studio/skills/carousel-design/styles/presence/";
    var [preset, decor] = await Promise.all([fetch(style + "preset.json").then(r => r.json()), fetch(style + "decor.css").then(r => r.text())]);
    CS.core.registry.registerPreset(preset, decor);
  }
  // presenting and thinking have a cut-out for each fade edge; talking is a framed portrait; pointing and arms-crossed are missing.
  function library() {
    var brand = FX.brand();
    brand.visual.presenter = { version: 1, poses: {
      presenting: { cutoutByFadeEdge: { right: "pr-r", left: "pr-l" } },
      thinking: { cutoutByFadeEdge: { right: "th-r", left: "th-l" } },
      talking: { portraitAssetId: "talk" } } };
    return brand;
  }
  var ASSETS = ["pr-r", "pr-l", "th-r", "th-l", "talk"].map(id => ({ id, kind: "image", mime: "image/png", ref: "asset:" + id }));
  function make(patch, slides) {
    var spec = FX.makeSpec(slides || [
      { type: "cover", headline: "اليوم" },
      { type: "checklist", title: "قائمة", bullets: ["جرب", "احفظ"] },
      { type: "checklist", title: "قائمة", bullets: ["راجع"] },
      { type: "rehook", headline: "جاهز" },
      { type: "step", title: "اختر" },
      { type: "cta", title: "جرب", cta: { kind: "save", text: "احفظ البوست" } }
    ], { preset: "presence", metaLabel: "Studio" });
    spec.cover = {}; spec.assets = ASSETS; delete spec.id;
    if (patch) patch(spec);
    return spec;
  }
  function host(spec, i, brand) { return FX.build(spec, i, { brand: brand || library() }); }
  function pose(spec, i, brand) { return host(spec, i, brand).querySelector("[data-presenter-pose]")?.dataset.presenterPose || null; }
  function asset(spec, i, brand) { return host(spec, i, brand).querySelector("[data-presenter-pose]")?.dataset.asset || null; }
  function all(spec, brand) { return spec.slides.map((s, i) => pose(spec, i, brand)); }
  function choose(spec, i, person) { spec.slides[i].visual = Object.assign({}, spec.slides[i].visual, { person: person }); }

  test("choice: a post whose slides carry no choice renders as before, and an empty visual changes nothing", async function () {
    await registerPresence();
    var plain = make(), withVisual = make(s => { s.slides[1].visual = { recipe: "under" }; });
    CST.deepEq(all(plain), ["presenting", "thinking", "presenting", null, null, "talking"]);
    CST.deepEq(all(withVisual), all(plain));
    eq(host(plain, 1).getAttribute("data-presenter-flip"), null);
  });

  test("choice: an explicit pose wins over the rule, and a repeat of the previous pose is allowed", async function () {
    await registerPresence();
    var spec = make(); choose(spec, 1, { pose: "thinking" }); choose(spec, 2, { pose: "thinking" });
    eq(pose(spec, 1), "thinking");
    eq(pose(spec, 2), "thinking", "the same pose twice in a row is the creator's call");
    var after = make(); choose(after, 1, { pose: "presenting" });
    eq(pose(after, 1), "presenting", "the cover also shows presenting: still allowed when asked for");
    eq(pose(after, 2), "thinking", "the engine's own choice on the next slide avoids the explicit pose before it");
  });

  test("choice: an explicit pose the library lacks falls back to the nearest one", async function () {
    await registerPresence();
    var spec = make(); choose(spec, 1, { pose: "arms-crossed" });
    eq(pose(spec, 1), "thinking", "arms-crossed is missing: thinking is the nearest present pose");
    choose(spec, 2, { pose: "pointing" });
    eq(pose(spec, 2), "presenting", "pointing is missing: the nearest is talking then presenting by order, a cut-out first");
  });

  test("choice: show false removes the person; show true adds one where the rule gives none and the layout has room", async function () {
    await registerPresence();
    var spec = make(); choose(spec, 1, { show: false });
    eq(pose(spec, 1), null);
    eq(pose(spec, 2), "presenting", "the slide after a removal is chosen as if the removed slide had no person");
    choose(spec, 3, { show: true });
    eq(pose(spec, 3), "talking", "a plain slide the rules leave empty takes the neutral talking pose");
    choose(spec, 4, { show: true });
    eq(pose(spec, 4), null, "a step slide has no room beside the copy, so adding changes nothing");
    var cover = make(); choose(cover, 0, { show: false });
    eq(pose(cover, 0), null);
  });

  test("choice: add or pose beats the brand's frequency, and a pose alone adds the person", async function () {
    await registerPresence();
    var brand = library(); brand.visual.presenter.frequency = "cover-only";
    var spec = make(); 
    CST.deepEq(all(spec, brand), ["presenting", null, null, null, null, null]);
    choose(spec, 2, { pose: "talking" }); choose(spec, 3, { show: true });
    CST.deepEq(all(spec, brand), ["presenting", null, "talking", "presenting", null, null]);
  });

  test("choice: the side picks the other fade edge and flips the layout; the default side changes nothing", async function () {
    await registerPresence();
    var spec = make();
    eq(asset(spec, 1), "th-r");
    choose(spec, 2, { side: "left" });
    eq(asset(spec, 2), "pr-r", "RTL: the person already stands on the left, its cut-out fades on the right");
    eq(host(spec, 2).getAttribute("data-presenter-flip"), null);
    choose(spec, 2, { side: "right" });
    eq(asset(spec, 2), "pr-l", "the person on the right fades on the left");
    eq(host(spec, 2).getAttribute("data-presenter-flip"), "1");
    spec.locale.dialect = "en";
    eq(asset(spec, 2), "pr-l", "LTR: the default side is the right");
    eq(host(spec, 2).getAttribute("data-presenter-flip"), null);
    choose(spec, 2, { side: "left" });
    eq(asset(spec, 2), "pr-r");
    eq(host(spec, 2).getAttribute("data-presenter-flip"), "1");
    choose(spec, 5, { side: "left" });
    eq(host(spec, 5).getAttribute("data-presenter-flip"), "1", "a framed portrait flips too");
  });

  test("choice: the cover keeps its own side", async function () {
    await registerPresence();
    var a = make(), b = make(); choose(b, 0, { side: "right" });
    eq(asset(b, 0), asset(a, 0));
    eq(host(b, 0).getAttribute("data-presenter-flip"), null);
  });

  test("choice: selection is the same in any render order and alone", async function () {
    await registerPresence();
    var spec = make(); choose(spec, 1, { pose: "thinking" }); choose(spec, 2, { pose: "thinking" }); choose(spec, 3, { show: false }); choose(spec, 5, { pose: "presenting" });
    var forward = all(spec), backward = spec.slides.map((s, i) => i).reverse().map(i => pose(spec, i)).reverse();
    CST.deepEq(backward, forward);
    var alone = make(); choose(alone, 1, { pose: "thinking" }); choose(alone, 2, { pose: "thinking" }); choose(alone, 3, { show: false }); choose(alone, 5, { pose: "presenting" });
    eq(pose(alone, 5), forward[5], "slide 6 rendered alone");
    eq(pose(alone, 2), forward[2], "slide 3 rendered alone");
  });

  test("choice: a hand-designed slide keeps its authored place and the layout rules of the host", async function () {
    await registerPresence();
    var free = { html: '<div class="f-root"><div class="f-photo cs-presence-pose" data-picture="presenter"></div></div>', css: "" };
    var keep = CS.visual;
    CS.visual = { free: { active: function (s) { return !!s.free?.html; }, compose: function () { return null; }, literals: function () { return []; },
      parse: function () { return { attrs: {}, children: [{ attrs: { class: "f-photo cs-presence-pose", "data-picture": "presenter" }, children: [] }] }; } } };
    try {
      var brand = library();
      function pick(spec, i) {
        var tokens = CS.core.resolve.slide(CS.core.resolve.post(spec, brand), spec.slides[i]);
        var cx = CS.core.compose.context(spec, spec.slides[i], tokens, brand, {});
        return CS.core.presenter.select(cx, function (c, id) { return { url: "u/" + id, mime: "image/png" }; });
      }
      var spec = make(s => { s.slides[1].free = free; });
      eq(pick(spec, 1).key, "thinking", "the engine's own choice on the hand-designed slide");
      choose(spec, 1, { pose: "talking" }); eq(pick(spec, 1).key, "talking");
      choose(spec, 1, { show: false }); eq(pick(spec, 1), null);
      choose(spec, 1, { pose: "presenting", side: "right" });
      eq(pick(spec, 1).assetId, "pr-r", "side is not read on a hand-designed slide: its layout fixes the edge");
      assert(!pick(spec, 1).side, "no flip is reported for it");
    } finally { CS.visual = keep; }
  });
})();
