/* brandbook/editor.js · the phone editor: the tools sheet under the slide (its state, its quick row, the keyboard) and the choices each tool offers.
 *
 * The Design screen builds the panel (tabs and the full tool). On a phone this file turns it into a bottom sheet: a grip, the four tool tabs,
 * the current tool's main choices as one scrolling row, and a button that pulls the full tool up. From 760 px the sheet parts are hidden
 * by the stylesheet and the panel stays a side panel. Nothing here waits for a transition to finish, so reduced motion behaves the same. */

var PHONE_QUERY = "(max-width: 759px)";
var SHEET_FLICK = 0.5;      // px per ms: a flick decides by direction alone
var SHEET_SLIP = 24;        // px: a slower drag shorter than this is a slip of the thumb
var SLOT_ICONS = { none: "minus", icon: "sparkles", photo: "image", cutout: "scissors", plate: "frame", screenshot: "scan-line", ui: "layout-grid" };
var KEYBOARD_MIN = 80;      // px: a smaller gap is the browser's own bar moving, not a keyboard

/** The sheet's next state. open: current state; ev: {type: toggle|open|close|drag, dy, vy} (dy > 0 is down, vy in px per ms). */
function sheetNext(open, ev) {
  switch (ev.type) {
    case "toggle": return !open;
    case "open": return true;
    case "close": return false;
    case "drag":
      if (Math.abs(ev.vy || 0) > SHEET_FLICK) return ev.vy < 0;
      if (Math.abs(ev.dy || 0) < SHEET_SLIP) return open;
      return ev.dy < 0;
    default: return open;
  }
}

/** True for an element a keyboard types into. */
function isEditableEl(el) {
  if (!el) return false;
  var tag = el.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag === "INPUT") return !/^(checkbox|radio|button|submit|range|color|file)$/i.test(el.type || "text");
  return !!el.isContentEditable;
}

/** Pixels of the layout viewport covered by the on-screen keyboard, from the visual viewport. */
function keyboardInset(layoutHeight, vv) {
  if (!vv) return 0;
  if ((vv.scale || 1) > 1.02) return 0;   // a pinch shrinks the visual viewport too: that is zoom, not a keyboard
  var gap = Math.round(layoutHeight - vv.height - (vv.offsetTop || 0));
  return gap > KEYBOARD_MIN ? gap : 0;
}

function firstEditable(ctx) { return ctx.root.querySelector('.ui-big [data-edit="text"]'); }

/** The main choices of each tool, as plain descriptors: {key, kind: look|cover|chip|action, label, icon, pressed, disabled, entry, run}. */
function quickChoices(ctx, tool) {
  var s = ctx.slide(), out = [];
  if (tool === "style") {
    var runLook = ctx.applyLook || function (e) { return applyLook(ctx, e); };
    lookEntries({ presets: ctx.presets(), spec: ctx.spec, brand: ctx.brand }).forEach(function (e) {
      out.push({ key: "look:" + e.id, kind: "look", label: e.name, pressed: e.current, entry: e, run: function () { runLook(e); } });
    });
  } else if (tool === "text") {
    out.push({ key: "edit", kind: "action", icon: "pencil", label: t("quick.text.edit"), run: function () {
      var n = firstEditable(ctx);
      if (n) { n.focus(); var r = document.createRange(); r.selectNodeContents(n); r.collapse(false); var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(r); }
    } });
    ["western", "arabic-indic"].forEach(function (v) {
      out.push({ key: "digits:" + v, kind: "chip", icon: "hash", label: t("digits." + v), pressed: ctx.spec.locale.digits === v, run: function () { ctx.setDigits(v); } });
    });
    var rules = CS.core && CS.core.registry ? guard("rules", function () { return CS.core.registry.rules(); }, null) : null;
    var dialects = rules && rules.locale && rules.locale.dialects ? Object.keys(rules.locale.dialects) : [];
    dialects.forEach(function (d) {
      out.push({ key: "dialect:" + d, kind: "chip", icon: "languages", label: U.dialectLabel(d), pressed: ctx.spec.locale.dialect === d, run: function () { ctx.setDialect(d); } });
    });
  } else if (tool === "visual" && s) {
    var media = s.media || { slot: "none" };
    var person = CS.visual && CS.visual.person, pm = person && person.applies(ctx.spec, ctx.brand) && CS.vui && CS.vui.person ? CS.vui.person.modelFor(ctx, s) : null;
    if (pm && pm.ok && pm.library) {   /* Presence: the creator's own pose first. A tile that is off still answers a tap, with its reason. */
      var why = function (code) { return code ? t("person.why." + code) : ""; }, go = function (kind, value) { CS.vui.person.change(ctx, s, kind, value); };
      (pm.reason && !pm.shown ? [] : pm.poses.filter(function (p) { return p.state !== "missing"; })).forEach(function (p) {   /* no room for the person here: only the add tile, and it says why when tapped */
        var off = p.state === "blocked" || pm.checking;
        out.push({ key: "pose:" + p.key, kind: "pose", label: t("person.pose." + p.key), pressed: p.state === "current", off: off, reason: why(p.reason), assetId: p.assetId,
          run: function () { if (off) U.toast(t("person.pose." + p.key) + ": " + why(p.reason), "info"); else if (p.state !== "current") go("pose", p.key); } });
      });
      if (pm.shown) {
        pm.sides.forEach(function (o) {
          var off = o.state === "blocked";
          out.push({ key: "side:" + o.side, kind: "chip", icon: o.side === "left" ? "arrow-left" : "arrow-right", label: t("person.side." + o.side), pressed: o.state === "current", off: off, reason: why(o.reason),
            run: function () { if (off) U.toast(why(o.reason), "info"); else if (o.state !== "current") go("side", o.side); } });
        });
        out.push({ key: "person:remove", kind: "action", icon: "x", label: t("person.remove.short"), off: !pm.canRemove.ok, reason: why(pm.canRemove.reason),
          run: function () { if (pm.canRemove.ok) go("remove"); else U.toast(why(pm.canRemove.reason), "info"); } });
      } else out.push({ key: "person:add", kind: "action", icon: "plus", label: t("person.add.short"), off: !pm.canAdd.ok, reason: why(pm.canAdd.reason),
        run: function () { if (pm.canAdd.ok) go("add"); else U.toast(why(pm.canAdd.reason) || t("person.checking"), "info"); } });
      if (pm.choice) out.push({ key: "person:reset", kind: "action", icon: "rotate-ccw", label: t("person.auto.short"), run: function () { go("reset"); } });
    }
    U.MEDIA_SLOTS.forEach(function (v) {
      out.push({ key: "slot:" + v, kind: "chip", icon: SLOT_ICONS[v] || "image", label: t("media.slot." + v), pressed: media.slot === v, run: function () { ctx.setSlide(s.id, { media: Object.assign({}, s.media, { slot: v }) }); } });
    });
    out.push({ key: "upload", kind: "action", icon: "upload", label: t("visual.upload"), run: function () {
      var input = h("input", { type: "file", accept: "image/*,video/mp4,video/webm", hidden: true });
      input.addEventListener("change", function () {
        var f = input.files && input.files[0];
        if (f) ctx.attachFile(s.id, f, media.slot && media.slot !== "none" ? media.slot : "photo");
        input.remove();
      });
      ctx.root.appendChild(input);
      input.click();
    } });
  } else if (tool === "slide" && s) {
    if (ctx.index() === 0) {
      coverCandidates(ctx.spec).forEach(function (c) {
        out.push({ key: "cover:" + c.id, kind: "cover", id: c.id, label: t("covers.n", { n: out.length + 1 }), pressed: c.role === "chosen", cand: c, run: function () { chooseCover(ctx, c.id); } });
      });
    }
    var preset = ctx.preset(), variants = (!s.free && preset && preset.variants && preset.variants[s.type]) || [];
    if (variants.length > 1) variants.forEach(function (v) {
      out.push({ key: "variant:" + v, kind: "chip", icon: "layout-grid", label: t("variant." + v), pressed: (s.variant || variants[0]) === v, run: function () { ctx.setSlide(s.id, { variant: v === variants[0] ? undefined : v }, { origin: "variant" }); } });
    });
    var i = ctx.index(), n = ctx.slides().length;
    out.push({ key: "move:-1", kind: "action", icon: "arrow-up", label: t("slide.move-earlier"), disabled: i <= 0, run: function () { ctx.moveSlide(s.id, -1); } });
    out.push({ key: "move:1", kind: "action", icon: "arrow-down", label: t("slide.move-later"), disabled: i >= n - 1, run: function () { ctx.moveSlide(s.id, 1); } });
    out.push({ key: "duplicate", kind: "action", icon: "copy-plus", label: t("slide.duplicate"), run: function () { var id = ctx.duplicateSlide(s.id); if (id) ctx.select(id); } });
  }
  return out;
}

/** One item of the quick row. */
function quickItem(ctx, c) {
  var common = { type: "button", dataset: { quick: c.key }, onclick: c.run };
  if (c.kind === "look") {
    return h("button", Object.assign({}, common, { class: "ui-quick-item ui-quick-look", "aria-pressed": String(c.pressed), dataset: { quick: c.key, quickLook: c.entry.id } }),
      lookFrame(ctx, c.entry, "ui-quick-frame").frame, h("span", { class: "ui-quick-name" }, c.label));
  }
  if (c.kind === "cover") {
    return h("button", Object.assign({}, common, { class: "ui-quick-item ui-quick-cover", "aria-pressed": String(c.pressed), "aria-label": c.label + " · " + (c.pressed ? t("covers.chosen") : t("covers.alt")), dataset: { quick: c.key, coverId: c.id } }),
      coverFrame(ctx, c, "ui-quick-frame").frame, h("span", { class: "ui-quick-name" }, t(c.pressed ? "covers.chosen" : "covers.alt")));
  }
  if (c.kind === "pose") {
    var asset = c.assetId ? ctx.assets(c.assetId) : null;
    return h("button", Object.assign({}, common, { class: "ui-quick-item ui-quick-pose" + (c.off ? " is-off" : ""), "aria-pressed": String(c.pressed), "aria-disabled": c.off ? "true" : null,
      "aria-label": c.label + (c.reason ? ". " + c.reason : ""), dataset: { quick: c.key, pose: c.key.slice(5) } }),
      h("span", { class: "ui-quick-photo", "aria-hidden": "true" }, asset && asset.url ? h("img", { src: asset.url, alt: "", draggable: "false" }) : icon("image")), h("span", { class: "ui-quick-name" }, c.label));
  }
  var attrs = Object.assign({}, common, { class: "ui-quick-item ui-quick-tile" + (c.off ? " is-off" : ""), disabled: !!c.disabled, "aria-disabled": c.off ? "true" : null });
  if (c.kind === "chip") attrs["aria-pressed"] = String(!!c.pressed);
  return h("button", attrs, h("span", { class: "ui-quick-glyph", "aria-hidden": "true" }, icon(c.icon || "sparkles")), h("span", { class: "ui-quick-name" }, c.label));
}

/**
 * Turn the Design panel into the phone sheet. parts: { panel, tablist, body, tabs }.
 * Returns { refresh(), open(), close(), isOpen() }; refresh() redraws the quick row after the tool or the spec changed.
 */
function ToolSheet(ctx, parts) {
  var panel = parts.panel, host = panel.parentNode;
  var state = { open: false, tool: null };
  var bodyId = U.uid("tool");
  parts.body.id = bodyId;
  var grip = h("div", { class: "ui-sheet-grip", "aria-hidden": "true" }, h("span"));
  var toggle = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost ui-sheet-toggle", "aria-controls": bodyId, dataset: { csSheet: "toggle" },
    onclick: function () { set(sheetNext(state.open, { type: "toggle" })); } }, icon("chevron-up"));
  var bar = h("div", { class: "ui-sheet-bar" }, parts.tablist, toggle);
  var quick = h("div", { class: "ui-quick", role: "group", "aria-label": t("sheet.quick"), dataset: { csQuick: "" } });
  clear(panel);
  [grip, bar, quick, parts.body].forEach(function (n) { panel.appendChild(n); });
  var region = host && host.classList && host.classList.contains("ui-design") ? host : null;

  function paintState() {
    var v = state.open ? "expanded" : "collapsed";
    panel.dataset.sheet = v;
    if (region) region.dataset.sheet = v;
    toggle.setAttribute("aria-expanded", String(state.open));
    var label = t(state.open ? "sheet.close" : "sheet.open");
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
  }
  function set(open) {
    if (open === state.open) return;
    state.open = open;
    paintState();
    measure();
  }

  /** The stage leaves room for the sheet: its height, measured, becomes a variable the stylesheet reads. */
  function measure() {
    ctx.root.style.setProperty("--ui-sheet-h", Math.ceil(panel.getBoundingClientRect().height) + "px");
  }
  var sizeWatch = typeof ResizeObserver !== "undefined" ? new ResizeObserver(function () { if (panel.isConnected) measure(); else dispose(); }) : null;
  if (sizeWatch) sizeWatch.observe(panel);

  /* a thumb drag on the grip or the bar: its direction and speed decide */
  var drag = null;
  function dragStart(e) {
    if (e.target.closest && e.target.closest("button")) return;
    drag = { y: e.clientY, t: e.timeStamp, id: e.pointerId, node: e.currentTarget };
    if (drag.node.setPointerCapture) { try { drag.node.setPointerCapture(e.pointerId); } catch (x) { /* a synthetic pointer */ } }
  }
  function dragEnd(e) {
    if (!drag || drag.id !== e.pointerId) return;
    if (drag.node.releasePointerCapture) { try { drag.node.releasePointerCapture(e.pointerId); } catch (x) { /* already released */ } }
    var dy = e.clientY - drag.y, dt = Math.max(1, e.timeStamp - drag.t);
    drag = null;
    set(sheetNext(state.open, { type: "drag", dy: dy, vy: dy / dt }));
  }
  [grip, bar].forEach(function (n) {
    n.addEventListener("pointerdown", dragStart);
    n.addEventListener("pointerup", dragEnd);
    n.addEventListener("pointercancel", function (e) {
      if (drag && drag.node.releasePointerCapture) { try { drag.node.releasePointerCapture(e.pointerId); } catch (x) { /* already released */ } }
      drag = null;
    });
  });

  /* touching the tool that is already on pulls the full tool up or puts it away (phone only) */
  var before = null;
  parts.tablist.addEventListener("click", function (e) { before = ctx.tab; }, true);
  parts.tablist.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("[data-cs-tab]");
    if (b && b.dataset.csTab === before && matchMedia(PHONE_QUERY).matches) set(sheetNext(state.open, { type: "toggle" }));
  });
  /* Escape puts the full tool away, wherever focus is (a choice rebuilds the tool and drops focus), unless a menu or dialog is open */
  function onEscape(e) {
    if (!panel.isConnected) { dispose(); return; }
    if (e.key !== "Escape" || !state.open || !matchMedia(PHONE_QUERY).matches) return;
    if (document.querySelector(".ui-menu, .ui-overlay")) return;
    set(false);
    toggle.focus();
  }
  function dispose() {
    document.removeEventListener("keydown", onEscape);
    if (sizeWatch) sizeWatch.disconnect();
  }
  document.addEventListener("keydown", onEscape);
  if (ctx.addDisposer) ctx.addDisposer(dispose);

  /** Redraw the quick row, keeping its scroll position and the focused item. */
  function refresh() {
    var tool = ctx.tab;
    var keep = quick.scrollLeft, focused = document.activeElement && quick.contains(document.activeElement) ? document.activeElement.dataset.quick : null;
    var firstOfTool = state.tool !== tool;
    state.tool = tool;
    clear(quick);
    var items = quickChoices(ctx, tool);
    items.forEach(function (c) { quick.appendChild(quickItem(ctx, c)); });
    quick.appendChild(h("button", { type: "button", class: "ui-quick-item ui-quick-tile ui-quick-more", onclick: function () { set(true); toggle.focus(); } },
      h("span", { class: "ui-quick-glyph", "aria-hidden": "true" }, icon("chevron-up")), h("span", { class: "ui-quick-name" }, t("sheet.more"))));
    if (firstOfTool) {
      var on = quick.querySelector('[aria-pressed="true"]');
      quick.scrollLeft = 0;
      if (on && quick.clientWidth) quick.scrollLeft += (on.getBoundingClientRect().left + on.getBoundingClientRect().right - quick.getBoundingClientRect().left - quick.getBoundingClientRect().right) / 2;
    } else quick.scrollLeft = keep;
    if (focused) { var again = quick.querySelector('[data-quick="' + focused.replace(/"/g, "") + '"]'); if (again) again.focus({ preventScroll: true }); }
    measure();
  }
  paintState();
  return { refresh: refresh, open: function () { set(true); }, close: function () { set(false); }, isOpen: function () { return state.open; } };
}

/** Follow the visual viewport: the on-screen keyboard lifts the editor and hides the rail, so the slide and the tools stay in view. */
function watchKeyboard(root) {
  var vv = window.visualViewport;
  if (!vv) return function () {};
  function apply() {
    var inset = isEditableEl(document.activeElement) ? keyboardInset(window.innerHeight, vv) : 0;
    root.style.setProperty("--ui-kb", inset + "px");
    root.classList.toggle("is-keyboard", inset > 0);
  }
  vv.addEventListener("resize", apply);
  vv.addEventListener("scroll", apply);
  document.addEventListener("focusin", apply);
  document.addEventListener("focusout", function () { setTimeout(apply, 0); });
  apply();
  return function () { vv.removeEventListener("resize", apply); vv.removeEventListener("scroll", apply); document.removeEventListener("focusin", apply); root.classList.remove("is-keyboard"); };
}
