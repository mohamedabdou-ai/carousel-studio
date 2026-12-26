/* week/model.js · what the creator answered about each post, and the text that takes it back to the chat. No DOM here. */

function tidy(text) { return String(text || "").replace(/\r\n?/g, "\n").replace(/[ \t]+/g, " ").replace(/ ?\n ?/g, "\n").replace(/\n{2,}/g, "\n").trim(); }

/** The things of a post a note can be about: each of its slides, then its caption. */
function noteKeys(post) { return post.slides.map(function (s) { return s.id; }).concat("caption"); }

/** An answer has what the page `by` had said by `at`: it is from that page, or knew it. `read` is {page: the time of its newest answer that was known}. */
function knows(answer, by, at) { return ((answer.by === by ? answer.at : (answer.read || {})[by]) || 0) >= at; }

/** What was kept about a post, `v` being the version of it on this page. The chat made that from the one before, `post.from`: {v, at, notes, read}, with all that
    the answer of `at` had in it and those notes carried out. What else they did there is `later`: it goes on here, instead of getting lost. A tick given there
    since counts only where they had seen that answer, and the post as it is now is approved as well: anything else in it is new to them. */
function keptOf(post, old) {
  var from = post.from, notes = {}, made, ok;
  if (!plainObject(old) || old.v === post.v) return plainObject(old) ? old : {};
  function had(by, at) { return from.read ? knows(from, by, at) : at <= from.at; }
  if (!from || old.v !== from.v || had(old.by, old.at)) return {};
  made = (Array.isArray(old.made) ? old.made : []).filter(function (m) { return m && !had(m.by, m.at); });
  Object.keys(plainObject(old.notes) ? old.notes : {}).forEach(function (key) { if (tidy(old.notes[key]) !== tidy((from.notes || {})[key])) notes[key] = old.notes[key]; });
  if (!(old.at > from.at)) ok = !made.length && !Object.keys(notes).length;
  else ok = old.ok === true && Object.keys(from.read || {}).every(function (page) { return knows(old, page, from.read[page]); });
  return { v: post.v, later: true, ok: ok && !!post.ok, at: old.at, by: old.by, read: old.read, notes: notes, made: made };
}

/** Where the page starts: a post approved earlier stays approved, and what this browser kept comes back on every post that still looks the same.
    `told` is what the chat last heard about a post's approval, "ok" or "back": copied from this page, or known to the page itself. On a later page
    only what this browser did after that still counts, for the chat may have taken an approval back since, or been given one. */
function startAnswers(week, kept) {
  var out = {};
  week.posts.forEach(function (post) {
    var old = keptOf(post, kept && kept[post.slot]), notes = {};
    noteKeys(post).forEach(function (key) { if (old.notes && tidy(old.notes[key])) notes[key] = String(old.notes[key]); });
    var made = (Array.isArray(old.made) ? old.made : []).filter(function (m) { return m && noteKeys(post).indexOf(m.key) >= 0 && typeof m.note === "string" && plainObject(m.change); });
    var ticked = old.ok === true, here = old.round === week.round, unheard = ticked !== (old.told === "ok");
    out[post.slot] = { ok: old.later ? ticked : !old.told ? ticked || !!post.ok : here || unheard ? ticked : !!post.ok, notes: notes, made: made };
    if (old.at > 0) Object.assign(out[post.slot], { at: old.at, by: old.by, read: plainObject(old.read) ? old.read : {} });
    var told = here && old.told || post.ok && "ok";
    if (told) out[post.slot].told = told;
  });
  return out;
}

function keptAnswers(week, answers) {
  var out = {};
  week.posts.forEach(function (post) {
    var a = answers[post.slot];
    out[post.slot] = { v: post.v, ok: a.ok, notes: a.notes };
    if (a.made.length) out[post.slot].made = a.made;
    if (a.at) Object.assign(out[post.slot], { at: a.at, by: a.by, read: a.read });
    if (a.told) { out[post.slot].told = a.told; out[post.slot].round = week.round; }
  });
  return out;
}

/** The answer about a post after two pages went on from it without hearing of each other: all of both. A change that one of them knew and does not have any
    more was undone there. A tick stays only when whoever gave it saw all of this. */
function bothOf(a, b) {
  var late = b.at > a.at || b.at === a.at && String(b.by) > String(a.by) ? b : a, early = late === a ? b : a, read = {};      // the same one on both pages
  function has(x, m) { return x.made.some(function (n) { return n.key === m.key && n.at === m.at && n.by === m.by; }); }
  function undone(x, m) { return !has(x, m) && knows(x, m.by, m.at); }
  /** The notes still open at x: one of them may be carried out at y by now. */
  function left(x, y) {
    var notes = {};
    Object.keys(x.notes).forEach(function (key) {
      if (!y.made.some(function (m) { return m.key === key && tidy(m.note) === tidy(x.notes[key]) && !has(x, m); })) notes[key] = x.notes[key];
    });
    return notes;
  }
  var notes = Object.assign(left(early, late), left(late, early)), seen = Object.keys(notes).every(function (key) { return key in late.notes; });
  var made = late.made.concat(early.made.filter(function (m) { return !has(late, m); })).filter(function (m) { return !undone(a, m) && !undone(b, m); });
  [a, b].forEach(function (x) {
    Object.keys(x.read || {}).forEach(function (page) { read[page] = Math.max(read[page] || 0, x.read[page]); });
    read[x.by] = Math.max(read[x.by] || 0, x.at);
  });
  var out = { ok: late.ok && seen && made.length === late.made.length && made.every(function (m) { return has(late, m); }), notes: notes,
    made: made.sort(function (x, y) { return x.at - y.at; }), at: late.at, by: late.by, read: read };
  if (late.told || early.told) out.told = late.told || early.told;
  return out;
}

/** "ok", "edit" (at least one note is written) or "" (nothing said yet). */
function answerOf(answer) {
  if (answer.ok) return "ok";
  return Object.keys(answer.notes).some(function (key) { return tidy(answer.notes[key]); }) ? "edit" : "";
}

/** An approval the chat may have, taken off here: the answer has to say so, or that post would still go out. */
function takenBack(answer) { return !!answer.told && !answerOf(answer); }

/** Is anything said here that the chat does not have yet? What it wrote down itself comes with the page, as `post.ok`. */
function unsaid(week, answers) {
  return week.posts.some(function (post) {
    var a = answers[post.slot];
    return a.ok ? !post.ok || a.told !== "ok" || a.made.length > 0 : !!answerOf(a) || takenBack(a);
  });
}

/** The answers in `sent` are on their way, on every post or on `only` one: from here on the chat has them. */
function heard(week, answers, sent, only) {
  week.posts.forEach(function (post) { var a = sent[post.slot]; if ((!only || only === post.slot) && (a.ok || a.told)) answers[post.slot].told = a.ok ? "ok" : "back"; });
}

function tally(week, answers) {
  var out = { ok: 0, edit: 0, back: week.posts.some(function (post) { return takenBack(answers[post.slot]); }), open: [] };
  week.posts.forEach(function (post) {
    var a = answerOf(answers[post.slot]);
    if (a) out[a]++;
    else out.open.push(post);
  });
  return out;
}

/** «3 تمام، وتعديل واحد», or that an approval is taken back when there is nothing else to send. */
function summary(count) {
  var parts = [];
  if (count.ok) parts.push(t("week.count.ok", { n: count.ok }));
  if (count.edit) parts.push(t("week.count.edit", { n: count.edit }));
  return parts.length > 1 ? t("week.and", { a: parts[0], b: parts[1] }) : parts[0] || (count.back ? t("week.reply.back") : "");
}

/** The answer as plain text, on every post or on `only` one. The last line names the page it answers, so an old page is never taken for the new one, and
 *  when each post was answered. What was changed here on the posts with a tick is in the page's data or, `whole`, in one more line. */
function replyText(week, answers, whole, only) {
  var lines = [t("week.reply.head", { dates: week.dates }), ""], marks = [], changes = {};
  week.posts.forEach(function (post) {
    var a = answers[post.slot], said = takenBack(a) ? "back" : answerOf(a), done = (said === "ok" || said === "edit") && a.made.length > 0;
    if (only && only !== post.slot) return;
    lines.push(post.day + ": " + t(done && said === "ok" ? "week.reply.done" : "week.reply." + (said || "open")));
    noteKeys(post).forEach(function (key, i) {
      var name = (key === "caption" ? t("week.caption") : t("week.slide", { n: i + 1 })) + ": ", note = said === "edit" && tidy(a.notes[key]);
      if (done) a.made.forEach(function (m) { if (m.key === key) lines.push("\u2713 " + name + tidy(m.note).replace(/\n/g, " ")); });
      if (note) lines.push("- " + name + note.replace(/\n/g, "\n  "));
    });
    if (done) changes[post.slot] = { v: post.v, at: a.at, by: a.by, read: a.read, made: a.made };
    marks.push(post.slot + "=" + (said || "?") + ((said === "ok" || said === "edit") && a.at ? "+" + a.at.toString(36) : ""));
  });
  lines.push("", "[" + week.week + " #" + week.round + "] " + marks.join(" "));
  if (whole && Object.keys(changes).length) lines.push(JSON.stringify(changes));
  return lines.join("\n");
}

/** What is new in a post since the creator last saw it; null when nothing is. */
function changesOf(post) {
  var slides = [], gone = post.gone || [];
  post.slides.forEach(function (s, i) { if (s.was || s.fresh || s.changed) slides.push({ slide: s, n: i + 1 }); });
  var caption = !!(post.caption && typeof post.caption.was === "string");
  return slides.length || gone.length || caption ? { slides: slides, gone: gone, caption: caption } : null;
}

/** The lines above the caption say how long it is: `was` is the text they were written for. */
function lengthNow(head, was, now) { return head.replace("(" + Array.from(was).length + " ", "(" + Array.from(now).length + " "); }

/** The new text in pieces [text, isNew], word by word, so the page can show what the change touched. */
function newWords(was, now) {
  function words(s) { return String(s).split(/(\s+)/).filter(Boolean); }
  var a = words(was).filter(function (w) { return w.trim(); }), b = words(now), i, j;
  var c = b.filter(function (w) { return w.trim(); }), table = [];
  for (i = a.length; i >= 0; i--) {
    table[i] = [];
    for (j = c.length; j >= 0; j--) table[i][j] = i === a.length || j === c.length ? 0 : a[i] === c[j] ? table[i + 1][j + 1] + 1 : Math.max(table[i + 1][j], table[i][j + 1]);
  }
  var kept = [];
  for (i = 0, j = 0; j < c.length;) {
    if (i < a.length && a[i] === c[j]) { kept.push(true); i++; j++; }
    else if (i < a.length && table[i + 1][j] >= table[i][j + 1]) i++;
    else { kept.push(false); j++; }
  }
  var out = [], at = 0, gap = "";
  b.forEach(function (w) {
    if (!w.trim()) { gap += w; return; }
    var fresh = !kept[at++], last = out[out.length - 1];
    if (last && last[1] === fresh) last[0] += gap + w;
    else { if (gap && last && !last[1]) { last[0] += gap; gap = ""; } out.push([gap + w, fresh]); }
    gap = "";
  });
  return out;
}
