/* Presence part 3: the creator's pose picker, in the Image tab (and its phone sheet). Presence posts with a pose library only.
 * State and wording come from CS.visual.person; every change goes through ctx.setSlide, so it is one undo step and moves the design approval. */
(function () {
  var U = CS.ui && CS.ui._;
  if (!U) return;
  var h = U.h, t = U.t, icon = U.icon;

  function reason(code) { return code ? t("person.why." + code) : ""; }

  function change(ctx, s, kind, value) {
    var P = CS.visual.person, cur = ctx.slide(s.id) || s;
    var visual = P.next(cur.visual, kind, value, ctx.spec);
    var done = ctx.setSlide(s.id, { visual: visual }, { origin: "visual" });
    if (done) U.toast(t(kind === "reset" ? "person.auto.done" : "person.done"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
    return done;
  }

  function poseCard(ctx, s, p, same) {
    var a = p.assetId ? ctx.assets(p.assetId) : null, current = p.state === "current", off = p.state === "blocked" || p.state === "missing";
    var thumb = h("span", { class: "ui-pose-thumb", "aria-hidden": "true" }, a && a.url ? h("img", { src: a.url, alt: "", draggable: "false" }) : icon("image"));
    var name = t("person.pose." + p.key);
    return h("button", {
      type: "button", class: "ui-preset ui-pose" + (off ? " is-off" : ""), dataset: { pose: p.key, state: p.state, reason: p.reason || "" },
      "aria-pressed": String(current), disabled: off, "aria-label": name + (p.reason ? ". " + reason(p.reason) : ""),
      onclick: function () { if (!current) change(ctx, s, "pose", p.key); }
    }, thumb, h("span", { class: "ui-preset-name" }, current ? icon("check") : null, name), p.reason && p.reason !== same ? h("small", { class: "ui-pose-why" }, reason(p.reason)) : null);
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
    var m = P.model(ctx.spec, ctx.brand, s.id);
    if (!m.ok) return null;
    var title = t("person.title");
    if (!m.library) return U.sec(title, null, h("p", { class: "ui-note", dataset: { personState: "empty" } }, icon("info"), h("span", null, t("person.nolib"))));
    var kids = [];
    if (m.reason) kids.push(h("p", { class: "ui-note", dataset: { personState: "blocked" } }, icon("info"), h("span", null, reason(m.reason))));
    if (m.reason && !m.shown) return U.sec(title, null, kids, "ui-person");   /* no room for the person here: the reason is the whole answer */
    kids.push(h("div", { class: "ui-poses", role: "group", "aria-label": t("person.pose"), dataset: { personState: m.shown ? "shown" : "none" } }, m.poses.map(function (p) { return poseCard(ctx, s, p, m.reason); })));
    if (m.poses.some(function (p) { return p.state === "missing"; })) kids.push(h("p", { class: "ui-hint", dataset: { personHint: "make" } }, t("person.make")));
    if (m.shown) kids.push(sideRow(ctx, s, m));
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
    if (m.shown && m.hand && m.canRemove.ok) kids.push(h("p", { class: "ui-hint", dataset: { personHint: "hand-remove" } }, reason("hand-remove")));
    return U.sec(title, t("person.hint"), kids, "ui-person");
  }

  (U.panels.visual = U.panels.visual || {}).person = section;   /* the Image tab runs it before its own sections */
  CS.vui = CS.vui || {};
  CS.vui.person = { section: section, change: change };
})();
