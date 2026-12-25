/* week/store.js · where the answers are kept: in this browser at once, and in the page's own data where it has some, so that the phone shows what the computer
 * did and the chat can read a change made here. */

/** `answers` is filled and kept up to date; `news(slot)` tells that another device answered. */
function answerStore(week, answers, news) {
  var name = "cs-week:" + week.week, room = "w-" + week.week.replace(/\D/g, ""), db = null, there = {}, going = {}, timers = {};
  Object.assign(answers, startAnswers(week, guard("kept answers", function () { return JSON.parse(local.get(name, "null")); }, null)));

  function save() { local.set(name, JSON.stringify(keptAnswers(week, answers))); }
  /** One write at a time for a post; what changed meanwhile goes after it. */
  async function push(slot) {
    var at = answers[slot].at;
    if (!db || going[slot] || !at || there[slot] >= at) return;
    going[slot] = true;
    try { await db.doc(room + "/" + slot).set(clone(keptAnswers(week, answers)[slot])); there[slot] = at; }
    catch (e) { if (!/^(?:unavailable|resource_exhausted)$/.test(e && e.code)) db = null; }      // whoever only looks at the page keeps their answers in the browser
    going[slot] = false;
    if (there[slot] === at) push(slot);
  }
  function take(slot, row) {
    var post = week.posts.filter(function (p) { return p.slot === slot; })[0];
    if (!post || !plainObject(row) || !(row.at > 0) || keptOf(post, row).v !== post.v) return;
    if (row.v === post.v) there[slot] = Math.max(there[slot] || 0, row.at);
    if (row.at <= (answers[slot].at || 0)) return;
    var one = {};
    one[slot] = row;
    answers[slot] = startAnswers(week, one)[slot];
    save();
    news(slot);
  }
  useCap("db").then(function (ns) {
    if (!ns) return;
    guard("page data", function () {
      ns.collection(room).onSnapshot(function (all) {
        all.docs.forEach(function (d) { if (d.exists) take(d.id, clone(d.data())); });
        if (db || all.metadata.fromCache) return;
        db = ns;
        week.posts.forEach(function (p) { push(p.slot); });                                     // what this browser alone knew
      }, function () { db = null; });
    });
  });

  /** The chat can read every change made here from the page's data. */
  function readable() { return !!db && week.posts.every(function (p) { var a = answers[p.slot]; return !a.made.length || there[p.slot] >= a.at; }); }

  return {
    save: save,
    readable: readable,
    /** The writes under way are done, or `ms` have passed. */
    settled: async function (ms) {
      week.posts.forEach(function (p) { clearTimeout(timers[p.slot]); push(p.slot); });
      for (var end = Date.now() + ms; db && !readable() && Date.now() < end;) await new Promise(function (r) { setTimeout(r, 40); });
    },
    /** Something about a post changed; `typing` waits for a pause before it leaves the browser. */
    keep: function (slot, typing) {
      var a = answers[slot];
      a.at = Math.max(Date.now(), (a.at || 0) + 1);
      save();
      clearTimeout(timers[slot]);
      if (typing) timers[slot] = setTimeout(function () { push(slot); }, 1200); else push(slot);
    }
  };
}
