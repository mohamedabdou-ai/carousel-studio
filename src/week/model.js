/* week/model.js · what the creator answered about each post, and the text they paste back into the chat. No DOM here. */

function tidy(text) { return String(text || "").replace(/\r\n?/g, "\n").replace(/[ \t]+/g, " ").replace(/ ?\n ?/g, "\n").replace(/\n{2,}/g, "\n").trim(); }

/** The things of a post a note can be about: each of its slides, then its caption. */
function noteKeys(post) { return post.slides.map(function (s) { return s.id; }).concat("caption"); }

/** Where the page starts: a post approved earlier stays approved, and what this browser kept comes back on every post that still looks the same.
    `told` is what the chat last heard about a post's approval, "ok" or "back": copied from this page, or known to the page itself. On a later page
    only what this browser did after that still counts, for the chat may have taken an approval back since, or been given one. */
function startAnswers(week, kept) {
  var out = {};
  week.posts.forEach(function (post) {
    var old = kept && kept[post.slot] || {}, notes = {};
    if (old.v !== post.v) old = {};
    noteKeys(post).forEach(function (key) { if (old.notes && tidy(old.notes[key])) notes[key] = String(old.notes[key]); });
    var ticked = old.ok === true, here = old.round === week.round, unheard = ticked !== (old.told === "ok");
    out[post.slot] = { ok: !old.told ? ticked || !!post.ok : here || unheard ? ticked : !!post.ok, notes: notes };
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
    if (a.told) { out[post.slot].told = a.told; out[post.slot].round = week.round; }
  });
  return out;
}

/** "ok", "edit" (at least one note is written) or "" (nothing said yet). */
function answerOf(answer) {
  if (answer.ok) return "ok";
  return Object.keys(answer.notes).some(function (key) { return tidy(answer.notes[key]); }) ? "edit" : "";
}

/** An approval the chat may have, taken off here: the answer has to say so, or that post would still go out. */
function takenBack(answer) { return !!answer.told && !answerOf(answer); }

/** The answer was copied: from here on the chat has it. */
function heard(week, answers) {
  week.posts.forEach(function (post) { var a = answers[post.slot]; if (a.ok || a.told) a.told = a.ok ? "ok" : "back"; });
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

/** The answer as plain text. The last line names the page it answers, so an old page is never taken for the new one. */
function replyText(week, answers) {
  var lines = [t("week.reply.head", { dates: week.dates }), ""], marks = [];
  week.posts.forEach(function (post) {
    var a = answers[post.slot], said = takenBack(a) ? "back" : answerOf(a);
    lines.push(post.day + ": " + t("week.reply." + (said || "open")));
    if (said === "edit") noteKeys(post).forEach(function (key, i) {
      var note = tidy(a.notes[key]);
      if (note) lines.push("- " + (key === "caption" ? t("week.caption") : t("week.slide", { n: i + 1 })) + ": " + note.replace(/\n/g, "\n  "));
    });
    marks.push(post.slot + "=" + (said || "?"));
  });
  return lines.concat("", "[" + week.week + " #" + week.round + "] " + marks.join(" ")).join("\n");
}

/** What is new in a post since the creator last saw it; null when nothing is. */
function changesOf(post) {
  var slides = [], gone = post.gone || [];
  post.slides.forEach(function (s, i) { if (s.was || s.fresh || s.changed) slides.push({ slide: s, n: i + 1 }); });
  var caption = !!(post.caption && typeof post.caption.was === "string");
  return slides.length || gone.length || caption ? { slides: slides, gone: gone, caption: caption } : null;
}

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
