/* ui/screen-script.js · checkpoint 2: review and edit the whole script as wireframe cards, then approve it. */

function sevPill(sev, n) {
  return pill(String(n), sev === "BLOCK" ? "bad" : sev === "FIX" ? "warn" : "mute", sev === "BLOCK" ? "circle-alert" : sev === "FIX" ? "triangle-alert" : "info");
}

function typeLabel(type) { return t("type." + type); }

/** Place the same first beat that C1 and the hook engine measure in the headline, with the rest in the sub line. */
function placeCover(cover, heroMax, wc) {
  var s = String(cover || "").trim();
  // The quality chunk may not be loaded yet (a shell page, or a test double): the whole headline is then the first beat.
  var beats = CS.qa && typeof CS.qa.splitCover === "function" ? CS.qa.splitCover(s) : { hero: s, sub: "" };
  if (!heroMax || !beats.sub || wc(beats.hero) > heroMax) return { headline: s };
  return { headline: beats.hero, sub: beats.sub };
}

/** The creative team's log (spec.ext.teamLog: at most six lines, one per key, each a decision and its reason); read-only, null when the post has none. */
function teamLogCard(spec) {
  var log = ((spec.ext || {}).teamLog || []).filter(function (e) { return e && e.t && hasStr("team.log." + e.k); }).slice(0, 6);
  if (!log.length) return null;
  return h("details", { class: "ui-card ui-team", dataset: { csTeamLog: "" } },
    h("summary", { class: "ui-label" }, t("team.log.title"), icon("chevron-down")),
    h("ul", { class: "ui-team-list" }, log.map(function (e) { return h("li", {}, h("strong", {}, t("team.log." + e.k) + ": "), h("span", { html: bidi(e.t) })); })));
}

/** Open the "add a slide" menu; `at` is the insertion index. */
function openAddMenu(ctx, anchor, at) {
  if (ctx.slides().length >= 10) { toast(t("slide.limit", { max: 10 }), "warn"); return; }
  openMenu(anchor, addableTypes().map(function (type) {
    return { label: typeLabel(type), icon: "plus", onSelect: function () { var id = ctx.insertSlide(type, at); if (id) { ctx.select(id); toast(t("slide.added"), "ok"); } } };
  }));
}

async function confirmDelete(ctx, slide) {
  var ok = await dialog({
    title: t("slide.delete.title"), body: t("slide.delete.text", { n: slide.n }),
    actions: [{ label: t("common.cancel"), value: false, kind: "ghost" }, { label: t("common.delete"), value: true, kind: "danger" }]
  });
  if (ok && ctx.removeSlide(slide.id)) toast(t("slide.deleted"), "info", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
}

/** Menu shared by the Script cards and the Design "Slide" tab. */
function slideMenu(ctx, anchor, slide) {
  var i = ctx.index(slide.id), n = ctx.slides().length;
  openMenu(anchor, [
    { label: t("slide.move-up"), icon: "arrow-up", disabled: i <= 0, onSelect: function () { ctx.moveSlide(slide.id, -1); } },
    { label: t("slide.move-down"), icon: "arrow-down", disabled: i >= n - 1, onSelect: function () { ctx.moveSlide(slide.id, 1); } },
    { divider: true },
    { label: t("slide.duplicate"), icon: "copy-plus", onSelect: function () { var id = ctx.duplicateSlide(slide.id); if (id) ctx.select(id); } },
    { label: t("slide.split"), icon: "scissors", onSelect: function () { if (ctx.slides().length >= 10) { ctx.splitSlide(slide.id); return; } if (ctx.splitSlide(slide.id)) toast(t("slide.split.done"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } }); else toast(t("slide.split.none"), "info"); } },
    { label: t("slide.add-after"), icon: "plus", onSelect: function () { openAddMenu(ctx, anchor, i + 1); } },
    { divider: true },
    { label: t("common.delete"), icon: "trash-2", danger: true, disabled: n <= 1, onSelect: function () { confirmDelete(ctx, slide); } }
  ]);
}

function findingLine(ctx, r) {
  return h("li", { class: "ui-find ui-find--" + r.sev.toLowerCase() },
    h("span", { class: "ui-find-dot", "aria-hidden": "true" }),
    h("span", { class: "ui-find-msg", html: bidi(ctx.findingText(r)) }));
}

function ScriptScreen(ctx) {
  var el = h("section", { class: "ui-screen ui-screen--script", dataset: { csScreen: "script" }, "aria-labelledby": "ui-h-script" });
  var summary = h("div", { class: "ui-summary" });
  var list = h("div", { class: "ui-script-list" });
  var status = h("div", { class: "ui-chips ui-script-status" });
  var cards = {};
  var built = false;
  var stale = true;
  var draftVersion = 0, draftTimer, draftFrame = null;

  el.appendChild(h("header", { class: "ui-screen-head" },
    h("h1", { class: "ui-h1", id: "ui-h-script" }, t("script.title")),
    h("p", { class: "ui-lede" }, t("script.lede"))));
  el.appendChild(summary);
  el.appendChild(status);
  el.appendChild(list);

  /* ---- summary: topic, chips, hook ------------------------------------------------------------------------- */
  function buildSummary() {
    clear(summary);
    var s = ctx.spec;
    var chips = h("div", { class: "ui-chips" });
    function chip(label, value) { if (value) chips.appendChild(h("span", { class: "ui-chip" }, h("span", { class: "ui-chip-k" }, label), h("span", { class: "ui-chip-v", html: bidi(value) }))); }
    chip(t("meta.intent"), s.intent ? t("intent." + s.intent) : "");
    chip(t("meta.architecture"), s.architecture ? t("arch." + s.architecture) : "");
    chip(t("meta.dialect"), dialectLabel(s.locale.dialect));
    chip(t("meta.digits"), t("digits." + s.locale.digits));
    var count = ctx.slides().length;
    var warn = ctx.plugin ? (count < ctx.plugin.slides.warnBelow ? "warn" : count > ctx.plugin.slides.recommendedMax ? "mute" : "ok") : "mute";
    chips.appendChild(pill(t("script.count", { n: count }), warn, count < (ctx.plugin ? ctx.plugin.slides.warnBelow : 4) ? "triangle-alert" : "layers"));

    summary.appendChild(h("div", { class: "ui-card ui-card--hero" },
      h("div", { class: "ui-eyebrow" }, t("script.topic")),
      h("p", { class: "ui-topic", html: bidi((s.brief && s.brief.topic) || "") }),
      chips,
      s.hook ? hookBlock() : null));
    appendTo(summary, teamLogCard(s));
  }

  function hookBlock() {
    var hook = ctx.spec.hook;
    var sc = hook.score;
    var box = h("div", { class: "ui-hook" },
      h("div", { class: "ui-eyebrow" }, t("script.hook")),
      h("div", { class: "ui-hook-main" },
        h("p", { class: "ui-hook-text", html: bidi(fieldEmphasis(String(hook.cover || hook.text || "")).plain.replace(/\n/g, " ")) }),
        h("div", { class: "ui-hook-meta" },
          pill(hook.family, "info"),
          sc ? h("span", { class: "ui-score", dir: "ltr", title: t("script.score.hint") }, "R " + (sc.R === undefined ? "–" : sc.R) + " · J " + (sc.J === undefined ? "–" : sc.J) + " · P " + (sc.P === undefined ? "–" : sc.P)) : null)));
    var alts = hook.alternates || [];
    if (alts.length) {
      var row = h("div", { class: "ui-hook-alts" }, h("span", { class: "ui-label" }, t("script.hook.alternates")));
      alts.forEach(function (a) {
        row.appendChild(h("button", {
          type: "button", class: "ui-hook-alt", onclick: function () { swapHook(a); }
        }, h("span", { class: "ui-hook-alt-text", html: bidi(fieldEmphasis(String(a.cover || a.text || "")).plain.replace(/\n/g, " ")) }), pill(a.family, "mute"), h("span", { class: "ui-hook-alt-use" }, t("script.hook.use"))));
      });
      box.appendChild(row);
    }
    return box;
  }

  function swapHook(alt) {
    ctx.commit(function (spec) {
      var cur = spec.hook;
      var oldRef = { id: cur.id, family: cur.family, cover: cur.cover };
      ["text", "score", "slide2"].forEach(function (k) { if (cur[k] !== undefined) oldRef[k] = cur[k]; });
      var next = Object.assign({}, alt, { alternates: [oldRef].concat((cur.alternates || []).filter(function (a) { return a.id !== alt.id; })).slice(0, 2) });
      var out = setPath(spec, ["hook"], next);
      var cover = out.slides[0];
      if (cover && (cover.type === "cover" || cover.type === "poster") && alt.cover) {
        var place = placeCover(alt.cover, ctx.plugin && ctx.plugin.cover && ctx.plugin.cover.heroMaxWords, ctx.words);
        out = setPath(out, ["slides", 0, "headline"], place.headline);
        if (place.sub) out = setPath(out, ["slides", 0, "sub"], place.sub);
      }
      return out;
    }, { path: "/hook", slides: [(ctx.slides()[0] || {}).id] });
    ctx.runTextQa();
    toast(t("script.hook.swapped"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  }

  /* ---- cards ------------------------------------------------------------------------------------------------ */
  function endDraft() {
    clearTimeout(draftTimer);
    draftVersion++;
    if (draftFrame) draftFrame.dataset.live = "1";
    draftFrame = null;
  }

  function previewInput(slide, thumb, input) {
    var field = input.dataset.field;
    if (!field) return;
    var index = input.dataset.index === undefined || input.dataset.index === "" ? undefined : Number(input.dataset.index);
    var value = cleanText(input.draftValue ? input.draftValue() : input.value);
    // Extension fields use nested paths. The built-in fields share the immutable public spec setter.
    var paths = { items: ["items", index, "title"], "items-text": ["items", index, "text"],
      demo: ["demo", "lines", index, "text"], "demo-caption": ["demo", "caption"] };
    var slideIndex = ctx.index(slide.id);
    if (slideIndex < 0) return;
    if (field === "number") {
      value = value.replace(/[٠-٩]/g, function (d) { return String(d.charCodeAt(0) - 0x660); });
      if (!/^\d+(?:\.\d+)?$/.test(value)) return;
    }
    endDraft();
    var version = draftVersion;
    draftFrame = thumb.frame;
    draftFrame.removeAttribute("data-live");
    draftTimer = setTimeout(async function () {
      try {
        var spec = paths[field] ? setPath(ctx.spec, ["slides", slideIndex].concat(paths[field]), value)
          : CS.core.spec.setField(ctx.spec, slide.id, field, value, index);
        var render = await ctx.renderFresh(slideIndex, "thumb", spec);
        if (version !== draftVersion || el.hidden || !thumb.frame.isConnected) { render.el.remove(); return; }
        clear(thumb.inner);
        thumb.inner.appendChild(render.el);
        thumb.frame.classList.remove("is-loading");
      } catch (e) { if (version === draftVersion) { endDraft(); reportError("script preview", e); } }
    }, 120);
  }

  function cardMeta(card, slide) {
    var host = card.querySelector(".ui-scard-meta");
    var findHost = card.querySelector(".ui-find-list");
    clear(host);
    var tot = slideTotals(ctx, slide);
    host.appendChild(h("span", { class: "ui-scard-words", title: t("script.words.hint") }, icon("type"), meter(tot.words, tot.limit, null)));
    var fs = ctx.findingsOf(slide.id);
    ["BLOCK", "FIX", "NOTE"].forEach(function (sev) {
      var n = fs.filter(function (f) { return f.sev === sev && !f.overridden; }).length;
      if (n) host.appendChild(sevPill(sev, n));
    });
    clear(findHost);
    fs.filter(function (f) { return !f.overridden; }).slice(0, 6).forEach(function (f) { findHost.appendChild(findingLine(ctx, f)); });
    findHost.hidden = !findHost.children.length;
  }

  function buildCard(slide, i) {
    var card = h("article", { class: "ui-scard", dataset: { sid: slide.id, type: slide.type, csSlide: slide.id } });
    var menuBtn = h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("slide.menu"), onclick: function () { slideMenu(ctx, menuBtn, ctx.slide(slide.id) || slide); } }, icon("ellipsis"));
    card.appendChild(h("header", { class: "ui-scard-head" },
      h("span", { class: "ui-scard-n", "aria-label": t("slide.n", { n: i + 1 }) }, String(i + 1)),
      h("div", { class: "ui-scard-title" }, h("strong", {}, typeLabel(slide.type)), h("div", { class: "ui-scard-meta" })),
      h("div", { class: "ui-scard-actions" },
        h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm", onclick: function () { ctx.select(slide.id); ctx.go("design"); } }, icon("palette"), t("script.open-design")),
        menuBtn)));
    var body = h("div", { class: "ui-scard-body" }, slideEditors(ctx, slide));
    var thumb = ctx.slideFrame(slide.id, "ui-script-thumb");
    thumb.frame.setAttribute("role", "img");
    thumb.frame.setAttribute("aria-label", t("script.thumbnail", { n: i + 1 }));
    body.addEventListener("input", function (e) { if (!e.isComposing) previewInput(slide, thumb, e.target); });
    body.addEventListener("compositionend", function (e) { previewInput(slide, thumb, e.target); });
    body.addEventListener("focusout", function () {
      // If change committed, the render queue already owns the next thumbnail. A cancelled draft restores the cached slide.
      if (draftFrame !== thumb.frame) return;
      endDraft();
      var saved = ctx.thumbClone(slide.id);
      if (saved) { clear(thumb.inner); thumb.inner.appendChild(saved); }
    });
    card.appendChild(h("div", { class: "ui-scard-edit" }, thumb.frame, body));
    card.appendChild(h("ul", { class: "ui-find-list", hidden: true }));
    cardMeta(card, slide);
    cards[slide.id] = card;
    return card;
  }

  function buildList() {
    releaseFrames(list);
    clear(list);
    cards = {};
    ctx.slides().forEach(function (s, i) { list.appendChild(buildCard(s, i)); });
    var addBtn = h("button", { type: "button", class: "ui-btn ui-btn--dashed", onclick: function () { var n = ctx.slides().length; var last = ctx.slides()[n - 1]; var at = last && (last.type === "cta" || last.type === "offer") ? n - 1 : n; openAddMenu(ctx, addBtn, at); } }, icon("plus"), t("script.add"));
    list.appendChild(addBtn);
  }

  function buildStatus() {
    clear(status);
    var sum = ctx.summary();
    var approved = !!(ctx.spec.approvals && ctx.spec.approvals.script);
    appendTo(status, [
      approved ? pill(t("script.approved"), "ok", "circle-check") : null,
      sum.counts.block ? pill(t("script.blocks", { n: sum.counts.block }), "bad", "circle-alert") : sum.counts.fix ? pill(t("script.fixes", { n: sum.counts.fix }), "warn", "triangle-alert") : pill(t("script.clean"), "ok", "shield-check")]);
  }

  function rebuildAll() { endDraft(); buildSummary(); buildList(); buildStatus(); built = true; stale = false; }

  ctx.bus.on("spec", function (d) {
    if (!built || el.hidden) { stale = true; return; }
    if (d.layout || d.structure) endDraft();
    if (d.origin === "form" && d.slides !== "all" && !d.structure) {
      d.slides.forEach(function (id) { var c = cards[id], s = ctx.slide(id); if (c && s) cardMeta(c, s); });
      buildStatus();
      return;
    }
    if (Array.isArray(d.slides) && !d.slides.length && !d.structure) {
      buildSummary(); buildStatus();
      return;
    }
    rebuildAll();
  });
  ctx.bus.on("qa", function () {
    if (!built || el.hidden) { stale = true; return; }
    ctx.slides().forEach(function (s) { if (cards[s.id]) cardMeta(cards[s.id], s); });
    buildStatus();
  });

  return {
    el: el,
    show: function () {
      if (!built || stale) rebuildAll();
      if (ctx.qa.stale) ctx.runTextQa();
    },
    hide: endDraft
  };
}
