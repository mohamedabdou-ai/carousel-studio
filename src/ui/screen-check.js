/* ui/screen-check.js · the quality gates: every finding with what is wrong, how to fix it, and a jump to the element. */

function findingPhrase(r) {
  var key = "finding." + r.rule;
  if (hasStr(key)) return key;
  if (r.rule === "X1.complete" && /\.mp4\b/i.test(r.msg?.en || "")) return "finding.missing-video";
  if (/^X1\.credit(?:-markup)?$/.test(r.rule)) return "finding.file-credit";
  if (/^V1\.(codec|profile|pixfmt|range|colour|level|faststart|keyframe|closed-gop)$/.test(r.rule)) return "finding.video-format";
  return "";
}

function findingText(r) {
  var key = findingPhrase(r);
  var field = String(r.el || "").replace(/^s\d+\./, "").split(".")[0];
  var name = hasStr("field." + field) ? t("field." + field) : t("finding.element");
  if (key) {
    var file = (r.msg?.en || "").match(/(?:[\w.-]+\/)*[\w.-]+\.(?:mp4|png|jpe?g|txt|md|pdf|json|html)\b/i);
    return t(key, { field: name, file: file ? file[0] : r.el || "" });
  }
  var text = msgOf(r.msg);
  if (r.el && !/\.(?:png|jpe?g|mp4|pdf|txt|json|html)$/i.test(r.el)) text = text.split(r.el).join(name);
  if (r.rule) text = text.split(r.rule).join(name);
  return text.replace(/\b(?:s\d{2}(?:\.[\w-]+)*|owner-\d+)\b/g, name).split(/(?<=[.!?؟])\s+/u)[0];
}

function jumpFinding(ctx, r) {
  var slot = r.el || "", rule = r.rule || r.gate || "", screen, selector;
  var path = msgOf(r.msg) + " " + slot;
  if (/^caption(?:\.|$)/.test(slot) || /(?:caption|hashtags|alt-text|slide-captions)\.txt/i.test(path)) {
    screen = "copy";
    var part = slot.split(".")[1];
    if (/^(perSlide|alt)$/.test(part)) {
      var row = Number(slot.split(".")[2]);
      selector = ".ui-persl-row" + (Number.isInteger(row) && row >= 0 ? ":nth-child(" + (row + 1) + ")" : "") + (part === "alt" ? " textarea" : " input");
    } else if (/alt-text\.txt/.test(path)) selector = ".ui-persl-row textarea";
    else if (/slide-captions\.txt/.test(path)) selector = ".ui-persl-row input";
    else if (part === "hashtags" || /hashtags\.txt/.test(path)) selector = '.ui-chips--tags + .ui-row input';
    else selector = '[data-field="' + (/^(firstLine|keywordLine|cta|body)$/.test(part) ? part : "body") + '"]';
  } else if (/^V1\.(loop|blank|flashes|still-hold|thin-frames|static)$/.test(rule)) {
    screen = "motion"; selector = "[data-cs-motion-review], .ui-motion-recipes";
  } else if (!r.slide && /^D7\./.test(rule)) {
    screen = "design"; selector = '.ui-preset[aria-pressed="true"]';
  } else if (r.slide && ctx.slide(r.slide)) {
    ctx.pendingFinding = { slide: r.slide, el: slot, rule: rule };
    ctx.select(r.slide); ctx.go("design", { finding: true });
    return;
  } else if (/^(X1|V1|D1)\./.test(rule)) {
    screen = "export"; selector = "[data-cs-export-options]";
  } else {
    screen = "script"; selector = "h1";
  }
  ctx.go(screen, { finding: true });
  if (screen === "design") ctx.setTab("style");
  raf().then(function () {
    var view = ctx.root.querySelector('[data-cs-screen="' + screen + '"]');
    var node = view && (view.querySelector(selector) || view.querySelector("h1"));
    if (!node || view.hidden) return;
    ctx.root.querySelectorAll(".is-finding-target").forEach(function (n) { n.classList.remove("is-finding-target"); });
    node.classList.add("is-finding-target");
    if (node.tabIndex < 0) node.setAttribute("tabindex", "-1");
    node.focus({ preventScroll: true });
    node.scrollIntoView({ block: "center" });
  });
}

function CheckScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--check", dataset: { csScreen: "check" }, "aria-labelledby": "ui-h-check" });
  var banner = h("div", { class: "ui-checkbanner" });
  var cueCard = h("div", {});
  var filterHost = h("div", { class: "ui-chips ui-chips--pick", role: "group", "aria-label": t("check.filters") });
  var list = h("div", { class: "ui-findings" });
  var extras = h("div", {});
  var facts = CS.ui._.factsPanel ? guard("facts panel", function () { return CS.ui._.factsPanel(ctx); }, null) : null;
  var filter = "all";
  /* a figure no claim covers is answered in the facts panel, in the same list as the claims; the findings list keeps the rest */
  function listed(r) { return !facts || (r.rule || r.gate) !== "SRC1.missing" || !!r.overridden; }

  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-check" }, t("check.title")), h("p", { class: "ui-lede" }, t("check.lede"))));
  el.appendChild(banner);
  if (facts) el.appendChild(facts.el);
  el.appendChild(filterHost);
  el.appendChild(list);
  el.appendChild(cueCard);
  el.appendChild(extras);

  function canAutofix() { return ctx.results().some(function (r) { var c = ctx.ruleOf(r); return !r.overridden && c && c.autofix; }); }

  function paintBanner() {
    clear(banner);
    var sum = ctx.summary();
    var running = ctx.qa.running;
    var partial = ctx.qa.stale || !ctx.qa.all;
    var kind = running ? "info" : sum.counts.block ? "bad" : partial || sum.counts.fix ? "warn" : "ok";
    var title = ctx.qa.failed ? t("check.run.failed") : running ? t("check.running") : sum.counts.block ? t("export.blocked.hard", { n: sum.counts.block }) :
      partial ? t("check.partial") : sum.counts.fix + sum.counts.note ? t("check.status.notes", { n: sum.counts.fix + sum.counts.note }) : t("check.empty.title");
    var inFacts = ctx.results().filter(function (r) { return !r.overridden && !listed(r); }).length;
    var sub = !running && inFacts ? t("check.in-facts", { n: inFacts }) : running ? t("check.running.hint") : !partial && ctx.qa.at ? t("check.last", { time: new Date(ctx.qa.at).toLocaleTimeString(uiLang() === "en" ? "en-GB" : "ar-EG-u-nu-latn", { hour: "2-digit", minute: "2-digit" }) }) : "";
    banner.className = "ui-checkbanner ui-checkbanner--" + kind;
    banner.appendChild(h("div", { class: "ui-checkbanner-main" },
      running ? h("span", { class: "ui-spinner", "aria-hidden": "true" }) : icon(kind === "ok" ? "shield-check" : kind === "warn" ? "triangle-alert" : "circle-alert"),
      h("div", {}, h("strong", { class: "ui-checkbanner-title" }, title), sub ? h("p", { class: "ui-hint" }, sub) : null)));
    banner.appendChild(h("div", { class: "ui-checkbanner-actions" },
      h("button", { type: "button", class: "ui-btn ui-btn--secondary", disabled: running, onclick: function () { ctx.runQa(); } }, icon("refresh-cw"), t("check.run")),
      h("button", { type: "button", class: "ui-btn ui-btn--primary", dataset: { csAction: "auto-fix" }, disabled: running || !canAutofix(), onclick: function () { ctx.autoFix().then(function () { return ctx.runQa(); }); } }, icon("wand-sparkles"), t("check.autofix"))));
  }

  function paintCue() {
    clear(cueCard);
    var loc = ctx.spec.locale;
    cueCard.appendChild(h("details", { class: "ui-card ui-details ui-cuecard" },
      h("summary", {}, icon("info"), t(loc.swipeCue === "neutral" ? "check.cue.neutral" : "check.cue.why")),
      h("p", { class: "ui-hint", html: bidi(t("cue.reason." + loc.swipeCue)) }),
      h("p", { class: "ui-hint", html: bidi(t("cue.verify")) })));
  }

  function paintFilters() {
    clear(filterHost);
    var all = ctx.results().filter(function (r) { return !r.overridden; });   // the same count as the banner and the header: facts-panel items included
    ["all", "BLOCK", "FIX", "NOTE"].forEach(function (sev) {
      var n = sev === "all" ? all.length : all.filter(function (r) { return r.sev === sev; }).length;
      filterHost.appendChild(h("button", {
        type: "button", class: "ui-chip-btn ui-chip-btn--" + sev.toLowerCase(), "aria-pressed": String(filter === sev), dataset: { csCheckFilter: sev },
        onclick: function () { filter = sev; paintFilters(); paintList(); filterHost.querySelector('[aria-pressed="true"]').focus(); }
      }, t(sev === "all" ? "check.all" : "sev." + sev), h("span", { class: "ui-chip-count" }, uiNumber(n))));
    });
  }

  async function doOverride(r) {
    var reason = await askText({
      title: t("check.override.title"), text: findingText(r), placeholder: t("check.override.ph"), confirm: t("check.override.confirm")
    });
    if (reason === null) return;
    if (!reason) { toast(t("check.override.need-reason"), "warn"); return; }
    if (ctx.override(r, reason)) toast(t("check.override.done"), "ok");
  }

  function findingCard(r) {
    var c = ctx.ruleOf(r);
    var over = ctx.isOverridable(r);
    var description = msgOf(r.msg), fix = msgOf(r.fix);
    var acts = h("div", { class: "ui-finding-actions" });
    acts.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", onclick: function () { jumpFinding(ctx, r); } }, icon("arrow-left", "ui-i-dir"), t("check.jump")));
    if ((r.rule || r.gate) === "SRC1.missing" && !r.overridden) acts.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", dataset: { csAction: "attest-number" }, onclick: function () { ctx.attestNumber(r); } }, icon("badge-check"), t("check.attest")));
    if (/^D4/.test(r.rule || r.gate)) acts.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", onclick: function () { ctx.go("design"); ctx.setTab("style"); } }, icon("circle-help"), t("style.accent.why")));
    if (c && c.autofix) acts.appendChild(pill(t("check.autofixable"), "info", "wand-sparkles"));
    if (over && !r.overridden && r.sev !== "NOTE") acts.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", onclick: function () { doOverride(r); } }, icon("lock-open"), t("check.override")));
    acts.appendChild(h("details", { class: "ui-finding-details" },
      h("summary", {}, t("check.details")),
      h("div", { class: "ui-finding-report" },
        h("div", { class: "ui-row" }, ltr(r.rule || r.gate), r.el ? ltr(r.el) : null),
        description ? h("p", { html: bidi(description) }) : null,
        fix ? h("p", { html: bidi(fix) }) : null)));
    return h("article", { class: "ui-finding ui-finding--" + r.sev.toLowerCase(), dataset: { gate: r.gate, rule: r.rule || "", sid: r.slide || "" } },
      h("div", { class: "ui-finding-head" },
        pill(t("sev." + r.sev), r.sev === "BLOCK" ? "bad" : r.sev === "FIX" ? "warn" : "mute"),
        r.slide ? h("span", { class: "ui-finding-slide" }, t("slide.n", { n: ctx.index(r.slide) + 1 })) : null),
      h("p", { class: "ui-finding-msg", html: bidi(findingText(r)) }),
      r.overridden ? h("p", { class: "ui-hint" }, icon("lock-open"), t("check.overridden", { reason: r.overridden.reason })) : null,
      acts);
  }

  function paintList() {
    clear(list);
    var all = ctx.results().filter(listed);
    var active = all.filter(function (r) { return !r.overridden && (filter === "all" || filter === r.sev); });
    var over = filter === "all" ? all.filter(function (r) { return r.overridden; }) : [];
    if (!all.length && !ctx.qa.running) {
      if (!ctx.qa.stale && ctx.qa.all) list.appendChild(h("p", { class: "ui-empty ui-empty--ok" }, t("check.empty.text")));
      return;
    }
    active.forEach(function (r) { list.appendChild(findingCard(r)); });
    var hidden = ctx.results().filter(function (r) { return !r.overridden && !listed(r) && (filter === "all" || filter === r.sev); }).length;
    if (hidden) list.appendChild(h("p", { class: "ui-hint ui-findings-facts", dataset: { csFactsNote: "" } }, icon("info"), t("check.in-facts", { n: hidden })));
    if (!active.length && !ctx.qa.running) list.appendChild(h("p", { class: "ui-empty" }, t("check.filtered")));
    if (over.length) {
      list.appendChild(h("h2", { class: "ui-h2 ui-h2--sec" }, t("check.overrides")));
      over.forEach(function (r) { list.appendChild(findingCard(r)); });
    }
  }

  function paint() {
    paintBanner(); if (facts) facts.paint(); paintCue(); paintFilters(); paintList();
    clear(extras);
    runExtensions(extras, CS.ui._.checkExtras, ctx, ctx.slide());
  }

  ctx.bus.on("qa", function () { if (!el.hidden) paint(); });
  ctx.bus.on("spec", function (d) { if (!el.hidden && d.origin !== "qa") paint(); });

  return {
    el: el,
    show: function () {
      if (ctx.pendingCheckFilter) { filter = ctx.pendingCheckFilter; ctx.pendingCheckFilter = null; }
      paint();
      if ((ctx.qa.stale || !ctx.qa.all) && !ctx.qa.running) { ctx.runTextQa(); ctx.runQa(); }
    },
    hide: function () { }
  };
}
