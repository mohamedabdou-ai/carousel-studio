/* ui/screen-preview.js · how the post will look: the phone feed, the profile grid, the 130 px tile test and the guide overlays. */

/* The sketch lives in cs-visual-ui.js (it is pure, and render_contact.mjs loads it without a page); a page without that chunk simply has no sketch mode. */
function sketchPure() { return CS.ui._pure && typeof CS.ui._pure.sketchModel === "function" ? CS.ui._pure : null; }
function needsSketch(spec) { var k = sketchPure(); return !!k && k.needsSketch(spec); }
function previewViews() { return sketchPure() ? ["sketch", "feed", "grid", "tile", "guides"] : ["feed", "grid", "tile", "guides"]; }

function monogram(ctx) {
  var name = (ctx.brand && ctx.brand.name) || (ctx.brand && ctx.brand.handle) || "?";
  return String(name).replace(/^@/, "").trim().charAt(0).toUpperCase();
}

function brandAvatar(ctx) {
  var logo = ctx.assets("logo");
  if (logo) return h("img", { class: "ui-avatar", src: logo.url, alt: "" });
  return h("span", { class: "ui-avatar ui-avatar--mono", "aria-hidden": "true" }, monogram(ctx));
}

function handleOf(ctx) {
  var hnd = (ctx.brand && ctx.brand.handle) || "";
  return hnd ? (hnd.charAt(0) === "@" ? hnd : "@" + hnd) : "";
}

function PreviewScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--preview", dataset: { csScreen: "preview" }, "aria-labelledby": "ui-h-preview" });
  var chosen = false;                       // until he picks a mode, the sketch leads while the design is still to be built
  var view = needsSketch(ctx.spec) ? "sketch" : "feed";
  var body = h("div", { class: "ui-preview-body" });
  var switcher = segmented(previewViews().map(function (v) { return { value: v, label: t("preview." + v) }; }), view, function (v) { chosen = true; view = v; paint(); }, "ui-seg--wide ui-seg--five");
  var stale = true;
  var guideSel = null;
  var active = false, coverFrame = null, coverVisible = true, tileTimer = 0;
  var playback = coverStage(ctx);

  function refreshCover() {
    var poster = coverFrame && coverFrame.inner.querySelector(".cs-slide");
    playback.attach(poster, active && coverVisible);
  }

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-preview" }, t("preview.title")), h("p", { class: "ui-lede" }, t("preview.lede"))));
  el.appendChild(switcher);
  el.appendChild(body);

  /* ---- sketch ----------------------------------------------------------------------------------------------- */
  function sketchView() {
    var K = sketchPure(), model = K.sketchModel(ctx.spec, ctx.brand);
    var cells = model.slides.map(function (sl) {
      var tag = hasStr("type." + sl.type) ? t("type." + sl.type) : t("sketch.type.unknown"), role = sl.role && hasStr(sl.role) ? t(sl.role) : "";
      var label = t("slide.n", { n: sl.n }) + " · " + tag + (sl.title ? " · " + sl.title : "") + (role ? " · " + role : "");
      return h("li", { class: "ui-sk-item" }, h("button", { type: "button", class: "ui-sk-cell", dataset: { sketch: sl.id, sketchType: sl.type }, "aria-label": label, title: t("sketch.open"),
        onclick: function () { ctx.select(sl.id); ctx.go("script"); } },
        h("span", { class: "ui-sk-art", html: K.sketchSvg(sl, model) }),
        h("span", { class: "ui-sk-cap" }, h("span", { class: "ui-sk-head" }, h("b", { class: "ui-sk-n" }, String(sl.n)), h("span", { class: "ui-sk-type" }, tag)),
          sl.title ? h("span", { class: "ui-sk-title", dir: "auto" }, sl.title) : null,
          role ? h("span", { class: "ui-sk-does" }, role) : null)));
    });
    var next = needsSketch(ctx.spec);
    return h("div", { class: "ui-sketch" },
      h("div", { class: "ui-sketch-intro" }, h("p", { class: "ui-sketch-lede" }, t(next ? "sketch.lede.pre" : "sketch.lede")),
        next ? h("button", { type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "sketch-go" }, onclick: function () { ctx.go("design"); } }, t("sketch.go"), icon("arrow-right", "ui-i-dir")) : null),
      h("ol", { class: "ui-sk-grid", "aria-label": t("preview.sketch") }, cells));
  }

  /* ---- feed ------------------------------------------------------------------------------------------------- */
  function captionPreview() {
    var full = guard("assembleCaption", function () { return CS.core.spec.assembleCaption(ctx.spec); }, "");
    var fold = ctx.plugin ? ctx.plugin.caption.firstLineMaxChars : 125;
    var chars = Array.from(full);
    var head = chars.slice(0, fold).join("");
    var tail = chars.slice(fold).join("");
    var expanded = false;
    var cap = h("div", { class: "ui-phone-cap" });
    function paint() {
      clear(cap);
      var handle = handleOf(ctx);
      var line = h("p", { class: "ui-cap-text", dir: ctx.isEn() ? "ltr" : "rtl" });
      if (handle) line.appendChild(h("strong", { class: "ui-cap-handle" }, ltr(handle)));
      line.append(" ", h("span", { html: bidi(expanded ? full : head) }));
      if (!expanded && tail) {
        line.appendChild(document.createTextNode("… "));
        line.appendChild(h("button", { type: "button", class: "ui-cap-more", onclick: function () { expanded = true; paint(); } }, t("preview.more")));
      }
      cap.appendChild(line);
      if (tail && !expanded) cap.appendChild(h("p", { class: "ui-hint" }, icon("info"), t("preview.fold", { n: fold })));
      if (!full) cap.appendChild(h("p", { class: "ui-hint" }, t("preview.nocaption")));
    }
    paint();
    return cap;
  }

  function feed() {
    var dir = filmDirection(ctx);
    var slides = ctx.slides();
    var scroller = h("div", { class: "ui-phone-scroll", dir: dir, tabindex: "0", "aria-label": t("preview.feed.scroll") });
    slides.forEach(function (s, index) {
      var f = ctx.slideFrame(s.id, "ui-phone-slide");
      if (index === 0) coverFrame = f;
      scroller.appendChild(h("div", { class: "ui-phone-cell" }, f.frame));
    });
    var dots = h("div", { class: "ui-dots", "aria-hidden": "true" }, slides.map(function () { return h("span", { class: "ui-dot" }); }));
    function paintDots() {
      if (!active || !body.contains(scroller)) return;
      var w = scroller.clientWidth || 1;
      var i = Math.round(Math.abs(scroller.scrollLeft) / w);
      Array.prototype.forEach.call(dots.children, function (d, k) { d.classList.toggle("is-on", k === i); });
      coverVisible = i === 0;
      playback.setVisible(coverVisible);
    }
    scroller.addEventListener("scroll", paintDots, { passive: true });
    requestAnimationFrame(paintDots);
    var phone = h("div", { class: "ui-phone" },
      h("div", { class: "ui-phone-head" }, brandAvatar(ctx), h("div", { class: "ui-phone-who" }, h("strong", {}, handleOf(ctx) ? ltr(handleOf(ctx)) : (ctx.brand && ctx.brand.name) || ""), h("small", {}, t("preview.sponsor")))),
      scroller, dots, playback.button,
      h("div", { class: "ui-phone-actions", "aria-hidden": "true" }, icon("heart"), icon("message-circle"), icon("send"), h("span", { class: "ui-grow" }), icon("bookmark")),
      captionPreview());
    return h("div", { class: "ui-preview-center" }, phone,
      h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t("preview.feed.note", { dir: dir === "rtl" ? t("preview.dir.rtl") : t("preview.dir.ltr") })) })));
  }

  /* ---- grid ------------------------------------------------------------------------------------------------- */
  function grid() {
    var first = ctx.slides()[0];
    var g = h("div", { class: "ui-grid3", dir: filmDirection(ctx) === "ltr" ? "ltr" : "rtl" });
    for (var i = 0; i < 9; i++) {
      if (i === 0 && first) { var f = ctx.slideFrame(first.id, "ui-grid-tile"); f.frame.classList.add("is-mine"); g.appendChild(f.frame); }
      else g.appendChild(h("div", { class: "ui-grid-ghost", "aria-hidden": "true" }, h("span", {})));
    }
    return h("div", { class: "ui-preview-center" },
      h("div", { class: "ui-phone ui-phone--grid" }, h("div", { class: "ui-phone-head" }, brandAvatar(ctx), h("div", { class: "ui-phone-who" }, h("strong", {}, handleOf(ctx) ? ltr(handleOf(ctx)) : ""), h("small", {}, t("preview.profile")))), g),
      h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t("preview.grid.note")) })));
  }

  /* ---- tile ------------------------------------------------------------------------------------------------- */
  function tile() {
    var first = ctx.slides()[0];
    var width = ctx.plugin ? ctx.plugin.thumbnail.widthPx : 130;
    var f = first ? ctx.slideFrame(first.id, "ui-tile-frame") : null;
    var verdict = h("div", { class: "ui-verdict" }, h("span", { class: "ui-spinner", "aria-hidden": "true" }), h("span", {}, t("preview.tile.checking")));
    var box = h("div", { class: "ui-tile-box" }, f ? h("div", { class: "ui-tile-slot", style: { width: width + "px" } }, f.frame) : null);
    if (f) {
      // the QA thumbnail test needs a laid-out slide, so wait for the clone to be in the frame
      tileTimer = setTimeout(function () { runTileTest(f, verdict); }, 120);
    }
    return h("div", { class: "ui-preview-center ui-tile-view" },
      h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("preview.tile.title")), h("p", { class: "ui-lede" }, t("preview.tile.lede", { px: width })), h("div", { class: "ui-tile-row" }, box, verdict)));
  }

  async function runTileTest(f, host) {
    var slideEl = f.inner.querySelector(".cs-slide");
    if (!slideEl) { clear(host); host.appendChild(h("p", { class: "ui-hint" }, t("preview.tile.unavailable"))); return; }
    var res = null;
    try { res = await CS.qa.thumbnail(slideEl); } catch (e) { reportError("qa.thumbnail", e); }
    if (!active || !body.contains(host)) return;
    clear(host);
    if (!res) { host.appendChild(h("p", { class: "ui-hint" }, t("preview.tile.unavailable"))); return; }
    var kind = res.pass ? "ok" : res.fix ? "warn" : "bad";
    host.appendChild(h("div", { class: "ui-verdict-main ui-verdict--" + kind },
      icon(kind === "ok" ? "circle-check" : kind === "warn" ? "triangle-alert" : "circle-alert"),
      h("div", {}, h("strong", {}, t("preview.tile.verdict." + kind)), h("p", { class: "ui-hint" }, t("preview.tile.verdict." + kind + ".text")))));
    host.appendChild(h("dl", { class: "ui-facts" },
      h("div", {}, h("dt", {}, t("preview.tile.hero")), h("dd", { dir: "ltr" }, (Math.round(res.heroPx * 10) / 10) + " px")),
      h("div", {}, h("dt", {}, t("preview.tile.contrast")), h("dd", { dir: "ltr" }, (Math.round(res.localContrast * 10) / 10) + ":1"))));
    if (!res.pass) host.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm", onclick: function () { ctx.select(ctx.slides()[0].id); ctx.go("design"); } }, icon("palette"), t("preview.tile.fix")));
  }

  /* ---- guides ----------------------------------------------------------------------------------------------- */
  function guideView() {
    if (!guideSel || !ctx.slide(guideSel)) guideSel = ctx.slides()[0] && ctx.slides()[0].id;
    var c = ctx.canvas();
    var f = ctx.slideFrame(guideSel, "ui-guide-frame");
    if (guideSel === ctx.slides()[0].id) coverFrame = f;
    var guideLayer = guidesLayer(ctx, ctx.guides);
    f.inner.appendChild(guideLayer);
    var toggles = h("div", { class: "ui-toggles" },
      [["safe", "guides.safe"], ["crop", "guides.crop"], ["content", "guides.content"], ["keepouts", "guides.keepouts"]].map(function (g) {
        return switchBox(t(g[1]), ctx.guides[g[0]], function (on) {
          ctx.guides[g[0]] = on;
          var next = guidesLayer(ctx, ctx.guides);
          guideLayer.replaceWith(next); guideLayer = next;
        });
      }));
    var idx = ctx.index(guideSel);
    var nav = makeStageNav(ctx, function (d) { var list = ctx.slides(); guideSel = list[Math.max(0, Math.min(list.length - 1, idx + d))].id; paint(); });
    nav.update(idx, ctx.slides().length);
    return h("div", { class: "ui-guides-view" },
      h("div", { class: "ui-guides-stage" }, nav.el, h("div", { class: "ui-guides-frame" }, f.frame), playback.button),
      h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("guides.title")), h("p", { class: "ui-hint" }, t("guides.lede", { w: c.w, h: c.h })), toggles));
  }

  function paint() {
    clearTimeout(tileTimer);
    playback.clear(); coverFrame = null; coverVisible = true;
    releaseFrames(body);
    clear(body);
    switcher.setValue(view);
    if (!ctx.slides().length) { body.appendChild(h("p", { class: "ui-empty" }, t("preview.empty"))); return; }
    body.appendChild(view === "sketch" ? sketchView() : view === "feed" ? feed() : view === "grid" ? grid() : view === "tile" ? tile() : guideView());
    refreshCover();
    stale = false;
  }

  ctx.bus.on("spec", function () { stale = true; if (active) paint(); });
  ctx.bus.on("thumbs", function (d) {
    if (active && coverFrame && (!d.ids || d.ids.indexOf(coverFrame.frame.dataset.sid) >= 0)) refreshCover();
  });

  return {
    el: el,
    show: function () {
      active = true;
      if (!chosen) { var lead = needsSketch(ctx.spec) ? "sketch" : "feed"; if (lead !== view) { view = lead; stale = true; } }
      if (stale || !body.firstChild) paint();
    },
    hide: function () { active = false; clearTimeout(tileTimer); playback.clear(); coverFrame = null; releaseFrames(body); stale = true; }
  };
}
