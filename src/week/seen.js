/* week/seen.js · how far the creator got in each post, so that the page goes on from there: after a call, tomorrow, and on their other device. It is no
 * answer: the chat hears nothing of it, and in the page's data it stands apart from the answers. */

/** `news()` tells that another device got further. */
function progress(week, news) {
  var name = "cs-week-seen:" + week.week, room = "seen-" + week.week.replace(/\D/g, ""), db = null, going = false, waits = 0, due = {};
  var rows = {};      // {slot: {v, at, on: the slide in hand last, ids: the slides they saw, words: they got to the end of the caption}}

  function postOf(slot) { return week.posts.filter(function (p) { return p.slot === slot; })[0]; }
  /** What was seen of a post joins what is known here. Is there anything new in it? */
  function take(slot, row) {
    var post = postOf(slot), mine = rows[slot], late = mine && plainObject(row) && mine.at >= row.at ? mine : row;
    if (!post || !plainObject(row) || row.v !== post.v || !(row.at > 0) || !Array.isArray(row.ids)) return false;
    rows[slot] = { v: post.v, at: late.at, on: String(late.on), words: row.words === true || !!mine && mine.words,
      ids: post.slides.map(function (s) { return s.id; }).filter(function (id) { return row.ids.indexOf(id) >= 0 || !!mine && mine.ids.indexOf(id) >= 0; }) };
    return JSON.stringify(rows[slot]) !== JSON.stringify(mine);
  }
  function save() { local.set(name, JSON.stringify(rows)); }
  /** One more thing was in front of them here: a slide or, without `id`, the end of the caption. */
  function see(slot, id) {
    var post = postOf(slot), was = rows[slot];
    if (!post || was && (id ? was.on === id && was.ids.indexOf(id) >= 0 : was.words)) return;
    take(slot, { v: post.v, at: Math.max(Date.now(), was ? was.at + 1 : 1), on: id || (was ? was.on : post.slides[0].id), ids: id ? [id] : [], words: !id });
    save();
    due[slot] = true;
    later();
  }
  function later() { clearTimeout(waits); waits = setTimeout(push, 4000); }
  /** What is known here goes to the page's data in a pause, or when they leave the page: one write at a time. */
  async function push() {
    var slot = Object.keys(due)[0];
    clearTimeout(waits);
    if (!db || going || !slot) return;
    going = true;
    delete due[slot];
    try {
      await db.doc(room + "/" + slot).set(clone(rows[slot]));
      going = false;
    } catch (e) {
      going = false;
      if (/^(?:unavailable|resource_exhausted)$/.test(e && e.code)) { due[slot] = true; return; }      // with the next step again
      db = null;                                                                                         // whoever only looks at the page keeps it in the browser
    }
    push();
  }

  var kept = guard("kept progress", function () { return JSON.parse(local.get(name, "null")); }, null);
  if (plainObject(kept)) Object.keys(kept).forEach(function (slot) { take(slot, kept[slot]); });
  useCap("db").then(function (ns) {
    if (ns) guard("progress", function () {
      ns.collection(room).onSnapshot(function (all) {
        var more = false, there = {};
        all.docs.forEach(function (d) {
          var row = d.exists ? clone(d.data()) : null;
          if (plainObject(row) && row.v === (postOf(d.id) || {}).v) there[d.id] = row.at;
          if (take(d.id, row)) more = true;
        });
        if (!db && !all.metadata.fromCache) {
          db = ns;
          Object.keys(rows).forEach(function (slot) { if (!(there[slot] >= rows[slot].at)) due[slot] = true; });      // what only this browser knows
          if (Object.keys(due).length) later();
        }
        if (more) { save(); news(); }
      }, function () { db = null; });
    });
  });

  return {
    /** A slide was in hand for a moment. */
    slide: function (slot, id) { see(slot, id); },
    /** They got to the end of the caption. */
    words: function (slot) { see(slot, ""); },
    /** They leave the page. */
    push: push,
    /** How far they got in a post, or null: `n` slides of `total`, the caption's `words`, all of it (`done`), `i` the slide to go on from, and when. */
    of: function (slot) {
      var s = rows[slot], post = postOf(slot);
      if (!s) return null;
      var words = s.words || !(post.caption || {}).text, i = post.slides.map(function (one) { return one.id; }).indexOf(s.on);
      return { n: s.ids.length, total: post.slides.length, words: words, done: words && s.ids.length === post.slides.length, i: Math.max(0, i), at: s.at };
    }
  };
}
