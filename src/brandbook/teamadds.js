/* brandbook/teamadds.js · what the team added to the creator's script, shown inside the script approval.
 *
 * When he presses approve and CS.core.approval.unpresented(spec) is not empty, he is shown the sentences the team added to his words, the
 * caveats that came with sources and the team's decisions on figures, each with its slide: a bottom sheet on a phone, a dialog on a desktop.
 * «شفتهم، اعتمد النص» resolves "go" (the approval then marks them presented in the same commit); «أراجع الأول» resolves "review". */

/** Where a sentence sits, in the creator's terms. */
function placeOfWhere(spec, where) {
  var place = factPlace(spec, where);
  return place || { slide: null, caption: false, n: 0 };
}

function placeLabel(place) {
  return place.caption ? t("facts.where.caption") : place.n ? t("slide.n", { n: place.n }) : "";
}

/** The three lists of the sheet, from what unpresented returned. Pure. */
function teamAddsModel(spec, pending) {
  var added = (pending.added || []).map(function (a) { return { text: a.text, place: placeOfWhere(spec, a.where) }; });
  var caveats = (pending.caveats || []).map(function (c) { return { id: c.id, text: factsPlain(c.text), note: String(c.caveat), place: placeOfWhere(spec, c.where) }; });
  var decided = (pending.decided || []).map(function (c) {
    var how = c.review === "dismissed" ? "set-aside" : c.status === "official" ? "official" : "other";
    return { id: c.id, text: factsPlain(c.text), how: how, reason: FACT_REASONS[c.reason] ? c.reason : "other", place: placeOfWhere(spec, c.where) };
  });
  return { added: added, caveats: caveats, decided: decided, count: added.length + caveats.length + decided.length };
}

function teamAddsBody(model) {
  function section(key, rows, build) {
    if (!rows.length) return null;
    return h("section", { class: "ui-adds-sec", dataset: { addsSection: key } },
      h("h3", { class: "ui-adds-h" }, t("team.adds." + key), h("span", { class: "ui-chip-count" }, String(rows.length))),
      h("ul", { class: "ui-adds-list" }, rows.map(build)));
  }
  function item(place, sentence, extra) {
    return h("li", { class: "ui-add", tabindex: "0" },
      h("p", { class: "ui-add-text", dir: "auto" }, "«" + sentence + "»"),
      extra || null,
      placeLabel(place) ? h("span", { class: "ui-add-where" }, placeLabel(place)) : null);
  }
  var body = h("div", { class: "ui-dialog-scroll ui-adds", tabindex: "0", dataset: { addsScroll: "" } }, h("p", { class: "ui-dialog-text" }, t("team.adds.lede")));
  [
    section("added", model.added, function (r) { return item(r.place, r.text); }),
    section("caveats", model.caveats, function (r) { return item(r.place, r.text, h("p", { class: "ui-fact-caveat" }, icon("info"), h("span", { dir: "auto" }, r.note))); }),
    section("decided", model.decided, function (r) {
      return item(r.place, r.text, h("p", { class: "ui-add-how" }, icon(r.how === "set-aside" ? "minus" : "shield-check"),
        t("team.decided." + r.how, { reason: t("facts.reason." + r.reason) })));
    })
  ].forEach(function (node) { if (node) body.appendChild(node); });
  return body;
}

/** True when a scroll box shows its end: scrolled down to it, or its whole content fits. */
function reachedEnd(box) { return box.scrollTop + box.clientHeight >= box.scrollHeight - 2; }

/** The sheet. It cannot be confirmed before its end is seen: the confirm button waits until the list has been scrolled to its end, or fits, or its
 *  last item has had focus (a keyboard or screen-reader user walks the items). Resolves "go", "review", or null when it was dismissed. */
function presentTeamAdds(ctx, pending) {
  var model = teamAddsModel(ctx.spec, pending), scroll = teamAddsBody(model), cueId = uid("adds-cue");
  var cue = h("p", { class: "ui-adds-cue", id: cueId, role: "status" }, icon("arrow-down"), t("team.adds.cue"));
  var wrap = h("div", { class: "ui-adds-wrap" }, scroll, cue);
  return dialog({
    title: t("team.adds.title", { n: model.count }), body: wrap, className: "ui-dialog--sheet",
    actions: [{ label: t("team.adds.review"), value: "review", kind: "ghost" }, { label: t("team.adds.go"), value: "go", kind: "primary" }],
    ready: function (dlg) {
      var go = dlg.buttons[1], items = scroll.querySelectorAll(".ui-add"), last = items[items.length - 1], seen = false;
      function open() { if (seen) return; seen = true; go.disabled = false; go.removeAttribute("aria-describedby"); cue.hidden = true; }
      function check() { if (!seen && reachedEnd(scroll)) open(); }
      go.disabled = true;
      go.setAttribute("aria-describedby", cueId);
      scroll.addEventListener("scroll", check, { passive: true });
      if (last) last.addEventListener("focus", open);
      setTimeout(check, 60);
      setTimeout(check, 400);
    }
  });
}

/** «أراجع الأول»: take him to the first thing he has not seen: a sentence on its slide, or a caveat or decision on the facts panel. */
function revealTeamAdds(ctx, pending) {
  var model = teamAddsModel(ctx.spec, pending);
  var first = model.added[0];
  if (first) {
    if (first.place.caption) { ctx.go("copy"); return; }
    if (first.place.slide && ctx.slide(first.place.slide)) {
      ctx.select(first.place.slide);
      ctx.go("script");
      raf().then(function () {
        var card = ctx.root.querySelector('[data-cs-screen="script"] [data-sid="' + first.place.slide + '"]');
        if (!card) return;
        card.scrollIntoView({ block: "center" });
        var field = card.querySelector("textarea, [contenteditable=true], input");
        if (field) field.focus({ preventScroll: true });
      });
      return;
    }
  }
  var claim = model.caveats[0] || model.decided[0];
  ctx.go("check");
  raf().then(function () {
    var row = claim && ctx.root.querySelector('[data-cs-screen="check"] [data-fact="' + claim.id + '"]');
    var group = row && row.closest("details");
    if (group) group.open = true;   // a settled or set-aside item lives in a closed group
    if (row) { row.scrollIntoView({ block: "center" }); row.focus({ preventScroll: true }); }
  });
}
