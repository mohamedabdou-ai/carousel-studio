/* ui/screen-motion.js · the animated cover: the gallery shows the creator's own cover in every motion it can use, one tap picks, the large player
 * shows the choice and checks that frame 0 equals the last frame. The live preview animates its own render of slide 1; it never touches the shared thumbs. */

function coverMotion(ctx) {
  return (ctx.spec.cover && ctx.spec.cover.motion) || { recipe: "none" };
}

function reducedCoverMotion() {
  return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
}

function mountCoverLoop(ctx, node, reduced, autoplay) {
  var motion = coverMotion(ctx);
  var rec = CS.motion.recommend(ctx.spec) || {};
  var timeline = CS.motion.build(node, {
    recipe: motion.recipe, seconds: motion.seconds || 6, fps: 30, feel: motion.feel,
    metaphor: motion.recipe === "story" ? rec.metaphor : undefined, topics: rec.tags, reducedMotion: reduced
  });
  return { timeline: timeline, player: CS.motion.mount(node, timeline, { loop: true, autoplay: autoplay }) };
}

/** Play on a private layer over the real poster, leaving its editor, thumbnail cache and guides intact. */
function coverStage(ctx) {
  var poster = null, layer = null, player = null, visible = false;
  var wanted = !reducedCoverMotion();
  var button = h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm ui-cover-play",
    hidden: true, dataset: { csAction: "cover-playback" }, onclick: function () {
      wanted = !player;
      if (wanted) play(); else stop();
    } });

  function label() {
    clear(button);
    var action = t(player ? "motion.pause-cover" : "motion.play-cover");
    button.setAttribute("aria-label", action);
    button.title = action;
    button.append(icon(player ? "pause" : "play"), h("span", { class: "ui-cover-play-label" }, action));
  }
  function stop() {
    if (player) player.destroy();
    if (layer) layer.remove();
    player = null; layer = null;
    label();
  }
  function play() {
    if (player || !visible || !poster || !poster.isConnected) return;
    var node = poster.cloneNode(true);
    layer = h("div", { class: "ui-cover-animation", inert: true, "aria-hidden": "true" }, node);
    poster.after(layer);
    try {
      player = mountCoverLoop(ctx, node, reducedCoverMotion(), true).player;
      label();
    } catch (e) {
      stop();
      reportError("cover playback", e);
      toast(t("motion.failed"), "warn");
    }
  }
  function setVisible(on) {
    visible = !!on;
    button.hidden = !visible || !poster;
    if (visible && wanted) play(); else if (player) stop();
  }
  function attach(node, on) {
    var m = coverMotion(ctx);
    if (!node || m.recipe === "none" || m.clip) node = null;
    if (poster !== node) { stop(); poster = node; }
    setVisible(on);
  }
  return { button: button, attach: attach, setVisible: setVisible, stop: stop, clear: function () { attach(null, false); } };
}

U.coverStage = coverStage;

var CLONES = 0;
/** A copy of the rendered slide that can sit in the page beside the original: every id in it gets a suffix of its own and the references to it follow (url(#id), href, for, aria-*). */
function cloneUnique(node) {
  var copy = node.cloneNode(true), tag = "-m" + (++CLONES), ids = {};
  Array.prototype.forEach.call(copy.querySelectorAll("[id]"), function (n) { ids[n.id] = 1; });
  if (copy.id) ids[copy.id] = 1;
  var names = Object.keys(ids);
  if (!names.length) return copy;
  function fix(text) { return names.reduce(function (t, id) { return t.split("#" + id).join("#" + id + tag); }, text); }
  var all = Array.prototype.slice.call(copy.querySelectorAll("*")); all.unshift(copy);
  all.forEach(function (n) {
    if (n.id && ids[n.id]) n.id = n.id + tag;
    Array.prototype.forEach.call(n.attributes, function (a) {
      if (a.name === "id") return;
      if (/^(for|aria-labelledby|aria-describedby|aria-controls|list)$/.test(a.name)) { n.setAttribute(a.name, a.value.split(/\s+/).map(function (v) { return ids[v] ? v + tag : v; }).join(" ")); return; }
      if (a.value.indexOf("#") >= 0) { var v = fix(a.value); if (v !== a.value) n.setAttribute(a.name, v); }
    });
    if (n.tagName && n.tagName.toLowerCase() === "style" && n.textContent.indexOf("#") >= 0) n.textContent = fix(n.textContent);
  });
  return copy;
}
U.cloneUnique = cloneUnique;

/* ------------------------------------------------------------------ the gallery's logic (pure) */

var TILE_LOOPS = { phone: 2, desktop: 6 };      // loops that play at once, each a render loop on a cover clone
var GALLERY_ORDER = ["highlight-sweep", "read-along", "tally", "counter", "stamp", "reorder", "split", "curtain", "notify", "arrive", "zoom", "story", "map-dots", "drop-clock", "calm"];

/**
 * What the gallery shows: every shipped recipe once. o = { recipes: [{ id, label, feel, requires }], allowed (the look's list or null), excluded (recipes that cross a face),
 * onPresenter, inspect: { number, presenter }, rec: { recipe, why } | null, current }. Available tiles come first (the suggestion on top, "none" last of them);
 * the ones the cover cannot use follow, each with its reason: look, face, number person or short.
 */
function galleryModel(o) {
  var inspect = o.inspect || {}, rank = function (id) { var i = GALLERY_ORDER.indexOf(id); return i < 0 ? 99 : i; };
  var tiles = o.recipes.map(function (r) {
    var reason = null;
    if (r.id !== "none") {
      if (o.allowed && o.allowed.indexOf(r.id) < 0) reason = "look";
      else if (o.onPresenter && (o.excluded || []).indexOf(r.id) >= 0) reason = "face";
      else if ((r.requires || []).indexOf("number") >= 0 && !inspect.number) reason = "number";
      else if ((r.requires || []).indexOf("presenter") >= 0 && !inspect.presenter) reason = "person";
      else if ((r.requires || []).indexOf("long") >= 0 && inspect.words !== undefined && inspect.words < 5) reason = "short";
    }
    var suggested = !reason && !!o.rec && o.rec.recipe === r.id;
    return { id: r.id, label: r.label, feel: r.feel, reason: reason, suggested: suggested, why: suggested ? o.rec.why : null, chosen: o.current === r.id };
  });
  tiles.sort(function (a, b) {
    var g = function (x) { return x.reason ? 2 : 0; };
    if (g(a) !== g(b)) return g(a) - g(b);
    if (a.suggested !== b.suggested) return a.suggested ? -1 : 1;
    if ((a.id === "none") !== (b.id === "none")) return a.id === "none" ? 1 : -1;
    return rank(a.id) - rank(b.id);
  });
  return { tiles: tiles, available: tiles.filter(function (x) { return !x.reason; }).length };
}

/** Who plays now: of the tiles in view, `max` hold a slot; a tile that has finished its loop goes to the back of the queue and the next one starts. */
function tileScheduler(max) {
  var playing = [], waiting = [];
  function fill() { while (playing.length < max && waiting.length) playing.push(waiting.shift()); }
  function drop(id) { playing = playing.filter(function (x) { return x !== id; }); waiting = waiting.filter(function (x) { return x !== id; }); }
  return {
    max: max,
    show: function (id) { if (playing.indexOf(id) < 0 && waiting.indexOf(id) < 0) { waiting.push(id); fill(); } },
    hide: function (id) { drop(id); fill(); },
    finish: function (id) { if (playing.indexOf(id) >= 0) { drop(id); waiting.push(id); fill(); } },
    reset: function () { playing = []; waiting = []; },
    playing: function () { return playing.slice(); },
    waiting: function () { return waiting.slice(); }
  };
}

/** A recipe's own loop on a copy of the cover (the large player, every tile and the loop check use it). */
function mountRecipeLoop(node, o) {
  var rec = o.rec || {};
  var timeline = CS.motion.build(node, { recipe: o.recipe, seconds: o.seconds || 6, fps: 30, feel: o.feel,
    metaphor: o.recipe === "story" ? rec.metaphor : undefined, topics: rec.tags, reducedMotion: o.reduced });
  return { timeline: timeline, player: CS.motion.mount(node, timeline, { loop: o.loop !== false, autoplay: !!o.autoplay }) };
}

function MotionScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--motion", dataset: { csScreen: "motion" }, "aria-labelledby": "ui-h-motion" });
  var stageHost = h("div", { class: "ui-motion-stage" });
  var controls = h("div", { class: "ui-motion-controls" });
  var badgeHost = h("div", { class: "ui-loopbadge" });
  var suggestHost = h("p", { class: "ui-note ui-motion-suggest", hidden: true, dataset: { csSuggest: "" } });
  var gridHost = h("div", { class: "ui-mtiles", role: "group", "aria-labelledby": "ui-h-gallery", dataset: { csGallery: "" } });
  var offHost = h("div", { class: "ui-mtiles-off" });
  var infoHost = h("div", { class: "ui-motion-info" });
  var panel = h("div", { class: "ui-motion-right", dataset: { sheet: "collapsed" } });
  var player = null, timeline = null, scrub = null, timeLabel = null, playBtn = null, loopTimer = 0;
  var gen = 0, stale = true, fullMotion = false, reduced = reducedCoverMotion();
  var pristine = null, tiles = [], watcher = null, scheduler = null, sheetOpen = false, painted = null, sheetSize = null;
  var quiet = function () { return reduced && !fullMotion; };    // the system asks for less motion and the creator has not turned the full motion on
  var phone = function () { return !!(window.matchMedia && window.matchMedia("(max-width: 759px)").matches); };
  var bodyId = U.uid("motion-tiles"), body = h("div", { class: "ui-motion-body", id: bodyId }, suggestHost, gridHost, offHost, infoHost);

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-motion" }, t("motion.title")), h("p", { class: "ui-lede" }, t("motion.lede"))));
  var grip = h("div", { class: "ui-sheet-grip", "aria-hidden": "true" }, h("span"));
  var toggle = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost ui-sheet-toggle", "aria-controls": bodyId, dataset: { csSheet: "toggle" }, onclick: function () { setSheet(sheetNext(sheetOpen, { type: "toggle" })); } }, icon("chevron-up"));
  var bar = h("div", { class: "ui-sheet-bar" }, h("h2", { class: "ui-h2", id: "ui-h-gallery" }, t("motion.recipes")), toggle);
  [grip, bar, body].forEach(function (n) { panel.appendChild(n); });
  el.appendChild(h("div", { class: "ui-motion" }, h("div", { class: "ui-motion-left", dataset: { csMotionReview: "" }, tabindex: "-1" }, stageHost, controls, badgeHost), panel));

  /* the phone's sheet: the tiles in one row, or pulled up into a grid */
  function setSheet(open) {
    sheetOpen = open;
    panel.dataset.sheet = open ? "expanded" : "collapsed";
    toggle.setAttribute("aria-expanded", String(open));
    var label = t(open ? "sheet.close" : "sheet.open");
    toggle.setAttribute("aria-label", label); toggle.title = label;
    measure(); retarget();
  }
  function measure() { ctx.root.style.setProperty("--ui-msheet-h", Math.ceil(panel.getBoundingClientRect().height) + "px"); }
  var drag = null;
  function dragStart(e) { if (e.target.closest && e.target.closest("button")) return; drag = { y: e.clientY, t: e.timeStamp, id: e.pointerId, node: e.currentTarget }; if (drag.node.setPointerCapture) { try { drag.node.setPointerCapture(e.pointerId); } catch (x) { /* a synthetic pointer */ } } }
  function dragEnd(e) {
    if (!drag || drag.id !== e.pointerId) return;
    if (drag.node.releasePointerCapture) { try { drag.node.releasePointerCapture(e.pointerId); } catch (x) { /* already released */ } }
    var dy = e.clientY - drag.y, dt = Math.max(1, e.timeStamp - drag.t); drag = null;
    setSheet(sheetNext(sheetOpen, { type: "drag", dy: dy, vy: dy / dt }));
  }
  [grip, bar].forEach(function (n) { n.addEventListener("pointerdown", dragStart); n.addEventListener("pointerup", dragEnd); n.addEventListener("pointercancel", function () { drag = null; }); });
  function onKey(e) { if (e.key === "Escape" && sheetOpen && !el.hidden && phone() && !document.querySelector(".ui-menu, .ui-overlay")) { setSheet(false); toggle.focus(); } }
  document.addEventListener("keydown", onKey);
  if (typeof ResizeObserver !== "undefined") { sheetSize = new ResizeObserver(function () { if (panel.isConnected && !el.hidden) measure(); }); sheetSize.observe(panel); }
  if (ctx.addDisposer) ctx.addDisposer(function () { document.removeEventListener("keydown", onKey); if (sheetSize) sheetSize.disconnect(); stopTiles(); });

  function fmtTime(t0) { return (Math.round(t0 * 10) / 10).toFixed(1) + " / " + (timeline ? timeline.duration.toFixed(1) : "6.0") + "s"; }

  function teardown() {
    clearTimeout(loopTimer);
    if (player) { try { player.destroy(); } catch (e) { /* already gone */ } }
    player = null; timeline = null;
  }

  /* ---- the large player ---- */
  async function mountStage(my) {
    teardown();
    releaseFrames(stageHost);
    clear(stageHost); clear(controls); clear(badgeHost);
    var c = ctx.canvas(), f = makeFrame(c.w, c.h, "ui-motion-frame");
    stageHost.appendChild(f.frame);
    var m = coverMotion(ctx), node = cloneUnique(pristine);
    f.inner.appendChild(node);
    if (m.clip || m.recipe === "none") {
      var clipState = node.dataset.coverVideo;
      var note = clipState === "attached" ? "motion.clip.preview" : clipState === "failed" ? "motion.clip.failed" : "motion.clip.missing";
      controls.appendChild(h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t(m.clip ? note : "motion.static")) })));
      return;
    }
    var poster = cloneUnique(pristine), rec = guard("motion.recommend", function () { return CS.motion.recommend(ctx.spec); }, null) || {};
    try {
      var playback = mountRecipeLoop(node, { recipe: m.recipe, seconds: m.seconds, feel: m.feel, rec: rec, reduced: reduced && !fullMotion, autoplay: !(reduced && !fullMotion) });
      timeline = playback.timeline; player = playback.player;
    } catch (e) {
      reportError("motion build", e);
      stageHost.appendChild(h("p", { class: "ui-note ui-note--warn" }, icon("triangle-alert"), h("span", { html: bidi(t("motion.failed")) })));
      return;
    }
    playBtn = h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--icon", "aria-label": t("motion.play-pause"), onclick: function () { player.toggle(); paintPlay(); } });
    scrub = h("input", {
      type: "range", class: "ui-range", min: 0, max: timeline.duration, step: 1 / 30, value: 0, "aria-label": t("motion.scrub"),
      oninput: function () { player.pause(); player.seek(+scrub.value); paintPlay(); timeLabel.textContent = fmtTime(+scrub.value); }
    });
    timeLabel = h("span", { class: "ui-time", dir: "ltr" }, fmtTime(0));
    var replay = h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--icon", "aria-label": t("motion.restart"), onclick: function () { player.seek(0); player.play(); paintPlay(); } }, icon("rotate-ccw"));
    controls.appendChild(h("div", { class: "ui-transport", dir: "ltr" }, playBtn, replay, scrub, timeLabel));
    player.onframe = function (tm) { scrub.value = tm; timeLabel.textContent = fmtTime(tm); };
    paintPlay();
    if (reduced) controls.appendChild(switchBox(t("motion.reduced"), fullMotion, function (on) { fullMotion = on; start(); }, t("motion.reduced.hint")));
    loopTimer = setTimeout(function () { if (my === gen) checkLoop(my, poster); }, 500);
  }

  function paintPlay() {
    if (!playBtn || !player) return;
    clear(playBtn);
    playBtn.appendChild(icon(player.playing ? "pause" : "play"));
  }

  async function checkLoop(my, poster) {
    clear(badgeHost);
    if (!player) return;
    badgeHost.appendChild(h("div", { class: "ui-verdict" }, h("span", { class: "ui-spinner", "aria-hidden": "true" }), h("span", {}, t("motion.loop.checking"))));
    var slideEl = cloneUnique(poster), m = coverMotion(ctx), rec = guard("motion.recommend", function () { return CS.motion.recommend(ctx.spec); }, null) || {};
    var tmp = h("div", { class: "ui-offscreen", inert: true, "aria-hidden": "true" }, slideEl, poster);
    var res = null, proof = null;
    stageHost.appendChild(tmp);
    try {
      proof = mountRecipeLoop(slideEl, { recipe: m.recipe, seconds: m.seconds, feel: m.feel, rec: rec, reduced: reduced && !fullMotion, autoplay: false });
      proof.player.seekFrame(0);
      await raf();
      if (my !== gen) return;
      var c0 = await CS.paint.toCanvas(slideEl, { scale: 0.25 });
      if (my !== gen) return;
      proof.player.seekFrame(proof.timeline.frames - 1);
      await raf();
      if (my !== gen) return;
      var c1 = await CS.paint.toCanvas(slideEl, { scale: 0.25 });
      if (my !== gen) return;
      var cp = await CS.paint.toCanvas(poster, { scale: 0.25 });
      if (my !== gen) return;
      res = CS.qa.loopCheck(c0, c1, cp);
    } catch (e) { reportError("loop check", e); }
    finally { if (proof) proof.player.destroy(); tmp.remove(); }
    if (my !== gen) return;
    clear(badgeHost);
    if (!res) { badgeHost.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("motion.loop.unavailable"))); return; }
    badgeHost.appendChild(h("div", { class: "ui-verdict-main ui-verdict--" + (res.ok ? "ok" : "bad") },
      icon(res.ok ? "circle-check" : "circle-alert"),
      h("strong", {}, res.ok ? t("motion.loop.ok") : t("motion.loop.bad"))));
  }

  /* ---- the tiles: each plays its own recipe on a copy of the creator's cover, only while in view, a few at a time ---- */
  function stopTiles() {
    if (watcher) { watcher.disconnect(); watcher = null; }
    tiles.forEach(function (tile) { dropLoop(tile); });
    tiles = []; scheduler = null;
  }
  function dropLoop(tile) {
    if (tile.player) { try { tile.player.destroy(); } catch (e) { /* already gone */ } }
    tile.player = null; tile.timeline = null;
  }
  function pick(tile) {
    var motion = coverMotion(ctx);
    if (tile.off || tile.failed || motion.recipe === tile.id) return;       // a tile that cannot be used is still on the keyboard's path: it only says why
    var name = msgOf(tile.label);
    if (ctx.setMotion({ recipe: tile.id, feel: tile.feel || "calm", source: "internal" })) toast(t("motion.applied", { name: name }), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  }
  /** Build the tile's loop when it takes a turn to play. A recipe the engine cannot lay out on this cover quietly says so. */
  function ensureLoop(tile) {
    if (tile.player || tile.failed || tile.off || !pristine) return !!tile.player;
    var node = cloneUnique(pristine), rec = painted.rec;
    clear(tile.inner); tile.inner.appendChild(node);
    try {
      var run = mountRecipeLoop(node, { recipe: tile.id, seconds: painted.seconds, feel: tile.feel, rec: rec, reduced: quiet(), autoplay: false });
      tile.timeline = run.timeline; tile.player = run.player; tile.last = 0;
      tile.player.onframe = function (tm) {
        if (tile.player && tile.player.playing && tm < tile.last - 0.5 && (quiet() || (scheduler && scheduler.waiting().length))) {    // the loop is over and someone waits for the turn
          Promise.resolve().then(function () { if (scheduler) scheduler.finish(tile.id); showPoster(tile); sync(); });
        }
        tile.last = tm;
      };
      return true;
    } catch (e) {
      tile.failed = true; showPoster(tile);
      tile.wrap.classList.add("is-off"); tile.button.setAttribute("aria-disabled", "true"); tile.button.dataset.state = "fit";
      tile.reasonEl.textContent = t("motion.reason.fit"); tile.reasonEl.hidden = false; tile.fitEl.hidden = true;
      tile.button.setAttribute("aria-label", msgOf(tile.label) + " · " + t("motion.reason.fit"));
      return false;
    }
  }
  /** A tile that is not playing shows the poster, the finished cover, never a frame from the middle of its story; its loop is given back. */
  function showPoster(tile) {
    dropLoop(tile); tile.manual = false;
    clear(tile.inner);
    if (pristine) tile.inner.appendChild(cloneUnique(pristine));
  }
  function sync() {
    if (!scheduler) return;
    var live = scheduler.playing();
    tiles.forEach(function (tile) {
      var on = live.indexOf(tile.id) >= 0 && !document.hidden && !quiet();
      if (on) { if (ensureLoop(tile) && !tile.player.playing) { tile.player.seek(0); tile.last = 0; tile.player.play(); } }
      else if (tile.player && !tile.manual) showPoster(tile);
    });
  }
  function retarget() { if (scheduler) scheduler.reset(); tiles.forEach(function (tile) { if (tile.visible && scheduler) scheduler.show(tile.id); }); sync(); }
  function watch() {
    scheduler = tileScheduler(phone() ? TILE_LOOPS.phone : TILE_LOOPS.desktop);
    if (typeof IntersectionObserver === "undefined") { tiles.forEach(function (tile) { if (tile.off) return; tile.visible = true; scheduler.show(tile.id); }); sync(); return; }
    watcher = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        var tile = tiles.filter(function (x) { return x.wrap === entry.target; })[0];
        if (!tile) return;
        tile.visible = entry.isIntersecting;
        if (tile.visible) scheduler.show(tile.id); else scheduler.hide(tile.id);
      });
      sync();
    }, { threshold: 0.25 });
    tiles.forEach(function (tile) { if (!tile.off) watcher.observe(tile.wrap); });
  }
  function onVisibility() { if (!el.hidden) sync(); }
  document.addEventListener("visibilitychange", onVisibility);
  if (ctx.addDisposer) ctx.addDisposer(function () { document.removeEventListener("visibilitychange", onVisibility); });

  function tileFor(entry, model) {
    var name = msgOf(entry.label), c = ctx.canvas(), f = makeFrame(c.w, c.h, "ui-mtile-frame");
    var off = !!entry.reason;
    var fit = h("small", { class: "ui-mtile-fit" }, t("motion.fit." + entry.id));
    var why = entry.reason ? h("small", { class: "ui-mtile-reason" }, t("motion.reason." + entry.reason)) : h("small", { class: "ui-mtile-reason", hidden: true });
    var meta = h("span", { class: "ui-mtile-meta" }, h("span", { class: "ui-mtile-name" }, h("strong", {}, name), entry.suggested ? icon("sparkles", "ui-mtile-star") : null, entry.chosen ? icon("circle-check", "ui-mtile-check") : null),
      entry.suggested ? h("span", { class: "ui-mtile-why" }, pill(t("motion.recommended"), "ok", "sparkles")) : null, off ? null : fit, why);
    var button = h("button", { type: "button", class: "ui-mtile", "aria-pressed": String(entry.chosen), "aria-disabled": off ? "true" : null, dataset: { recipe: entry.id, state: off ? entry.reason : entry.suggested ? "suggested" : "ok" },
      "aria-label": name + (off ? " · " + t("motion.reason." + entry.reason) : (entry.suggested ? " · " + t("motion.recommended") : "") + " · " + t("motion.fit." + entry.id)), onclick: function () { pick(tile); } }, f.frame, meta);
    var wrap = h("div", { class: "ui-mtile-wrap" + (off ? " is-off" : "") + (entry.chosen ? " is-chosen" : "") }, button);
    var tile = { id: entry.id, off: off, label: entry.label, feel: entry.feel, wrap: wrap, button: button, inner: f.inner, reasonEl: why, fitEl: fit, player: null, timeline: null, visible: false, failed: false, last: 0 };
    if (!off) f.inner.appendChild(cloneUnique(pristine));            // the poster until the tile takes its turn
    if (quiet() && !off && entry.id !== "none") {
      wrap.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--icon ui-mtile-play", "aria-label": t("motion.tile.play", { name: name }), title: t("motion.tile.play", { name: name }), onclick: function () {
        if (!ensureLoop(tile)) return;
        tile.manual = true; tile.player.seek(0); tile.last = 0; tile.player.play();
      } }, icon("play")));
    }
    return tile;
  }

  function paintGallery() {
    stopTiles(); releaseFrames(gridHost); releaseFrames(offHost);
    clear(gridHost); clear(offHost); clear(infoHost); clear(suggestHost); suggestHost.hidden = true;
    var m = coverMotion(ctx);
    if (m.clip) {
      infoHost.appendChild(h("div", { class: "ui-label" }, t("motion.seconds")));
      infoHost.appendChild(h("p", { class: "ui-note" }, t("motion.seconds.n", { n: m.seconds })));
      return;
    }
    var preset = ctx.preset(), spec = ctx.spec, brand = ctx.brand;
    var compose = CS.core && CS.core.compose, motionApi = CS.motion || {};
    var onPresenter = !!(compose && compose.presenterCover && guard("motion.presenter", function () { return compose.presenterCover(spec, brand); }, false));
    var presetId = onPresenter && motionApi.presenter ? guard("motion.preset", function () { return motionApi.presenter.presetIdOf(spec, brand); }, "") : "";
    var engine = guard("motion.recommend", function () { return CS.motion.recommend(spec, brand); }, null);
    var recipes = guard("motion.list", function () { return CS.motion.list({ shippedOnly: true, all: true }); }, []).filter(function (r) { return r.id !== "none"; });
    recipes.push({ id: "none", label: { ar: "من غير حركة", en: "No motion" }, feel: "calm" });
    // A proposal names a shipped recipe (anything else is ignored: it is advice that cannot be followed).
    var proposal = m.proposal && m.proposal.why && m.proposal.recipe !== "none" && recipes.some(function (r) { return r.id === m.proposal.recipe; }) ? { recipe: m.proposal.recipe, why: { ar: m.proposal.why, en: m.proposal.why } } : null;
    var excluded = onPresenter ? guard("motion.excluded", function () { return CS.core.registry.getPreset(presetId).motion.presenterExcluded || []; }, []) : [];
    var inspect = motionApi.inspect ? guard("motion.inspect", function () { return motionApi.inspect(pristine); }, { number: true, presenter: true }) : { number: true, presenter: true };
    function modelFor(rec) { return galleryModel({ recipes: recipes, allowed: preset && preset.motion && preset.motion.allowed, onPresenter: onPresenter, excluded: excluded, inspect: inspect, rec: rec, current: m.recipe || "none" }); }
    // The designer's own proposal is what is marked; when the cover cannot use it, or there is none, the engine's suggestion for the cover.
    var model = modelFor(proposal || engine);
    if (proposal && !model.tiles.some(function (x) { return x.suggested; })) model = modelFor(engine);
    painted = { rec: engine || {}, seconds: m.seconds || 6, model: model, proposal: JSON.stringify(m.proposal || null) };
    var lead = model.tiles.filter(function (x) { return x.suggested; })[0];
    if (lead) { suggestHost.hidden = false; suggestHost.appendChild(icon("lightbulb")); suggestHost.appendChild(h("span", {}, h("strong", {}, t("motion.recommended") + " · " + msgOf(lead.label)), " — ", msgOf(lead.why))); }
    var first = true;
    model.tiles.forEach(function (entry) {
      var tile = tileFor(entry, model);
      if (entry.reason && first) { first = false; offHost.appendChild(h("h3", { class: "ui-h3 ui-mtiles-off-title" }, t("motion.off.title"))); offHost.appendChild(h("div", { class: "ui-mtiles ui-mtiles--off", role: "group" })); }
      (entry.reason ? offHost.lastChild : gridHost).appendChild(tile.wrap);
      tiles.push(tile);
    });
    if (m.recipe !== "none") {
      infoHost.appendChild(h("div", { class: "ui-label" }, t("motion.seconds")));
      infoHost.appendChild(segmented([{ value: "5", label: t("motion.seconds.n", { n: 5 }) }, { value: "6", label: t("motion.seconds.n", { n: 6 }) }], String(m.seconds || 6), function (v) { ctx.setMotion({ seconds: +v }); }));
      infoHost.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("motion.poster-first")));
    }
    watch();
  }

  /** A choice only moves the mark and the large player; the tiles keep their place, their scroll and their loops. */
  function markChosen() {
    var current = coverMotion(ctx).recipe || "none";
    tiles.forEach(function (tile) {
      var on = tile.id === current;
      tile.button.setAttribute("aria-pressed", String(on)); tile.wrap.classList.toggle("is-chosen", on);
      var nameEl = tile.button.querySelector(".ui-mtile-name"), mark = nameEl && nameEl.querySelector(".ui-mtile-check");
      if (on && !mark && nameEl) nameEl.appendChild(icon("circle-check", "ui-mtile-check")); else if (!on && mark) mark.remove();
    });
  }

  async function start() {
    var my = ++gen;
    teardown(); stopTiles();
    releaseFrames(stageHost); clear(stageHost); clear(controls); clear(badgeHost);
    if (coverMotion(ctx).clip) paintGallery();                // a clip cover has no recipes: its length is shown at once
    var first = ctx.slides()[0];
    if (!first) return;
    var c = ctx.canvas(), f = makeFrame(c.w, c.h, "ui-motion-frame is-loading");
    stageHost.appendChild(f.frame);
    var r;
    try { r = await ctx.renderFresh(0, "thumb"); }
    catch (e) { if (my === gen) { reportError("motion render", e); f.frame.classList.add("is-failed"); } return; }
    if (my !== gen) { r.el.remove(); return; }
    pristine = r.el;
    await mountStage(my);
    if (my !== gen) return;
    paintGallery();
    measure();
  }

  ctx.bus.on("spec", function (d) {
    var motionChanged = d.path === "/cover/motion" || d.slides === "all" || d.structure || (d.slides && d.slides.indexOf((ctx.slides()[0] || {}).id) >= 0);
    if (!motionChanged) return;
    if (el.hidden) { stale = true; return; }
    var m = coverMotion(ctx);
    if (d.path === "/cover/motion" && pristine && painted && painted.seconds === (m.seconds || 6) && !m.clip && !d.structure && d.slides !== "all") {
      ++gen; markChosen(); mountStage(gen);                    // only the recipe changed
      if (painted.proposal !== JSON.stringify(m.proposal || null)) paintGallery();    // a proposal that arrives now repaints the suggestion and its mark
      return;
    }
    stale = false; start();
  });

  return {
    el: el,
    show: function () { if (stale) { start(); stale = false; } else { retarget(); } },
    hide: function () { teardown(); gen++; if (scheduler) scheduler.reset(); tiles.forEach(function (tile) { dropLoop(tile); }); releaseFrames(stageHost); clear(stageHost); stale = true; }
  };
}
