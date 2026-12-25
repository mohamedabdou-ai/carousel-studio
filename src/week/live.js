/* week/live.js · the slides the page draws itself, with the engine the Studio draws them with: every slide of a post that has no pictures (the Claude app and
 * Cowork have no browser to make them in), and any slide a change was made on here. */

// The rules of the export that a post's words can break. Where a figure comes from is not among them: the page carries no sources, and readAnswer lets in only
// the figures of the post and of the note.
var WORD_GATES = ["C1", "C2", "C3", "C4", "C9", "O1", "N1", "B1", "SEN1"];

/** What stops the export of a post with these words: the findings of those rules, but for what the creator kept over them. The last check of a finished post
 *  stops at a word that is only suspected too. */
function refusals(spec, brand) {
  return CS.qa.runText({ spec: spec, brand: brand }, { gates: WORD_GATES }).filter(function (f) { return (f.sev === "BLOCK" || f.gate === "O1" && f.sev === "FIX") && !f.overridden; });
}
/** Why, in the words of the rule. A spelling rule names the word it wants only in its remedy. */
function reasonOf(f) { return /“[^”]/.test((f.fix || {}).en) ? { ar: f.msg.ar + " " + f.fix.ar, en: f.msg.en + " " + f.fix.en } : f.msg; }
/** A text with its spelling and its punctuation put right where a rule leaves no doubt, before anybody reads it on a slide. */
function spelledRight(text, spec, brand) {
  var loc = spec.locale || {}, how = { dialect: loc.dialect, digits: loc.digits, allow: ((brand || {}).voice || {}).allow };
  for (var was = null, pass = 0; text !== was && pass < 4; pass++) {
    var at = [], plain = "", next = Infinity;                                                     // the rules read it without its marks of emphasis
    was = text;
    for (var n = 0; n < text.length; n++) if (text.substr(n, 2) === "==") n++; else { at.push(n); plain += text[n]; }
    CS.qa.lintText(plain, how).filter(function (i) { return /^ORTHO-/.test(i.rule) && i.sev !== "NOTE" && i.end > i.start && (i.autofix || i.fix && i.confidence >= 0.8); }).reverse().forEach(function (i) {
      var from = at[i.start], to = at[i.end - 1] + 1;
      if (to > next || was.slice(from, to).indexOf("==") >= 0) return;
      text = text.slice(0, from) + i.fix + text.slice(to);
      next = from;
    });
  }
  return text;
}
/** What stops the export of a slide as it is drawn here: the rule and the part of each finding of its rendered rules. */
async function stopsOf(spec, brand, r) {
  var found = await CS.qa.runRendered({ spec: spec, brand: brand, tokens: r.tokens, deck: { slides: [r], tokens: r.tokens } });
  return found.filter(function (f) { return f.sev === "BLOCK" && !f.overridden; }).map(function (f) { return f.rule + " " + f.el; });
}
/** How many words the export lets a slide have, as its rules put it, for Claude to write within. Only the cover and slide 2 hold few. */
function limitsOf(spec, key) {
  var at = spec.slides.findIndex(function (s) { return s.id === key; }), own = (spec.ext || {}).source === "creator-script", out = [];
  var gate = at === 1 ? "C3" : at >= 0 && /^(?:cover|poster)$/.test(spec.slides[at].type) ? "C1" : "";
  CS.qa.rules().gates.forEach(function (g) {
    if (g.id === gate) g.checks.forEach(function (c) { if (c.sev === "BLOCK" && (c.params || {}).max && !(own && c.creatorScriptSev)) out.push(c.when.replace("params.max", c.params.max)); });
  });
  return out;
}

/** `live` is the page's cs-week-live block: {brands, pictures: {name: data URI}, posts: {slot: {brand, spec, old}}}, `old` being the post as the
 *  creator saw it before. */
function liveSlides(live) {
  var kept = {}, last = Promise.resolve(), count = 0;
  CS.core.registry.loadPage(document);
  Object.keys(live.posts).forEach(function (slot) {
    [live.posts[slot].spec, live.posts[slot].old].forEach(function (spec) {
      (spec && spec.assets || []).forEach(function (a) { a.ref = live.pictures[a.ref] || a.ref; });
    });
  });

  function resolver(spec, brand) {
    return function (id) {
      var logo = brand && brand.visual && brand.visual.logo, row = (spec.assets || []).filter(function (a) { return a.id === id; })[0];
      var url = id === "logo" ? logo && logo.dataUri : row && row.ref;
      return /^data:/.test(url || "") ? { url: url, mime: row && row.mime || /^data:([^;,]*)/.exec(url)[1], w: row && row.width, h: row && row.height } : null;
    };
  }
  /** A slide designed by hand brings css under its own number, and every post here has a slide 5, a changed one even two: each gets a name of its own. */
  function apart(el) {
    var scope = function (id) { return '[data-cs-slide="' + id + '"]'; }, id = el.getAttribute("data-cs-slide"), name = "wk" + ++count;
    el.setAttribute("data-cs-slide", name);
    el.querySelectorAll("style").forEach(function (s) { s.textContent = s.textContent.split(scope(id)).join(scope(name)); });
    return el;
  }
  /** One slide as its export will draw it, after the ones asked for before it: {el, seen}, where `look` reads it while it is laid out, and `seen.stops`
   *  is what the export has against it. */
  function draw(slot, spec, id, look) {
    var brand = live.brands[live.posts[slot].brand], now = last.then(function () {
      return CS.core.render.slide(spec, brand, spec.slides.findIndex(function (s) { return s.id === id; }), { mode: "export", assets: resolver(spec, brand) });
    }).then(async function (r) {
      try { var seen = look ? Object.assign(look(r), { stops: await stopsOf(spec, brand, r) }) : null; } finally { r.el.remove(); }
      return { el: apart(r.el), seen: seen };
    });
    last = now.catch(function (e) { reportError("slide " + slot + " " + id, e); });
    return now;
  }

  return {
    draw: draw,
    blocks: function (slot, spec) { return refusals(spec, live.brands[live.posts[slot].brand]); },
    limits: limitsOf,
    spelled: function (slot, text) { return spelledRight(text, live.posts[slot].spec, live.brands[live.posts[slot].brand]); },
    /** A slide as a picture on the page, drawn once under its `name`. `drawn` of the element settles when it is there. */
    frame: function (slot, spec, id, alt, name) {
      var size = spec.canvas || {}, box = makeFrame(size.w || 1080, size.h || 1440, "wk-pic is-loading"), frame = box.frame;
      if (alt) { frame.setAttribute("role", "img"); frame.setAttribute("aria-label", alt); } else frame.setAttribute("aria-hidden", "true");
      if (!kept[name]) kept[name] = draw(slot, spec, id);
      frame.drawn = kept[name].then(function (r) { box.inner.append(r.el.cloneNode(true)); frame.classList.remove("is-loading"); },
        function () { frame.classList.replace("is-loading", "is-failed"); });
      return frame;
    }
  };
}
