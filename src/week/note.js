/* week/note.js · a note on its way to the slide: understood while it is typed and shown on the slide at once, put to Claude when it takes some thought, undone
 * with one tap. What only the chat can do stays in the box and goes there with the answer. */

/** `on`: {answers, live, pages, store, link() the chat can be reached from here, send(slot), changed(slot, key) something about a post looks different}. */
function noteTaker(on) {
  var edits = on.pages ? slideEdits(on.pages) : null, answers = on.answers, trial = null, pen = null, peek = "", boxes = {}, turn = Promise.resolve(), typed = 0, alone = false;
  var jobs = {};      // what became of a note: {note, how}, how being "doing" with what stops that, or why the page did not do it, {why} in the words of a rule, or "sent"

  function can(slot) { return !!(edits && on.live.posts[slot]); }
  function able(slot, key) { return can(slot) && (key !== "caption" || on.words(slot)); }
  function done(slot) { return withChange(on.live.posts[slot].spec, changeOf(answers[slot].made)); }
  function lastOf(slot, key) { return answers[slot].made.filter(function (m) { return m.key === key; }).pop(); }
  function tried(slot, key) { return trial && trial.slot === slot && trial.key === key ? trial : null; }
  /** This is the note they are writing now, and the page has not begun on it. */
  function writing(slot, key) { return !!pen && pen.slot === slot && pen.key === key; }
  function written(slot, key) { return tidy(answers[slot].notes[key]); }
  function touched(slot, key) { tell(slot, key); on.changed(slot, key); }
  function doing(id) { return !!jobs[id] && jobs[id].how === "doing"; }
  /** Whatever became of a note is over. Work on it that goes on somewhere comes to nothing. */
  function forget(slot, key) { var id = slot + " " + key; if (doing(id)) jobs[id].stop.abort(); delete jobs[id]; }

  /** What the page itself understands of a note: {change, move, less}, {no}, {back}, or null when it is for Claude. */
  async function read(slot, key, note) {
    var spec = done(slot), last = lastOf(slot, key), parts = await edits.parts(slot, spec, key), moves = readNote(note, parts, last && last.move);
    if (!moves) return null;
    if (moves === "back") return { back: true };
    return Object.assign({ slot: slot, key: key, note: note, move: moves[moves.length - 1] }, await edits.move(slot, spec, key, moves));
  }
  /** What is against a change, {how, because: the same for Claude}, or null: a rule of the export that the post did not break before, or no room on the slide. */
  async function against(slot, spec, key, change) {
    function at(f) { return [f.rule, f.slide, f.el].join(" "); }
    var was = on.pages.blocks(slot, spec).map(at), broken = on.pages.blocks(slot, withChange(spec, change)).filter(function (f) { return was.indexOf(at(f)) < 0; });
    if (broken.length) return { how: { why: reasonOf(broken[0]) }, because: broken.map(function (f) { return reasonOf(f).en; }) };
    return key !== "caption" && await edits.check(slot, spec, key, change) ? { how: "room", because: ["The text does not fit in its place any more, or a picture covers words or leaves the slide."] } : null;
  }
  /** Claude's turn: "" when it is done, or why it is not. What cannot stand goes back once with the reason. An answer to what is not asked any more, or about a
   *  slide that was changed meanwhile, is left. */
  async function ask(slot, key, note, job) {
    var stands = function () { return JSON.stringify([written(slot, key), (lastOf(slot, key) || {}).at]); }, was = stands();
    var spec = done(slot), sample = alone ? null : await useCap("sample"), raw, change, held = null, wrong;
    if (!sample || key === "caption" && !on.words(slot)) return "chat";
    var parts = key === "caption" ? [] : await edits.parts(slot, spec, key), before = answers[slot].made.filter(function (m) { return m.key === key; }).map(function (m) { return m.note; });
    for (;;) {
      try { raw = await sample.json(askText(spec, key, note, { earlier: before, parts: parts, limits: on.pages.limits(spec, key), held: held }), { cache: false, signal: job.stop.signal }); }
      catch (e) {
        alone = /^(?:not_granted|sampling_disabled|not_declared|capability_disabled|capability_removed)$/.test(e && e.code);
        return alone ? "chat" : "failed";
      }
      change = readAnswer(raw, key, spec, parts.map(function (p) { return p.name; }), note, on.pages.spelled.bind(null, slot));
      if (!change) return held ? held.how : "chat";
      wrong = await against(slot, spec, key, change);
      if (job.stop.signal.aborted || stands() !== was) return "";
      if (!wrong) break;
      if (held) return wrong.how;
      held = { answer: raw.change, because: wrong.because, how: wrong.how };
    }
    keepMade({ slot: slot, key: key, note: note, change: change, less: !!held });
    return "";
  }
  /** What came of a question, or "failed" when it takes too long or is taken back. */
  function inTime(job, asking) {
    var timer = setTimeout(function () { job.stop.abort(); }, 90000);
    return Promise.race([asking, new Promise(function (done) { job.stop.signal.addEventListener("abort", function () { done("failed"); }); })]).finally(function () { clearTimeout(timer); });
  }
  async function carryOut(slot, key) {
    var id = slot + " " + key, note = written(slot, key), how = "", got, job;
    pen = null;
    if (!note || doing(id)) return;
    typed++;
    if (tried(slot, key) && trial.note === note) return settle();
    trial = null;
    job = jobs[id] = { note: note, how: "doing", stop: new AbortController() };
    touched(slot, key);
    try {
      got = key === "caption" ? null : await read(slot, key, note);
      if (jobs[id] !== job) return;
      if (got && got.back) { delete answers[slot].notes[key]; undo(slot, key); }
      else if (got && got.change) keepMade(got);
      else if (got) how = got.no === "gone" ? "chat" : "room";
      else how = await (turn = turn.then(function () { return jobs[id] === job ? inTime(job, ask(slot, key, note, job)).catch(function (e) { reportError("note", e); return "chat"; }) : ""; }));
    } catch (e) { reportError("note", e); how = "chat"; }
    if (jobs[id] !== job) return;
    if (how) job.how = how; else delete jobs[id];
    touched(slot, key);
  }
  /** While they type: what the page understands stands on the slide before the note is finished. */
  function listen(slot, key) {
    var mine = ++typed;
    if (tried(slot, key)) { trial = null; touched(slot, key); }
    if (!can(slot) || key === "caption") return;
    setTimeout(async function () {
      var note = written(slot, key), got = mine === typed && note ? await guardAsync("note", function () { return read(slot, key, note); }, null) : null;
      if (mine !== typed || !got || !got.change) return;
      trial = got;
      peek = "";
      touched(slot, key);
    }, 350);
  }

  function keepMade(one) {
    var a = answers[one.slot], entry = { key: one.key, note: one.note, change: one.change, at: Math.max(Date.now(), (a.at || 0) + 1) };      // after everything the chat was told
    if (one.move) entry.move = one.move;
    if (one.less) entry.less = true;
    a.made.push(entry);
    a.ok = false;
    delete a.notes[one.key];
    forget(one.slot, one.key);
    peek = "";
    on.store.keep(one.slot);
    touched(one.slot, one.key);
  }
  /** They went on without pressing anything: what stands on the slide is meant, and what they wrote for Claude is finished. */
  function settle() {
    var one = trial, last = pen;
    trial = pen = null;
    if (one && written(one.slot, one.key) === one.note) keepMade(one);
    else if (last && able(last.slot, last.key)) carryOut(last.slot, last.key);
  }
  function undo(slot, key) {
    var a = answers[slot], at = a.made.lastIndexOf(lastOf(slot, key));
    typed++;
    forget(slot, key);                                                                          // a note that goes on from this one stays in the box
    if (tried(slot, key)) { trial = null; delete a.notes[key]; } else if (at >= 0) { a.made.splice(at, 1); a.ok = false; }
    peek = "";
    on.store.keep(slot);
    touched(slot, key);
  }

  /* ---- the box ---- */
  function grow(area) { area.style.height = "auto"; area.style.height = area.scrollHeight + 2 + "px"; }
  function act(label, fn) { return h("button", { type: "button", class: "wk-act", onclick: fn }, label); }
  function tell(slot, key) {
    var id = slot + " " + key, box = boxes[id], job = (jobs[id] || {}).how, last = lastOf(slot, key);
    if (!box || !box.area.isConnected && box.shown) return;
    if (box.area.value !== (answers[slot].notes[key] || "")) { box.area.value = answers[slot].notes[key] || ""; grow(box.area); }
    box.area.readOnly = doing(id);
    if (box.go) box.go.disabled = doing(id);
    clear(box.state);
    function say(mark, what) { box.state.append(h("p", null, mark, h("span", { html: bidi(t(what, { why: job && job.why ? msgOf(job.why) : "" })) }))); box.state.append.apply(box.state, Array.prototype.slice.call(arguments, 2).filter(Boolean)); }
    var back = act(t("week.undo"), function () { undo(slot, key); });
    if (doing(id)) say(h("span", { class: "ui-spinner" }), "week.doing");
    else if (tried(slot, key)) say(icon("circle-check"), "week.tried", back);
    else if (job === "failed") say(null, "week.not-reached", act(t("week.retry"), function () { carryOut(slot, key); }));
    else if (job === "sent") say(icon("circle-check"), "week.note.sent");
    else if (job || able(slot, key) && written(slot, key) && !writing(slot, key)) say(null, job && job.why ? "week.refused" : job === "room" ? "week.no-room" : "week.for-claude", on.link() ? act(t("week.now-please"), function () { on.send(slot); }) : null);
    else if (last) say(icon("circle-check"), last.less ? "week.done.less" : "week.done", act(t(peek === id ? "week.after" : "week.before"), function () { peek = peek === id ? "" : id; touched(slot, key); }), back);
  }
  function box(slot, key, label) {
    var id = uid("note"), here = able(slot, key), calm = !!(window.matchMedia && window.matchMedia("(pointer: coarse)").matches);
    var area = h("textarea", { class: "ui-input", id: id, rows: 2, maxlength: 600, enterkeyhint: "send", placeholder: t(here && key !== "caption" ? "week.note.hint" : "week.note.hint.caption"), value: answers[slot].notes[key] || "" });
    var go = here ? h("button", { type: "button", class: "wk-do", "aria-label": t("week.do"), onclick: run }, icon("arrow-up")) : null;
    function run() { carryOut(slot, key); if (calm) area.blur(); }
    area.addEventListener("input", function () {
      var a = answers[slot];
      if (tidy(area.value)) { a.notes[key] = area.value; a.ok = false; } else delete a.notes[key];
      pen = { slot: slot, key: key };
      forget(slot, key);
      grow(area);
      on.store.keep(slot, true);
      listen(slot, key);
      touched(slot, key);
    });
    area.addEventListener("keydown", function (e) { if (here && e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); run(); } });
    area.addEventListener("blur", function () { if (tried(slot, key) || document.hasFocus()) settle(); });       // a look at another window is not the end of a note
    var one = boxes[slot + " " + key] = { area: area, go: go, state: h("div", { class: "wk-state", role: "status" }) };
    requestAnimationFrame(function () { grow(area); one.shown = true; });
    tell(slot, key);
    return h("div", { class: "wk-note" }, h("label", { for: id, html: bidi(label) }), one.state, h("div", { class: "wk-say" }, area, go));
  }

  return {
    box: box, settle: settle, undo: undo, done: done, can: can,
    /** What is on the slide now is only being tried. */
    trying: function (slot, key) { return !!tried(slot, key); },
    /** All that was done to a post here, with the note that is being typed. */
    change: function (slot) { return changeOf(answers[slot].made.concat(trial && trial.slot === slot ? [trial] : [])); },
    /** They asked to see this slide, or the caption, as it was. */
    before: function (slot, key) { return peek === slot + " " + key; },
    busy: function (slot) { return Object.keys(jobs).some(function (id) { return doing(id) && id.indexOf(slot + " ") === 0; }); },
    /** The answers as the chat may have them: a note that is being worked on here is not for it too. */
    said: function () {
      var out = {};
      Object.keys(answers).forEach(function (slot) {
        var notes = Object.assign({}, answers[slot].notes);
        Object.keys(notes).forEach(function (key) { if (doing(slot + " " + key)) delete notes[key]; });
        out[slot] = Object.assign({}, answers[slot], { notes: notes });
      });
      return out;
    },
    /** Another device had something to say about this. */
    show: function (slot, key) {
      var id = slot + " " + key, note = written(slot, key);
      if (jobs[id] && jobs[id].note !== note) forget(slot, key);
      if (tried(slot, key) && trial.note !== note) trial = null;
      touched(slot, key);
    },
    /** A note is written that the page has not carried out. */
    waits: function (slot) { return Object.keys(answers[slot].notes).some(function (key) { return written(slot, key) && !tried(slot, key); }); },
    drop: function (slot, key) { typed++; trial = tried(slot, key) ? null : trial; delete answers[slot].notes[key]; forget(slot, key); on.store.keep(slot); touched(slot, key); },
    /** The chat has these notes of a post. */
    sent: function (slot, out) { Object.keys(out.notes).forEach(function (key) { if (written(slot, key) && written(slot, key) === tidy(out.notes[key])) { forget(slot, key); jobs[slot + " " + key] = { note: written(slot, key), how: "sent" }; tell(slot, key); } }); }
  };
}
