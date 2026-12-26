/* week/view.js · what the creator sees: every cover with «تمام» and «عدّل», one post with its slides and notes, and, after a change, what is new. */

function mountWeek(app, data) {
  var week = data.week, brand = data.brand || {}, answers = {}, view = { name: "all" }, gridTop = 0, refill = {};
  var pages = data.live ? liveSlides(data.live) : null, store = answerStore(week, answers, news);
  var told = "", chat = null, link = "", thread = "", place = null;      // told: what became of the answer; chat: the page can write to Claude in the chat, while link is "available"
  var notes = noteTaker({ answers: answers, live: data.live, pages: pages, store: store, link: linked, send: send, words: ownWords, changed: changed });
  var seen = progress(week, function () { if (view.name === "all") drawSeen(); });
  var turn = null, going = 0, ways = 0, ending = 0;      // turn: to another slide of the post that is open; going: the page moves the strip, and may still put it right so many times
  var head = h("header", { class: "wk-head" }), main = h("main", { class: "wk-main" }), bar = h("footer", { class: "wk-bar" });

  function keep(slot) { store.keep(slot); more(); }
  function more() { if (told !== "sending") told = ""; }      // there is something to send again
  function postOf(slot) { return week.posts.filter(function (p) { return p.slot === slot; })[0]; }
  function said(slot) { return answerOf(answers[slot]); }
  function text(tag, cls, words) { return h(tag, { class: cls, html: bidi(words) }); }
  function button(label, kind, fn, glyph) {
    return h("button", { type: "button", class: "ui-btn ui-btn--" + kind + " ui-btn--lg", onclick: fn }, glyph ? icon(glyph) : null, h("span", { html: bidi(label) }));
  }
  function picture(id, alt) { return h("img", { class: "wk-pic", src: data.pictures[id], alt: alt || "", draggable: "false" }); }
  /** What a change made here did to one slide, or null. */
  function touched(slot, id) { var all = notes.can(slot) && !notes.before(slot, id) ? notes.change(slot).slides : null; return all && all[id] || null; }
  /** A slide as it is now or, with `old`, as the creator saw it before: its picture, or drawn here when it has none or something was changed here. */
  function slideOf(post, slide, alt, old) {
    var slot = post.slot, now = old ? null : touched(slot, slide.id), pic = old ? slide.was : slide.pic, own = notes.can(slot) && data.live.posts[slot], one = {};
    if (!own || !now && data.pictures[pic]) return picture(pic, alt);
    one[slide.id] = now || {};
    return pages.frame(slot, withChange(old ? own.old : own.spec, { slides: one }), slide.id, alt, slot + " " + slide.id + (old ? " old" : JSON.stringify(one)));
  }
  /** `calm`: the slide is being worked on, and stands still. */
  function shown(post, slide, calm) { return slide.clip && !calm && !still() && !touched(post.slot, slide.id) ? moving(slide) : slideOf(post, slide, slide.alt); }
  /** The page can change the caption: it puts it together from its parts just as it will be posted. */
  function ownWords(slot) { return notes.can(slot) && CS.core.spec.assembleCaption(data.live.posts[slot].spec) === (postOf(slot).caption || {}).text; }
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
    notes.settle();
    answers[slot].ok = on;
    if (on && notes.waits(slot)) toast(t("week.unsent"), "info");
    keep(slot);
  }
  /** A slide, the caption or the answers of a post are not what the page shows any more. */
  function changed(slot, key) {
    var post = postOf(slot);
    more();
    if (view.name === "all") { if (refill[slot]) refill[slot](); }
    else if (view.name === "post" && view.slot === slot) { if (key === "caption") drawWords(post); else paint(post, noteKeys(post).indexOf(key)); drawNotes(post); }
    drawBar();
  }
  /** The same post was answered on another device. */
  function news(slot) {
    if (view.slot === slot && view.name === "change") draw();
    else if (view.slot === slot) noteKeys(postOf(slot)).forEach(function (key) { notes.show(slot, key); });
    else changed(slot);
  }

  /* ---- moving between the pages: the address keeps the post, so the phone's back button returns to the covers ---- */
  function go(next, focus) {
    notes.settle();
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
    if (postOf(slot)) openPost(slot); else go({ name: "all" });
  });
  /** Slide `i`, or where they were. */
  function openPost(slot, i, note) { go({ name: "post", slot: slot, i: i === undefined ? resume(slot) : i }, note ? ".wk-note textarea" : ""); }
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

  /* ---- how far they got ---- */
  /** A post they are in the middle of: {n, total, i, …}, or null. */
  function halfway(slot) { var s = seen.of(slot); return s && s.n && !s.done && said(slot) !== "ok" ? s : null; }
  function resume(slot) { return (halfway(slot) || { i: 0 }).i; }
  /** On the covers: how much of each post they saw, and the way back to the one they had in hand last. */
  function drawSeen() {
    var on = head.querySelector(".wk-on"), last = week.posts.filter(function (p) { return halfway(p.slot); }).sort(function (a, b) { return seen.of(b.slot).at - seen.of(a.slot).at; })[0];
    week.posts.forEach(function (p) {
      var s = halfway(p.slot), all = !s && !said(p.slot) && (seen.of(p.slot) || {}).done;
      main.querySelector('[data-slot="' + p.slot + '"] .wk-seen').innerHTML = bidi(all ? t("week.seen.all") : !s ? "" : s.n < s.total ? t("week.seen", { n: s.n, total: s.total }) : t("week.seen.words"));
    });
    clear(on);
    if (!last) return;
    var at = halfway(last.slot), words = at.n === at.total;
    on.append(button(t("week.resume", { day: last.day, place: words ? t("week.caption") : t("week.slide", { n: at.i + 1 }) }), "secondary", function () {
      openPost(last.slot);
      if (words) main.querySelector(".wk-words").scrollIntoView();
    }));
  }
  /* What stays in front of them for a moment counts: the slide in hand, and the caption when its end stands above the bar. */
  var front = {};
  setInterval(function () {
    var was = front, words = view.name === "post" && !document.hidden && main.querySelector(".wk-caption"), end = words && words.getBoundingClientRect().bottom;
    front = words ? { slide: view.slot + " " + view.i, words: end > 0 && end <= bar.getBoundingClientRect().top && view.slot } : {};
    if (front.slide && front.slide === was.slide) seen.slide(view.slot, postOf(view.slot).slides[view.i].id);
    if (front.words && front.words === was.words) seen.words(view.slot);
  }, 500);

  /* ---- all the covers ---- */
  function choice(post, value, label, glyph, fn) {
    return h("button", { type: "button", class: "wk-choice", dataset: { v: value }, "aria-pressed": String(said(post.slot) === value), onclick: fn }, icon(glyph), h("span", null, label));
  }
  function card(post) {
    var slot = post.slot, box = h("li", { class: "wk-card", dataset: { slot: slot } });
    (refill[slot] = function fill() {
      var fine = choice(post, "ok", t("week.ok"), "check", function () { approve(slot, said(slot) !== "ok"); again("ok"); });
      fine.disabled = notes.busy(slot);      // what they would say yes to is still being made
      clear(box).append(
        h("button", { type: "button", class: "wk-cover", "aria-label": t("week.open", { day: post.day }) + ": " + post.title, onclick: function () { openPost(slot); } },
          slideOf(post, post.slides[0], "")),
        h("div", { class: "wk-foot" }, h("h2", { class: "wk-day" }, h("span", { html: bidi(post.day) }), changesOf(post) || answers[slot].made.length ? h("span", { class: "wk-tag" }, t("week.edited")) : null, h("span", { class: "wk-seen" })), post.when ? text("p", "wk-when", post.when) : null, h("div", { class: "wk-acts" },
          fine,
          choice(post, "edit", t("week.edit"), "pencil", function () { answers[slot].ok = false; keep(slot); openPost(slot, 0, true); }))));
      function again(v) { fill(); drawBar(); box.querySelector('[data-v="' + v + '"]').focus(); }
    })();
    return box;
  }
  function drawAll() {
    head.append(h("div", { class: "wk-brand" }, brand.logo ? h("img", { src: brand.logo, alt: "" }) : null, h("h1", { tabindex: "-1", html: bidi(brand.name || t("week.title")) })), text("p", "wk-side", week.dates), text("p", "wk-hint", t("week.hint")), h("div", { class: "wk-on" }));
    main.append(h("ul", { class: "wk-grid", dataset: { n: week.posts.length } }, week.posts.map(card)));
  }

  /* ---- one post ---- */
  /** All that was asked about a post: what is done already, with a tick, and what goes to Claude. */
  function drawNotes(post) {
    var list = main.querySelector(".wk-notes"), a = answers[post.slot];
    if (!list) return;
    clear(list);
    noteKeys(post).forEach(function (key, i) {
      var name = key === "caption" ? t("week.caption") : t("week.slide", { n: i + 1 }), mine = a.made.filter(function (m) { return m.key === key; });
      function row(note, done, drop) {
        list.append(h("li", { class: done ? "is-done" : "" }, done ? icon("check") : null,
          h("button", { type: "button", class: "wk-jump", onclick: function () { if (key === "caption") main.querySelector(".wk-words textarea").focus(); else turn(i); } }, text("b", "", name), text("span", "", tidy(note))),
          drop ? h("button", { type: "button", class: "wk-drop", "aria-label": done ? t("week.undo") + ": " + name : t("week.note.remove", { what: name }), onclick: drop }, icon("x")) : null));
      }
      mine.forEach(function (m, n) { row(m.note, true, n === mine.length - 1 && !notes.trying(post.slot, key) ? function () { notes.undo(post.slot, key); } : null); });
      if (tidy(a.notes[key])) row(a.notes[key], false, function () { notes.drop(post.slot, key); });
    });
  }
  /** One slide of the strip again, once the new one is there to take its place. */
  function paint(post, i) {
    var strip = main.querySelector(".wk-strip"), fig = strip && strip.children[i], now = fig && touched(post.slot, post.slides[i].id), as = JSON.stringify(now);
    if (!fig || fig.as === as) return;
    fig.as = as;
    var next = fig.next = shown(post, post.slides[i], true);
    function put() { if (fig.next !== next) return; releaseFrames(fig); fig.replaceChildren(next); fig.classList.toggle("is-new", !!now); }
    if (next.drawn) next.drawn.then(put); else put();
  }
  function drawWords(post) {
    var box = main.querySelector(".wk-words .wk-caption"), head = main.querySelector(".wk-words .wk-about"), was = (post.caption || {}).text || "", slot = post.slot;
    var now = ownWords(slot) && !notes.before(slot, "caption") ? CS.core.spec.assembleCaption(notes.done(slot)) : was;
    if (head) head.innerHTML = bidi(lengthNow(post.caption.before, was, now));
    if (box) clear(box).append.apply(box, now === was ? [h("span", { html: bidi(was) })] : newWords(was, now).map(function (p) { return h(p[1] ? "mark" : "span", { html: bidi(p[0]) }); }));
  }
  /** How far the middle of a slide is from the middle of the strip. */
  function off(strip, i) { var a = strip.getBoundingClientRect(), b = strip.children[i].getBoundingClientRect(); return b.left + b.width / 2 - a.left - a.width / 2; }
  /** The strip goes to the slide in hand, and is kept at it until it stands there. */
  function show(now) { going = 6; bring(now || still()); }
  function bring(now) {
    var strip = main.querySelector(".wk-strip"), mine = ++ways;
    if (!strip) return;
    strip.scrollTo({ left: strip.scrollLeft + off(strip, view.i), behavior: now ? "auto" : "smooth" });      // scrollBy half a pixel would snap to the next slide
    arrive();
    // A step in the middle of a smooth way ends that way, but what the strip had moved meanwhile comes on top of it: seen two frames later.
    if (now) requestAnimationFrame(function () { requestAnimationFrame(function () { if (mine === ways) look(); }); });
  }
  /** Is the strip where it should be? If not, once more. */
  function look(last) {
    var strip = main.querySelector(".wk-strip");
    if (!going || !strip) return;
    if (Math.abs(off(strip, view.i)) >= 2) { if (--going) bring(true); } else if (last) going = 0;
  }
  /** Nothing has moved for a while. */
  function arrive() { clearTimeout(ending); ending = setTimeout(look, 300, true); }
  /* Leaving the box carries out what is in it and draws the buttons again: the press that leaves it has to do its work first. */
  app.addEventListener("mousedown", function (e) { if (e.target.closest("button") && (document.activeElement || {}).tagName === "TEXTAREA") e.preventDefault(); });
  /* A phone's keyboard takes half of the screen: while a note is written the slide stands small right above the box, and nothing else takes room. */
  var resting = 0, top = 0;
  main.addEventListener("focusin", function (e) {
    var box = e.target.closest(".wk-note");
    if (!box || e.target.tagName !== "TEXTAREA" || !(window.matchMedia && window.matchMedia("(pointer: coarse) and (max-width: 859px)").matches)) return;
    clearTimeout(resting);
    if (app.classList.contains("is-typing")) return;
    top = window.scrollY || 0;
    app.style.setProperty("--wk-small", Math.round(Math.min(window.innerWidth * 0.6, window.innerHeight * 0.24)) + "px");      // now: the keyboard may take from the height
    app.dataset.on = box.closest(".wk-words") ? "caption" : "slide";
    app.classList.add("is-typing");
    show(true);
    window.scrollTo(0, 0);
  });
  // A tap that ends the writing lands before the page moves back.
  main.addEventListener("focusout", function () { clearTimeout(resting); resting = setTimeout(rest, 250); });
  function rest() {
    var strip = main.querySelector(".wk-strip");
    clearTimeout(resting);
    if (!app.classList.contains("is-typing")) return;
    app.classList.remove("is-typing");
    show(true);
    window.scrollTo(0, app.dataset.on === "slide" && strip ? strip.getBoundingClientRect().top + window.scrollY - 8 : top);      // all of the slide that was worked on
  }

  function drawPost(post) {
    var total = post.slides.length, count = h("p", { class: "wk-count", "aria-live": "polite" }), box = h("div", { class: "wk-ask" });
    var strip = h("div", { class: "wk-strip", tabindex: "0", role: "group", "aria-label": post.title }, post.slides.map(function (s) {
      var fig = h("figure", null, shown(post, s));
      if (!s.clip) fig.as = JSON.stringify(touched(post.slot, s.id));
      return fig;
    }));
    function step(by) { return function () { turn(clamp(view.i + by, 0, total - 1)); }; }
    var before = h("button", { type: "button", class: "wk-step", "aria-label": t("week.prev"), onclick: step(-1) }, icon("chevron-left", "ui-i-dir"));
    var after = h("button", { type: "button", class: "wk-step", "aria-label": t("week.next"), onclick: step(1) }, icon("chevron-right", "ui-i-dir"));
    function at(i) {
      notes.settle();
      view.i = i;
      rest();
      count.innerHTML = bidi(t("week.slide-of", { n: i + 1, total: total }));
      before.disabled = i === 0; after.disabled = i === total - 1;
      clear(box).append(notes.box(post.slot, post.slides[i].id, t("week.note.slide", { n: i + 1 })));
    }
    var waiting = false, held = false;
    going = 0;
    /** The slide they ask for is in hand at once: what they write while the strip is still on its way there is about that one. */
    turn = function (i) { if (i !== view.i) at(i); show(); };
    /** Moved by hand, the slide in the middle is the one the box is about. */
    function follow() {
      if (!strip.isConnected) return;
      if (going) return arrive();
      var best = 0;
      post.slides.forEach(function (s, i) { if (Math.abs(off(strip, i)) < Math.abs(off(strip, best))) best = i; });
      if (best !== view.i) at(best);
    }
    /* A swipe while a note is written ends the writing, and the small slides grow again. Not under the finger: it would land on another one. */
    function landed() { clearTimeout(ending); ending = setTimeout(function () { if (!held) follow(); }, 140); }
    ["touchstart", "touchend", "touchcancel"].forEach(function (name) { strip.addEventListener(name, function (e) { held = e.touches.length > 0; going = 0; landed(); }, { passive: true }); });
    strip.addEventListener("wheel", function (e) { if (Math.abs(e.deltaX) > Math.abs(e.deltaY)) going = 0; }, { passive: true });
    strip.addEventListener("scroll", function () {
      if (going) return arrive();
      if (app.classList.contains("is-typing")) return landed();
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(function () { waiting = false; follow(); });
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
          words.before ? text("p", "wk-small wk-about", words.before) : null, h("p", { class: "wk-caption" }), words.after ? text("p", "wk-small", words.after) : null,
          notes.box(post.slot, "caption", t("week.note.caption"))))));
    var start = view.i;
    at(start);
    drawWords(post);
    drawNotes(post);
    if (start) requestAnimationFrame(function () { show(true); });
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

  /* ---- the answer goes to the chat: written there from here where the page can, else copied ---- */
  function linked() { return !!chat && link === "available"; }
  function lookForChat() { if (chat) guardAsync("chat", function () { return chat.canSendToClaude(); }, "off").then(function (now) { if (now !== link) { link = now; drawBar(); } }); }
  useCap("comments").then(function (ns) {
    chat = ns;
    if (ns) guardAsync("chat", function () { return ns.anchorFor(app); }, null).then(function (at) { place = at; lookForChat(); });
  });
  document.addEventListener("visibilitychange", function () { if (document.hidden) seen.push(); else lookForChat(); });

  function bytes(words) { return new TextEncoder().encode(words).length; }
  /** The whole answer, or what is said about one post. */
  async function send(only) {
    if (told === "sending") return;
    notes.settle();
    only = typeof only === "string" ? only : "";
    var asked = replyText(week, notes.said(), false, only), out, words, got;
    if (!linked() || bytes(asked) > 4000) return copy(only);
    told = "sending"; drawBar();
    await store.settled(700);                                                                   // the chat reads what was changed from the page's data
    out = notes.said();
    words = replyText(week, out, !store.readable(), only);
    if (replyText(week, out, false, only) !== asked) {                                          // from another device: they see it before it goes
      told = "";
      toast(t("week.look-again"), "info");
      return drawBar();
    }
    if (bytes(words) <= 4000) got = await guardAsync("send", function () { return chat.sendToClaude(thread ? { threadId: thread, text: words } : { anchor: place, text: words }); }, null);
    if (got) {
      thread = got.threadId || thread;
      store.heard(out, only);
      week.posts.forEach(function (p) { if (!only || only === p.slot) notes.sent(p.slot, out[p.slot]); });
    } else lookForChat();
    told = !got ? "missed" : only || replyText(week, notes.said(), false) !== asked ? "" : "sent";
    drawBar();
  }
  async function copy(only) {
    only = typeof only === "string" ? only : "";
    var out = notes.said(), words = replyText(week, out, true, only);
    store.heard(out, only);
    if (await copyText(words)) { told = "copied"; drawBar(); } else await showManualCopy(t("week.answer"), words);
  }

  /* ---- the bar at the bottom: one thing to do next ---- */
  function drawBar() {
    clear(bar);
    if (view.name === "all") {
      drawSeen();
      var count = tally(week, answers), what = summary(count), good = told === "sent" || told === "copied";
      if (told) bar.append(h("p", { class: good ? "wk-said" : "wk-side", role: "status" }, good ? icon("circle-check") : null, h("span", null, t({ sent: "week.sent", copied: "week.copied", sending: "week.sending", missed: "week.not-reached" }[told]))));
      if (told === "copied") bar.append(button(t("week.copy-again"), "secondary", copy, "copy"));
      if (told === "missed") bar.append(button(t("week.retry"), "primary", send), button(t("week.copy", { what: what }), "secondary", copy, "copy"));
      if (!told) {
        var waits = unsaid(week, answers);
        if (!waits && !count.open.length) {                                                      // a post without pictures is not published from the chat
          var goes = week.posts.some(function (p) { return p.slides[0].pic; });
          return bar.append(h("p", { class: "wk-said", role: "status" }, icon("circle-check"), h("span", null, t("week.approved") + (goes ? " " + t("week.publish") : ""))));
        }
        if (what && count.open.length) bar.append(text("p", "wk-side", t("week.left", { days: count.open.map(function (p) { return p.day; }).join(uiLang() === "en" ? ", " : "، ") })));
        var busy = week.posts.some(function (p) { return notes.busy(p.slot); }), act = button(t(busy ? "week.doing" : !waits ? "week.start" : linked() ? "week.send" : "week.copy", { what: what }), "primary", send);
        act.disabled = !waits || busy;
        bar.append(act);
      }
      return;
    }
    var slot = view.slot, post = postOf(slot);
    if (view.name === "change") {
      bar.append(button(t("week.fine"), "primary", function () { approve(slot, true); onward(); }),
        button(t("week.again"), "secondary", function () { answers[slot].ok = false; keep(slot); var c = changesOf(post).slides[0]; openPost(slot, c ? c.n - 1 : 0, true); }));
    } else if (said(slot) === "ok" || notes.waits(slot) && !notes.busy(slot)) bar.append(button(t("week.keep"), "primary", onward));
    else {
      var fine = button(t(notes.busy(slot) ? "week.doing" : "week.ok"), "primary", function () { approve(slot, true); onward(); }, notes.busy(slot) ? null : "check");
      fine.disabled = notes.busy(slot);
      bar.append(fine);
    }
  }

  function draw() {
    app.dataset.view = view.name;
    app.classList.remove("is-typing");
    releaseFrames(main);
    clear(head); clear(main); clear(bar);
    if (view.name === "all") drawAll(); else (view.name === "change" ? drawChange : drawPost)(postOf(view.slot));
    drawBar();
  }

  clear(app).append(head, main, bar);
  app.classList.add("wk");
  setLayer(app);
  var asked = location.hash.slice(1), first = week.posts.filter(function (p) { return changesOf(p) && !said(p.slot); })[0];
  if (postOf(asked)) view = { name: "post", slot: asked, i: resume(asked) };
  else if (first && asked !== "all") view = { name: "change", slot: first.slot };
  draw();
}
