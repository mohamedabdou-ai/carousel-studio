/* week/store.js · where the answers are kept: in this browser at once, and in the page's own data where it has some, so that the phone shows what the computer
 * did and the chat can read a change made here. A row of that data is a whole answer, and two devices may each write one before they hear of the other's:
 * each says who it is from and what that page had read, so nothing gets lost that was said on either. */

/** `answers` is filled and kept up to date; `news(slot)` tells that another device answered. */
function answerStore(week, answers, news) {
  var name = "cs-week:" + week.week, room = "w-" + week.week.replace(/\D/g, ""), me = uid(), db = null, going = {}, timers = {};
  var there = {};      // which answer the page's data has
  var isRead, read = new Promise(function (done) { isRead = done; });
  Object.assign(answers, startAnswers(week, guard("kept answers", function () { return JSON.parse(local.get(name, "null")); }, null)));

  function save() { local.set(name, JSON.stringify(keptAnswers(week, answers))); }
  /** Which answer this is. */
  function mark(a) { return [a.at, a.by, a.told].join(" "); }
  /** What it says. */
  function said(a) { return JSON.stringify([a.ok, Object.keys(a.notes).sort().map(function (key) { return [key, a.notes[key]]; }), a.made.map(function (m) { return [m.key, m.at, m.by]; })]); }

  /** Something was said here. */
  function keep(slot, typing) {
    var a = answers[slot];
    if (a.by !== me) {                                                                           // it goes on from what another page said
      a.read = Object.assign({}, a.read);
      if (a.at) a.read[a.by] = a.at;
      a.by = me;
    }
    a.made.forEach(function (m) { if (!m.by && m.at > (a.at || 0)) m.by = me; });
    a.at = Math.max(Date.now(), (a.at || 0) + 1);
    save();
    clearTimeout(timers[slot]);
    if (typing) timers[slot] = setTimeout(function () { push(slot); }, 1200); else push(slot);
  }
  /** One write at a time for a post; what changed meanwhile goes after it, and one that failed goes again after a while. */
  async function push(slot) {
    var now = mark(answers[slot]);
    if (!db || going[slot] || !answers[slot].at || there[slot] === now) return;
    going[slot] = true;
    there[slot] = "";
    try {
      await db.doc(room + "/" + slot).set(clone(keptAnswers(week, answers)[slot]));
      there[slot] = there[slot] || now;                                                         // what came in meanwhile may stand there instead
    } catch (e) {
      if (/^(?:unavailable|resource_exhausted)$/.test(e && e.code)) await new Promise(function (r) { setTimeout(r, 8000); });
      else db = null;                                                                           // whoever only looks at the page keeps their answers in the browser
    }
    going[slot] = false;
    push(slot);
  }
  /** What the page's data has about a post: from here, from this page on another device, or from the page before it that is still open somewhere.
      It is left when it is part of what is here, and takes its place when it goes on from that. Else neither page had heard of the other. */
  function take(slot, row) {
    var post = week.posts.filter(function (p) { return p.slot === slot; })[0], mine = answers[slot], one = {}, was, now, told;
    if (!post || !plainObject(row) || !(row.at > 0) || row.v !== post.v && row.v !== (post.from || {}).v) return;      // or the post has gone out, and this page is without it
    was = said(mine) + mine.told;
    there[slot] = "another";
    if (keptOf(post, row).v !== post.v) return;                                                  // the chat has done all that is in it
    one[slot] = row;
    one = startAnswers(week, one)[slot];
    told = one.told;
    if (mine.at && knows(mine, one.by, one.at)) {
      now = mine;
      now.told = one.at === mine.at && told || mine.told || told;
    } else if (!mine.at || knows(one, mine.by, mine.at)) {
      now = one;
      now.told = told || mine.told;
    } else {
      now = bothOf(mine, one);
      if (said(now) === said(mine)) now = Object.assign(mine, { read: now.read, told: now.told });
    }
    if (row.v === post.v) there[slot] = said(one) === said(now) && one.at >= now.at && (told || !now.told) ? mark(now) : mark({ at: one.at, by: one.by, told: told });
    answers[slot] = now;
    if (now === mine || now === one) save(); else keep(slot);
    if (said(now) + now.told !== was) news(slot);
  }
  useCap("db").then(function (ns) {
    if (!ns) return isRead();
    guard("page data", function () {
      ns.collection(room).onSnapshot(function (all) {
        var rows = {};
        all.docs.forEach(function (d) { if (d.exists) { rows[d.id] = true; take(d.id, clone(d.data())); } });
        if (all.metadata.fromCache) return;
        db = ns;
        week.posts.forEach(function (p) { if (!rows[p.slot]) there[p.slot] = ""; push(p.slot); });      // what this browser alone knows, or another page wrote over
        isRead();
      }, function () { db = null; isRead(); });
    });
  });

  /** The answers here are in the page's data, all of them or those with a change in them. */
  function stored(all) { return !!db && week.posts.every(function (p) { var a = answers[p.slot]; return !(all ? a.at : a.made.length) || there[p.slot] === mark(a); }); }

  return {
    /** The chat can read every change made here from the page's data. */
    readable: function () { return stored(); },
    /** The chat has the answers in `sent`, on every post or on `only` one. The other devices are to know that. */
    heard: function (sent, only) { heard(week, answers, sent, only); save(); week.posts.forEach(function (p) { push(p.slot); }); },
    /** What other devices did is known, and the writes under way are done, or it took too long. */
    settled: async function (ms) {
      await Promise.race([read, new Promise(function (r) { setTimeout(r, 5000); })]);
      week.posts.forEach(function (p) { clearTimeout(timers[p.slot]); push(p.slot); });
      for (var end = Date.now() + ms; db && !stored(true) && Date.now() < end;) await new Promise(function (r) { setTimeout(r, 40); });
    },
    /** Something about a post changed; `typing` waits for a pause before it leaves the browser. */
    keep: keep
  };
}
