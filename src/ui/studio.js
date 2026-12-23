/* ui/studio.js · the Studio shell: top bar, navigation, screens and the StudioController (CONTRACT 4.8). */

/** Screens in navigation order. The secondary screens are registered by cs-brandbook.js (CS.ui._.screens) and built on first use. */
function lateScreen(id) {
  return function (ctx) {
    var build = CS.ui._.screens[id];
    if (!build) throw new CS.CSError("E_DEP_LOAD", "screen " + id + " is not loaded (cs-brandbook.js)");
    if (id === "export") ensureExport(ctx);
    return build(ctx);
  };
}

/** Export can arrive after the core editor; missing optional chunks do not prevent editing. */
function ensureExport(ctx) {
  if (ctx.exp) return;
  var attach = CS.ui._.attachExport;
  if (!attach) throw new CS.CSError("E_DEP_LOAD", "export flow is not loaded (cs-brandbook.js)");
  attach(ctx);
}
var SCREENS = [
  { id: "script", icon: "file-text", build: ScriptScreen },
  { id: "design", icon: "palette", build: DesignScreen },
  { id: "preview", icon: "smartphone", build: lateScreen("preview") },
  { id: "motion", icon: "clapperboard", build: lateScreen("motion") },
  { id: "copy", icon: "message-square-text", build: lateScreen("copy") },
  { id: "check", icon: "shield-check", build: CheckScreen },
  { id: "export", icon: "package-open", build: lateScreen("export") },
  { id: "about", icon: "info", build: lateScreen("about") }
];
/** The small mark of the save state. Its shape tells the states apart, so colour is never the only difference. */
function saveIndicator(key) {
  switch (key) {
    case "save.saving": return { shape: "spinner", tone: "mute" };
    case "top.unsaved": case "save.file-unsaved": return { shape: "dot", tone: "warn" };
    case "save.no-storage": return { shape: "slash", tone: "warn" };
    case "save.device-time": case "save.host-time": return { shape: "check", tone: "ok" };
    default: return { shape: "ring", tone: "mute" };
  }
}
var NEXT_SCREEN = { script: "design", design: "preview", preview: "motion", motion: "copy", copy: "check", check: "export" };

function applyTheme(mode) {
  var r = document.documentElement;
  if (mode === "light" || mode === "dark") r.setAttribute("data-theme", mode); else r.removeAttribute("data-theme");
  local.set("cs-theme", mode);
}

function currentTheme() {
  var attr = document.documentElement.getAttribute("data-theme");
  return attr === "light" || attr === "dark" ? attr : "auto";
}

function initialUiDialect(data) {
  var pref = local.get("cs-ui-dialect", null);
  if (pref && UI_DIALECTS.indexOf(pref) >= 0) return pref;
  var cfg = data.config && data.config.uiDialect;
  if (cfg && UI_DIALECTS.indexOf(cfg) >= 0) return cfg;
  var spec = data.spec, brand = data.brand;
  return (spec && spec.locale && spec.locale.uiDialect) || (brand && brand.locale && brand.locale.uiDialect) || (spec && spec.locale && spec.locale.dialect) || "msa-white";
}

function mountStudio(root, data, opts) {
  if (!data || !data.spec) throw new CS.CSError("E_SCHEMA", "mountStudio needs a spec");
  var startedAt = performance.now();
  if (!document.querySelector('meta[name="viewport"]')) {
    var viewport = document.createElement("meta");
    viewport.name = "viewport";
    viewport.content = "width=device-width,initial-scale=1,viewport-fit=cover";
    document.head.appendChild(viewport);
  }
  captureBoot(root);
  loadUiStrings();
  var saved = local.get("cs-theme", null);
  if (saved && !document.documentElement.getAttribute("data-theme")) applyTheme(saved);
  setUiDialect(initialUiDialect(data));

  var ctx = createCtx(root, data, opts);
  var demo = data.config && data.config.identityDemo === true;
  ctx.identityDemo = demo;
  setUiDigits(ctx.spec.locale && ctx.spec.locale.digits);
  ctx.startedAt = startedAt;
  var current = null;
  var built = {};
  var chrome = {};
  var disposers = [];
  ctx.addDisposer = function (fn) { disposers.push(fn); };
  var pendingInput = false;
  var topSize = null;
  var noticeDismissed = local.get("cs-save-hint:" + ctx.spec.id) === "1";

  attachRender(ctx);
  attachQa(ctx);
  attachPersist(ctx);
  ctx.exportKit = function () { ensureExport(ctx); return ctx.exportKit.apply(ctx, arguments); };
  if (CS.ui._.attachExport) ensureExport(ctx);
  attachRegen(ctx);
  attachActions(ctx);

  var readyDone = false;
  ctx.markReady = function () {
    if (readyDone) return;
    readyDone = true;
    var done = function () {
      if (window.__csReady) return;
      window.__csReady = true;
      CS.emit("cs:ready", { ms: Math.round(performance.now() - startedAt) });
    };
    var fonts = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
    fonts.then(function () { return raf(); }).then(function () { return raf(); }).then(done, done);
  };

  /* ---- top bar ---------------------------------------------------------------------------------------------- */
  function buildTop() {
    chrome.title = h("span", { class: "ui-doc-title", dir: "auto" });
    chrome.stateMark = h("span", { class: "ui-state-mark", "aria-hidden": "true" });
    chrome.stateText = h("span", { class: "ui-state-text" });
    chrome.state = h("span", { class: "ui-doc-state", role: "status", "aria-live": "polite" }, chrome.stateMark, chrome.stateText);
    chrome.undo = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("top.undo"), title: t("top.undo"), onclick: function () { ctx.undo(); } }, icon("undo-2", "ui-i-dir"));
    chrome.redo = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("top.redo"), title: t("top.redo"), onclick: function () { ctx.redo(); } }, icon("redo-2", "ui-i-dir"));
    chrome.qa = h("button", { type: "button", class: "ui-qachip", onclick: function () { ctx.go("check"); } });
    chrome.save = h("button", { type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "save" }, onclick: function () { ctx.save("manual"); } });
    chrome.menu = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("top.menu"), "aria-haspopup": "menu", onclick: function () { openTopMenu(); } }, icon("ellipsis"));
    var credit = hasStr("about.credit")
      ? h("button", { type: "button", class: "ui-credit", dataset: { csCredit: "", csAction: "open-about" }, onclick: function () { ctx.go("about"); } }, t("about.credit"))
      : null;
    chrome.credit = credit;
    chrome.notice = h("aside", { class: "ui-save-notice", hidden: true },
      icon("info"), h("span", { html: bidi(t("save.file-help")) }),
      h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("common.close"), onclick: function () {
        noticeDismissed = true; local.set("cs-save-hint:" + ctx.spec.id, "1"); chrome.notice.hidden = true;
      } }, icon("x")));
    return h("header", { class: "ui-top" },
      h("div", { class: "ui-top-in" },
        h("div", { class: "ui-wordmark" }, markSvg(), h("span", { class: "ui-wordmark-text" }, t("app.name"))),
        h("div", { class: "ui-doc" }, chrome.title, demo ? null : chrome.state),
        h("div", { class: "ui-top-actions" }, chrome.undo, chrome.redo, demo ? null : chrome.qa, demo ? null : chrome.save, chrome.menu)),
      h("div", { class: "ui-toasts", "aria-live": "polite" }));
  }

  function openTopMenu() {
    var theme = currentTheme();
    var next = theme === "auto" ? "light" : theme === "light" ? "dark" : "auto";
    var phone = window.matchMedia("(max-width: 759px)").matches;
    var shortcuts = phone ? [
      { label: chrome.stateText.textContent, icon: "info", disabled: true },
      ctx.caps.publish === false || !ctx.writer ? { label: t("save.explain"), icon: "circle-help", onSelect: function () { dialog({ title: t("save.explain"), body: t("save.file-help"), actions: [{ label: t("common.close"), value: true, kind: "primary" }] }); } } : null,
      { divider: true },
      { label: t("top.undo"), icon: "undo-2", disabled: !ctx.canUndo(), onSelect: ctx.undo },
      { label: t("top.redo"), icon: "redo-2", disabled: !ctx.canRedo(), onSelect: ctx.redo },
      { label: t("nav.preview"), icon: "smartphone", onSelect: function () { ctx.go("preview"); } },
      { divider: true }
    ] : [];
    openMenu(chrome.menu, shortcuts.filter(Boolean).concat([
      { label: t("menu.theme", { mode: t("theme." + theme) }), hint: t("theme." + next), icon: theme === "dark" ? "moon" : "sun", onSelect: function () { applyTheme(next); } },
      { label: uiDialect === "en" ? t("menu.lang.ar") : t("menu.lang.en"), icon: "languages", onSelect: toggleLanguage },
      { divider: true },
      { label: t("menu.copy-patch"), icon: "copy", action: "copy-patch", onSelect: function () { ctx.copyPatch(); } },
      { label: t("menu.about"), icon: "info", action: "open-about", onSelect: function () { ctx.go("about"); } }
    ]));
  }

  function toggleLanguage() {
    var home = initialUiDialect(data);
    var target = uiDialect === "en" ? (home === "en" ? "msa-white" : home) : "en";
    local.set("cs-ui-dialect", target);
    setUiDialect(target);
    rebuild();
  }

  function paintTop() {
    setUiDigits(ctx.spec.locale && ctx.spec.locale.digits);
    var topic = postTitle(ctx.spec) || (ctx.brand && ctx.brand.name) || t("app.name");
    chrome.title.textContent = topic;   // plain text: its own first strong letter sets its direction, so a long title is cut at its end
    chrome.title.title = topic;
    document.title = topic;
    var localTime = ctx.deviceSavedAt();
    var unsaved = pendingInput || (ctx.dirty && !localTime);
    var time = localTime || (ctx.spec.meta && ctx.spec.meta.updatedBy === "studio" && ctx.spec.meta.updatedAt);
    var stateKey = ctx.busy.save ? "save.saving" : !ctx.draftDurable ? "save.no-storage" :
      unsaved ? (ctx.caps.publish === false || !ctx.writer ? "save.file-unsaved" : "top.unsaved") : localTime ? "save.device-time" : time ? "save.host-time" : "save.original";
    var state = t(stateKey, { time: time ? new Date(time).toLocaleTimeString(uiLang(), { hour: "2-digit", minute: "2-digit" }) : "" });
    if (chrome.stateText.textContent !== state) chrome.stateText.textContent = state;
    var mark = saveIndicator(stateKey);
    if (chrome.stateMark.dataset.shape !== mark.shape) {
      chrome.stateMark.dataset.shape = mark.shape;
      clear(chrome.stateMark);
      if (mark.shape === "check") chrome.stateMark.appendChild(icon("check"));
      else if (mark.shape === "slash") chrome.stateMark.appendChild(icon("triangle-alert"));
    }
    chrome.state.dataset.tone = mark.tone;
    chrome.state.classList.toggle("is-dirty", unsaved || !ctx.draftDurable);
    chrome.notice.hidden = demo || noticeDismissed || (ctx.caps.publish !== false && ctx.writer);
    chrome.undo.disabled = !ctx.canUndo();
    chrome.redo.disabled = !ctx.canRedo();
    var sum = ctx.summary(), counts = sum.counts;
    chrome.qa.className = "ui-qachip ui-qachip--" + sum.status;
    clear(chrome.qa);
    chrome.qa.appendChild(icon("shield-check"));
    chrome.qa.appendChild(h("span", { class: "ui-qa-label" }, t("nav.check")));
    // The chip and rail count every open item, the same number as the banner and the chips on the Check screen.
    var count = counts.block + counts.fix + counts.note;   // the one count: the banner, the chips and this badge all show the total
    if (count) chrome.qa.appendChild(h("span", { class: "ui-qa-count" }, uiNumber(count)));
    chrome.qa.title = t("top.qa.open") + (count ? " · " + uiNumber(count) : "");
    chrome.qa.setAttribute("aria-label", chrome.qa.title);
    clear(chrome.save);
    chrome.save.appendChild(ctx.busy.save ? h("span", { class: "ui-spinner", "aria-hidden": "true" }) : icon("save"));
    chrome.save.appendChild(h("span", { class: "ui-btn-label" }, t("top.save")));
    chrome.save.setAttribute("aria-label", t("top.save"));
    chrome.save.disabled = !!ctx.busy.save;
    chrome.save.setAttribute("aria-busy", String(!!ctx.busy.save));
    paintNavBadges();
    paintNext();
  }

  /* ---- navigation ------------------------------------------------------------------------------------------- */
  function buildNav() {
    chrome.navBtns = {};
    function navBtn(id) {
      var def = SCREENS.filter(function (s) { return s.id === id; })[0];
      var b = h("button", {
        type: "button", class: "ui-nav-btn", dataset: { screen: id }, "aria-label": t("nav." + id),
        onclick: function () { ctx.go(id); }
      }, icon(def.icon), h("span", { class: "ui-nav-label" }, t("nav." + id)), h("span", { class: "ui-nav-badge", hidden: true }));
      chrome.navBtns[id] = b;
      return b;
    }
    var all = SCREENS.filter(function (s) { return s.id !== "about" && (!demo || ["design", "preview"].includes(s.id)); }).map(function (s) { return navBtn(s.id); });
    chrome.next = h("button", { type: "button", class: "ui-nav-btn ui-next", onclick: function () {
      ctx.flushActiveField();
      if (ctx.screen === "script" && !(ctx.spec.approvals && ctx.spec.approvals.script)) ctx.approve("script");
      else if (NEXT_SCREEN[ctx.screen]) ctx.go(NEXT_SCREEN[ctx.screen]);
    } }, icon("arrow-right", "ui-i-dir"), h("span", { class: "ui-nav-label" }));
    var aboutBtn = navBtn("about");
    return h("nav", { class: "ui-nav", "aria-label": t("nav.label") },
      h("div", { class: "ui-nav-main" }, all),
      chrome.next,
      h("div", { class: "ui-nav-foot" }, aboutBtn));
  }

  function paintNav() {
    Object.keys(chrome.navBtns).forEach(function (id) {
      var on = id === ctx.screen;
      chrome.navBtns[id].setAttribute("aria-current", on ? "page" : "false");
      if (!on) chrome.navBtns[id].removeAttribute("aria-current");
    });
    paintNext();
    root.setAttribute("data-ui-screen", ctx.screen);
  }

  function paintNext() {
    var next = demo && ctx.screen !== "design" ? null : NEXT_SCREEN[ctx.screen];
    var approve = ctx.screen === "script" && !(ctx.spec.approvals && ctx.spec.approvals.script);
    chrome.next.hidden = !next;
    if (!next) return;
    var label = approve ? t("nav.approve-script") : t("nav.next");
    chrome.next.querySelector(".ui-nav-label").textContent = label;
    chrome.next.title = approve ? t("script.approve") : t("nav.next-to", { screen: t("nav." + next) });
    chrome.next.setAttribute("aria-label", chrome.next.title);
    chrome.next.setAttribute("data-cs-action", approve ? "approve-script" : "next-screen");
  }

  function paintNavBadges() {
    var sum = ctx.summary();
    function badge(id, text, kind) {
      var b = chrome.navBtns[id] && chrome.navBtns[id].querySelector(".ui-nav-badge");
      if (!b) return;
      b.hidden = !text;
      b.textContent = text || "";
      b.className = "ui-nav-badge" + (kind ? " ui-nav-badge--" + kind : "");
    }
    var open = sum.counts.block + sum.counts.fix + sum.counts.note;
    badge("check", open ? uiNumber(open) : "", sum.counts.block ? "bad" : "warn");
    badge("script", ctx.spec.approvals && ctx.spec.approvals.script ? "✓" : "", "ok");
    badge("design", designApproval(ctx).ok ? "✓" : "", "ok");
  }

  /* ---- screens ---------------------------------------------------------------------------------------------- */
  function screenObj(id) {
    if (built[id]) return built[id];
    var def = SCREENS.filter(function (s) { return s.id === id; })[0];
    ctx.bus.group("screens");
    var s = def.build(ctx);
    ctx.bus.group(null);
    s.el.hidden = true;
    chrome.main.insertBefore(s.el, chrome.foot);
    built[id] = s;
    return s;
  }

  function showScreen(id) {
    if (current && current !== id && built[current]) { built[current].hide(); built[current].el.hidden = true; }
    var s = screenObj(id);
    s.el.hidden = false;
    current = id;
    paintNav();
    s.show();
    window.scrollTo(0, 0);
  }

  /* ---- build / rebuild -------------------------------------------------------------------------------------- */
  function buildShell() {
    if (current && built[current]) built[current].hide();
    releaseFrames(root);
    clear(root);
    root.className = "ui-app";
    root.setAttribute("dir", uiDir());
    root.setAttribute("lang", uiLang());
    built = {};
    current = null;
    ctx.bus.drop("screens");
    var topEl = buildTop();
    chrome.foot = h("footer", { class: "ui-foot" }, chrome.credit || null);
    chrome.main = h("main", { class: "ui-main", id: "ui-main", tabindex: "-1" }, chrome.notice, chrome.foot);
    var hint = !demo && CS.ui._.firstRunHint ? CS.ui._.firstRunHint(ctx) : null;
    if (hint) chrome.main.insertBefore(hint, chrome.notice.nextSibling);
    var layer = h("div", { class: "ui-layer" });
    root.appendChild(h("a", { class: "ui-skip", href: "#ui-main", onclick: function (e) { e.preventDefault(); chrome.main.focus(); } }, t("a11y.skip")));
    root.appendChild(topEl);
    if (typeof ResizeObserver !== "undefined") {
      if (topSize) topSize.disconnect();
      topSize = new ResizeObserver(function () {
        document.documentElement.style.setProperty("--ui-sticky-height", Math.ceil(topEl.getBoundingClientRect().height) + "px");
      });
      topSize.observe(topEl);
    }
    root.appendChild(h("div", { class: "ui-body" }, buildNav(), chrome.main));
    root.appendChild(layer);
    if (ctx.holder) root.appendChild(ctx.holder);
    setLayer(layer);
    paintTop();
  }

  function rebuild() {
    var screen = ctx.screen;
    buildShell();
    showScreen(screen);
  }

  /* ---- events ----------------------------------------------------------------------------------------------- */
  ctx.bus.on("screen", function (d) { showScreen(d.screen); paintTop(); });
  ctx.bus.on("spec", function (d) { if (!d.quiet) pendingInput = false; paintTop(); });
  ctx.bus.on("qa", function () { paintTop(); });
  ctx.bus.on("busy", function () { paintTop(); });
  ctx.bus.on("export", function () { /* export screen repaints itself */ });
  ctx.bus.on("select", function () { paintTop(); });

  function onKey(e) {
    var mod = e.ctrlKey || e.metaKey;
    if (!mod) return;
    var tag = (e.target && e.target.tagName) || "";
    var editing = tag === "INPUT" || tag === "TEXTAREA" || (e.target && e.target.isContentEditable);
    var k = e.key.toLowerCase();
    if (k === "s") { e.preventDefault(); ctx.save("manual"); }
    else if (k === "z" && !editing) { e.preventDefault(); if (e.shiftKey) ctx.redo(); else ctx.undo(); }
    else if (k === "y" && !editing) { e.preventDefault(); ctx.redo(); }
  }
  function onInput(e) {
    if (e.target.matches(".ui-field input, .ui-field textarea, [contenteditable=true]")) { pendingInput = true; paintTop(); }
  }
  function onBlur() { if (pendingInput) { pendingInput = false; paintTop(); } }
  function flushOnHide() { ctx.flushActiveField(); }
  function onVisibility() { if (document.visibilityState === "hidden") flushOnHide(); }
  root.addEventListener("input", onInput);
  root.addEventListener("focusout", onBlur);
  window.addEventListener("pagehide", flushOnHide);
  document.addEventListener("visibilitychange", onVisibility);
  disposers.push(function () {
    root.removeEventListener("input", onInput);
    root.removeEventListener("focusout", onBlur);
    window.removeEventListener("pagehide", flushOnHide);
    document.removeEventListener("visibilitychange", onVisibility);
  });
  document.addEventListener("keydown", onKey);
  disposers.push(function () { document.removeEventListener("keydown", onKey); });

  /* ---- start ------------------------------------------------------------------------------------------------ */
  disposers.push(CS.ui._.watchKeyboard ? CS.ui._.watchKeyboard(root) : function () {});
  buildShell();
  var cfgView = data.config && data.config.view;
  var firstScreen = demo || cfgView === "design" ? "design" : "script";
  ctx.screen = firstScreen;
  ctx.view = firstScreen === "script" ? "script" : "design";
  showScreen(firstScreen);

  ctx.runTextQa();
  ctx.renderAll().then(function () { ctx.markReady(); });
  capabilities().then(function (c) {
    ctx.caps = c;
    paintTop();
    ctx.bus.emit("caps");
  });
  isOwner().then(function (o) { ctx.owner = o; if (built.design && ctx.tab === "slide") built.design.refreshTab(); });
  ctx.restoreStash();

  /* ---- controller ------------------------------------------------------------------------------------------- */
  var controller = {
    getSpec: function () { return ctx.spec; },
    setSpec: async function (spec, o) {
      var source = (o && o.source) || "claude";
      var res = guard("schema.validate", function () { return CS.core.schema.validate("spec", spec); }, { ok: true, errors: [] });
      // An older oversized post must open for repair. C5 owns the export BLOCK;
      // every other schema error still rejects the incoming spec.
      var errors = (res.errors || []).filter(function (e) { return !(spec.format === "carousel" && e.path === "/slides" && e.keyword === "maxItems"); });
      if (errors.length) throw new CS.CSError("E_SCHEMA", "spec does not match the schema", errors);
      ctx.replaceSpec(spec, { source: source, origin: "external", rebase: source !== "studio" && source !== "user" });
      await ctx.flushRender();
    },
    get view() { return ctx.view; },
    setView: function (v) { ctx.go(v === "script" ? "script" : "design"); },
    select: function (id) { ctx.select(id); },
    applyPreset: async function (id) { ctx.applyPreset(id); await ctx.flushRender(); },
    applyOccasion: async function (id) { ctx.applyOccasion(id); await ctx.flushRender(); },
    runQa: function () { return ctx.runQa(); },
    autoFix: async function () { await ctx.autoFix(); },
    approve: function (cp) { return ctx.approve(cp); },
    regenerate: function (slideId, mode) { return ctx.regenerate(slideId, mode); },
    save: function () { return ctx.save("manual"); },
    copyPatch: function () { return ctx.copyPatch(); },
    exportKit: function () { return ctx.exportKit(); },
    destroy: function () {
      disposers.forEach(function (d) { d(); });
      if (topSize) topSize.disconnect();
      Object.keys(built).forEach(function (id) { built[id].hide(); });
      releaseFrames(root);
      clear(root);
      if (CS.ui.current === controller) CS.ui.current = null;
    },
    _ctx: ctx
  };
  CS.ui.current = controller;

  // action hooks for the stable automation attributes (CONTRACT 4.8)
  root.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("[data-cs-action]");
    if (!a || a.getAttribute("data-cs-action") !== "open-about") return;
    ctx.go("about");
  });

  return controller;
}
