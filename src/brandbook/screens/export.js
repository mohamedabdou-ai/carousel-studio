/* ui/screen-export.js · «حزمة النشر» (the publishing kit), single files, save-to-photos on phones and the posting guide. */

var SINGLE_EXPORTS = [
  ["png", "image", "export.single.png"], ["png-one", "image", "export.single.png-one"], ["mp4", "film", "export.single.mp4"], ["mp4-4x5", "film", "export.single.mp4-4x5"],
  ["jpeg", "crop", "export.single.jpeg"], ["pdf", "file-text", "export.single.pdf"], ["source", "square-pen", "export.single.source"],
  ["text:caption", "message-square-text", "export.single.caption"], ["text:hashtags", "hash", "export.single.hashtags"],
  ["text:slideCaptions", "list-checks", "export.single.slideCaptions"], ["text:alt", "eye", "export.single.alt"], ["text:postingGuide", "book-open", "export.single.postingGuide"]
];

function isTouchDevice() {
  var viaUtil = guard("util.isTouch", function () { return CS.util.isTouch(); }, null);
  if (viaUtil !== null) return !!viaUtil;
  return !!(window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
}

/** The generated guide has numbered steps followed by a separate list of real file paths. */
function renderGuide(md, options) {
  var cards = h("div", { class: "ui-guide-cards" }), files = h("ul", { class: "ui-guide-files" });
  var cur = null, number = 0, title = "";
  md.split(/\r?\n/).forEach(function (line) {
    var m;
    if ((m = /^#\s+(.+)$/.exec(line))) { title = m[1]; return; }
    if ((m = /^##\s+(\d+)\.\s+(.+)$/.exec(line))) {
      number = Number(m[1]);
      cur = h("div", { class: "ui-gcard-body" }, h("h3", { class: "ui-h3" }, number === 2 ? t("export.guide.ratio") : m[2]));
      cards.appendChild(h("article", { class: "ui-gcard" + (number === 5 ? " ui-gcard--ai" : "") },
        h("span", { class: "ui-gcard-n", dir: "ltr" }, number === 5 ? icon("sparkles") : m[1]), cur));
    } else if (/^##\s/.test(line)) {
      cur = null;
    } else if ((m = /^- \x60([^\x60]+)\x60\s+—\s+(.+)$/.exec(line))) {
      files.appendChild(h("li", {}, h("bdi", { dir: "ltr" }, m[1]), " — ", m[2]));
    } else if (cur && line.trim()) {
      var text = line.trim();
      if (number === 1 && (options.single || !options.video)) text = t(options.single ? "export.guide.single" : "export.guide.stills");
      if (number === 2) text = t("export.guide.original") + (options.crop ? " " + t("export.guide.scheduler") : "");
      cur.appendChild(h("p", { class: "ui-gcard-text", html: bidi(text) }));
    }
  });
  return { title: title, cards: cards, files: files.children.length ? files : null };
}

function ExportScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--export", dataset: { csScreen: "export" }, "aria-labelledby": "ui-h-export" });
  var readyHost = h("div"), kitHost = h("div"), progressHost = h("div"), resultHost = h("div");
  var singlesHost = h("div"), guideHost = h("div");
  var progress = null;
  el.appendChild(h("header", { class: "ui-screen-head" }, h("h1", { class: "ui-h1", id: "ui-h-export" }, t("export.title")), h("p", { class: "ui-lede" }, t("export.lede"))));
  [readyHost, kitHost, progressHost, resultHost, singlesHost, guideHost].forEach(function (node) { el.appendChild(node); });

  function button(label, action, hook) {
    return h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", dataset: { csAction: hook }, onclick: action }, label);
  }
  function openChecks() { ctx.pendingCheckFilter = "BLOCK"; ctx.go("check", { findings: true }); }
  function step(ok, title, detail, action) {
    return h("li", { class: "ui-step" + (ok ? " is-ok" : "") },
      h("span", { class: "ui-step-mark", "aria-hidden": "true" }, ok ? icon("check") : null),
      h("div", { class: "ui-step-body" }, h("strong", {}, title), h("small", {}, detail), action || null));
  }
  function paintReady(state) {
    clear(readyHost);
    var blocks = state.blockers, counts = ctx.summary().counts, notes = counts.fix + counts.note;
    var checked = !state.pending && !blocks.length;
    var qaLabel = blocks.length ? t("export.step.qa.todo", { n: blocks.length }) : ctx.qa.failed ? t("check.run.failed") :
      state.pending ? t("export.reason.checking") : notes ? t("check.status.notes", { n: notes }) : t("check.empty.title");
    var row = h("ol", { class: "ui-steps-list" },
      step(state.script, t("export.step.script"), state.script ? t("export.step.done") : t("export.step.script.todo"),
        state.script ? null : button(t("nav.script"), function () { ctx.go("script"); })),
      step(state.design, t("export.step.design"), state.design ? t("export.step.done") : t("export.step.design.todo"),
        state.design ? null : button(t("nav.design"), function () { ctx.go("design"); })),
      step(checked, t("export.step.qa"), qaLabel, blocks.length ? button(t("export.review-blockers"), openChecks) :
        ctx.qa.failed ? button(t("check.run"), function () { ctx.runQa(); }) : null));
    var card = h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("export.ready")), row);
    if (blocks.length) {
      card.appendChild(h("ul", { class: "ui-blocker-list" }, blocks.map(function (r) {
        var label = (r.slide ? t("slide.n", { n: ctx.index(r.slide) + 1 }) + " · " : "") + ctx.findingText(r);
        return h("li", {}, button(label, function () { ctx.jumpFinding(r); }));
      })));
      if (!state.pending && blocks.every(function (r) { return ctx.isOverridable(r); })) card.appendChild(button(t("export.review-overrides"), reviewOverrides, "review-overrides"));
    }
    readyHost.appendChild(card);
  }

  async function reviewOverrides() {
    var blocks = ctx.blockers();
    if (!blocks.length || !blocks.every(function (r) { return ctx.isOverridable(r); })) return;
    var generation = ctx.qa.generation;
    var reason = await askText({ title: t("check.override.title"), text: t("export.override.hint"), placeholder: t("check.override.ph"), confirm: t("check.override.confirm") });
    if (reason === null || ctx.qa.generation !== generation) return;
    if (!reason.trim()) { toast(t("check.override.need-reason"), "warn"); return; }
    blocks.forEach(function (r) { if (ctx.blockers().includes(r)) ctx.override(r, reason.trim()); });
    await ctx.runQa();
  }

  function paintKit(state) {
    clear(kitHost);
    var opts = ctx.exp.options, running = ctx.exp.running;
    function option(key, label, hint, disabled) {
      var sw = switchBox(t(label), opts[key], function (on) { ctx.setExportOption(key, on); }, hint ? t(hint) : "");
      sw.querySelector("input").disabled = !!disabled || running;
      return sw;
    }
    var files = [["export.kit.f.slides", true], ["export.kit.f.video", opts.video], ["export.kit.f.crop", opts.variants4x5], ["export.kit.f.pdf", opts.pdf], ["export.kit.f.text", true], ["export.kit.f.guide", true]];
    if (opts.source) files.push(["export.kit.f.source", true]);
    kitHost.appendChild(h("div", { class: "ui-card ui-card--kit" },
      h("h2", { class: "ui-h2" }, t("export.kit.title")),
      h("ul", { class: "ui-kit-files" }, files.map(function (f) { return h("li", { class: f[1] ? "" : "is-off" }, icon(f[1] ? "check" : "x"), t(f[0])); })),
      h("div", { class: "ui-toggles", tabindex: "-1", dataset: { csExportOptions: "" } },
        option("video", "export.opt.video", state.video ? "export.reason." + state.video : "export.opt.video.hint", !opts.video && !!state.video),
        option("variants4x5", "export.opt.crop", "export.opt.crop.hint"),
        option("pdf", "export.opt.pdf"), option("source", "export.opt.source", "export.opt.source.hint")),
      ctx.spec.cover?.motion?.clip && !opts.video ? h("p", { class: "ui-hint" }, t("export.clip.poster")) : null,
      h("p", { class: "ui-hint" }, t("export.pack-check")),
      state.reason ? h("p", { class: "ui-note ui-note--warn", id: "ui-export-reason", dataset: { csExportReason: state.reason } }, icon("circle-alert"), t("export.reason." + state.reason)) : null,
      h("button", { type: "button", class: "ui-btn ui-btn--primary ui-btn--lg", disabled: running || !state.ok, "aria-busy": String(!!running), "aria-describedby": state.reason ? "ui-export-reason" : null, dataset: { csAction: "export-kit" }, onclick: function () { ctx.exportKit(); } }, running ? h("span", { class: "ui-spinner", "aria-hidden": "true" }) : icon("package-open"), t("export.kit.button")),
      h("p", { class: "ui-hint", dataset: { csDeliveryMode: state.delivery } }, t("export.delivery." + state.delivery))));
    if (isTouchDevice() && ctx.exp.capsValue?.webShareFiles) {
      kitHost.appendChild(h("div", { class: "ui-card ui-card--quiet" }, h("p", { class: "ui-hint" }, t("export.photos.text")),
        button(t("export.photos.button"), function () { if (!running) ctx.exportFiles("photos"); })));
    }
  }

  function paintProgress() {
    if (!ctx.exp.running) { clear(progressHost); progress = null; return; }
    if (!progress) {
      var title = h("strong", { role: "status" }), number = h("span", { class: "ui-time" });
      var fill = h("span"), track = h("div", { class: "ui-progress", role: "progressbar", "aria-label": t("export.working"), "aria-valuemin": "0", "aria-valuemax": "100" }, fill);
      progress = { title: title, number: number, track: track, fill: fill };
      progressHost.appendChild(h("div", { class: "ui-card ui-card--progress" }, h("div", { class: "ui-row ui-row--between" }, title, number), track,
        button(t("common.cancel"), function () { ctx.cancelExport(); })));
    }
    var pct = ctx.exp.total ? Math.max(0, Math.min(100, Math.round(100 * ctx.exp.done / ctx.exp.total))) : null;
    var label = ctx.exp.label || t("export.working");
    if (progress.title.textContent !== label) progress.title.textContent = label;
    var locale = uiLang() === "en" ? "en" : ctx.spec.locale?.digits === "arabic-indic" ? "ar-EG" : "ar-EG-u-nu-latn";
    progress.number.textContent = pct === null ? "" : new Intl.NumberFormat(locale).format(pct) + (uiLang() === "en" ? "%" : "٪");
    progress.track.classList.toggle("is-indeterminate", pct === null);
    if (pct === null) progress.track.removeAttribute("aria-valuenow"); else progress.track.setAttribute("aria-valuenow", pct);
    progress.fill.style.width = pct === null ? "" : pct + "%";
  }

  /** What the kit holds and whether it is fit to post: one line per thing, a failed one says what to do (the cover video also offers the still cover). */
  function madeCard(made) {
    var state = !made.ok ? "todo" : made.caution ? "caution" : "ok";   // caution: made and fit to download, but one line could not be checked
    var card = h("div", { class: "ui-card ui-made", role: "status", dataset: { csMade: state } },
      h("h2", { class: "ui-h2" }, t("export.made.title")),
      h("p", { class: "ui-made-verdict ui-made-verdict--" + (state === "ok" ? "ok" : "todo") }, icon(state === "ok" ? "circle-check" : "circle-alert"), h("strong", {}, t(state === "ok" ? "export.made.green" : state === "caution" ? "export.made.caution" : "export.made.red"))));
    card.appendChild(h("ul", { class: "ui-made-list" }, made.items.map(function (it) {
      var caution = it.ok && it.caution;                  // made, but not proven: the card's own warning state with an alert mark, not the green tick
      return h("li", { class: "ui-made-item" + (it.ok && !caution ? " is-ok" : " is-bad"), dataset: { made: it.id } },
        h("span", { class: "ui-made-mark", "aria-hidden": "true" }, icon(caution ? "circle-alert" : it.ok ? "check" : "x")),
        h("div", { class: "ui-made-body" }, h("span", { html: bidi(it.text) }), it.fix ? h("small", {}, it.fix) : null,
          it.action === "still" ? h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm", disabled: ctx.exp.running, dataset: { csAction: "export-still" }, onclick: function () { ctx.exportKit({ video: false }); } }, icon("image"), t("export.made.still")) : null));
    })));
    return card;
  }

  function paintResult() {
    clear(resultHost);
    var last = ctx.exp.last;
    if (!last) return;
    if (ctx.exp.made && (last.saved.length || last.reason === "pack" || last.reason === "ready-to-share")) resultHost.appendChild(madeCard(ctx.exp.made));
    var card = h("div", { class: "ui-card", role: "status", dataset: { csExportResult: last.reason || last.mode || "done" } }, h("h2", { class: "ui-h2" }, t("export.result")));
    if (last.reason) {
      var key = last.reason.indexOf("E_") === 0 ? "export.err." + last.reason : "export.result." + last.reason;
      card.appendChild(h("p", {}, t(key)));
      var ask = last.reason === "error" || last.reason.indexOf("E_") === 0 ? problemLink("ui-link", "export", last.code) : null;
      if (ask) card.appendChild(ask);
      if (last.reason === "ready-to-share") card.appendChild(button(t("export.share-files"), ctx.sharePrepared));
      if (last.reason === "pack") {
        if (ctx.qa.fileFindings?.some(function (r) { return r.sev === "BLOCK" && !r.overridden; })) {
          card.appendChild(button(t("export.review-blockers"), openChecks));
          card.appendChild(button(t("export.retry-files"), ctx.retryFileChecks));
        } else {
          card.appendChild(h("ul", { class: "ui-blocker-list" }, last.blockers.map(function (r) {
            return h("li", {}, button(ctx.findingText(r), function () { ctx.jumpFinding(r); }));
          })));
        }
      }
      if (last.reason === "qa-failed") card.appendChild(button(t("check.run"), function () { ctx.go("check"); }));
      if (last.reason !== "ready-to-share") card.appendChild(button(t("common.close"), function () { ctx.exp.last = null; paintResult(); }));
    }
    var ul = h("ul", { class: "ui-result" });
    function fileLine(name, status, cls) { ul.appendChild(h("li", { class: cls }, h("bdi", { dir: "ltr" }, name), h("small", {}, status))); }
    last.saved.forEach(function (n) { fileLine(n, t(last.mode === "anchor" ? "export.result.requested" : "export.step.done"), "is-ok"); });
    last.declined.forEach(function (n) { fileLine(n, t("export.result.declined"), "is-mute"); });
    last.failed.forEach(function (f) { fileLine(f.name, t("export.result.save-failed"), "is-bad"); });
    last.skipped.forEach(function (s) {
      var why = /writer could not be loaded/i.test(s.reason) ? "export.err.E_DEP_LOAD" : /H\.264 encoder/i.test(s.reason) ? "export.err.E_ENCODER_UNSUPPORTED" :
        /external motion/i.test(s.reason) ? "export.reason.external" : /mp4$/i.test(s.path) ? "export.result.video-failed" : "export.result.skipped";
      fileLine(s.path, t(why), "is-warn");
    });
    if (ul.children.length) card.appendChild(ul);
    if (last.saved.length) card.appendChild(h("p", { class: "ui-hint" }, t("export.result.next")));
    resultHost.appendChild(card);
  }

  function paintSingles(state) {
    clear(singlesHost);
    var grid = h("div", { class: "ui-singles" });
    SINGLE_EXPORTS.forEach(function (s) {
      var reason = state.delivery === "none" ? "delivery" : /^mp4/.test(s[0]) ? state.video : "";
      grid.appendChild(h("button", {
        type: "button", class: "ui-single", disabled: ctx.exp.running || !!reason, title: reason ? t("export.reason." + reason) : "", dataset: { kind: s[0] },
        onclick: function () { ctx.exportFiles(s[0]); }
      }, icon(s[1]), h("span", {}, t(s[2]))));
    });
    singlesHost.appendChild(h("div", { class: "ui-card" }, h("h2", { class: "ui-h2" }, t("export.singles")), h("p", { class: "ui-hint" }, t("export.singles.hint")), grid));
  }

  function paintGuide(state) {
    clear(guideHost);
    var md = ctx.postingGuideText();
    if (!md) return;
    var opts = ctx.exp.options;
    var g = renderGuide(md, { video: opts.video, crop: opts.variants4x5, single: ctx.spec.format === "single" });
    guideHost.appendChild(h("div", { class: "ui-card" },
      h("div", { class: "ui-guide-heading" }, h("h2", { class: "ui-h2" }, g.title || t("export.guide")),
        h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", disabled: ctx.exp.running || state.delivery === "none", onclick: function () { ctx.exportFiles("text:postingGuide"); } }, icon("download"), t("export.guide.save"))),
      g.cards, g.files ? h("details", { class: "ui-details" }, h("summary", {}, t("export.guide.files")), g.files) : null));
  }

  function paint() {
    var state = ctx.exportReadiness();
    paintReady(state); paintKit(state); paintProgress(); paintResult(); paintSingles(state); paintGuide(state);
  }
  ctx.bus.on("export", function (d) { if (!el.hidden) { if (d && d.progress) paintProgress(); else paint(); } });
  function refreshCheck() { if (ctx.qa.stale && !ctx.qa.running && !ctx.qa.failed) ctx.runQa(); }
  ctx.bus.on("qa", function (d) { if (!el.hidden) { paint(); if (d && d.kind === "done") refreshCheck(); } });
  ctx.bus.on("caps", function () { if (!el.hidden) paint(); });
  ctx.bus.on("spec", function () { if (!el.hidden) { paint(); refreshCheck(); } });
  return {
    el: el,
    show: function () { paint(); ctx.exportCaps(); if (ctx.qa.stale || !ctx.qa.all) ctx.runQa(); },
    hide: function () {}
  };
}
