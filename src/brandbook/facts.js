/* brandbook/facts.js · «فحص الحقايق»: every sentence of the post that could be wrong, where it is, and where it stands, in the creator's words.
 *
 * The model (factsModel) is a pure read of spec.claims and the findings of the figure gate; the panel on the Check screen draws it.
 * The creator's tap is the creator's own decision and is written by CS.core.approval.attest, the twin of `spec_edit.py claim attest --creator`;
 * nothing here writes a decision of the team. No id, kind, status or reason code is ever drawn: each has a sentence in the string files. */

var FACT_REASONS = { name: 1, count: 1, step: 1, "date-line": 1 };
var FACT_STATE_ICON = { official: "shield-check", other: "link", own: "badge-check", open: "circle" };

/** The words of a field as a reader sees them: highlight markers gone, whitespace collapsed. */
function factsPlain(text) {
  return String(text == null ? "" : text).replace(/==/g, "").split(/\s+/).filter(Boolean).join(" ");
}

/** The plain words of every place a claim can sit: {slideId: text, caption: text}. */
function factsTexts(spec) {
  var out = { caption: "" };
  function join(parts) { return parts.filter(function (x) { return typeof x === "string" && x; }).map(factsPlain).join(" \n "); }
  (spec.slides || []).forEach(function (s) {
    if (!s || typeof s !== "object") return;
    var parts = [s.kicker, s.headline, s.title, s.sub, s.body, s.attribution, s.cta && s.cta.text].concat(s.bullets || [], (s.sides || []).map(function (x) { return x && x.text; }),
      (s.items || []).reduce(function (a, i) { return a.concat([i && i.title, i && i.text]); }, []), ((s.demo && s.demo.lines) || []).map(function (l) { return l && l.text; }));
    if (s.number && s.number.value != null && s.number.value !== "") parts.push(s.number.value + (s.number.unit ? " " + s.number.unit : ""));
    out[s.id] = join(parts);
  });
  var pack = spec.captionPack;
  if (pack && typeof pack === "object") out.caption = join([pack.firstLine, pack.keywordLine, pack.body, pack.cta]);
  return out;
}

/** The place of a claim: {slide: id | null, caption: bool, n: slide number | 0}, or null when the place no longer exists. */
function factPlace(spec, where) {
  var m = /^(s\d+)\./.exec(String(where || ""));
  if (m) {
    var at = (spec.slides || []).findIndex(function (s) { return s && s.id === m[1]; });
    return at < 0 ? null : { slide: m[1], caption: false, n: at + 1 };
  }
  return /^caption\./.test(String(where || "")) ? { slide: null, caption: true, n: 0 } : null;
}

function factSafeUrl(url) { return /^https?:\/\/[^\s]+$/i.test(String(url || "")) ? String(url) : ""; }

/**
 * What the panel shows. figures: the open findings of the figure gate, [{slide, text, finding}] (figures no claim covers).
 * rows: every claim whose words are still on the post, in reading order; state is official | other | own | open.
 * quiet: the claims the team set aside as not claims. A decision made for an older post (reason "legacy") was never a decision and is not listed.
 */
function factsModel(spec, figures) {
  var texts = factsTexts(spec), rows = [], quiet = [];
  (spec.claims || []).forEach(function (c, index) {
    if (!c || typeof c !== "object" || !c.id) return;
    var place = factPlace(spec, c.where);
    var plain = factsPlain(c.text);
    if (!place || !plain || (place.caption ? texts.caption : texts[place.slide] || "").indexOf(plain) < 0) return;
    if (c.review === "dismissed") {
      if (c.decidedBy === "team" && c.reason !== "legacy") quiet.push({ id: c.id, text: plain, place: place, reason: FACT_REASONS[c.reason] ? c.reason : "other", order: index });
      return;
    }
    var src = c.source && typeof c.source === "object" ? c.source : {};
    var state = c.status === "official" ? "official" : c.status === "third-party" ? "other" : c.status === "creator-word" ? "own" : "open";
    rows.push({ id: c.id, key: c.id, text: plain, place: place, state: state, title: src.title ? String(src.title) : "", date: src.pageDate ? String(src.pageDate) : "",
      url: factSafeUrl(src.url), caveat: c.caveat ? String(c.caveat) : "", order: index });
  });
  var byPlace = function (a, b) { return (a.place.caption ? 1e4 : a.place.n) - (b.place.caption ? 1e4 : b.place.n) || a.order - b.order; };
  rows.sort(byPlace);
  quiet.sort(byPlace);
  var open = (figures || []).map(function (f, i) {
    var at = (spec.slides || []).findIndex(function (s) { return s && s.id === f.slide; });
    return { key: "figure:" + (f.slide || "") + ":" + i, figure: true, finding: f.finding, text: factsPlain(f.text), place: { slide: f.slide || null, caption: false, n: at + 1 }, state: "open", title: "", date: "", url: "", caveat: "" };
  });
  var all = rows.concat(open);
  return { rows: rows, figures: open, quiet: quiet, open: all.filter(function (r) { return r.state === "open"; }).length, done: all.filter(function (r) { return r.state !== "open"; }).length };
}

/** The sentence a figure finding quotes, the way «الرقم ده من عندي» records it. */
function figureText(ctx, finding) {
  var quoted = /«([^»]+)»|“([^”]+)”/.exec(msgOf(finding.msg) || "");
  return quoted ? quoted[1] || quoted[2] : ctx.findingText ? ctx.findingText(finding) : "";
}

function openFactTarget(ctx, place) {
  if (place.caption) { ctx.go("copy"); return; }
  if (place.slide && ctx.slide(place.slide)) { ctx.select(place.slide); ctx.go("design"); }
}

/** One creator's tap on «ده كلامي»: his own decision, written once for the Studio and the command line. Only a claim that is still open can be answered. */
function attestAsCreator(ctx, id) {
  var row = (ctx.spec.claims || []).filter(function (c) { return c && c.id === id; })[0];
  if (!row || row.status !== "not-checked" || row.review === "dismissed") return false;
  var words = "[Studio] " + t("facts.act.mine");
  var done = ctx.commit(function (spec) { return CS.core.approval.attest(spec, id, words, isoNow()); }, { layout: false, slides: [], path: "/claims" });
  if (!done) return false;
  ctx.runTextQa();
  U.toast(t("facts.done"), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); ctx.runTextQa(); } } });
  return true;
}

function factShort(text) {
  var words = String(text).split(" "), out = "";
  for (var i = 0; i < words.length && out.length + words[i].length < 54; i++) out += (out ? " " : "") + words[i];
  return out + (out.length < text.length ? "…" : "");
}

/** The panel: what needs him first, as cards with their actions; what is settled after it, one compact line each in a closed group.
 *  It draws itself again on paint(); it keeps what he opened and the control that had focus. */
function FactsPanel(ctx) {
  var headId = uid("facts");
  var el = h("section", { class: "ui-fchk", dataset: { csFacts: "" }, "aria-labelledby": headId });
  var quietOpen = false, settledOpen = false;

  function key(node, k, act) { node.dataset.factKey = k; if (act) node.dataset.factAct = act; return node; }

  function sourceLine(r) {
    var parts = [];
    if (r.title) parts.push(h("span", { class: "ui-fact-src-title", dir: "auto" }, r.title));
    if (r.date) parts.push(h("span", { class: "ui-fact-src-date", dir: "ltr" }, r.date));
    if (!parts.length && !r.url) return null;
    var line = h("p", { class: "ui-fact-src" }, parts.reduce(function (a, p, i) { return i ? a.concat([h("span", { class: "ui-fact-dot", "aria-hidden": "true" }, "·"), p]) : [p]; }, []));
    if (r.url) line.appendChild(key(h("a", { class: "ui-fact-link", href: r.url, target: "_blank", rel: "noopener noreferrer" }, icon("external-link"), t("facts.act.open-source")), r.key, "link"));
    return line;
  }

  function placeButton(r) {
    var label = r.place.caption ? t("facts.where.caption") : t("slide.n", { n: r.place.n });
    var b = key(h("button", { type: "button", class: "ui-fact-where", "aria-label": label + " · " + t("facts.act.go") }, label, icon("arrow-right", "ui-i-dir")), r.key, "where");
    b.addEventListener("click", function () { openFactTarget(ctx, r.place); });
    return b;
  }

  function stateLine(r) { return h("span", { class: "ui-fact-state" }, icon(FACT_STATE_ICON[r.state]), t("facts.state." + r.state)); }
  function caveatLine(r) {
    return r.caveat ? h("p", { class: "ui-fact-caveat" }, icon("info"), h("span", {}, h("strong", {}, t("facts.caveat") + ": "), h("span", { dir: "auto" }, r.caveat))) : null;
  }
  function rowNode(r, cls, kids) {
    return key(h("li", { class: "ui-fact " + cls, tabindex: "-1", dataset: { fact: r.id || "", factState: r.state } }, kids), r.key);
  }

  /** An open item: the whole sentence, where it is, and what he can do about it. */
  function openCard(r) {
    var mine = key(h("button", { type: "button", class: "ui-btn ui-btn--secondary ui-btn--sm", dataset: { csAction: r.figure ? "attest-number" : "attest-claim" } }, icon("badge-check"), t(r.figure ? "check.attest" : "facts.act.mine")), r.key, "mine");
    mine.addEventListener("click", function () { if (r.figure) ctx.attestNumber(r.finding); else attestAsCreator(ctx, r.id); });
    var edit = key(h("button", { type: "button", class: "ui-btn ui-btn--ghost ui-btn--sm" }, icon("pencil"), t("facts.act.edit")), r.key, "edit");
    edit.addEventListener("click", function () { openFactTarget(ctx, r.place); });
    return rowNode(r, "ui-fact--open",
      [h("p", { class: "ui-fact-text", dir: "auto" }, "«" + r.text + "»"),
        h("div", { class: "ui-fact-meta" }, stateLine(r), placeButton(r)),
        r.figure ? h("p", { class: "ui-hint ui-fact-hint" }, t("facts.figure.hint")) : null,
        caveatLine(r), h("div", { class: "ui-fact-actions" }, mine, edit)]);
  }

  /** A settled item: one compact line, its source and caveat kept under it. */
  function settledLine(r) {
    return rowNode(r, "ui-fact--settled ui-fact--" + r.state,
      [h("div", { class: "ui-fact-line" }, h("span", { class: "ui-fact-line-text", dir: "auto" }, "«" + factShort(r.text) + "»"), stateLine(r), placeButton(r)), sourceLine(r), caveatLine(r)]);
  }

  function group(cls, summaryText, n, rows, build, isOpen, onToggle, attr) {
    if (!rows.length) return null;
    var box = h("details", { class: cls, dataset: attr }, h("summary", {}, icon("chevron-down"), h("span", {}, summaryText), h("span", { class: "ui-chip-count" }, U.uiNumber(n))), h("ul", { class: "ui-fact-quiet-list" }, rows.map(build)));
    box.open = isOpen;
    box.addEventListener("toggle", function () { onToggle(box.open); });
    return box;
  }

  function quietBlock(list) {
    return group("ui-fact-quiet", t("facts.quiet"), list.length, list, function (q) {
      return h("li", { class: "ui-fact-q", tabindex: "-1", dataset: { fact: q.id } },
        h("span", { class: "ui-fact-q-text", dir: "auto" }, "«" + q.text + "»"),
        h("span", { class: "ui-hint" }, t("facts.reason." + q.reason) + " · " + (q.place.caption ? t("facts.where.caption") : t("slide.n", { n: q.place.n }))));
    }, quietOpen, function (o) { quietOpen = o; }, { factQuiet: "" });
  }

  function paint() {
    var active = document.activeElement && el.contains(document.activeElement) ? document.activeElement : null;
    var focus = active && active.dataset.factKey ? [active.dataset.factKey, active.dataset.factAct || ""] : null;
    var figures = ctx.results().filter(function (r) { return (r.rule || r.gate) === "SRC1.missing" && !r.overridden; })
      .map(function (r) { return { slide: r.slide || null, text: figureText(ctx, r), finding: r }; });
    var model = factsModel(ctx.spec, figures);
    var all = model.rows.concat(model.figures), open = all.filter(function (r) { return r.state === "open"; }), settled = all.filter(function (r) { return r.state !== "open"; });
    clear(el);
    el.appendChild(h("header", { class: "ui-fchk-head" }, h("h2", { class: "ui-h2", id: headId }, t("facts.title")), h("p", { class: "ui-hint" }, t("facts.lede"))));
    if (!all.length && !model.quiet.length) { el.appendChild(h("p", { class: "ui-fchk-empty" }, icon("shield-check"), t("facts.empty"))); return; }
    if (open.length) {
      el.appendChild(h("div", { class: "ui-fchk-count", role: "status" }, h("span", { class: "ui-pill ui-pill--warn" }, icon("circle"), h("span", {}, t("facts.count.open")), h("b", { class: "ui-fchk-n" }, String(open.length)))));
      el.appendChild(h("ul", { class: "ui-fact-list" }, open.map(openCard)));
    } else if (all.length) {
      el.appendChild(h("p", { class: "ui-fchk-clear", role: "status" }, icon("circle-check"), t("facts.all-clear")));
    }
    var done = group("ui-fact-settled", t("facts.count.done"), settled.length, settled, settledLine, settledOpen, function (o) { settledOpen = o; }, { factSettled: "" });
    if (done) el.appendChild(done);
    var quiet = quietBlock(model.quiet);
    if (quiet) el.appendChild(quiet);
    if (focus) {
      var again = el.querySelector('[data-fact-key="' + focus[0].replace(/"/g, "") + '"][data-fact-act="' + focus[1] + '"]') || el.querySelector('li[data-fact-key="' + focus[0].replace(/"/g, "") + '"]') || el.querySelector(".ui-fact-list .ui-btn");
      if (again) again.focus({ preventScroll: true });
    }
  }
  return { el: el, paint: paint };
}
