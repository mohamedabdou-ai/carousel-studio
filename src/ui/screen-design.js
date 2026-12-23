/* ui/screen-design.js · checkpoint 3: the big editable slide, the filmstrip in the audience's app order, and the Style / Text / Visual / Slide panel. */

var DESIGN_TABS = ["style", "text", "visual", "slide"];

/** Direction of the filmstrip: the way the audience's Instagram lays slides out (Arabic UI: slide 2 sits on the left). */
function filmDirection(ctx) {
  var cue = ctx.spec.locale && ctx.spec.locale.swipeCue;
  if (cue === "arrow-ltr") return "ltr";
  if (cue === "arrow-rtl") return "rtl";
  return uiDir();
}

/**
 * Previous / counter / next controls laid out in the audience's order (Arabic UI: the next slide is on the left).
 * Returns {el, update(index, total)}; onStep(delta) is called with -1 or 1.
 */
function makeStageNav(ctx, onStep) {
  var prevBtn = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--secondary", "aria-label": t("design.prev"), onclick: function () { onStep(-1); } });
  var nextBtn = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--secondary", "aria-label": t("design.next"), onclick: function () { onStep(1); } });
  var count = h("span", { class: "ui-stage-count", dir: uiDir(), "aria-live": "polite" });
  var el = h("div", { class: "ui-stage-nav" }, prevBtn, count, nextBtn);
  function update(i, n) {
    var dir = filmDirection(ctx);
    el.setAttribute("dir", dir);
    clear(prevBtn); clear(nextBtn);
    prevBtn.appendChild(icon(dir === "rtl" ? "chevron-right" : "chevron-left"));
    nextBtn.appendChild(icon(dir === "rtl" ? "chevron-left" : "chevron-right"));
    count.textContent = t("design.count", { i: i + 1, n: n });
    prevBtn.disabled = i <= 0;
    nextBtn.disabled = i >= n - 1;
  }
  return { el: el, update: update };
}

function fitIssues(render) {
  var out = [];
  var slots = render && render.fit && render.fit.slots;
  if (!slots) return out;
  Object.keys(slots).forEach(function (k) {
    var s = slots[k];
    if (s.status === "floor" || s.status === "overflow") out.push({ key: k, role: s.role, status: s.status, lines: s.lines });
  });
  return out;
}

function DesignScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--design", dataset: { csScreen: "design" }, "aria-labelledby": "ui-h-design" });
  var built = false;
  var editGen = 0;
  var pendingRefresh = false;
  var filmDirty = true, tabDirty = true;
  var refreshTimer = 0;
  var active = false;
  var approving = false;
  var findingTarget = null;
  var focusedSlot = null;

  /* ---- stage ------------------------------------------------------------------------------------------------ */
  var c = ctx.canvas();
  var big = makeFrame(c.w, c.h, "ui-big");
  big.frame.tabIndex = -1;
  var playback = CS.ui._.coverStage ? CS.ui._.coverStage(ctx) : null;
  big.inner.addEventListener("focusin", function () { if (playback) playback.stop(); });
  var guides = null;
  var editbar = h("div", { class: "ui-editbar", hidden: true, role: "toolbar", "aria-label": t("design.editbar") });
  var fitNotes = h("div", { class: "ui-fitnotes", "aria-live": "polite" });
  var stageNav = makeStageNav(ctx, function (d) { step(d); });
  var guideBtn = h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm ui-guide-btn", "aria-expanded": "false", onclick: function () {
    guideOptions.hidden = !guideOptions.hidden;
    guideBtn.setAttribute("aria-expanded", String(!guideOptions.hidden));
    if (!guideOptions.hidden) paintGuideOptions();
  } }, icon("ruler"), t("design.guides"));
  var guideOptions = h("div", { class: "ui-toggles ui-stage-guides", role: "group", "aria-label": t("design.guides"), hidden: true });
  var approveHost = h("div", { class: "ui-stage-approve", "aria-live": "polite", dataset: { csDesignApproval: "" } });
  var approveReason = h("p", { id: "ui-design-reason", class: "ui-design-reason", dataset: { csDesignReason: "" }, hidden: true });
  var stagebar = h("div", { class: "ui-stagebar" }, stageNav.el, guideBtn, playback && playback.button);
  var film = h("div", { class: "ui-film", dataset: { csFilmstrip: "" }, role: "listbox", "aria-label": t("design.film"), tabindex: "-1" });
  var hint = h("p", { class: "ui-hint ui-stage-hint" }, icon("pencil"), t("design.hint"));

  var clipNote = CS.export?.mp4?.clip?.picker(ctx, uiLang()) || h("span");
  var clipStatus = h("p", { class: "ui-hint", hidden: true });
  var stage = h("div", { class: "ui-stage" }, stagebar, guideOptions, h("div", { class: "ui-bigwrap" }, big.frame),
    editbar, approveHost, approveReason, film, fitNotes, hint, clipNote, clipStatus);

  /* ---- panel ------------------------------------------------------------------------------------------------ */
  var tabs = {};
  var panelBody = h("div", { class: "ui-panel-body", role: "tabpanel" });
  var tablist = h("div", { class: "ui-tabs", role: "tablist", "aria-label": t("design.panel") });
  DESIGN_TABS.forEach(function (name) {
    tablist.appendChild(h("button", {
      type: "button", role: "tab", class: "ui-tab", id: "ui-tab-" + name, dataset: { csTab: name }, "aria-selected": String(ctx.tab === name),
      onclick: function () { ctx.setTab(name); }
    }, icon(name === "style" ? "palette" : name === "text" ? "type" : name === "visual" ? "image" : "layers"), h("span", {}, t("tab." + name))));
  });
  var panel = h("aside", { class: "ui-panel", "aria-label": t("design.panel") }, tablist, panelBody);

  el.appendChild(h("h1", { class: "ui-h1", id: "ui-h-design" }, t("design.title")));
  /* the slide comes first: on a phone it sits on top and the tools (the panel) are a sheet under it */
  var designEl = h("div", { class: "ui-design" }, stage, panel, teamLogCard(ctx.spec));
  designEl.style.setProperty("--ui-r", String(c.w / c.h));
  el.appendChild(designEl);
  var sheet = CS.ui._.toolSheet ? CS.ui._.toolSheet(ctx, { panel: panel, tablist: tablist, body: panelBody }) : null;

  function tabFor(name) {
    if (tabs[name]) return tabs[name];
    tabs[name] = name === "style" ? StyleTab(ctx) : name === "text" ? TextTab(ctx) : name === "visual" ? VisualTab(ctx) : SlideTab(ctx);
    return tabs[name];
  }

  function showTab() {
    tabDirty = false;
    DESIGN_TABS.forEach(function (n) {
      var b = tablist.querySelector('[data-cs-tab="' + n + '"]');
      b.setAttribute("aria-selected", String(n === ctx.tab));
      b.tabIndex = n === ctx.tab ? 0 : -1;
    });
    var tab = tabFor(ctx.tab);
    releaseFrames(panelBody);
    clear(panelBody);
    panelBody.setAttribute("aria-labelledby", "ui-tab-" + ctx.tab);
    tab.refresh();
    panelBody.appendChild(tab.el);
    if (sheet) sheet.refresh();
  }

  tablist.addEventListener("keydown", function (e) {
    var i = DESIGN_TABS.indexOf(ctx.tab);
    var rtl = uiDir() === "rtl";
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
      var d = (e.key === "ArrowRight") === rtl ? -1 : 1;
      var n = DESIGN_TABS[(i + d + DESIGN_TABS.length) % DESIGN_TABS.length];
      ctx.setTab(n);
      var b = tablist.querySelector('[data-cs-tab="' + n + '"]');
      if (b) b.focus();
    }
  });

  /* ---- stage controls --------------------------------------------------------------------------------------- */
  function step(d) {
    var i = ctx.index() + d, list = ctx.slides();
    if (i >= 0 && i < list.length) ctx.select(list[i].id);
  }

  function paintCounter() {
    stageNav.update(ctx.index(), ctx.slides().length);
    if (clipNote.update) clipNote.update();
    var s = ctx.slide();
    stageNav.el.setAttribute("title", s ? typeLabel(s.type) : "");
  }
  function refreshSheet() { if (sheet) sheet.refresh(); }

  function paintGuideOptions() {
    clear(guideOptions);
    ["safe", "crop", "content", "keepouts"].forEach(function (key) {
      guideOptions.appendChild(switchBox(t("guides." + key), ctx.guides[key], function (on) {
        ctx.guides[key] = on; paintGuides();
      }));
    });
  }

  function paintGuides() {
    if (guides) guides.remove();
    guides = null;
    if (!(ctx.guides.safe || ctx.guides.crop || ctx.guides.content || ctx.guides.keepouts)) return;
    guides = guidesLayer(ctx, ctx.guides);
    big.inner.appendChild(guides);
  }
  ctx.paintGuides = paintGuides;

  function paintApprove() {
    clear(approveHost);
    if (ctx.identityDemo) { approveReason.hidden = true; return; }
    var s = ctx.spec;
    var approval = designApproval(ctx);
    approveReason.hidden = !approval.reason;
    approveReason.textContent = approval.reason ? t(approval.reason) : "";
    var motion = s.cover && s.cover.motion;
    var movingCover = !(ctx.config && ctx.config.stillCover) && motion && (motion.clip || motion.recipe !== "none");
    if (approval.ok) {
      approveHost.appendChild(pill(t("design.approved"), "ok", "lock"));
    } else if (!approval.reason && movingCover && ctx.index() > 0) {
      approveHost.appendChild(h("button", {
        type: "button", class: "ui-btn ui-btn--secondary", dataset: { csAction: "review-cover" },
        onclick: function () {
          ctx.select(ctx.slides()[0].id);
          big.frame.focus({ preventScroll: true });
          big.frame.scrollIntoView({ block: "center", inline: "nearest" });
        }
      }, icon("eye"), t("design.review-cover")));
    } else {
      approveHost.appendChild(h("button", {
        type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "approve-design" }, disabled: approving,
        "aria-describedby": approval.reason ? approveReason.id : null,
        "aria-label": t(approving ? "approve.design.checking" : movingCover ? "design.approve-motion" : "design.approve"),
        "aria-busy": String(approving), onclick: async function () {
          if (approving) return;
          approving = true; paintApprove();
          try { await ctx.approve("design"); }
          finally { approving = false; paintApprove(); }
        }
      }, approving ? h("span", { class: "ui-spinner", "aria-hidden": "true" }) : icon("lock-open"),
        h("span", { class: "ui-btn-full" }, t(approving ? "approve.design.checking" : movingCover ? "design.approve-motion" : "design.approve")),
        h("span", { class: "ui-btn-short", "aria-hidden": "true" }, t(approving ? "approve.design.checking" : "design.approve.short"))));
    }
  }

  /* ---- filmstrip -------------------------------------------------------------------------------------------- */
  function buildFilm() {
    filmDirty = false;
    releaseFrames(film);
    clear(film);
    var dir = filmDirection(ctx);
    film.setAttribute("dir", dir);
    ctx.slides().forEach(function (s, i) {
      var f = ctx.slideFrame(s.id, "ui-film-frame");
      var fs = ctx.findingsOf(s.id).filter(function (x) { return !x.overridden; });
      var sev = fs.some(function (x) { return x.sev === "BLOCK"; }) ? "bad" : fs.some(function (x) { return x.sev === "FIX"; }) ? "warn" : "";
      var item = h("button", {
        type: "button", class: "ui-film-item", role: "option", dataset: { csSlideId: s.id },
        "aria-selected": String(s.id === ctx.sel), "aria-current": s.id === ctx.sel ? "true" : null,
        "aria-label": t("slide.n", { n: i + 1 }) + " · " + typeLabel(s.type),
        onclick: function () { ctx.select(s.id); }
      }, f.frame, h("span", { class: "ui-film-n", dir: "ltr" }, uiNumber(i + 1)), !ctx.identityDemo && sev ? h("span", { class: "ui-film-dot ui-film-dot--" + sev, "aria-hidden": "true" }) : null);
      film.appendChild(item);
    });
    scrollFilmToSelected();
  }

  function paintFilmSelection() {
    Array.prototype.forEach.call(film.children, function (b) {
      var on = b.dataset.csSlideId === ctx.sel;
      b.setAttribute("aria-selected", String(on));
      if (on) b.setAttribute("aria-current", "true"); else b.removeAttribute("aria-current");
    });
    scrollFilmToSelected();
  }

  function scrollFilmToSelected() {
    var b = film.querySelector('[aria-current="true"]');
    if (!b || !active || !film.clientWidth) return;
    var box = b.getBoundingClientRect(), strip = film.getBoundingClientRect();
    if (box.left < strip.left || box.right > strip.right) film.scrollLeft += (box.left + box.right - strip.left - strip.right) / 2;
  }

  film.addEventListener("keydown", function (e) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    var rtl = film.getAttribute("dir") === "rtl";
    var forward = (e.key === "ArrowLeft") === rtl;
    e.preventDefault();
    step(forward ? 1 : -1);
    var b = film.querySelector('[aria-current="true"]');
    if (b) b.focus();
  });

  /* ---- big editable slide ----------------------------------------------------------------------------------- */
  function currentValue(slide, field, index) {
    if (field === "bullets") return (slide.bullets || [])[index];
    if (field === "sides") return ((slide.sides || [])[index] || {}).text;
    return slide[field];
  }

  function commitSlot(slot) {
    var slide = ctx.slide(slot.slideId);
    if (!slide) return false;
    var text = slotText(slot.el);
    if (text === slot.savedText) return false;
    slot.savedText = text;
    if (CS.vui?.commitFree && slide.free) return CS.vui.commitFree(ctx, slide, slot, text);
    var cur = currentValue(slide, slot.field, slot.index === null ? undefined : slot.index);
    if (text === (cur || "")) return false;
    if (slot.field === "bullets" && !text) {
      var list = (slide.bullets || []).slice();
      list.splice(slot.index, 1);
      ctx.setSlide(slide.id, { bullets: list.length ? list : [""] }, { origin: "inplace" });
    } else {
      ctx.setField(slide.id, slot.field, text, slot.index === null ? undefined : slot.index, { origin: "inplace" });
    }
    ctx.runTextQa();
    return true;
  }

  function slotLimit(slot) {
    var s = ctx.slide();
    return s ? fieldLimit(ctx, s, slot.field) : null;
  }

  // The fitter can split one phrase into separate marks across word, bidi and physical-line wrappers.
  function slotText(node) { return cleanText(readSlotText(node).replace(/==([ \t]+)==/g, "$1")); }

  function inlineSelection(slot) {
    var node = slot.el, sel = window.getSelection(), live = sel && sel.rangeCount && sel.getRangeAt(0);
    var range = live && node.contains(live.commonAncestorContainer) ? live : editbar.contains(document.activeElement) && slot.range;
    var marks = Array.from(node.querySelectorAll("mark.cs-em"));
    var choice = { action: "hint", marks: marks, parts: [] };
    if (!range || range.collapsed || !range.toString().trim() || range.cloneContents().querySelector("br, div, p")) return choice;
    var it = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
    var exact = marks.length > 0;
    for (var text = it.nextNode(); text; text = it.nextNode()) {
      var inMark = !!text.parentElement.closest("mark.cs-em"), length = text.length;
      var from = range.startContainer === text ? range.startOffset : 0;
      var to = range.endContainer === text ? range.endOffset : length;
      if (!range.intersectsNode(text) || to <= from) { if (inMark && text.data.trim()) exact = false; continue; }
      if (inMark && (text.data.slice(0, from).trim() || text.data.slice(to).trim())) exact = false;
      if (!inMark && text.data.slice(from, to).trim()) exact = false;
      choice.parts.push({ node: text, from: from, to: to });
    }
    if (choice.parts.length) choice.action = exact ? "remove" : marks.length ? "move" : "add";
    return choice;
  }

  function applyInlineHighlight(slot, choice) {
    var parts = choice.parts;
    choice.marks.forEach(function (m) { while (m.firstChild) m.parentNode.insertBefore(m.firstChild, m); m.remove(); });
    // Mark text inside each existing layout wrapper; extracting a multi-word range would also move those wrappers.
    if (choice.action !== "remove") parts.forEach(function (part) {
      var range = document.createRange();
      range.setStart(part.node, part.from); range.setEnd(part.node, part.to);
      var mark = h("mark", { class: "cs-em", dataset: { m: "em" } });
      range.surroundContents(mark);
      part.node = mark.firstChild; part.from = 0; part.to = part.node.length;
    });
    var selected = document.createRange(), last = parts[parts.length - 1];
    selected.setStart(parts[0].node, parts[0].from); selected.setEnd(last.node, last.to);
    slot.el.focus({ preventScroll: true });
    var sel = window.getSelection();
    sel.removeAllRanges(); sel.addRange(selected); slot.range = selected.cloneRange();
    commitSlot(slot);
    paintEditbar();
  }

  function paintEditbar() {
    clear(editbar);
    if (!focusedSlot) { editbar.hidden = true; return; }
    editbar.hidden = false;
    var slot = focusedSlot;
    var n = ctx.words(slotText(slot.el));
    var lim = slotLimit(slot);
    editbar.appendChild(h("span", { class: "ui-editbar-label" }, t("field." + slot.field)));
    editbar.appendChild(meter(n, lim && lim.soft, lim && lim.hard));
    if (lim && n > lim.soft) {
      editbar.appendChild(h("button", {
        type: "button", class: "ui-btn ui-btn--ghost ui-btn--xs", onmousedown: function (e) { e.preventDefault(); },
        onclick: function () { commitSlot(slot); ctx.setTab("slide"); ctx.regenerate(ctx.sel, "shorter"); }
      }, icon("sparkles"), t("design.shorten")));
    }
    if (slot.field === "number" || slot.field.indexOf("free-edit.") === 0) return;
    var label = h("span");
    var hint = h("span", { class: "ui-hint ui-mark-hint", role: "status", hidden: true }, t("edit.emphasis.hint"));
    var button = h("button", {
      type: "button", class: "ui-btn ui-btn--ghost ui-btn--xs ui-highlight-btn", title: t("edit.emphasis.hint"),
      onpointerdown: function (e) { e.preventDefault(); },
      onclick: function () {
        var choice = inlineSelection(slot);
        if (choice.action === "hint") { hint.hidden = false; return; }
        applyInlineHighlight(slot, choice);
      }
    }, icon("highlighter"), label);
    slot.updateHighlight = function () {
      var choice = inlineSelection(slot);
      setHighlightButton(button, label, choice.action, !!choice.marks.length);
      if (choice.action !== "hint") hint.hidden = true;
    };
    appendTo(editbar, [button, hint]);
    slot.updateHighlight();
  }

  function bindEditing(render) {
    var slots = listSlots(render.el);
    slots.forEach(function (slot) {
      var node = slot.el;
      slot.slideId = render.id;
      slot.savedText = slotText(node);
      function rememberRange() {
        var sel = window.getSelection();
        if (!sel || !sel.rangeCount) return;
        var range = sel.getRangeAt(0);
        if (!node.contains(range.commonAncestorContainer)) return;
        slot.range = range.cloneRange();
        if (slot.updateHighlight) slot.updateHighlight();
      }
      node.setAttribute("contenteditable", "true");
      node.setAttribute("spellcheck", "false");
      node.setAttribute("enterkeyhint", "done");
      node.setAttribute("role", "textbox");
      node.setAttribute("aria-label", t("field." + slot.field));
      node.addEventListener("focus", function () {
        focusedSlot = slot; paintEditbar();
        document.addEventListener("selectionchange", rememberRange);
      });
      node.addEventListener("input", function () { paintEditbar(); });
      node.addEventListener("blur", function () {
        rememberRange();
        document.removeEventListener("selectionchange", rememberRange);
        var changed = commitSlot(slot);
        setTimeout(function () {
          var a = document.activeElement;
          if (!(a && ((big.inner.contains(a) && a.isContentEditable) || editbar.contains(a)))) {
            focusedSlot = null; paintEditbar();
            if (pendingRefresh && !changed) { pendingRefresh = false; loadEditor(); }
          }
        }, 60);
      });
      node.addEventListener("keydown", function (e) {
        if (e.isComposing || e.keyCode === 229) return;
        if (e.key === "Enter") {
          e.preventDefault();
          if (slot.field === "headline") document.execCommand("insertLineBreak"); else node.blur();
        }
        if (e.key === "Escape") { e.preventDefault(); node.blur(); }
      });
      node.addEventListener("paste", function (e) {
        e.preventDefault();
        var txt = ((e.clipboardData || window.clipboardData).getData("text/plain") || "").replace(/\s*\n\s*/g, " ");
        insertPlain(txt);
      });
    });
  }

  function paintFitNotes(render) {
    clear(fitNotes);
    var issues = fitIssues(render);
    if (!issues.length) return;
    var s = ctx.slide();
    issues.slice(0, 2).forEach(function (x) {
      fitNotes.appendChild(h("div", { class: "ui-note ui-note--warn" }, icon("triangle-alert"),
        h("span", { html: bidi(t(x.status === "overflow" ? "design.fit.overflow" : "design.fit.floor", { role: t("role." + (x.role || "body")) })) }),
        h("span", { class: "ui-note-actions" },
          h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--xs", onclick: function () { ctx.setTab("slide"); ctx.regenerate(ctx.sel, "shorter"); } }, icon("sparkles"), t("design.shorten")),
          s ? h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--xs", onclick: function () { if (ctx.splitSlide(s.id)) toast(t("slide.split.done"), "ok"); } }, icon("scissors"), t("slide.split")) : null)));
    });
  }

  async function loadEditor() {
    var id = ctx.sel;
    if (!id || !active || ctx.screen !== "design") { pendingRefresh = true; return; }
    var gen = ++editGen, atSpec = ctx.spec;
    if (playback) playback.clear();
    big.frame.classList.add("is-loading");
    var r;
    try { r = await ctx.renderEditor(id); }
    catch (e) {
      if (gen !== editGen) return;
      big.frame.classList.remove("is-loading");
      big.frame.classList.add("is-failed");
      reportError("editor render", e);
      return;
    }
    if (gen !== editGen) { r.el.remove(); return; }
    big.frame.classList.remove("is-loading", "is-failed");
    var old = big.inner.querySelector(".cs-slide");
    if (old) old.remove();
    big.inner.insertBefore(r.el, big.inner.firstChild);
    big.frame.dataset.sid = id;
    var clipState = r.el.dataset.coverVideo;
    clipStatus.hidden = !clipState;
    if (clipState) clipStatus.textContent = t("motion.clip." + (clipState === "attached" ? "preview" : clipState === "failed" ? "failed" : "missing"));
    ctx.editRender = r;
    r.spec = atSpec;   /* the spec this drawing is of: the pose picker trusts it only while it is still the current one */
    if (ctx.tab === "visual") showTab();
    focusedSlot = null;
    paintEditbar();
    if (playback && ctx.index() === 0) playback.attach(r.el, true);
    bindEditing(r);
    paintGuides();
    paintFitNotes(r);
    if (ctx.pendingFinding || ctx.pendingFocus) {
      var finding = ctx.pendingFinding || { el: ctx.pendingFocus };
      ctx.pendingFinding = null; ctx.pendingFocus = null;
      if (!finding.slide || finding.slide === id) ctx.focusSlot(finding.el || "", finding.rule);
    }
    if (ctx.markReady) ctx.markReady();
  }

  /** A check may identify an editable slot, a painted element, an image setting or the entire slide. */
  ctx.focusSlot = function (key, rule) {
    if (!ctx.editRender || !active) return false;
    if (playback) playback.stop();
    var slideEl = ctx.editRender.el, target = null;
    if (/^A1\./.test(rule || "")) {
      ctx.setTab("visual");
      var setting = /text-check/.test(rule) ? "textcheck" : /flag/.test(rule) ? "ai" : /calm/.test(rule) ? "calm" : "asset";
      target = panelBody.querySelector('[data-cs-image-setting="' + setting + '"]') || panelBody.querySelector('[data-cs-image-setting="slot"]') || panelBody;
    } else {
      var hit = listSlots(slideEl).find(function (s) { return s.key === key || s.field === key; });
      target = hit && hit.el;
      if (!target && key) target = Array.from(slideEl.querySelectorAll("[data-slot-key],[data-slot]")).find(function (n) {
        return n.dataset.slotKey === key || n.dataset.slot === key;
      });
      var owner = /^owner-(\d+)$/.exec(key);
      if (!target && owner && CS.qav?._rendered?.measure) {
        target = guard("finding owner", function () {
          return CS.qav._rendered.measure(slideEl, { platform: ctx.platform, canvasW: c.w, canvasH: c.h }).owners[+owner[1]];
        }, null);
      }
    }
    target = target || big.frame;
    if (!target.isContentEditable && !target.hasAttribute("tabindex")) target.tabIndex = -1;
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (findingTarget) findingTarget.classList.remove("is-finding-target");
    target.classList.add("is-finding-target"); findingTarget = target;
    return true;
  };

  /* ---- events ----------------------------------------------------------------------------------------------- */
  function refreshEditorSoon() {
    clearTimeout(refreshTimer);
    refreshTimer = setTimeout(function () {
      if (!active) return;
      var a = document.activeElement;
      if (a && big.inner.contains(a) && a.isContentEditable) { pendingRefresh = true; return; }
      loadEditor();
    }, 90);
  }

  ctx.bus.on("select", function () {
    if (findingTarget) { findingTarget.classList.remove("is-finding-target"); findingTarget = null; }
    if (!active) { tabDirty = true; return; }
    paintCounter();
    paintApprove();
    paintFilmSelection();
    loadEditor();
    if (ctx.tab !== "style") showTab(); else refreshSheet();
  });
  ctx.bus.on("tab", function () { if (active) showTab(); else tabDirty = true; });
  ctx.bus.on("person-probe", function () { if (active && ctx.tab === "visual") showTab(); });
  ctx.bus.on("spec", function (d) {
    if (!active) {
      if (d.structure || d.slides === "all") filmDirty = true;
      tabDirty = true;
      return;
    }
    paintCounter();
    paintApprove();
    var selChanged = d.slides === "all" || d.structure || (d.slides && d.slides.indexOf(ctx.sel) >= 0);
    if (d.structure || d.slides === "all") buildFilm();
    if (selChanged && ctx.screen === "design") refreshEditorSoon(); else if (selChanged) pendingRefresh = true;
    if (d.origin !== "form" && d.origin !== "inplace" && !(Array.isArray(d.slides) && !d.slides.length)) showTab();
    else if (d.origin === "inplace" && ctx.tab === "text") {
      panelBody.querySelectorAll("textarea").forEach(function (input) { if (input.syncStored) input.syncStored(); });
    }
    if (d.origin === "form" || d.origin === "inplace") refreshSheet();
  });
  ctx.bus.on("thumbs", function () { if (built) { /* frames repaint themselves; refresh the dots */ refreshDots(); } });
  ctx.bus.on("qa", function () { if (built) refreshDots(); });
  ctx.bus.on("render-error", function () { big.frame.classList.add("is-failed"); });

  function refreshDots() {
    if (ctx.identityDemo) return;
    Array.prototype.forEach.call(film.children, function (item) {
      var id = item.dataset.csSlideId;
      var fs = ctx.findingsOf(id).filter(function (x) { return !x.overridden; });
      var sev = fs.some(function (x) { return x.sev === "BLOCK"; }) ? "bad" : fs.some(function (x) { return x.sev === "FIX"; }) ? "warn" : "";
      var dot = item.querySelector(".ui-film-dot");
      if (dot) dot.remove();
      if (sev) item.appendChild(h("span", { class: "ui-film-dot ui-film-dot--" + sev, "aria-hidden": "true" }));
    });
  }

  return {
    el: el,
    show: function () {
      active = true;
      built = true;
      if (filmDirty) buildFilm();
      if (tabDirty) showTab();
      paintCounter();
      paintApprove();
      if (!guideOptions.hidden) paintGuideOptions();
      paintFilmSelection();
      loadEditor();
      pendingRefresh = false;
    },
    hide: function () {
      active = false; editGen++; clearTimeout(refreshTimer); focusedSlot = null;
      if (playback) playback.clear();
      if (findingTarget) { findingTarget.classList.remove("is-finding-target"); findingTarget = null; }
    },
    refreshTab: showTab
  };
}
