/* Presence part 3: the creator's pose picker, in the Image tab (and its phone sheet). Presence posts with a pose library only.
 * State comes from CS.vui.personModel; what the slide was drawn with comes from the rendered slide itself, and whether adding the person fits from a trial render.
 * Every change goes through ctx.setSlide, so it is one undo step and moves the design approval. */
(function () {
  var U = CS.ui && CS.ui._;
  if (!U) return;
  var h = U.h, t = U.t, icon = U.icon;
  var probes = new WeakMap();   // spec -> { slideId: "waiting" | { fits } }: one trial render per slide and spec
  var left = {};                // slides whose "the engine removed your photo" note the creator chose to leave
  var asking = null;            // the hand-designed slide whose removal waits for the creator's yes

  function reason(code) { return code ? t("person.why." + code) : ""; }
  function M() { return CS.vui.personModel; }

  /** The marker of the slide as the stage drew it, when that drawing is of this slide and of the spec as it is now. */
  function renderedOf(ctx, id) {
    var r = ctx.editRender;
    if (!r || !r.el || r.spec !== ctx.spec || r.el.getAttribute("data-cs-slide") !== id) return undefined;
    var host = r.el.querySelector("[data-presenter-pose]");
    return { pose: host ? host.dataset.presenterPose || null : null };
  }

  function lines(ctx, spec, id) {
    return CS.core.render.deck(spec, ctx.brand, { mode: "export", useFrozen: false, assets: ctx.assets, slideIds: [id] }).then(function (deck) {
      var el = deck.slides[0].el, person = !!el.querySelector("[data-presenter-pose]");
      var found = CS.qa ? CS.qa.runRendered({ spec: spec, brand: ctx.brand, tokens: deck.tokens || CS.core.resolve.post(spec, ctx.brand), deck: deck }) : Promise.resolve([]);
      return found.then(function (list) { return { person: person, lines: list.some(function (r) { return r.rule === "D6.lines" && r.slide === id; }) }; })
        .then(function (r) { deck.dispose(); return r; }, function (e) { deck.dispose(); throw e; });
    });
  }
  /** Would the person fit if added? The same measured limits as the export: drawn at all, and no line limit passed that was not passed without it. */
  function probe(ctx, id, map) {
    var spec = ctx.spec, work = Object.assign({}, spec, { slides: spec.slides.map(function (s) {
      return s.id === id ? Object.assign({}, s, { visual: Object.assign({}, s.visual, { person: { show: true } }) }) : s;
    }) });
    Promise.all([lines(ctx, work, id), lines(ctx, spec, id)]).then(function (r) { map[id] = { fits: r[0].person && !(r[0].lines && !r[1].lines) }; },
      function () { map[id] = { fits: true }; })   // a trial that fails never blocks the creator
      .then(function () { if (ctx.sel === id && ctx.tab === "visual" && ctx.spec === spec) ctx.bus.emit("person-probe", { slide: id }); });
  }
  function fitsOf(ctx, s) {
    var map = probes.get(ctx.spec);
    if (!map) probes.set(ctx.spec, map = {});
    if (!(s.id in map)) { map[s.id] = "waiting"; probe(ctx, s.id, map); }
    return map[s.id];
  }
  /** The picker's state for a slide, for the panel and the phone sheet alike. */
  function modelFor(ctx, s) {
    var seen = { rendered: renderedOf(ctx, s.id) }, m = M().model(ctx.spec, ctx.brand, s.id, seen);
    if (m.ok && m.library && !m.shown && !m.reason) {
      var f = fitsOf(ctx, s);
      if (f === "waiting") seen.waiting = true; else seen.fits = f.fits;
      m = M().model(ctx.spec, ctx.brand, s.id, seen);
    }
    return m;
  }

  function openSheet(ctx) {
    var toggle = ctx.root && ctx.root.querySelector('[data-cs-sheet="toggle"]');
    if (toggle && toggle.getAttribute("aria-expanded") === "false" && window.matchMedia("(max-width: 759px)").matches) toggle.click();
  }
  function rebuild(ctx) { ctx.setTab(ctx.tab); }

  function change(ctx, s, kind, value, confirmed) {
    var cur = ctx.slide(s.id) || s;
    if (kind === "remove" && !confirmed && CS.visual.person.handmade(cur) && CS.visual.person.hasHost(cur)) {   // a hand-designed slide is built around the person: ask first
      asking = s.id; openSheet(ctx); rebuild(ctx); return false;
    }
    asking = null;
    var visual = M().next(cur.visual, kind, value, ctx.spec);
    var done = ctx.setSlide(s.id, { visual: visual }, { origin: "visual" });
    if (done) U.toast(kind === "reset" ? t("person.auto.done") : confirmed ? t("person.confirm.done", { n: cur.n }) : t("person.done"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
    return done;
  }

  function poseCard(ctx, s, p, same, wait) {
    var a = p.assetId ? ctx.assets(p.assetId) : null, current = p.state === "current", off = p.state === "blocked" || wait;
    var thumb = h("span", { class: "ui-pose-thumb", "aria-hidden": "true" }, a && a.url ? h("img", { src: a.url, alt: "", draggable: "false" }) : icon("image"));
    var name = t("person.pose." + p.key), note = p.reason && p.reason !== same ? reason(p.reason) : p.framedOnly ? t("person.framed") : "";
    return h("button", {
      type: "button", class: "ui-preset ui-pose" + (off ? " is-off" : ""), dataset: { pose: p.key, state: p.state, reason: p.reason || "" },
      "aria-pressed": String(current), disabled: off, "aria-label": name + (note ? ". " + note : ""),
      onclick: function () { if (!current) change(ctx, s, "pose", p.key); }
    }, thumb, h("span", { class: "ui-preset-name" }, current ? icon("check") : null, name), note ? h("small", { class: "ui-pose-why" }, note) : null);
  }

  function sideRow(ctx, s, m) {
    var why = [];
    var chips = h("div", { class: "ui-chips ui-chips--pick", role: "group", "aria-label": t("person.side") }, m.sides.map(function (o) {
      var off = o.state === "blocked";
      if (off && o.reason && why.indexOf(o.reason) < 0) why.push(o.reason);
      return h("button", {
        type: "button", class: "ui-chip-btn", dataset: { side: o.side, state: o.state }, "aria-pressed": String(o.state === "current"), disabled: off,
        onclick: function () { if (o.state !== "current") change(ctx, s, "side", o.side); }
      }, t("person.side." + o.side));
    }));
    var fixed = m.cover || m.hand;
    return U.field(t("person.side"), chips, fixed ? reason(m.cover ? "cover-side" : "hand-side") : why.length ? reason(why[0]) : null);
  }

  function section(ctx, s) {
    var P = CS.visual && CS.visual.person;
    if (!P || !P.applies(ctx.spec, ctx.brand)) return null;
    if (asking && asking !== s.id) asking = null;
    var m = modelFor(ctx, s);
    if (!m.ok) return null;
    var title = t("person.title");
    if (!m.library) return U.sec(title, null, h("p", { class: "ui-note", dataset: { personState: "empty" } }, icon("info"), h("span", null, t("person.nolib"))));
    var kids = [];
    if (m.reason) kids.push(h("p", { class: "ui-note", dataset: { personState: m.removed ? "removed" : "blocked" } }, icon("info"), h("span", null, reason(m.reason))));
    if (m.removed && !left[s.id]) kids.push(h("div", { class: "ui-actions-grid" },
      h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "shorten" }, onclick: function () { ctx.setTab("text"); } }, icon("pencil"), t("person.removed.edit")),
      h("button", { type: "button", class: "ui-btn ui-btn--ghost", dataset: { personAction: "leave" }, onclick: function () { left[s.id] = true; rebuild(ctx); } }, t("person.removed.leave"))));
    if (m.reason && !m.shown) return U.sec(title, null, kids, "ui-person");   /* no room for the person here: the reason is the whole answer */
    var shownPoses = m.poses.filter(function (p) { return p.state !== "missing"; });
    kids.push(h("div", { class: "ui-poses", role: "group", "aria-label": t("person.pose"), dataset: { personState: m.shown ? "shown" : m.checking ? "checking" : "none", n: String(shownPoses.length) } },
      shownPoses.map(function (p) { return poseCard(ctx, s, p, m.reason, m.checking); })));
    if (m.poses.some(function (p) { return p.state === "missing"; })) kids.push(h("p", { class: "ui-hint", dataset: { personHint: "make" } }, t("person.make")));
    if (m.checking) kids.push(h("p", { class: "ui-hint", dataset: { personHint: "checking" } }, t("person.checking")));
    if (m.shown) kids.push(sideRow(ctx, s, m));
    if (asking === s.id && m.shown && m.canRemove.ok) {   // the confirm step: say what will happen, two ways out
      kids.push(h("div", { class: "ui-note ui-note--warn ui-person-confirm", role: "alertdialog", dataset: { personState: "confirm" } }, icon("triangle-alert"), h("span", null, t("person.confirm.text"))));
      kids.push(h("div", { class: "ui-actions-grid" },
        h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "keep" }, onclick: function () { asking = null; rebuild(ctx); } }, icon("check"), t("person.confirm.keep")),
        h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "confirm-remove" }, onclick: function () { change(ctx, s, "remove", null, true); } }, icon("x"), t("person.confirm.remove"))));
      return U.sec(title, t("person.hint"), kids, "ui-person");
    }
    var acts = [];
    if (m.shown) acts.push(h("button", {
      type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "remove" }, disabled: !m.canRemove.ok, title: m.canRemove.ok ? null : reason(m.canRemove.reason),
      onclick: function () { change(ctx, s, "remove"); }
    }, icon("x"), t("person.remove")));
    else acts.push(h("button", {
      type: "button", class: "ui-btn ui-btn--secondary", dataset: { personAction: "add" }, disabled: !m.canAdd.ok,
      onclick: function () { change(ctx, s, "add"); }
    }, icon("plus"), t("person.add")));
    if (m.choice) acts.push(h("button", { type: "button", class: "ui-btn ui-btn--ghost", dataset: { personAction: "reset" }, onclick: function () { change(ctx, s, "reset"); } }, icon("rotate-ccw"), t("person.auto")));
    kids.push(h("div", { class: "ui-actions-grid" }, acts));
    if (m.shown && !m.canRemove.ok && m.canRemove.reason) kids.push(h("p", { class: "ui-hint" }, reason(m.canRemove.reason)));
    return U.sec(title, t("person.hint"), kids, "ui-person");
  }

  (U.panels.visual = U.panels.visual || {}).person = section;   /* the Image tab runs it before its own sections */
  CS.vui = CS.vui || {};
  CS.vui.person = { section: section, change: change, modelFor: modelFor };
})();
