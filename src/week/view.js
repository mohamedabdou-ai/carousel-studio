/* week/view.js · what the creator sees: every cover with «تمام» and «عدّل», one post with its slides and notes, and, after a change, what is new. */

function mountWeek(app, data) {
  var week = data.week, brand = data.brand || {}, store = "cs-week:" + week.week;
  var kept = guard("kept answers", function () { return JSON.parse(local.get(store, "null")); }, null);
  var answers = startAnswers(week, kept), view = { name: "all" }, copied = false, gridTop = 0;
  /** A slide as it is now or, with `old`, as the creator saw it before: its picture, or drawn here when the post has none. */
  var slideOf = function (post, slide, alt, old) { return picture(old ? slide.was : slide.pic, alt); };
  if (data.live) slideOf = liveSlides(data.live, slideOf);
  var head = h("header", { class: "wk-head" }), main = h("main", { class: "wk-main" }), bar = h("footer", { class: "wk-bar" });

  function keep() { local.set(store, JSON.stringify(keptAnswers(week, answers))); copied = false; }
  function postOf(slot) { return week.posts.filter(function (p) { return p.slot === slot; })[0]; }
  function said(slot) { return answerOf(answers[slot]); }
  function text(tag, cls, words) { return h(tag, { class: cls, html: bidi(words) }); }
  function button(label, kind, fn, glyph) {
    return h("button", { type: "button", class: "ui-btn ui-btn--" + kind + " ui-btn--lg", onclick: fn }, glyph ? icon(glyph) : null, h("span", { html: bidi(label) }));
  }
  function picture(id, alt) { return h("img", { class: "wk-pic", src: data.pictures[id], alt: alt || "", draggable: "false" }); }
  function still() { return !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches); }
  /** The cover as it will be posted: it moves. Its picture stands in wherever it may not play. */
  function moving(slide) {
    var film = h("video", { class: "wk-pic", poster: data.pictures[slide.pic], src: data.pictures[slide.clip], loop: "", playsinline: "", "aria-label": slide.alt || "" });
    film.muted = true;
    film.autoplay = true;
    guard("cover", function () { var going = film.play(); if (going && going.catch) going.catch(function () {}); });
    return film;
  }

  /* ---- answers ---- */
  function approve(slot, on) {
    var a = answers[slot], notes = a.notes;
    a.ok = on;
    if (on && noteKeys(postOf(slot)).some(function (k) { return tidy(notes[k]); })) toast(t("week.unsent"), "info");
    keep();
  }
  function writeNote(slot, key, value) {
    var a = answers[slot];
    if (tidy(value)) { a.notes[key] = value; a.ok = false; } else delete a.notes[key];
    keep();
  }

  /* ---- moving between the pages: the address keeps the post, so the phone's back button returns to the covers ---- */
  function go(next, focus) {
    if (view.name === "all") gridTop = window.scrollY || 0;
    view = next;
    draw();
    try { if (location.hash.slice(1) !== (next.slot || "all") && (next.slot || location.hash)) location.hash = next.slot || "all"; } catch (e) { /* a frame without an address */ }
    window.scrollTo(0, next.name === "all" ? gridTop : 0);
    var to = focus && app.querySelector(focus) || app.querySelector("h1");
    if (to) to.focus({ preventScroll: !focus });
  }
  window.addEventListener("hashchange", function () {
    var slot = location.hash.slice(1);
    if (slot === (view.slot || "all") || !slot && view.name === "all") return;
    if (postOf(slot)) go({ name: "post", slot: slot, i: 0 }); else go({ name: "all" });
  });
  function openPost(slot, i, note) { go({ name: "post", slot: slot, i: i || 0 }, note ? ".wk-note textarea" : ""); }
  function onward() {
    var next = week.posts.filter(function (p) { return changesOf(p) && !said(p.slot); })[0];
    go(view.name === "change" && next ? { name: "change", slot: next.slot } : { name: "all" });
  }
  function postHead(post, side) {
    head.append(
      h("button", { type: "button", class: "wk-back", onclick: function () { go({ name: "all" }); } }, icon("arrow-left", "ui-i-dir"), h("span", null, t("week.back"))),
      h("div", { class: "wk-title" }, h("h1", { tabindex: "-1", html: bidi(t("week.post", { day: post.day })) }), text("p", "wk-side", side)),
      text("p", "wk-line", post.title));
  }

  /* ---- all the covers ---- */
  function choice(post, value, label, glyph, fn) {
    return h("button", { type: "button", class: "wk-choice", dataset: { v: value }, "aria-pressed": String(said(post.slot) === value), onclick: fn }, icon(glyph), h("span", null, label));
  }
  function card(post) {
    var slot = post.slot, box = h("li", { class: "wk-card", dataset: { slot: slot } });
    (function fill() {
      clear(box).append(
        h("button", { type: "button", class: "wk-cover", "aria-label": t("week.open", { day: post.day }) + ": " + post.title, onclick: function () { openPost(slot); } },
          slideOf(post, post.slides[0], "")),
        h("div", { class: "wk-foot" }, h("h2", { class: "wk-day" }, h("span", { html: bidi(post.day) }), changesOf(post) ? h("span", { class: "wk-tag" }, t("week.edited")) : null), post.when ? text("p", "wk-when", post.when) : null, h("div", { class: "wk-acts" },
          choice(post, "ok", t("week.ok"), "check", function () { approve(slot, said(slot) !== "ok"); again("ok"); }),
          choice(post, "edit", t("week.edit"), "pencil", function () { answers[slot].ok = false; keep(); openPost(slot, 0, true); }))));
      function again(v) { fill(); drawBar(); box.querySelector('[data-v="' + v + '"]').focus(); }
    })();
    return box;
  }
  function drawAll() {
    head.append(h("div", { class: "wk-brand" }, brand.logo ? h("img", { src: brand.logo, alt: "" }) : null, h("h1", { tabindex: "-1", html: bidi(brand.name || t("week.title")) })), text("p", "wk-side", week.dates), text("p", "wk-hint", t("week.hint")));
    main.append(h("ul", { class: "wk-grid", dataset: { n: week.posts.length } }, week.posts.map(card)));
  }

  /* ---- one post ---- */
  function noteBox(post, key, label) {
    var id = uid("note"), area = h("textarea", { class: "ui-input", id: id, rows: 2, maxlength: 600, placeholder: t("week.note.hint"), value: answers[post.slot].notes[key] || "" });
    area.addEventListener("input", function () { grow(area); writeNote(post.slot, key, area.value); drawNotes(post); drawBar(); });
    requestAnimationFrame(function () { grow(area); });
    return h("div", { class: "wk-note" }, h("label", { for: id, html: bidi(label) }), area);
  }
  function grow(area) { area.style.height = "auto"; area.style.height = area.scrollHeight + 2 + "px"; }
  function drawNotes(post) {
    var list = main.querySelector(".wk-notes"), notes = answers[post.slot].notes;
    if (!list) return;
    clear(list);
    noteKeys(post).forEach(function (key, i) {
      if (!tidy(notes[key])) return;
      var name = key === "caption" ? t("week.caption") : t("week.slide", { n: i + 1 });
      list.append(h("li", null,
        h("button", { type: "button", class: "wk-jump", onclick: function () { if (key === "caption") main.querySelector(".wk-words textarea").focus(); else show(i); } }, text("b", "", name), text("span", "", tidy(notes[key]))),
        h("button", { type: "button", class: "wk-drop", "aria-label": t("week.note.remove", { what: name }), onclick: function () { writeNote(post.slot, key, ""); go(view); } }, icon("x"))));
    });
  }
  function show(i, now) {
    var strip = main.querySelector(".wk-strip"), to = strip && strip.children[i];
    if (!to) return;
    var a = strip.getBoundingClientRect(), b = to.getBoundingClientRect(), calm = now || still();
    strip.scrollBy({ left: b.left + b.width / 2 - a.left - a.width / 2, behavior: calm ? "auto" : "smooth" });
  }
  function drawPost(post) {
    var total = post.slides.length, count = h("p", { class: "wk-count", "aria-live": "polite" }), box = h("div", { class: "wk-ask" });
    var strip = h("div", { class: "wk-strip", tabindex: "0", role: "group", "aria-label": post.title }, post.slides.map(function (s) { return h("figure", null, s.clip && !still() ? moving(s) : slideOf(post, s, s.alt)); }));
    function step(by) { return function () { show(clamp(view.i + by, 0, total - 1)); }; }
    var before = h("button", { type: "button", class: "wk-step", "aria-label": t("week.prev"), onclick: step(-1) }, icon("chevron-left", "ui-i-dir"));
    var after = h("button", { type: "button", class: "wk-step", "aria-label": t("week.next"), onclick: step(1) }, icon("chevron-right", "ui-i-dir"));
    function at(i) {
      view.i = i;
      count.innerHTML = bidi(t("week.slide-of", { n: i + 1, total: total }));
      before.disabled = i === 0; after.disabled = i === total - 1;
      clear(box).append(noteBox(post, post.slides[i].id, t("week.note.slide", { n: i + 1 })));
    }
    var waiting = false;
    strip.addEventListener("scroll", function () {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(function () {
        waiting = false;
        var a = strip.getBoundingClientRect(), mid = a.left + a.width / 2, best = 0, far = Infinity;
        Array.prototype.forEach.call(strip.children, function (f, i) { var b = f.getBoundingClientRect(), d = Math.abs(b.left + b.width / 2 - mid); if (d < far) { far = d; best = i; } });
        if (best !== view.i) at(best);
      });
    }, { passive: true });
    strip.addEventListener("keydown", function (e) {
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      step((e.key === "ArrowLeft") === (uiDir() === "rtl") ? 1 : -1)();
    });
    postHead(post, post.when || "");
    var words = post.caption || {};
    main.append(h("div", { class: "wk-post" },
      h("section", { class: "wk-slides" }, strip, h("div", { class: "wk-steps" }, before, count, after)),
      h("div", { class: "wk-talk" }, box, h("ul", { class: "wk-notes", "aria-label": t("week.notes") }),
        (post.check || []).length ? h("section", { class: "wk-check" }, h("h2", null, t("week.check")), h("ul", null, post.check.map(function (n) { return text("li", "", n); }))) : null,
        h("section", { class: "wk-words" }, h("h2", null, t("week.words")),
          words.before ? text("p", "wk-small", words.before) : null, text("p", "wk-caption", words.text || ""), words.after ? text("p", "wk-small", words.after) : null,
          noteBox(post, "caption", t("week.note.caption"))))));
    var start = view.i;
    at(start);
    drawNotes(post);
    if (start) requestAnimationFrame(function () { show(start, true); });
  }

  /* ---- after a change ---- */
  function bubble(words) { return words ? text("p", "wk-asked", words) : text("p", "wk-with", t("week.with")); }
  function drawChange(post) {
    var what = changesOf(post), total = post.slides.length, changed = what.slides.map(function (c) { return c.slide.id; });
    var many = what.slides.length + what.gone.length;
    postHead(post, many > 1 ? t("week.changed", { n: many }) : what.slides.length ? t("week.slide-of", { n: what.slides[0].n, total: total }) : "");
    var same = post.slides.filter(function (s) { return changed.indexOf(s.id) < 0; });
    main.append(h("div", { class: "wk-new" },
      what.slides.map(function (c) {
        return h("section", { class: "wk-pair" },
          h("div", { class: "wk-was" }, bubble(c.slide.note), c.slide.was ? [h("h2", null, t("week.was")), slideOf(post, c.slide, "", true)] : null),
          h("div", { class: "wk-now" }, h("h2", { html: bidi(t(c.slide.fresh ? "week.new" : "week.now") + (many > 1 ? " · " + t("week.slide", { n: c.n }) : "")) }), slideOf(post, c.slide, c.slide.alt)));
      }),
      what.gone.map(function (s) {
        return h("section", { class: "wk-pair" }, s.was ? h("div", { class: "wk-was" }, slideOf(post, s, "", true)) : null,
          h("div", { class: "wk-gone" }, bubble(s.note), h("h2", { html: bidi(t("week.gone", { n: s.n })) })));
      }),
      what.caption ? h("section", { class: "wk-retold" }, bubble(post.caption.note), h("h2", null, t("week.caption.now")),
        h("p", { class: "wk-caption" }, newWords(post.caption.was, post.caption.text).map(function (p) { return h(p[1] ? "mark" : "span", { html: bidi(p[0]) }); }))) : null,
      many && same.length ? h("section", { class: "wk-same" }, h("h2", null, icon("check"), h("span", null, t("week.rest"))), h("ul", null, same.map(function (s) {
        var i = post.slides.indexOf(s);
        return h("li", null, h("button", { type: "button", "aria-label": t("week.slide", { n: i + 1 }), onclick: function () { openPost(post.slot, i); } }, slideOf(post, s, "")));
      }))) : null));
  }

  /* ---- the bar at the bottom: one thing to do next ---- */
  async function send() {
    var words = replyText(week, answers);
    week.posts.forEach(function (p) { if (answers[p.slot].ok) answers[p.slot].sent = true; });
    keep();
    if (await copyText(words)) { copied = true; drawBar(); } else await showManualCopy(t("week.answer"), words);
  }
  function drawBar() {
    clear(bar);
    if (view.name === "all") {
      var count = tally(week, answers), what = summary(count);
      if (copied) bar.append(h("p", { class: "wk-said", role: "status" }, icon("circle-check"), h("span", null, t("week.copied"))), button(t("week.copy-again"), "secondary", send, "copy"));
      else {
        if (what && count.open.length) bar.append(text("p", "wk-side", t("week.left", { days: count.open.map(function (p) { return p.day; }).join(uiLang() === "en" ? ", " : "، ") })));
        var act = button(what ? t("week.copy", { what: what }) : t("week.start"), "primary", send);
        act.disabled = !what;
        bar.append(act);
      }
      return;
    }
    var slot = view.slot, post = postOf(slot);
    if (view.name === "change") {
      bar.append(button(t("week.fine"), "primary", function () { approve(slot, true); onward(); }),
        button(t("week.again"), "secondary", function () { answers[slot].ok = false; keep(); var c = changesOf(post).slides[0]; openPost(slot, c ? c.n - 1 : 0, true); }));
    } else if (said(slot)) bar.append(button(t("week.keep"), "primary", onward));
    else bar.append(button(t("week.ok"), "primary", function () { approve(slot, true); onward(); }, "check"));
  }

  function draw() {
    app.dataset.view = view.name;
    releaseFrames(main);
    clear(head); clear(main); clear(bar);
    if (view.name === "all") drawAll(); else (view.name === "change" ? drawChange : drawPost)(postOf(view.slot));
    drawBar();
  }

  clear(app).append(head, main, bar);
  app.classList.add("wk");
  setLayer(app);
  var asked = location.hash.slice(1), first = week.posts.filter(function (p) { return changesOf(p) && !said(p.slot); })[0];
  if (postOf(asked)) view = { name: "post", slot: asked, i: 0 };
  else if (first && asked !== "all") view = { name: "change", slot: first.slot };
  draw();
}
