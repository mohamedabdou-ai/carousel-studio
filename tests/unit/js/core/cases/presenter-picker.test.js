/* Presence part 3: the state the pose picker shows (CS.visual.person), the changes it writes and the notes about missing poses.
 * It reads the engine's own select(), so these cases also pin that the picker and the render agree. Synthetic library only. */
(function () {
  var test = CST.test, eq = CST.eq, assert = CST.assert, deq = CST.deepEq;

  function load(url) { return new Promise(function (ok, no) { var s = document.createElement("script"); s.src = url; s.onload = ok; s.onerror = no; document.head.appendChild(s); }); }
  var ready;
  async function setup() {
    await FX.setup();
    var style = "/plugins/carousel-studio/skills/carousel-design/styles/presence/";
    var [preset, decor] = await Promise.all([fetch(style + "preset.json").then(r => r.json()), fetch(style + "decor.css").then(r => r.text())]);
    CS.core.registry.registerPreset(preset, decor);
    if (!ready) ready = (async function () { CS.ui = CS.ui || { _: {} }; await load("/src/visual/root.js"); await load("/src/visual/person.js"); await load("/src/visual-ui/person-model.js"); })();
    await ready;
    CS.visual.free = { active: function (s) { return !!(s.free && s.free.html); }, compose: function () { return null; }, literals: function () { return []; },
      parse: function () { return { attrs: {}, children: [{ attrs: { class: "f-photo cs-presence-pose", "data-picture": "presenter" }, children: [] }] }; } };
  }
  function brand(poses) {
    var b = FX.brand();
    b.visual.presenter = { version: 1, poses: poses || {
      presenting: { cutoutByFadeEdge: { right: "pr-r", left: "pr-l" } }, thinking: { cutoutByFadeEdge: { right: "th-r", left: "th-l" } }, talking: { portraitAssetId: "talk" } } };
    return b;
  }
  function make(patch) {
    var spec = FX.makeSpec([
      { type: "cover", headline: "اليوم" }, { type: "checklist", title: "قائمة", bullets: ["جرب", "احفظ"] },
      { type: "checklist", title: "قائمة", bullets: ["راجع"] }, { type: "rehook", headline: "جاهز" },
      { type: "step", title: "اختر" }, { type: "cta", title: "جرب", cta: { kind: "save", text: "احفظ البوست" } }
    ], { preset: "presence", metaLabel: "Studio" });
    spec.cover = {}; delete spec.id;
    if (patch) patch(spec);
    return spec;
  }
  function states(m) { var o = {}; m.poses.forEach(function (p) { o[p.key] = p.state + (p.reason ? ":" + p.reason : ""); }); return o; }

  test("picker: a post in another look, or with no library, offers nothing to choose from", async function () {
    await setup();
    var other = FX.example(); other.style.presetId = "creator@1.0";
    eq(CS.vui.personModel.model(other, brand(), other.slides[1].id).ok, false);
    var m = CS.vui.personModel.model(make(), FX.brand(), "s02");
    eq(m.ok, true); eq(m.library, false); deq(m.poses, []);
  });

  test("picker: the shown pose is current, the previous slide's pose is blocked as a repeat, a pose the library lacks is missing", async function () {
    await setup();
    var spec = make(), m = CS.vui.personModel.model(spec, brand(), "s02");
    eq(m.shown.pose, "thinking");
    deq(states(m), { presenting: "blocked:repeat", pointing: "missing:missing", thinking: "current", "arms-crossed": "missing:missing", talking: "available" });
    eq(m.side, "left", "RTL copy: the person stands on the left");
    deq(m.sides.map(s => s.side + ":" + s.state), ["left:current", "right:available"]);
    deq([m.canRemove.ok, m.canAdd.ok], [true, false]);
    eq(CS.vui.personModel.model(spec, Object.assign(brand(), {}), "s02").poses.length, 5);
  });

  test("picker: a pose the creator chose is current and the side they chose is marked", async function () {
    await setup();
    var spec = make(function (s) { s.slides[2].visual = { person: { pose: "thinking", side: "right" } }; });
    var m = CS.vui.personModel.model(spec, brand(), "s03");
    eq(m.shown.pose, "thinking"); eq(m.shown.flipped, true); eq(m.side, "right");
    deq(m.sides.map(s => s.side + ":" + s.state), ["left:available", "right:current"]);
    deq(m.choice, { pose: "thinking", side: "right" });
  });

  test("picker: a pose with a cut-out for one edge only cannot follow the person to the other side", async function () {
    await setup();
    var spec = make(), b = brand({ presenting: { cutoutByFadeEdge: { right: "pr-r" } }, talking: { portraitAssetId: "talk" } });
    var m = CS.vui.personModel.model(spec, b, "s03");
    eq(m.shown.pose, "presenting");
    var right = m.sides.find(s => s.side === "right");
    deq([right.state, right.reason], ["blocked", "no-cutout"]);
  });

  test("picker: remove and add, and why a slide has no room", async function () {
    await setup();
    var spec = make(function (s) { s.slides[2].visual = { person: { show: false } }; });
    var removed = CS.vui.personModel.model(spec, brand(), "s03");
    eq(removed.shown, null); deq([removed.canAdd.ok, removed.canRemove.ok], [true, false]);
    deq(removed.sides.map(s => s.state), ["blocked", "blocked"]);
    var plain = CS.vui.personModel.model(spec, brand(), "s04");
    eq(plain.shown, null); eq(plain.canAdd.ok, true, "a plain slide the rules leave empty can take the person");
    var step = CS.vui.personModel.model(spec, brand(), "s05");
    deq([step.canAdd.ok, step.canAdd.reason], [false, "layout"]);
    step.poses.forEach(p => { if (p.state !== "missing") eq(p.reason, "layout"); });
    var long = make(function (s) { s.slides[3].headline = "عنوان طويل جدا ".repeat(6); });
    eq(CS.vui.personModel.model(long, brand(), "s04").canAdd.reason, "long");
    var art = make(function (s) { s.slides[3].visual = { anchor: { kind: "word", word: "كلمة" } }; });
    eq(CS.vui.personModel.model(art, brand(), "s04").canAdd.reason, "picture");
    var hand = make(function (s) { s.slides[3].free = { html: "<div class=\"f-root\"></div>" }; });
    CS.visual.free.parse = function () { return { attrs: {}, children: [] }; };
    eq(CS.vui.personModel.model(hand, brand(), "s04").canAdd.reason, "hand-none");
  });

  test("picker: the cover chooses a pose only; a hand-designed slide keeps its side", async function () {
    await setup();
    var spec = make(), c = CS.vui.personModel.model(spec, brand(), "s01");
    eq(c.shown.pose, "presenting");
    deq([c.canRemove.ok, c.canRemove.reason], [false, "cover-remove"]);
    deq(c.sides.map(s => s.state + ":" + s.reason), ["current:cover-side", "blocked:cover-side"]);
    eq(states(c).thinking, "available");
    var file = make(function (s) { s.cover = { presenter: { assetId: "mine", treatment: "cutout" } }; });
    eq(CS.vui.personModel.model(file, brand(), "s01").reason, "cover-picture");
    eq(states(CS.vui.personModel.model(file, brand(), "s01")).thinking, "blocked:cover-picture");
    var top = make(function (s) { s.slides[0].variant = "top"; });
    eq(CS.vui.personModel.model(top, brand(), "s01").reason, "cover-layout");
    var hand = make(function (s) { s.slides[1].free = { html: '<div class="cs-presence-pose" data-picture="presenter"></div>' }; });
    var m = CS.vui.personModel.model(hand, brand(), "s02");
    eq(m.hand, true); eq(m.sides.find(s => s.side === "right").reason, "hand-side");
  });

  test("picker: the drawn slide has the last word: a person the engine removed is said so, not marked current", async function () {
    await setup();
    var spec = make(), M = CS.vui.personModel.model, b = brand();
    var plain = M(spec, b, "s02");
    eq(plain.shown.pose, "thinking");
    var seen = M(spec, b, "s02", { rendered: { pose: "thinking" } });
    eq(seen.shown.pose, "thinking"); eq(seen.removed, false);
    var gone = M(spec, b, "s02", { rendered: { pose: null } });
    deq([gone.shown, gone.removed, gone.reason], [null, true, "removed"]);
    deq([gone.canAdd.ok, gone.canAdd.reason], [false, "removed"]);
    gone.poses.forEach(p => { if (p.state !== "missing") eq(p.reason, "removed"); });
    var other = M(spec, b, "s02", { rendered: { pose: "presenting" } });
    eq(other.shown.pose, "presenting", "what is drawn is what is marked");
  });

  test("picker: add is offered only where a trial render says the person fits", async function () {
    await setup();
    var M = CS.vui.personModel.model, spec = make(), b = brand();
    var open = M(spec, b, "s04");
    deq([open.canAdd.ok, open.checking], [true, false], "without a trial the text-only rule decides");
    var waiting = M(spec, b, "s04", { waiting: true });
    deq([waiting.canAdd.ok, waiting.checking], [false, true]);
    var no = M(spec, b, "s04", { fits: false });
    deq([no.canAdd.ok, no.canAdd.reason], [false, "long"]);
    eq(M(spec, b, "s04", { fits: true }).canAdd.ok, true);
  });

  test("picker: the thumbnail is the cut-out when the pose has one, a framed-only pose says so, and a one-pose library lists one pose", async function () {
    await setup();
    var M = CS.vui.personModel.model, spec = make();
    var m = M(spec, brand(), "s02"), by = Object.fromEntries(m.poses.map(p => [p.key, p]));
    deq([by.presenting.framedOnly, by.presenting.assetId], [false, "pr-r"]);
    deq([by.talking.framedOnly, by.talking.assetId], [true, "talk"]);
    var both = brand({ presenting: { cutoutByFadeEdge: { right: "pr-r", left: "pr-l" }, portraitAssetId: "pr-frame" } });
    eq(M(spec, both, "s02").poses.find(p => p.key === "presenting").assetId, "pr-r", "the cut-out wins over the framed portrait");
    var one = M(spec, brand({ thinking: { portraitAssetId: "th" } }), "s02");
    deq(one.poses.filter(p => p.state !== "missing").map(p => p.key), ["thinking"]);
    eq(one.library, true);
  });

  test("picker: one name per pose per dialect, in the picker's strings, the notes and brand setup", async function () {
    await setup();
    var P = CS.visual.person, strings = await fetch("/plugins/carousel-studio/skills/carousel-design/runtime/ui-strings-studio.json").then(r => r.json()).then(j => j.strings);
    ["eg", "gulf", "levant", "msa-white", "en"].forEach(function (d) {
      P.POSES.forEach(function (k) { eq(strings["person.pose." + k][d].toLowerCase(), P.name(k, d).toLowerCase(), k + " in " + d); });
    });
    var bank = await fetch("/plugins/carousel-studio/skills/brand-setup/references/question-bank.md").then(r => r.text());
    var vi12 = bank.slice(bank.indexOf("#### VI-12"), bank.indexOf("#### VI-13"));
    ["eg", "gulf", "levant", "msa-white", "en"].forEach(function (d) {
      var line = vi12.split("\n").find(l => l.indexOf("- " + d + ":") === 0).toLowerCase();
      P.POSES.forEach(function (k) { assert(line.indexOf(P.name(k, d).toLowerCase()) >= 0, "VI-12 says '" + P.name(k, d) + "' in " + d); });
    });
  });

  test("picker: next() writes the smallest choice and an emptied visual disappears", async function () {
    await setup();
    var spec = make(), N = CS.vui.personModel.next;
    deq(N(undefined, "pose", "thinking", spec), { person: { pose: "thinking" } });
    deq(N({ recipe: "under" }, "pose", "talking", spec), { recipe: "under", person: { pose: "talking" } });
    deq(N({ person: { pose: "talking", side: "right" } }, "side", "left", spec), { person: { pose: "talking" } }, "the engine's default side is stored as no choice");
    deq(N({ person: { pose: "talking" } }, "side", "right", spec), { person: { pose: "talking", side: "right" } });
    deq(N({ person: { pose: "talking", side: "right" } }, "remove", null, spec), { person: { show: false } });
    deq(N({ person: { show: false } }, "pose", "thinking", spec), { person: { pose: "thinking" } }, "choosing a pose brings the person back");
    deq(N({ person: { show: false } }, "add", null, spec), { person: { show: true } });
    eq(N({ person: { pose: "talking" } }, "reset", null, spec), undefined);
    deq(N({ recipe: "under", person: { show: true } }, "reset", null, spec), { recipe: "under" });
    spec.locale.dialect = "en"; deq(N({ person: { side: "left" } }, "side", "right", spec), undefined, "English default side is the right");
  });

  test("picker: gaps name the pose a slide wants and the library lacks, and the pose a creator asked for", async function () {
    await setup();
    var spec = make(), g = CS.visual.person.gaps(spec, brand());
    deq(g.map(x => x.slide + ":" + x.want + ">" + x.shown + ":" + x.explicit), ["s02:pointing>thinking:false"], "s03 would also point, but pointing twice in a row falls to talking, which the library has");
    var asked = make(function (s) { s.slides[3].visual = { person: { pose: "arms-crossed" } }; });
    var one = CS.visual.person.gaps(asked, brand()).find(x => x.explicit);
    deq([one.slide, one.want, one.shown], ["s04", "arms-crossed", "thinking"]);
    var full = brand({ presenting: { portraitAssetId: "a" }, pointing: { portraitAssetId: "b" }, thinking: { portraitAssetId: "c" }, "arms-crossed": { portraitAssetId: "d" }, talking: { portraitAssetId: "e" } });
    deq(CS.visual.person.gaps(asked, full), []);
    deq(CS.visual.person.gaps(make(), FX.brand()), []);
  });

  test("picker: check() gives the same paths as validate.py for the shared cases", async function () {
    await setup();
    var doc = await fetch("/tests/unit/js/core/fixtures/person-check-cases.json").then(r => r.json());
    doc.cases.forEach(function (c) {
      var paths = CS.visual.person.check({ slides: c.slides }).map(e => e.path);
      deq(paths, c.paths, c.name);
    });
  });

  test("picker: check() names choices that contradict themselves or the layout", async function () {
    await setup();
    var spec = make(function (s) {
      s.slides[0].visual = { person: { show: false } };
      s.slides[1].visual = { person: { pose: "thinking", show: false } };
      s.slides[2].visual = { person: { side: "left" } };
      s.slides[3].free = { html: "<div></div>" }; s.slides[3].visual = { person: { side: "left" } };
      s.slides[5].visual = { person: { pose: "talking" } };
    });
    deq(CS.visual.person.check(spec).map(e => e.path), ["/slides/0/visual/person", "/slides/1/visual/person", "/slides/3/visual/person"]);
    var coverSide = make(function (s) { s.slides[0].visual = { person: { side: "right" } }; });
    eq(CS.visual.person.check(coverSide).length, 1);
    eq(CS.core.spec.validate(spec).structure.filter(e => /person/.test(e.path)).length, 3, "validate() reports the same");
  });
})();
