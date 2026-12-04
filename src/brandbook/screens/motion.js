/* ui/screen-motion.js · the animated cover: pick a recipe, watch the loop, check that frame 0 equals the last frame.
 * The live preview animates its own render of slide 1; it never touches the shared thumbs. */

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

function MotionScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--motion", dataset: { csScreen: "motion" }, "aria-labelledby": "ui-h-motion" });
  var stageHost = h("div", { class: "ui-motion-stage" });
  var controls = h("div", { class: "ui-motion-controls" });
  var chipsHost = h("div", { class: "ui-motion-recipes" });
  var infoHost = h("div", { class: "ui-motion-info" });
  var badgeHost = h("div", { class: "ui-loopbadge" });
  var player = null, timeline = null, scrub = null, timeLabel = null, playBtn = null, loopTimer = 0;
  var gen = 0;
  var stale = true;
  var fullMotion = false;
  var reduced = reducedCoverMotion();

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-motion" }, t("motion.title")), h("p", { class: "ui-lede" }, t("motion.lede"))));
  el.appendChild(h("div", { class: "ui-motion" },
    h("div", { class: "ui-motion-left", dataset: { csMotionReview: "" }, tabindex: "-1" }, stageHost, controls, badgeHost),
    h("div", { class: "ui-motion-right" }, chipsHost, infoHost)));

  function recipeList() {
    var list = guard("motion.list", function () { return CS.motion.list({ shippedOnly: true }); }, []);
    if (!list.some(function (r) { return r.id === "none"; })) list = list.concat([{ id: "none", label: { ar: "من غير حركة", en: "No motion" }, feel: "calm" }]);
    return list;
  }

  function teardown() {
    clearTimeout(loopTimer);
    if (player) { try { player.destroy(); } catch (e) { /* already gone */ } }
    player = null; timeline = null;
  }

  function fmtTime(t0) { return (Math.round(t0 * 10) / 10).toFixed(1) + " / " + (timeline ? timeline.duration.toFixed(1) : "6.0") + "s"; }

  async function mountPlayer() {
    var my = ++gen;
    teardown();
    releaseFrames(stageHost);
    clear(stageHost); clear(controls); clear(badgeHost);
    var first = ctx.slides()[0];
    if (!first) return;
    var c = ctx.canvas();
    var f = makeFrame(c.w, c.h, "ui-motion-frame is-loading");
    stageHost.appendChild(f.frame);
    var m = coverMotion(ctx);
    var r;
    try { r = await ctx.renderFresh(0, "thumb"); }
    catch (e) { if (my === gen) { reportError("motion render", e); f.frame.classList.add("is-failed"); } return; }
    if (my !== gen) { r.el.remove(); return; }
    f.inner.appendChild(r.el);
    f.frame.classList.remove("is-loading");
    if (m.clip || m.recipe === "none") {
      var clipState = r.el.dataset.coverVideo;
      var note = clipState === "attached" ? "motion.clip.preview" : clipState === "failed" ? "motion.clip.failed" : "motion.clip.missing";
      controls.appendChild(h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t(m.clip ? note : "motion.static")) })));
      return;
    }
    var poster = r.el.cloneNode(true);
    try {
      var playback = mountCoverLoop(ctx, r.el, reduced && !fullMotion, !(reduced && !fullMotion));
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
    if (reduced) controls.appendChild(switchBox(t("motion.reduced"), fullMotion, function (on) { fullMotion = on; mountPlayer(); }, t("motion.reduced.hint")));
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
    var slideEl = poster.cloneNode(true);
    var tmp = h("div", { class: "ui-offscreen", inert: true, "aria-hidden": "true" }, slideEl, poster);
    var res = null, proof = null;
    stageHost.appendChild(tmp);
    try {
      proof = mountCoverLoop(ctx, slideEl, reduced && !fullMotion, false);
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

  function paintRecipes() {
    clear(chipsHost); clear(infoHost);
    var m = coverMotion(ctx);
    if (m.clip) {
      infoHost.appendChild(h("div", { class: "ui-label" }, t("motion.seconds")));
      infoHost.appendChild(h("p", { class: "ui-note" }, t("motion.seconds.n", { n: m.seconds })));
      return;
    }
    var preset = ctx.preset();
    var allowed = preset && preset.motion && preset.motion.allowed;
    var rec = guard("motion.recommend", function () { return CS.motion.recommend(ctx.spec); }, null);
    chipsHost.appendChild(h("h2", { class: "ui-h2" }, t("motion.recipes")));
    var list = h("div", { class: "ui-recipes" });
    recipeList().forEach(function (r) {
      var ok = r.id === "none" || !allowed || allowed.indexOf(r.id) >= 0;
      list.appendChild(h("button", {
        type: "button", class: "ui-recipe", "aria-pressed": String(m.recipe === r.id), disabled: !ok,
        onclick: function () {
          if (m.recipe !== r.id && ctx.setMotion({ recipe: r.id, feel: r.feel || "calm", source: "internal" })) {
            toast(t("motion.applied", { name: msgOf(r.label) }), "ok");
          }
        }
      }, h("strong", {}, msgOf(r.label)),
        !ok ? h("small", {}, t("motion.not-allowed")) : null,
        rec && rec.recipe === r.id ? pill(t("motion.recommended"), "ok", "sparkles") : null));
    });
    chipsHost.appendChild(list);
    if (rec) infoHost.appendChild(h("p", { class: "ui-note" }, icon("lightbulb"), h("span", { html: bidi(msgOf(rec.why)) })));
    if (m.recipe !== "none") {
      infoHost.appendChild(h("div", { class: "ui-label" }, t("motion.seconds")));
      infoHost.appendChild(segmented([{ value: "5", label: t("motion.seconds.n", { n: 5 }) }, { value: "6", label: t("motion.seconds.n", { n: 6 }) }], String(m.seconds || 6), function (v) { ctx.setMotion({ seconds: +v }); }));
      infoHost.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("motion.poster-first")));
    }
  }

  ctx.bus.on("spec", function (d) {
    var motionChanged = d.path === "/cover/motion" || d.slides === "all" || d.structure || (d.slides && d.slides.indexOf((ctx.slides()[0] || {}).id) >= 0);
    if (!motionChanged) return;
    stale = true;
    if (!el.hidden) { paintRecipes(); mountPlayer(); stale = false; }
  });

  return {
    el: el,
    show: function () { if (stale) { paintRecipes(); mountPlayer(); stale = false; } },
    hide: function () { teardown(); gen++; releaseFrames(stageHost); clear(stageHost); stale = true; }
  };
}
