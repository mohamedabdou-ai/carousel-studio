/* week/read.js · a note that only asks to move or resize something, read here, at once. It answers when it understands every word of the note, in any
 * dialect of the page; every other note is for Claude. No DOM here. */

var READ_WORDS = {
  down: "نزل انزل وطي تحت لتحت اسفل لاسفل الاسفل للاسفل down lower", up: "طلع ارفع رفع فوق لفوق اعلي لاعلي الاعلي للاعلي up raise higher",
  right: "يمين اليمين لليمين يمينا right", left: "شمال الشمال للشمال شمالا يسار اليسار لليسار يسارا left",
  bigger: "كبر اكبر bigger larger enlarge", smaller: "صغر اصغر smaller shrink",
  little: "شويه شوي شويتين حبه سنه قليلا bit little slightly", lot: "كتير كثير كثيرا اوي قوي وايد lot much", more: "كمان برضه اكتر اكثر again more", extra: "زياده",
  move: "حرك زحزح زق move shift nudge push", put: "حط خلي ودي انقل make put",
  drawing: "الرسمه رسمه الرسم الايقونه ايقونه drawing illustration icon", person: "صورتي الشخص me", picture: "الصوره صوره picture image photo", logo: "اللوجو لوجو الشعار logo",
  title: "العنوان عنوان الهيدلاين title headline", body: "الشرح الفقره paragraph", words: "الكلام words", list: "القايمه القائمه النقط النقاط الخطوات list", cta: "الزرار الزر button",
  some: "جمله الجمله كلمه الكلمه سطر السطر عباره العباره line word phrase",
  glue: "لو سمحت ممكن فضلك عايز عاوز عايزه عاوزه عايزك ابي ابغي بدي اريد ياريت بس كده هيك دي ده هذه هذي هذا هاي الي ناحيه جهه نحو the a an please can you i want to it this that"
};
var READ_KIND = {};
Object.keys(READ_WORDS).forEach(function (kind) { READ_WORDS[kind].split(" ").forEach(function (w) { READ_KIND[w] = kind; }); });
var READ_VERB = /^(نزل|انزل|وطي|طلع|ارفع|رفع|كبر|صغر|حرك|زحزح|زق|حط|خلي|ودي|انقل)(?:ي|وا)?(ها|ه|هم)?(?:لي)?$/;
var READ_PICTURES = ["media", "presenter", "anchor"], READ_WAY = { down: [0, 1], up: [0, -1], right: [1, 0], left: [-1, 0] };

/** Letters as people type them: no vowels, one alef, ه for ة, ي for ى, no punctuation. */
function foldWords(text) {
  return String(text || "").normalize("NFKC").toLowerCase().replace(/[\u064B-\u065F\u0670\u0640]/g, "").replace(/[أإآٱ]/g, "ا").replace(/ة/g, "ه").replace(/ى/g, "ي").replace(/ؤ/g, "و").replace(/ئ/g, "ي")
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

/** What kind of word it is: {kind, it: it points back, with «ها»}, or null. */
function readWord(w) {
  if (READ_KIND[w]) return { kind: READ_KIND[w], it: false };
  var verb = READ_VERB.exec(w) || READ_VERB.exec(w.replace(/^[تي]/, ""));
  return verb ? { kind: READ_KIND[verb[1]], it: !!verb[2] } : null;
}

/** One request, as the words [{kind, it, name}] of it. `last` is what the slide was asked before. Returns a move, or null. */
function readOne(list, parts, last) {
  var has = {}, names = [], it = false, name = null;
  for (var i = 0; i < list.length; i++) { var w = list[i]; if (w.name) names.push(w.name); else has[w.kind] = true; it = it || !!w.it; }
  function there(name) { return parts.some(function (p) { return p.name === name; }) ? name : ""; }
  function one(all) { var some = all.filter(there); return some.length === 1 ? some[0] : ""; }
  var asked = { drawing: one(["media", "anchor"]), person: there("presenter"), picture: one(READ_PICTURES), logo: there("logo"), title: one(["headline", "title"]), body: there("body"), words: (parts.filter(function (p) { return p.text; })[0] || {}).name || "", list: one(["items", "bullets"]), cta: there("cta") };
  for (var kind in asked) if (has[kind]) { if (!asked[kind]) return null; names.push(asked[kind]); }
  if (names.length > 1 || has.some && !names.length) return null;
  // «الكلام» is all of it. What goes down takes the rest with it; any other way the first of them would go alone.
  if (has.words && !has.down && parts.filter(function (p) { return p.text && !/-\d$/.test(p.name); }).length > 1) return null;
  name = names[0] || last && last.name;
  var ways = Object.keys(READ_WAY).filter(function (k) { return has[k]; }), size = has.bigger ? 1 : has.smaller ? -1 : 0, picture = READ_PICTURES.indexOf(name) >= 0 || name === "logo";
  if (!name || ways.length > 1 || ways.length && size || has.bigger && has.smaller) return null;
  if (!ways.length && !size) {                                                                   // «كمان شوية»: the same thing again
    if (!last || last.name !== name || !has.more && !has.little || names.length || has.move || has.put) return null;
    if (last.grow) size = last.grow > 1 ? 1 : -1;
    else ways = Object.keys(READ_WAY).filter(function (k) { return READ_WAY[k][0] === Math.sign(last.x) && READ_WAY[k][1] === Math.sign(last.y); });
    if (!size && !ways.length) return null;
  }
  if (size) return picture ? { name: name, grow: (size > 0 ? [1.1, 1.2, 1.35] : [0.9, 0.83, 0.74])[has.lot ? 2 : has.little ? 0 : 1] } : null;
  // «حط الرسمة تحت» is a place, not a push, and «الرسمة تحت قوي» may well say that it is too low.
  if (!list.verb && !has.more && (!has.little || has.lot || has.extra)) return null;
  var far = (picture && name !== "logo" ? [48, 72, 120] : [28, 42, 70])[has.lot ? 2 : has.little ? 0 : 1], way = READ_WAY[ways[0]];
  return { name: name, x: way[0] * far, y: way[1] * far };
}

/** The moves a note asks for: [{name, x, y} in px of the canvas, or {name, grow}], "back" to undo what was done last, or null when it asks for anything else.
 *  `parts` is what the slide has: [{name, text}] in reading order, `headline-2` being the second line of the headline, and pictures without text. */
function readNote(note, parts, last) {
  var text = " " + foldWords(note) + " ", names = [], found = [], done = [];
  if (last && /^ (?:رجع|ارجع|الغي)(?:ها|ه)?(?: (?:زي ما كانت?|زي الاول|مكانها|مكانه|تاني))? $|^ (?:undo|put it back) $/.test(text)) return "back";
  var title = parts.filter(function (p) { return /^(?:headline|title)$/.test(p.name); })[0];
  function take(words, name) { if (words && text.indexOf(" " + words + " ") >= 0) { text = text.replace(" " + words + " ", " #" + names.length + " "); names.push(name); return true; } return false; }
  [["التاني", "الثاني", "تاني", "ثاني", "second"], ["التالت", "الثالث", "تالت", "ثالث", "third"]].forEach(function (rank, n) {
    rank.some(function (r) { return title && ["السطر " + r, r + " سطر", r + " line"].some(function (w) { return take(w, title.name + "-" + (n + 2)); }); });
  });
  parts.filter(function (p) { return p.text; }).map(function (p) { return [foldWords(p.text), p.name]; }).sort(function (a, b) { return b[0].length - a[0].length; }).forEach(function (p) { take(p[0], p[1]); });
  var now = [];
  now.verb = false;
  var all = text.trim().split(" ").filter(Boolean);
  for (var i = 0; i < all.length; i++) {
    var w = all[i], word = w.charAt(0) === "#" ? { name: names[+w.slice(1)] } : readWord(w), and = !word && /^و./.test(w) && readWord(w.slice(1)) || !word && (w === "و" || w === "and") && { kind: "glue" };
    if (!word && !and) return null;
    if (and) { found.push(now); now = []; now.verb = false; word = and; }
    if (/^(?:down|up|bigger|smaller|move)$/.test(word.kind || "") && READ_VERB.test(w.replace(/^و/, "").replace(/^[تي]/, "")) || word.kind === "move") now.verb = true;
    now.push(word);
  }
  found.push(now);
  for (var k = 0; k < found.length; k++) {
    var move = readOne(found[k], parts, last);
    if (!move || !parts.some(function (p) { return p.name === move.name; })) return null;
    done.push(move);
    last = move;
  }
  return done;
}
