// The week page (src/week): what the creator answered, the text they paste back, and what is new since they last looked.
// Run: node --test tests/unit/js/ui/week.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import vm from "node:vm";
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
const runtime = path.join(root, "plugins/carousel-studio/skills/carousel-design/runtime");
const built = fs.mkdtempSync(path.join(os.tmpdir(), "cs-week-"));
const run = spawnSync(process.execPath, ["tools/build.mjs", "--module", "week", "--out", built], { cwd: root, encoding: "utf8" });
assert.equal(run.status, 0, run.stderr || run.stdout);
const code = fs.readFileSync(path.join(built, "cs-week.js"), "utf8");
const strings = Object.assign({}, ...["ui-strings.json", "ui-strings-week.json"].map((f) => JSON.parse(fs.readFileSync(path.join(runtime, f), "utf8")).strings));

/** An element with what the page's helpers use of one. */
const element = (tag) => ({ nodeType: 1, tag, style: {}, dataset: {}, on: {}, kids: [], isConnected: true, setAttribute() {}, blur() {}, addEventListener(name, fn) { this.on[name] = fn; },
  append(...more) { this.kids.push(...more); }, appendChild(kid) { this.kids.push(kid); }, removeChild(kid) { this.kids.splice(this.kids.indexOf(kid), 1); }, get firstChild() { return this.kids[0]; } });
const here = { away: false };      // the creator is in another window
function load(dialect = "eg", more = {}) {
  const block = { textContent: JSON.stringify({ strings }) };
  const box = { console, setTimeout, clearTimeout, AbortController, requestAnimationFrame: (fn) => fn(), navigator: {}, document: { getElementById: (id) => (id === "cs-ui-strings" ? block : null), createElement: element,
    createElementNS: (_, tag) => element(tag), createTextNode: (text) => ({ text }), documentElement: { setAttribute() {}, getAttribute: () => null }, hasFocus: () => !here.away }, ...more };
  box.window = box;
  vm.runInContext(code, vm.createContext(box), { filename: "cs-week.js" });
  box.CS.week._pure.loadUiStrings();
  box.CS.week._pure.setUiDialect(dialect);
  return box.CS.week._pure;
}
const plain = (v) => JSON.parse(JSON.stringify(v));
const slides = (n) => Array.from({ length: n }, (_, i) => ({ id: "s0" + (i + 1), pic: "p" + i, alt: "" }));
const week = () => ({ week: "2026-12-26", round: 1, dates: "27 إلى 31 ديسمبر", posts: [
  { slot: "w5-1", day: "الأحد 27", title: "ليه قهوتك بتطلع مُرّة؟", slides: slides(6), caption: { text: "كلام" } },
  { slot: "w5-3", day: "الأربعاء 30", title: "3 حاجات بتسرق ريحة البن", slides: slides(7), caption: { text: "كلام" } },
  { slot: "w5-4", day: "الخميس 31", title: "سهرة الليلة", slides: slides(7), caption: { text: "كلام" } } ] });

test("a post is an edit only once a note is written, and an approval keeps the notes without sending them", () => {
  const P = load(), w = week(), a = P.startAnswers(w, null);
  assert.deepEqual(plain(P.tally(w, a)).open.map((p) => p.slot), ["w5-1", "w5-3", "w5-4"]);
  a["w5-3"].notes.s06 = "   \n ";
  assert.equal(P.answerOf(a["w5-3"]), "");
  a["w5-3"].notes.s06 = "اكتب المقاسات";
  assert.equal(P.answerOf(a["w5-3"]), "edit");
  a["w5-3"].ok = true;
  assert.equal(P.answerOf(a["w5-3"]), "ok");
  assert.ok(!P.replyText(w, a).includes("المقاسات"));
});

test("the button says what will be sent, with Arabic plurals", () => {
  const P = load(), say = (ok, edit) => P.summary({ ok, edit });
  assert.equal(say(3, 1), "3 تمام، وتعديل واحد");
  assert.equal(say(1, 2), "واحد تمام، وتعديلين");
  assert.equal(say(0, 3), "3 تعديلات");
  assert.equal(say(4, 0), "4 تمام");
  assert.equal(load("en").summary({ ok: 3, edit: 1 }), "3 approved, 1 edit");
});

test("the reply names each day with its answer, the notes by slide, and the page it answers", () => {
  const P = load(), w = week(), a = P.startAnswers(w, null);
  a["w5-1"].ok = true;
  a["w5-3"].notes.s06 = "اكتب المقاسات:  كيلو \r\n\r\n وربع كيلو ";
  a["w5-3"].notes.caption = "شيل آخر سطر";
  assert.equal(P.replyText(w, a), [
    "ردّي على محتوى الأسبوع (27 إلى 31 ديسمبر):", "",
    "الأحد 27: تمام", "الأربعاء 30: تعديل", "- سلايد 6: اكتب المقاسات: كيلو", "  وربع كيلو", "- الكابشن: شيل آخر سطر", "الخميس 31: لسه", "",
    "[2026-12-26 #1] w5-1=ok w5-3=edit w5-4=?"].join("\n"));
});

test("there is something to send only while the chat does not have all of it", () => {
  const P = load(), w = week(), a = P.startAnswers(w, null);
  assert.equal(P.unsaid(w, a), false, "nothing was said yet");
  a["w5-1"].ok = true;
  assert.equal(P.unsaid(w, a), true);
  P.heard(w, a, a);
  assert.equal(P.unsaid(w, a), true, "it went, but the page does not know yet that it was written down");
  const kept = plain(P.keptAnswers(w, a));
  w.round = 2;
  w.posts[0].ok = true;                                                                         // the page that the chat made then
  const b = P.startAnswers(w, kept);
  assert.equal(P.unsaid(w, b), false, "the chat has that yes, and nothing was said about the others");
  b["w5-1"].ok = false;
  assert.equal(P.unsaid(w, b), true, "taken back");
  b["w5-1"].ok = true;
  assert.equal(P.unsaid(w, b), false, "and given again, for the same post");
  b["w5-1"].made.push({ key: "s01", note: "نزّل العنوان شوية", change: {}, at: 5, by: "a" });
  assert.equal(P.unsaid(w, b), true, "a yes to a change that the chat does not have");
  b["w5-1"].made.pop();
  b["w5-3"].notes.s06 = "اكتب المقاسات";
  assert.equal(P.unsaid(w, b), true, "a note");
  delete b["w5-3"].notes.s06;
  b["w5-1"].told = "back";
  assert.equal(P.unsaid(w, b), true, "the chat was told that it is taken back, and here it is approved again");
});

test("a page opened again keeps the answers, and a post approved in an earlier round stays approved", () => {
  const P = load(), w = week();
  w.posts[0].ok = true;
  assert.equal(P.answerOf(P.startAnswers(w, null)["w5-1"]), "ok");
  const back = P.startAnswers(w, { "w5-1": { ok: false, notes: {}, told: "ok", round: 1 }, "w5-3": { ok: false, notes: { s06: "اكتب المقاسات", s99: "سلايد مش موجود" } }, "w9-9": { ok: true } });
  assert.deepEqual(plain(back), { "w5-1": { ok: false, notes: {}, made: [], told: "ok" }, "w5-3": { ok: false, notes: { s06: "اكتب المقاسات" }, made: [] }, "w5-4": { ok: false, notes: {}, made: [] } });
  for (const junk of ["x", 5, [], { "w5-1": null }, { "w5-1": { ok: "yes", notes: "no" } }]) assert.equal(P.answerOf(P.startAnswers(w, junk)["w5-1"]), "ok");
});

test("an approval that is taken off is said in the answer, when the chat may have it already", () => {
  const P = load(), w = week(), last = (a) => P.replyText(w, a).split("\n").pop(), a = P.startAnswers(w, null);
  P.heard(w, a, a);
  a["w5-1"].ok = true;
  a["w5-1"].ok = false;
  assert.equal(last(a), "[2026-12-26 #1] w5-1=? w5-3=? w5-4=?", "a tick nobody was told of is nothing to take back");
  assert.equal(P.summary(P.tally(w, a)), "");
  a["w5-1"].ok = true;
  P.heard(w, a, a);
  a["w5-1"].ok = false;                                                                         // it was copied, then taken off
  assert.equal(last(a), "[2026-12-26 #1] w5-1=back w5-3=? w5-4=?");
  assert.ok(P.replyText(w, a).includes("الأحد 27: رجعت في موافقتي"));
  assert.equal(P.summary(P.tally(w, a)), "رجعت في موافقتي", "there is something to copy, though nothing is approved");
  assert.deepEqual(plain(P.tally(w, a)).open.length, 3);
  const kept = plain(P.keptAnswers(w, a));
  assert.equal(last(P.startAnswers(w, kept)), "[2026-12-26 #1] w5-1=back w5-3=? w5-4=?", "a closed tab keeps it");
  w.round = 2;
  assert.equal(last(P.startAnswers(w, kept)), "[2026-12-26 #2] w5-1=? w5-3=? w5-4=?", "a new page knows itself what the chat has");
  w.posts[0].ok = true;
  assert.equal(last(P.startAnswers(w, null)), "[2026-12-26 #2] w5-1=ok w5-3=? w5-4=?");
  assert.equal(last(P.startAnswers(w, kept)), "[2026-12-26 #2] w5-1=back w5-3=? w5-4=?");
  w.posts[1].ok = true;
  assert.equal(last(P.startAnswers(w, kept)), "[2026-12-26 #2] w5-1=back w5-3=ok w5-4=?", "approved in the chat, and this browser had only left it alone");
  const ticked = { "w5-1": { ...kept["w5-1"], ok: true }, "w5-4": { ...kept["w5-4"], ok: true } };
  w.posts[0].ok = false;
  assert.equal(last(P.startAnswers(w, ticked)), "[2026-12-26 #2] w5-1=? w5-3=ok w5-4=ok", "the chat took back what it had; a tick it never heard of stays");
  P.heard(w, a, a);                                                                                // and now they copied that it is taken back
  assert.equal(last(a), "[2026-12-26 #2] w5-1=back w5-3=? w5-4=?", "said again as often as it is copied: the first time may not have been pasted");
  const back = plain(P.keptAnswers(w, a));
  assert.equal(last(P.startAnswers(w, back)), "[2026-12-26 #2] w5-1=back w5-3=ok w5-4=?", "the same page opened again");
  w.round = 3;
  assert.equal(last(P.startAnswers(w, back)), "[2026-12-26 #3] w5-1=? w5-3=ok w5-4=?");
  w.posts[0].ok = true;
  assert.equal(last(P.startAnswers(w, back)), "[2026-12-26 #3] w5-1=ok w5-3=ok w5-4=?", "they approved it in the chat after that");
  back["w5-1"].ok = true;
  w.posts[0].ok = false;
  assert.equal(last(P.startAnswers(w, back)), "[2026-12-26 #3] w5-1=ok w5-3=ok w5-4=?", "ticked again after that, and not copied yet");
  w.round = 2;
  a["w5-1"].notes.s02 = "كبّر الرقم";
  assert.equal(last(a), "[2026-12-26 #2] w5-1=edit w5-3=? w5-4=?", "a note says more than taking it back");
});

test("a new page brings back the notes of the posts that still look the same, never those of a post that changed", () => {
  const P = load(), w = week();
  w.posts.forEach((p) => { p.v = "one"; });
  const said = P.startAnswers(w, null);
  said["w5-3"].notes.s06 = "اكتب المقاسات";
  said["w5-4"].notes.caption = "شيل آخر سطر";
  const kept = plain(P.keptAnswers(w, said));
  w.round = 2;
  w.posts[1].v = "two";
  const next = P.startAnswers(w, kept);
  assert.deepEqual(plain(next["w5-3"].notes), {});
  assert.deepEqual(plain(next["w5-4"].notes), { caption: "شيل آخر سطر" });
});

test("the length above the caption is the one of the caption that stands there", () => {
  const P = load();
  assert.equal(P.lengthNow("الحساب: @a339\nالكابشن (9 حرف):", "كلام 🔨 طو", "كلام 🔨"), "الحساب: @a339\nالكابشن (6 حرف):");
  assert.equal(P.lengthNow("Caption (4 characters):", "words", "word"), "Caption (4 characters):", "another number is left alone");
  assert.equal(P.lengthNow("", "a", "b"), "");
});

test("what is new: the slides with another picture, a slide that was not there, and the caption", () => {
  const P = load(), post = week().posts[1];
  assert.equal(P.changesOf(post), null);
  post.slides[5].was = "old";
  post.slides[6].fresh = true;
  post.slides[1].changed = true;
  post.caption.was = "كلام قديم";
  const got = P.changesOf(post);
  assert.deepEqual(plain(got.slides.map((c) => c.n)), [2, 6, 7]);
  assert.equal(got.caption, true);
  const left = week().posts[1];
  left.gone = [{ id: "s03", n: 3, note: "احذفه" }];
  assert.deepEqual(plain(P.changesOf(left)), { slides: [], gone: [{ id: "s03", n: 3, note: "احذفه" }], caption: false });
});

test("the words a change touched are marked, and the text reads the same", () => {
  const P = load(), was = "اطحن البن قبل ما تحضّر\nووزن الكمية بدل المعلقة", now = "اطحن البن قبل ما تحضّر\nواوزن الكمية بالميزان بدل المعلقة";
  const got = plain(P.newWords(was, now));
  assert.equal(got.map((p) => p[0]).join(""), now);
  assert.deepEqual(got.filter((p) => p[1]).map((p) => p[0].trim()), ["واوزن", "بالميزان"]);
  assert.deepEqual(plain(P.newWords("", "كلام جديد")), [["كلام جديد", true]]);
  assert.deepEqual(plain(P.newWords(now, now)), [[now, false]]);
});

/* ---- a note carried out on the page ---- */
const COVER = [{ name: "headline", text: "أول رف ليك… من لوح واحد" }, { name: "headline-2", text: "من لوح واحد" }, { name: "sub", text: "الشاكوش والميزان بس" }, { name: "media" }, { name: "presenter" }];
const INNER = [{ name: "title", text: "اختار البنطة صح" }, { name: "items", text: "أرفع من المسمار عشان السن يمسك في الخشب" }, { name: "bridge", text: "شوف الفرق" }, { name: "anchor" }];

test("a note that only moves or resizes something is read on the page, whatever the dialect", () => {
  const read = (note, parts = COVER, last) => plain(load().readNote(note, parts, last));
  // The two notes this was made for, letter by letter as they were typed.
  assert.deepEqual(read("نزل الرسمه شوية لتحت"), [{ name: "media", x: 0, y: 48 }]);
  assert.deepEqual(read("نزل جملة من لوح واحد تحت شوية"), [{ name: "headline-2", x: 0, y: 28 }]);
  for (const [note, want] of [
    ["نزّل الرسمة", { name: "media", x: 0, y: 72 }], ["ارفع الرسمة كتير", { name: "media", x: 0, y: -120 }], ["ممكن تطلّع الرسمة لفوق شوية؟", { name: "media", x: 0, y: -48 }],
    ["حرّك الرسمة يمين شوية", { name: "media", x: 48, y: 0 }], ["وديها شمال شوية الرسمة", { name: "media", x: -48, y: 0 }], ["الرسمة تحت شوية", { name: "media", x: 0, y: 48 }],
    ["أنزل الرسم قليلا إلى الأسفل", { name: "media", x: 0, y: 48 }], ["نزّل الرسمة شوي", { name: "media", x: 0, y: 48 }], ["ارفع الرسمة وايد", { name: "media", x: 0, y: -120 }],
    ["الرسمة تحت كمان", { name: "media", x: 0, y: 72 }], ["كبّر صورتي شوية", { name: "presenter", grow: 1.1 }], ["نزّل الشخص شوية", { name: "presenter", x: 0, y: 48 }],
    ["move the drawing down a bit", { name: "media", x: 0, y: 48 }], ["shift the drawing left slightly, please", { name: "media", x: -48, y: 0 }],
    ["كبّر الرسمة", { name: "media", grow: 1.2 }], ["صغّر الرسمة شوية", { name: "media", grow: 0.9 }], ["خلي الرسمة أكبر", { name: "media", grow: 1.2 }], ["make the drawing bigger", { name: "media", grow: 1.2 }],
    ["نزل العنوان شوية", { name: "headline", x: 0, y: 28 }], ["ارفع السطر التاني شوية", { name: "headline-2", x: 0, y: -28 }], ["نزّل «من لوح واحد» شوية", { name: "headline-2", x: 0, y: 28 }],
    ["نزل الكلام شوية", { name: "headline", x: 0, y: 28 }], ["نزل جملة الشاكوش والميزان بس شوية", { name: "sub", x: 0, y: 28 }],
  ]) assert.deepEqual(read(note), [want], note);
  assert.deepEqual(read("نزل العنوان", INNER), [{ name: "title", x: 0, y: 42 }]);
  assert.deepEqual(read("صغّر الأيقونة", INNER), [{ name: "anchor", grow: 0.83 }]);
  assert.deepEqual(read("نزل الصورة شوية", INNER), [{ name: "anchor", x: 0, y: 48 }], "the only picture there");
  assert.deepEqual(read("نزل القايمة شوية", INNER), [{ name: "items", x: 0, y: 28 }]);
  assert.deepEqual(read("ارفع الكلام شوية", [{ name: "headline", text: "أول رف ليك" }, { name: "media" }]), [{ name: "headline", x: 0, y: -28 }], "all the words there are");
  assert.deepEqual(read("كبّر الرسمة ونزّلها شوية"), [{ name: "media", grow: 1.2 }, { name: "media", x: 0, y: 48 }]);
});

test("a note goes on from the one before it on the same slide", () => {
  const P = load(), read = (note, last) => plain(P.readNote(note, COVER, last)), down = { name: "media", x: 0, y: 48 };
  assert.deepEqual(read("نزلها كمان شوية", down), [down]);
  assert.deepEqual(read("كمان شوية", down), [down]);
  assert.deepEqual(read("كمان", { name: "media", grow: 0.9 }), [{ name: "media", grow: 0.83 }]);
  assert.deepEqual(read("ارفعها سنة", down), [{ name: "media", x: 0, y: -48 }]);
  assert.equal(read("نزلها كمان شوية"), null, "nothing was touched yet, so nobody knows what «ها» is");
  for (const note of ["رجّعها", "رجعها زي ما كانت", "undo"]) assert.equal(read(note, down), "back", note);
  assert.equal(read("رجّعها"), null);
});

test("a note with one word that is not understood is not for the page", () => {
  const P = load();
  for (const note of ["", "شوية", "كبّر الكلام", "كبّر العنوان", "حط الرسمة تحت", "خلي الرسمة في النص", "نزل الرسمة ومتغطيش الكلام", "ماتنزلش الرسمة", "مش عاجباني الرسمة", "غيّر الرسمة", "نزل الرسمة تحت العنوان",
    "نزل الرسمة والعنوان", "نزل اللوجو شوية", "نزل أول رف ليك شوية", "العنوان", "ليه الرسمة تحت؟", "نزل الرسمة لفوق", "make the drawing a hammer", "نزلها في النص", "كبّر الرسمة وغيّر لونها",
    "الرسمة تحت قوي", "الرسمة تحت أوي", "الرسمة تحت كتير", "العنوان فوق وايد", "الرسمة تحت زيادة", "الرسمة تحت زيادة شوية", "الرسمة يمين قوي", "ارفع الكلام", "طلّع الكلام فوق شوية", "حرّك الكلام يمين شوية"])
    assert.equal(P.readNote(note, COVER, null), null, note);
  assert.equal(P.readNote("نزل الصورة شوية", COVER, null), null, "a drawing and a person, and the note does not say which");
  assert.equal(P.readNote("كبّر صورتي", INNER, null), null, "nobody is on this slide");
  assert.equal(P.readNote("نزل الرسمة شوية", [{ name: "title", text: "كلام" }], null), null);
});

const SPEC = () => ({ style: { presetId: "identity@1.0" }, slides: [
  { id: "s01", type: "cover", headline: "أول رف ليك…\n==من لوح واحد==", sub: "الشاكوش والميزان بس", media: { slot: "photo", assetId: "a1" }, visual: { place: { "headline-2": { y: 28 } } } },
  { id: "s02", type: "step", title: "حضّر دول", bridge: "وبعدين؟", items: [{ title: "لوح 80 سم", text: "خشب زان" }, { title: "2 زاوية", icon: "ruler" }, { title: "ميزان مية" }], free: { html: "<div></div>", from: "list-b" } },
  { id: "s03", type: "cta", title: "رفك اتعلّق", cta: { kind: "save", text: "احفظها", assetId: "k1" } } ],
  captionPack: { firstLine: "أول رف", keywordLine: "تركيب رف", body: "كلام طويل عن الرف.", cta: "احفظ البوست.", hashtags: ["#نجارة_البيت", "#رف"] } });

test("a move adds to what the slide has already, and stays inside what the engine takes", () => {
  const P = load(), slide = SPEC().slides[0];
  assert.deepEqual(plain(P.movedParts(slide, [{ name: "media", x: 0, y: 48 }])), { visual: { place: { media: { y: 48 } } } });
  assert.deepEqual(plain(P.movedParts(slide, [{ name: "headline-2", x: 0, y: 28 }])), { visual: { place: { "headline-2": { y: 56 } } } });
  assert.deepEqual(plain(P.movedParts(slide, [{ name: "media", grow: 1.2 }, { name: "media", x: -48, y: 0 }])), { visual: { place: { media: { scale: 1.2, x: -48 } } } });
  slide.visual.place.media = { y: 390, scale: 1.9 };
  assert.deepEqual(plain(P.movedParts(slide, [{ name: "media", x: 0, y: 72 }, { name: "media", grow: 1.35 }])), { visual: { place: { media: { y: 400, scale: 2 } } } });
});

test("changes lie on top of each other the way the script applies them, and the post itself is not touched", () => {
  const P = load(), spec = SPEC(), was = plain(spec);
  const made = [{ key: "s01", change: { slides: { s01: { visual: { place: { media: { y: 48 } } } } } } }, { key: "s01", change: { slides: { s01: { headline: "رفك الأول", sub: null } } } },
    { key: "caption", change: { post: { captionPack: { body: "كلام أقصر." } } } }, { key: "s01", change: { slides: { s01: { visual: { place: { media: { y: 96 } } } } } } }];
  const change = P.changeOf(made);
  assert.deepEqual(plain(change), { slides: { s01: { visual: { place: { media: { y: 96 } } }, headline: "رفك الأول", sub: null } }, post: { captionPack: { body: "كلام أقصر." } } });
  const now = plain(P.withChange(spec, change));
  assert.equal(now.slides[0].headline, "رفك الأول");
  assert.ok(!("sub" in now.slides[0]));
  assert.deepEqual(now.slides[0].visual.place, { "headline-2": { y: 28 }, media: { y: 96 } });
  assert.equal(now.captionPack.body, "كلام أقصر.");
  assert.deepEqual(now.captionPack.hashtags, was.captionPack.hashtags);
  assert.deepEqual(plain(spec), was);
  assert.deepEqual(plain(P.changeOf([])), {});
});

test("what Claude answers is taken only as words and places of what is there", () => {
  const P = load(), read = (raw, key, note = "") => plain(P.readAnswer(raw, key, SPEC(), ["headline", "headline-2", "sub", "media", "title", "items", "bridge"], note));
  assert.deepEqual(read({ change: { headline: "أول رف في بيتك", place: { media: { y: 30.4 } } } }, "s01"), { slides: { s01: { headline: "أول رف في بيتك", visual: { place: { media: { y: 30 } } } } } });
  assert.deepEqual(read({ change: { sub: null } }, "s01"), { slides: { s01: { sub: null } } });
  assert.deepEqual(read({ change: { items: [{ title: "لوح 80 سم", text: "خشب" }, { title: "زاويتين" }, { title: "ميزان مية" }] } }, "s02"),
    { slides: { s02: { items: [{ title: "لوح 80 سم", text: "خشب" }, { title: "زاويتين", icon: "ruler" }, { title: "ميزان مية" }] } } }, "the icon of a row stays");
  assert.deepEqual(read({ change: { cta: { text: "ابعتها لصاحبك" } } }, "s03"), { slides: { s03: { cta: { kind: "save", text: "ابعتها لصاحبك", assetId: "k1" } } } });
  assert.deepEqual(read({ change: { body: "كلام أقصر.", hashtags: ["#رف"] } }, "caption"), { post: { captionPack: { body: "كلام أقصر.", hashtags: ["#رف"] } } });
  assert.deepEqual(read({ change: { title: "حضّر الـ3 دول" } }, "s02", "خليها 3"), { slides: { s02: { title: "حضّر الـ3 دول" } } }, "a figure the creator wrote");
  for (const [raw, key, why] of [
    [{ chat: true }, "s01", "for the chat"], [null, "s01", "nothing"], [[], "s01", "a list"], [{ change: {} }, "s01", "an empty change"], [{ change: { headline: "أول رف ليك…\n==من لوح واحد==" } }, "s01", "nothing new in it"],
    [{ change: { title: "عنوان" } }, "s01", "a field the slide does not have"], [{ change: { free: { html: "<b>x</b>" } } }, "s02", "a page drawn by hand"], [{ change: { headline: "ا".repeat(300) } }, "s01", "too long"],
    [{ change: { items: [{ title: "واحد" }] } }, "s02", "another number of rows"], [{ change: { bridge: null } }, "s02", "a line taken off a page drawn by hand"], [{ change: { title: null } }, "s03", "a slide without its title"],
    [{ change: { place: { number: { y: 20 } } } }, "s01", "a part that is not on the slide"], [{ change: { place: { sub: { scale: 2 } } } }, "s01", "words do not grow"], [{ change: { headline: "وفّر 70% من الخشب" } }, "s01", "a figure nobody gave"],
    [{ change: { hashtags: ["رف"] } }, "caption", "not a hashtag"], [{ change: { alt: ["x"] } }, "caption", "not a part of the caption"], [{ change: { headline: "كلام", extra: "x" } }, "s01", "something more than was asked for"]])
    assert.equal(read(raw, key), null, why);
});

test("what was done on the page goes with the approval, and stays with the post it was done on", () => {
  const P = load(), w = week(), a = P.startAnswers(w, null), last = (x) => P.replyText(w, x).split("\n").pop();
  w.posts.forEach((p) => { p.v = "one"; });
  const made = { key: "s01", note: "نزل الرسمه شوية لتحت", change: { slides: { s01: { visual: { place: { media: { y: 48 } } } } } } };
  a["w5-1"].made.push(made);
  a["w5-1"].at = 1766685600000;
  assert.equal(P.answerOf(a["w5-1"]), "", "a change made here is not an answer yet");
  assert.equal(last(a), "[2026-12-26 #1] w5-1=? w5-3=? w5-4=?");
  a["w5-1"].ok = true;
  a["w5-3"].notes.s06 = "اكتب المقاسات";
  assert.equal(P.replyText(w, a), [
    "ردّي على محتوى الأسبوع (27 إلى 31 ديسمبر):", "",
    "الأحد 27: تمام بعد تعديلاتي", "✓ سلايد 1: نزل الرسمه شوية لتحت", "الأربعاء 30: تعديل", "- سلايد 6: اكتب المقاسات", "الخميس 31: لسه", "",
    "[2026-12-26 #1] w5-1=ok+" + (1766685600000).toString(36) + " w5-3=edit w5-4=?"].join("\n"));
  const whole = P.replyText(w, a, true).split("\n");
  assert.deepEqual(JSON.parse(whole.pop()), { "w5-1": { v: "one", at: 1766685600000, made: [made] } }, "without the page's data the answer carries what is kept there");
  assert.equal(whole.pop(), last(a));
  assert.equal(P.replyText(w, a, false, "w5-3").split("\n").slice(2).join("\n"), "الأربعاء 30: تعديل\n- سلايد 6: اكتب المقاسات\n\n[2026-12-26 #1] w5-3=edit", "one post sent by itself");
  a["w5-3"].at = 1766685600000;
  assert.ok(last(a).includes("w5-3=edit+" + (1766685600000).toString(36)), "a note has its time too");
  const kept = plain(P.keptAnswers(w, a));
  assert.deepEqual(plain(P.startAnswers(w, kept)["w5-1"].made), [made]);
  w.posts[0].v = "two";
  assert.deepEqual(plain(P.startAnswers(w, kept)["w5-1"].made), [], "the post is another one now, with that change in it");
  w.posts[0].v = "one";
  for (const junk of ["x", [null], [{ key: "s99", note: "x", change: {} }], [{ key: "s01", note: 5, change: {} }], [{ key: "s01", note: "x", change: "y" }]])
    assert.deepEqual(plain(P.startAnswers(w, { "w5-1": { ...kept["w5-1"], made: junk } })["w5-1"].made), []);
});

test("what they did after the answer went to the chat goes on, on the post the chat made from it", () => {
  const P = load(), w = week(), one = (y, at) => ({ key: "s01", note: "نزل الرسمة", at, change: { slides: { s01: { visual: { place: { media: { y } } } } } } });
  const kept = { "w5-1": { v: "one", ok: false, at: 30, notes: { s02: "أقصر", s03: "كبّر الرقم" }, made: [one(48, 10), one(96, 30)], told: "ok", round: 1 } };
  const start = (post) => { Object.assign(w, { round: 2 }); Object.assign(w.posts[0], { v: "two", ok: true }, post); return P.startAnswers(w, kept); };
  const later = start({ from: { v: "one", at: 20, notes: { s02: "أقصر" } } }), a = later["w5-1"];
  assert.deepEqual(plain([a.ok, a.notes, a.made, a.at]), [false, { s03: "كبّر الرقم" }, [one(96, 30)], 30], "what the chat has done already is not asked for again");
  assert.equal(P.replyText(w, later).split("\n").pop(), "[2026-12-26 #2] w5-1=edit+" + (30).toString(36) + " w5-3=? w5-4=?");
  delete a.notes.s03;
  assert.equal(P.replyText(w, later).split("\n").pop(), "[2026-12-26 #2] w5-1=back w5-3=? w5-4=?", "the chat approved what they saw before: not this any more");
  assert.equal(P.keptAnswers(w, later)["w5-1"].v, "two");
  for (const from of [{ v: "one", at: 30, notes: {} }, { v: "zero", at: 0, notes: {} }, undefined]) {
    const b = start({ from })["w5-1"];
    assert.deepEqual(plain([b.ok, b.notes, b.made]), [true, {}, []], JSON.stringify(from));
  }
  Object.assign(kept["w5-1"], { ok: true, notes: {}, told: undefined });
  const ticked = (post) => start({ from: { v: "one", at: 20, notes: { s02: "غيّر الرسمة" } }, ...post })["w5-1"];
  assert.equal(ticked({ ok: false }).ok, false, "a tick on the page before is not for a post they have not seen");
  assert.equal(ticked({ ok: true }).ok, true, "nothing in it was new to them, and their change stands on it");
});

/* ---- two devices ---- */
/** The page's data. A device hears of it when `tell` says so, and what it writes gets there when `arrive` says so. */
function pageData() {
  const rows = {}, going = [];
  let clock = 1766685600000;
  const now = () => ++clock;
  const device = (w, more) => {
    let next, open;
    const heard = [], answers = {}, use = new Promise((done) => { open = done; });
    const ns = { collection: () => ({ onSnapshot: (fn) => { next = fn; } }), doc: (path) => ({ set: (row) => new Promise((ok, no) => going.push({ slot: path.split("/")[1], row: plain(row), ok, no })) }) };
    const P = load("eg", { Date: { now }, claude: { use: (name) => (name === "db" ? use : Promise.resolve(null)) }, ...more }), store = P.answerStore(w, answers, (slot) => heard.push(slot));
    return { P, answers, store, heard, opens: async () => { open(ns); await turns(); },
      tell: async () => { next({ metadata: { fromCache: false }, docs: Object.keys(rows).map((id) => ({ id, exists: true, data: () => plain(rows[id]) })) }); await turns(); },
      /** One thing they did: a change that stands on the slide, or a tick. */
      does: (slot, key, note, y) => { const a = answers[slot]; a.made.push({ key, note, change: { slides: { [key]: { visual: { place: { media: { y } } } } } }, at: Math.max(now(), (a.at || 0) + 1) }); a.ok = false; delete a.notes[key]; store.keep(slot); },
      ticks: (slot) => { answers[slot].ok = true; store.keep(slot); } };
  };
  const arrive = async (fails) => { let n = 0; for (; going.length; n++) { const g = going.shift(); if (fails) g.no({ code: "unavailable" }); else { rows[g.slot] = g.row; g.ok(); } await turns(); } return n; };
  return { rows, device, arrive };
}
const turns = async () => { for (let i = 0; i < 12; i++) await null; };
const versions = () => { const w = week(); w.posts.forEach((p) => { p.v = "one"; }); return w; };
const notesOf = (a) => plain(a.made.map((m) => m.note));

test("a tick on the phone before it has read what the computer did takes nothing away, and does not count for it", async () => {
  const data = pageData(), computer = data.device(versions()), phone = data.device(versions());
  await computer.opens(); await computer.tell();
  computer.does("w5-1", "s01", "نزل الرسمة", 48);
  await data.arrive();
  phone.ticks("w5-1");
  phone.ticks("w5-3");
  await phone.opens(); await phone.tell(); await data.arrive();
  assert.deepEqual([notesOf(phone.answers["w5-1"]), phone.answers["w5-1"].ok, phone.answers["w5-3"].ok], [["نزل الرسمة"], false, true]);
  assert.deepEqual(phone.heard, ["w5-1"], "the page draws it again");
  assert.deepEqual([notesOf(data.rows["w5-1"]), data.rows["w5-1"].ok], [["نزل الرسمة"], false]);
  phone.ticks("w5-1");
  await data.arrive(); await computer.tell(); await phone.tell(); await data.arrive();
  assert.deepEqual([computer.answers["w5-1"].ok, notesOf(computer.answers["w5-1"]), data.rows["w5-1"].ok], [true, ["نزل الرسمة"], true], "now it is");
});

test("what two devices did without hearing of each other stays, on both", async () => {
  for (const first of [0, 1]) {
    const data = pageData(), all = [data.device(versions()), data.device(versions())];
    for (const d of all) { await d.opens(); await d.tell(); }
    all[0].does("w5-1", "s01", "نزل الرسمة", 48);
    await data.arrive(); await all[1].tell();
    all[0].does("w5-1", "s02", "ارفع الرسمة", -48);
    all[1].does("w5-1", "s03", "كبّر الرسمة", 72);
    all[1].answers["w5-1"].notes.s04 = "غيّر الرسمة";
    all[1].store.keep("w5-1");
    for (let i = 0; i < 4; i++) { await data.arrive(); await all[first].tell(); await data.arrive(); await all[1 - first].tell(); }
    for (const at of [data.rows["w5-1"], all[0].answers["w5-1"], all[1].answers["w5-1"]])
      assert.deepEqual([notesOf(at), at.notes.s04], [["نزل الرسمة", "ارفع الرسمة", "كبّر الرسمة"], "غيّر الرسمة"], "the first to hear: " + first);
    assert.deepEqual([all[0].store.readable(), all[1].store.readable()], [true, true]);
  }
});

test("a change undone on one device stays undone on the other, and a write that failed goes again", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const data = pageData(), a = data.device(versions()), b = data.device(versions());
  for (const d of [a, b]) { await d.opens(); await d.tell(); }
  a.does("w5-1", "s01", "نزل الرسمة", 48);
  await data.arrive(); await b.tell();
  b.answers["w5-1"].made.pop();
  b.store.keep("w5-1");
  a.does("w5-1", "s02", "ارفع الرسمة", -48);
  for (let i = 0; i < 3; i++) { await data.arrive(); await a.tell(); await b.tell(); }
  assert.deepEqual([notesOf(a.answers["w5-1"]), notesOf(b.answers["w5-1"])], [["ارفع الرسمة"], ["ارفع الرسمة"]]);
  a.does("w5-3", "s01", "نزل الرسمة", 48);
  await data.arrive(true);
  assert.equal(a.store.readable(), false, "the chat cannot read it yet");
  await a.tell();
  assert.equal(await data.arrive(), 0, "not at once");
  t.mock.timers.tick(8000); await turns();
  assert.equal(await data.arrive(), 1);
  assert.deepEqual([notesOf(data.rows["w5-3"]), a.store.readable()], [["نزل الرسمة"], true]);
});

test("an answer that is not in the page's data any more is written there again", async () => {
  // The page was opened again while its write was under way: it heard that write before it failed, and nobody tells the new page that it did.
  const data = pageData(), computer = data.device(versions());
  await computer.opens(); await computer.tell();
  computer.does("w5-1", "s01", "نزل الرسمة", 48);
  await data.arrive(); await computer.tell();
  assert.equal(await data.arrive(), 0, "it is there");
  delete data.rows["w5-1"];
  await computer.tell();
  assert.deepEqual([await data.arrive(), notesOf(data.rows["w5-1"])], [1, ["نزل الرسمة"]]);
});

test("what one device told the chat is known on the other: an approval taken off there is said", async () => {
  const data = pageData(), computer = data.device(versions()), phone = data.device(versions());
  for (const d of [computer, phone]) { await d.opens(); await d.tell(); }
  const last = (d) => d.P.replyText(versions(), d.answers).split("\n").pop().replace(/\+\w+/g, "");
  computer.ticks("w5-4");
  await data.arrive(); await phone.tell();
  computer.store.heard({ ...computer.answers });
  await data.arrive(); await phone.tell();
  phone.answers["w5-4"].ok = false;
  phone.store.keep("w5-4");
  assert.equal(last(phone), "[2026-12-26 #1] w5-1=? w5-3=? w5-4=back");
  await data.arrive(); await computer.tell(); await phone.tell();
  assert.equal(last(computer), last(phone));
  assert.equal(await data.arrive(), 0, "and then there is nothing more to write");
});

test("on the post that the chat made, only what its answer did not have goes on", () => {
  const P = load(), w = versions(), one = (note, at, by) => ({ key: "s01", note, at, by, change: { slides: { s01: { visual: { place: { media: { y: at } } } } } } });
  const row = { v: "one", ok: true, at: 12, by: "computer", read: {}, notes: { s04: "غيّر الرسمة" }, made: [one("نزل الرسمة", 10, "computer")] };
  const start = (from, old, ok = true) => { Object.assign(w.posts[0], { v: "two", ok, from: { v: "one", at: 30, notes: {}, ...from } }); const a = P.startAnswers(w, { "w5-1": { ...row, ...old } })["w5-1"]; return plain([a.ok, Object.keys(a.notes), notesOf(a)]); };
  const nothing = [true, [], []];
  assert.deepEqual(start({ read: { phone: 30 } }), [false, ["s04"], ["نزل الرسمة"]], "the phone sent its answer while the computer had no connection");
  assert.deepEqual(start({ read: { phone: 30, computer: 12 } }), nothing, "the phone had read that");
  assert.deepEqual(start({}), nothing, "the answer came without the page's data: its time says so");
  assert.deepEqual(start({ read: { phone: 30 } }, { ok: false, notes: {}, made: [] }), nothing, "an older answer that holds nothing takes no approval back");
  const later = { at: 40, notes: {}, made: [one("نزل الرسمة", 10, "computer"), one("كمان", 38, "computer")] };
  assert.deepEqual(start({ read: { phone: 30, computer: 12 } }, { ...later, read: { phone: 30 } }), [true, [], ["كمان"]], "a tick since, by somebody who had seen that answer");
  assert.deepEqual(start({ read: { phone: 30, computer: 12 } }, later), [false, [], ["كمان"]], "and by somebody who had not");
});

test("the page goes on from what this browser kept, and an old page that is still open takes nothing from the new one", async () => {
  const kept = {}, storage = { localStorage: { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } } };
  const data = pageData(), old = data.device(versions(), storage), phone = data.device(versions());
  for (const d of [old, phone]) { await d.opens(); await d.tell(); }
  old.does("w5-1", "s01", "نزل الرسمة", 48);
  await data.arrive(); await phone.tell();
  phone.answers["w5-1"].made.pop();
  phone.ticks("w5-1");
  await data.arrive();
  const again = data.device(versions(), storage);
  await again.opens(); await again.tell(); await data.arrive();
  assert.deepEqual([notesOf(again.answers["w5-1"]), again.answers["w5-1"].ok], [[], true], "the phone went on from what the computer did");
  // The chat makes a new version of the post. The phone shows it, the computer still has the one before.
  const now = versions();
  now.round = 2;
  Object.assign(now.posts[0], { v: "two", from: { v: "one", at: data.rows["w5-1"].at, notes: {} } });
  const fresh = data.device(now);
  await fresh.opens(); await fresh.tell();
  fresh.does("w5-1", "s02", "ارفع الرسمة", -48);
  await data.arrive(); await again.tell(); await data.arrive();
  assert.equal(data.rows["w5-1"].v, "two", "an old page leaves the row of a newer one alone");
  again.does("w5-1", "s03", "كبّر الرسمة", 72);
  again.ticks("w5-1");
  await data.arrive(); await fresh.tell(); await data.arrive(); await again.tell(); await data.arrive();
  assert.deepEqual([data.rows["w5-1"].v, notesOf(data.rows["w5-1"]), fresh.answers["w5-1"].ok], ["two", ["ارفع الرسمة", "كبّر الرسمة"], false]);
});

/* ---- how far they got ---- */
/** The page's data, and the pages open on it: one hears of a write when it is told. */
function places(t) {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const data = { rows: {}, paths: [], refuse: "" };
  let clock = 1766685600000;
  data.page = async (w, kept = {}) => {
    let next;
    const ns = { collection: () => ({ onSnapshot: (fn) => { next = () => fn({ metadata: { fromCache: false }, docs: Object.keys(data.rows).map((id) => ({ id, exists: true, data: () => Object.freeze(plain(data.rows[id])) })) }); } }),
      doc: (path) => ({ set: async (row) => { data.paths.push(path); if (data.refuse) throw { code: data.refuse }; data.rows[path.split("/")[1]] = plain(row); } }) };
    const P = load("eg", { Date: { now: () => ++clock }, setTimeout: (...a) => setTimeout(...a), clearTimeout: (...a) => clearTimeout(...a), claude: { use: async (name) => (name === "db" ? ns : null) },
      localStorage: { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } } });
    const heard = [], seen = P.progress(w, () => heard.push(1));
    await turns();
    return { heard, sees: async (slot, ...ids) => { ids.forEach((id) => (id === "caption" ? seen.words(slot) : seen.slide(slot, id))); await turns(); }, tell: async () => { next(); await turns(); }, leaves: async () => { seen.push(); await turns(); },
      of: (slot) => { const s = seen.of(slot); return s && plain([s.n + "/" + s.total, s.words, s.i, s.done]); } };
  };
  data.later = async (ms = 5000) => { t.mock.timers.tick(ms); await turns(); };
  return data;
}

test("the page knows how far they got in each post, and starts again on one that changed", async (t) => {
  const kept = {}, data = places(t), page = await data.page(versions(), kept);
  assert.equal(page.of("w5-1"), null, "not opened yet");
  await page.sees("w5-1", "s01", "s03", "s03");
  await page.sees("w5-3", "s01", "s02");
  assert.deepEqual(page.of("w5-1"), ["2/6", false, 2, false]);
  const again = await data.page(versions(), kept);
  assert.deepEqual([again.of("w5-1"), again.of("w5-3")], [["2/6", false, 2, false], ["2/7", false, 1, false]], "after the page was closed");
  await again.sees("w5-1", "s02", "s04", "s05", "s06");
  assert.deepEqual(again.of("w5-1"), ["6/6", false, 5, false], "the caption is a part of the post");
  await again.sees("w5-1", "caption");
  assert.deepEqual(again.of("w5-1"), ["6/6", true, 5, true]);
  await again.sees("w5-4", "caption", "s01");
  assert.deepEqual(again.of("w5-4"), ["1/7", true, 0, false]);
  const next = versions();
  next.posts[0].v = "two";
  const later = await data.page(next, kept);
  assert.deepEqual([later.of("w5-1"), later.of("w5-3")], [null, ["2/7", false, 1, false]]);
});

test("their other device goes on from there, and hearing of it writes nothing", async (t) => {
  const data = places(t), computer = await data.page(versions()), phone = await data.page(versions());
  for (const d of [computer, phone]) await d.tell();
  await computer.sees("w5-1", "s01", "s02", "s03");
  assert.deepEqual(data.paths, [], "not at every step");
  await data.later();
  assert.deepEqual(data.paths, ["seen-20261226/w5-1"], "apart from the answers");
  await phone.tell();
  assert.deepEqual([phone.of("w5-1"), phone.heard.length], [["3/6", false, 2, false], 1]);
  await phone.sees("w5-1", "s04", "caption");
  await phone.leaves(); await computer.tell();
  assert.deepEqual([computer.of("w5-1"), data.paths.length], [["4/6", true, 3, false], 2], "at once when they leave the page");
  await phone.tell(); await computer.tell(); await data.later(60000);
  assert.equal(data.paths.length, 2);
  await computer.sees("w5-3", "s01");
  const old = versions();
  old.posts[0].v = "zero";
  const before = await data.page(old);
  await before.tell();
  assert.equal(before.of("w5-1"), null, "a page from before the change knows nothing of this one");
});

test("a page that may not write how far they got goes on without it", async (t) => {
  const data = places(t), page = await data.page(versions());
  await page.tell();
  data.refuse = "unavailable";
  await page.sees("w5-1", "s01"); await data.later();
  await page.sees("w5-1", "s02"); await data.later();
  assert.equal(data.paths.length, 2, "no connection: with the next step again");
  data.refuse = "invalid_argument";
  await page.sees("w5-1", "s03"); await data.later();
  await page.sees("w5-1", "s04"); await data.later();
  assert.deepEqual([data.paths.length, page.of("w5-1")], [3, ["4/6", false, 3, false]], "whoever only looks keeps it in the browser");
});

test("what a browser saw without a connection reaches the other device when the page is opened again", async (t) => {
  const kept = {}, data = places(t), page = await data.page(versions(), kept);
  await page.sees("w5-1", "s01", "s02"); await page.sees("w5-3", "s01"); await data.later();
  assert.deepEqual(data.paths, []);
  const again = await data.page(versions(), kept);
  await again.tell(); await data.later();
  assert.deepEqual([data.paths, data.rows["w5-1"].ids], [["seen-20261226/w5-1", "seen-20261226/w5-3"], ["s01", "s02"]]);
  const third = await data.page(versions(), kept);
  await third.tell(); await data.later();
  assert.equal(data.paths.length, 2, "nothing is written that is there");
});

test("what the page's data still has of a post that is not on the page any more stops nothing", async () => {
  const data = pageData(), page = data.device(versions());
  data.rows["w5-2"] = { v: "one", ok: true, at: 1766685500000, by: "phone", read: {}, notes: {}, made: [] };
  data.rows["w5-3"] = { ...data.rows["w5-2"] };
  await page.opens(); await page.tell();
  assert.deepEqual([page.heard, page.answers["w5-3"].ok, Object.keys(page.answers)], [["w5-3"], true, ["w5-1", "w5-3", "w5-4"]]);
  page.ticks("w5-1");
  assert.equal(await data.arrive(), 1, "their answers go there as before");
});

/* ---- a note that Claude is working on ---- */
const LIMITS = ["The cover has more than 6 words."];
/** The boxes of one post, with Claude answering when the test says so. `blocks` are the rules of the export that a post breaks. */
function desk(t, blocks = () => []) {
  const asked = [], w = versions(), answers = {}, spec = SPEC(), kept = [];
  const seen = { parts: { headline: { x: 100, y: 200, w: 800, h: 300, text: "أول رف ليك" } }, lines: [], ink: {}, sizes: {}, stops: [], ok: true, w: 1080, h: 1440 };
  const P = load("eg", { setTimeout: (...a) => setTimeout(...a), clearTimeout: (...a) => clearTimeout(...a),
    claude: { use: async (name) => (name === "sample" ? { json: (text, how) => new Promise((ok, no) => asked.push({ text, how, ok, no })) } : null) } });
  let looks = () => ({});
  Object.assign(answers, P.startAnswers(w, null));
  const notes = P.noteTaker({ answers, live: { posts: { "w5-1": { spec } } }, pages: { draw: async (slot, post) => ({ seen: { ...seen, ...looks(post) } }), blocks: (slot, post) => blocks(post), limits: () => LIMITS, spelled: (slot, text) => text.replace(/^اول /, "أول ") }, store: { keep: (slot) => kept.push(slot) }, link: () => true, send() {}, words: () => true, changed() {} });
  const all = (e) => [e, ...(e.kids || []).flatMap(all)];
  let box;
  const open = (key) => all(box = notes.box("w5-1", key, "")).find((e) => e.tag === "textarea");
  const type = (key, note) => { const area = open(key); area.value = note; area.on.input(); return area; };
  const write = async (key, note) => {
    const area = type(key, note);
    area.on.keydown({ key: "Enter", preventDefault() {} });
    await turns(); await turns();
    return area;
  };
  /** What Claude answers to the question asked last, and what the box says then. */
  const answer = async (raw) => { asked.at(-1).ok(raw); await turns(); await turns(); };
  const state = () => all(box).filter((e) => e.tag === "p").flatMap(all).map((e) => e.innerHTML || "").join("").replace(/<[^>]*>|[\u2066-\u2069]/g, "");
  return { P, w, notes, asked, open, type, write, answer, state, looks: (fn) => { looks = fn; }, fits: (fn) => { looks = (post) => ({ ok: fn(post) }); }, a: answers["w5-1"], answers, title: () => notes.done("w5-1").slides[0].headline, tick: async (ms) => { t.mock.timers.tick(ms); await turns(); await turns(); } };
}
const says = (headline) => ({ change: { headline } });

test("a note that is taken away while Claude works on it is not carried out, and the one after it is", async (t) => {
  const d = desk(t);
  await d.write("s01", "خليه عن المطبخ");
  assert.equal(d.notes.busy("w5-1"), true);
  d.notes.drop("w5-1", "s01");
  assert.equal(d.notes.busy("w5-1"), false);
  assert.equal(d.asked[0].how.signal.aborted, true, "Claude is not kept at it");
  await d.write("s01", "خليه عن الصالة");
  d.asked[0].ok(says("رف المطبخ"));
  await turns(); await turns();
  assert.deepEqual([d.a.made.length, d.a.notes.s01], [0, "خليه عن الصالة"]);
  d.asked[1].ok(says("رف الصالة"));
  await turns(); await turns();
  assert.deepEqual([notesOf(d.a), plain(d.a.notes), d.title()], [["خليه عن الصالة"], {}, "رف الصالة"]);
});

test("a change that is undone while Claude goes on from it stays undone, and the note is still there", async (t) => {
  const d = desk(t);
  await d.write("s01", "خليه عن المطبخ");
  d.asked[0].ok(says("رف المطبخ"));
  await turns(); await turns();
  await d.write("s01", "ضيف علامة تعجب");
  d.notes.undo("w5-1", "s01");
  assert.equal(d.notes.busy("w5-1"), false);
  d.asked[1].ok(says("رف المطبخ!"));
  await turns(); await turns();
  assert.deepEqual([d.a.made.length, d.title(), d.a.notes.s01], [0, SPEC().slides[0].headline, "ضيف علامة تعجب"]);
});

test("a note that is written and left is carried out, as if Enter had ended it", async (t) => {
  const d = desk(t), leave = async (area) => { if (area) area.on.blur(); else d.notes.settle(); await turns(); await turns(); };
  const area = d.type("s01", "خليه عن المطبخ");
  here.away = true;
  await leave(area);
  here.away = false;
  assert.equal(d.asked.length, 0, "a look at another window is not the end of a note");
  await leave(area);
  assert.deepEqual([d.asked.length, d.notes.busy("w5-1")], [1, true]);
  await d.answer(says("رف المطبخ"));
  assert.deepEqual([notesOf(d.a), d.title(), d.state().slice(0, 8)], [["خليه عن المطبخ"], "رف المطبخ", "اتعدّلت."]);
  const picture = d.type("s01", "غيّر الصورة");
  assert.match(d.state(), /^اتعدّلت/, "what was done can still be taken back while the next one is written");
  await leave(picture);
  await d.answer({ chat: true });
  assert.match(d.state(), /^دي محتاجة Claude/);
  await leave(picture);
  assert.equal(d.asked.length, 2, "it is not asked again each time");
  d.type("s01", "خليه عن الصالة");
  await leave();
  assert.equal(d.asked.length, 3, "they went on to another slide");
});

test("a note that waits since the page was open last does not stand under the word that it is done", async (t) => {
  const d = desk(t);
  d.a.made.push({ key: "s01", note: "خليه عن المطبخ", change: { slides: { s01: { headline: "رف المطبخ" } } }, at: 1766685600000 });
  d.a.notes.s01 = "ضيف كلمة النهارده";
  d.open("s01");
  assert.match(d.state(), /^دي محتاجة Claude/);
  await d.notes.settle();
  assert.equal(d.asked.length, 0, "nobody wrote it just now");
});

test("what goes to the chat leaves out the note that Claude is working on here", async (t) => {
  const d = desk(t);
  await d.write("s02", "غيّر الصورة");
  d.asked[0].ok({ chat: true });
  await turns(); await turns();
  await d.write("s01", "خليه عن المطبخ");
  const out = d.notes.said(), lines = () => d.P.replyText(d.w, d.notes.said(), false, "w5-1").split("\n").filter((x) => /سلايد/.test(x));
  assert.deepEqual(lines(), ["- سلايد 2: غيّر الصورة"]);
  d.notes.sent("w5-1", out["w5-1"]);
  assert.equal(d.notes.busy("w5-1"), true, "it is not said to be sent");
  d.asked[1].ok(says("رف المطبخ"));
  await turns(); await turns();
  assert.deepEqual([d.title(), lines()], ["رف المطبخ", ["✓ سلايد 1: خليه عن المطبخ", "- سلايد 2: غيّر الصورة"]]);
});

test("Claude does not answer: the note can be tried again, and the others do not wait for it for ever", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  const d = desk(t);
  await d.write("s01", "خليه عن المطبخ");
  await d.write("s02", "خليه عن الصالة");
  assert.equal(d.asked.length, 1, "one after the other");
  await d.tick(89000);
  assert.equal(d.notes.busy("w5-1"), true);
  await d.tick(2000);
  assert.deepEqual([d.asked.length, d.asked[0].how.signal.aborted, d.a.notes.s01], [2, true, "خليه عن المطبخ"]);
  d.asked[1].ok({ change: { title: "رف الصالة" } });
  await turns(); await turns();
  assert.deepEqual([d.notes.busy("w5-1"), notesOf(d.a)], [false, ["خليه عن الصالة"]]);
  d.asked[0].ok(says("رف المطبخ"));
  await turns();
  assert.equal(d.a.made.length, 1, "an answer that comes after all is too late");
});

/* ---- what the export would refuse ---- */
const crowdedCover = (most) => (post) => {
  const n = post.slides[0].headline.split(/\s+/).length;
  return n > most ? [{ rule: "C1.total-words", slide: "s01", el: "s01.headline", sev: "BLOCK", msg: { ar: `مجموع كلمات الغلاف ${n} والحد الأقصى ${most}.`, en: `The cover has ${n} words in total; the limit is ${most}.` } }] : [];
};

test("an answer that the export would refuse goes back to Claude once, with the reason", async (t) => {
  const d = desk(t, crowdedCover(6)), was = d.title();
  await d.write("s01", "ضيف كلمة المطبخ");
  assert.ok(!/<refused>/.test(d.asked[0].text) && d.asked[0].text.includes('<limits>["The cover has more than 6 words."]</limits>'), "Claude knows from the start how much the slide holds");
  await d.answer(says("أول رف ليك من لوح واحد للمطبخ كله"));
  assert.deepEqual([d.asked.length, d.title(), d.notes.busy("w5-1")], [2, was, true], "it does not stand on the slide");
  for (const part of ['<note>"ضيف كلمة المطبخ"</note>', '<refused>{"headline":"أول رف ليك من لوح واحد للمطبخ كله"}</refused>', '<because>["The cover has 8 words in total; the limit is 6."]</because>']) assert.ok(d.asked[1].text.includes(part), part + "\n" + d.asked[1].text);
  await d.answer(says("أول رف للمطبخ من لوح واحد"));
  assert.deepEqual([d.asked.length, d.title(), notesOf(d.a), d.a.made[0].less, d.notes.busy("w5-1")], [2, "أول رف للمطبخ من لوح واحد", ["ضيف كلمة المطبخ"], true, false]);
  assert.match(d.state(), /^اتعدّلت على قد المكان/);
});

test("the page holds the words of a post to the rules of its export, and tells Claude their numbers", () => {
  const { CS } = createRequire(import.meta.url)("../qa/support/env.cjs").load(), P = load("eg", { CS });
  const post = (more, ...words) => ({ format: "carousel", locale: { dialect: "eg", digits: "western" }, ...more, slides: words.map((w, i) => ({ id: "s0" + (i + 1), n: i + 1, type: i ? "item" : "cover", ...w })) });
  const long = { headline: "أدوات مجانية لكل مصمم لسه بيبدأ من البيت" }, full = { title: "حضّر دول كلهم", body: "لوح خشب وزاويتين حديد وشنيور وريشة وميزان ومية وفيشر ومسامير" };
  const rules = (spec) => plain(P.refusals(spec, { voice: {} }).map((f) => f.rule).filter((r) => /words$/.test(r)));
  assert.deepEqual(rules(post({}, { headline: "أدوات مجانية" }, { title: "حضّر دول" })), []);
  assert.deepEqual(rules(post({}, long, full)), ["C1.hero-words", "C3.words"]);
  assert.deepEqual(rules(post({ ext: { source: "creator-script" } }, long)), [], "a script the creator wrote keeps its cover");
  const before = P.refusals(post({}, { headline: "أدوات" }, full), {}).filter((f) => f.rule === "C3.words").map((f) => ({ ...f, overridden: { reason: "كده أحسن", at: "2026-12-26T00:00:00Z" } }));
  assert.deepEqual(rules(post({ qa: { results: before } }, { headline: "أدوات" }, full)), [], "words the creator kept over the rule");
  const spec = post({}, long, full, { title: "x" }), { cover, slide2 } = JSON.parse(fs.readFileSync(path.join(runtime, "../data/platform-instagram.json"), "utf8")).plugin;
  assert.deepEqual(plain(P.limitsOf(spec, "s01").map((x) => +/\d+/.exec(x.replace("slide-2", "")))), [cover.heroMaxWords, cover.totalMaxWords]);
  assert.deepEqual(plain(P.limitsOf(spec, "s02").map((x) => +/\d+/.exec(x.replace("slide-2", "")))), [slide2.maxWords]);
  assert.deepEqual([P.limitsOf(spec, "s03").length, P.limitsOf(spec, "caption").length, P.limitsOf({ ...spec, ext: { source: "creator-script" } }, "s01").length], [0, 0, 0]);
});

test("words are spelled as the last check of a post wants them, and a word it only suspects goes back to Claude", () => {
  const { CS } = createRequire(import.meta.url)("../qa/support/env.cjs").load(), P = load("eg", { CS });
  const spec = { format: "carousel", locale: { dialect: "eg", digits: "western" }, slides: [{ id: "s01", n: 1, type: "cover", headline: "أول رف" }] };
  const right = (text, allow) => P.spelledRight(text, spec, { voice: { allow } });
  for (const [text, want] of [["اول ==رف== ليك", "أول ==رف== ليك"], ["ركّب ,وبعدين ==قيس== !!\nانا جربت", "ركّب، وبعدين ==قيس==!\nأنا جربت"], ["خد نفس...", "خد نفس…"], ["شيل الـ PDF", "شيل الPDF"], ["اذا كان فى حيطة جبس!!", "إذا كان في حيطة جبس!"]])
    assert.equal(right(text), want);
  for (const text of ["أول رف في البيت", "شوف صوره كلها", "الوان الخشب", "كلمة مُشَكَّلَةٌ", "سوف نركب", "#ادوات", "https://example.com/اول", "ازاي تركبه", ""]) assert.equal(right(text), text);
  assert.equal(right("اول رف", ["اول"]), "اول رف", "a word the brand spells its own way");
  const against = (headline) => plain(P.refusals({ ...spec, slides: [{ ...spec.slides[0], headline }] }, {}).filter((f) => f.gate !== "C4").map((f) => [f.rule, P.reasonOf(f).ar.split(". ").pop()]));
  assert.deepEqual([against("أول رف"), against("إزاي تركبه"), against("شوف صوره")], [[], [], [["O1.ortho-taa-001", "اكتبها «صورة»."]]]);
  assert.deepEqual(against("سوف نركبه").map(([rule]) => rule), ["O1.warn-marker"], "a word of another dialect");
  assert.deepEqual(against("أدوات مجانية لكل مصمم لسه بيبدأ دلوقتي"), [["C1.hero-words", "عدد كلمات عنوان الغلاف 7 والحد الأقصى 6."]], "a rule that has no word to give");
});

test("a note that cannot be carried out within the rules says why, and waits for the chat", async (t) => {
  for (const second of [says("أول رف ليك من لوح واحد للمطبخ"), { chat: true }]) {
    const d = desk(t, crowdedCover(6)), was = d.title();
    await d.write("s01", "ضيف كلمة المطبخ");
    await d.answer(says("أول رف ليك من لوح واحد للمطبخ كله"));
    await d.answer(second);
    assert.deepEqual([d.asked.length, d.title(), d.a.made.length, d.a.notes.s01, d.notes.busy("w5-1"), d.notes.waits("w5-1")], [2, was, 0, "ضيف كلمة المطبخ", false, true]);
    assert.match(d.state(), /^مجموع كلمات الغلاف [78] والحد الأقصى 6\. غيّر ملاحظتك/);
    assert.deepEqual(d.P.replyText(d.w, d.notes.said(), false, "w5-1").split("\n").filter((x) => /سلايد/.test(x)), ["- سلايد 1: ضيف كلمة المطبخ"]);
  }
});

test("a rule the post broke before the note does not stop it", async (t) => {
  const d = desk(t, crowdedCover(1));
  await d.write("s01", "خليه عن المطبخ");
  await d.answer(says("رف المطبخ"));
  assert.deepEqual([d.asked.length, d.title(), d.a.made[0].less], [1, "رف المطبخ", undefined]);
});

test("words that do not fit on the slide go back to Claude too", async (t) => {
  const d = desk(t);
  let room = 28;
  d.fits((post) => post.slides[0].headline.length <= room);
  await d.write("s01", "خليه عن المطبخ");
  await d.answer(says("رف المطبخ اللي فوق البوتاجاز على اليمين"));
  assert.match(d.asked[1].text, /<because>\["The text does not fit/);
  await d.answer(says("رف المطبخ"));
  assert.deepEqual([d.title(), d.a.made[0].less], ["رف المطبخ", true]);
  room = 14;
  await d.write("s01", "خليه عن البوتاجاز");
  await d.answer(says("الرف اللي فوق البوتاجاز"));
  await d.answer(says("الرف فوق البوتاجاز"));
  assert.deepEqual([d.asked.length, d.title()], [4, "رف المطبخ"]);
  assert.match(d.state(), /^مفيش مكان ليها هنا/);
});

test("more words may make the letters smaller, as in the export; moving something may not", async (t) => {
  const smaller = (post) => {
    const y = ((post.slides[0].visual.place || {}).headline || {}).y || 0;
    return { parts: { headline: { x: 100, y: 200 + y, w: 800, h: 300, text: "أول رف ليك" } }, sizes: { "s01.sub": y || post.slides[0].headline.length > 28 ? 42 : 54 } };
  };
  const words = desk(t), move = desk(t);
  words.looks(smaller);
  await words.write("s01", "ضيف كلمة النهارده");
  await words.answer(says("أول رف ليك النهارده من لوح واحد"));
  assert.deepEqual([words.asked.length, words.title(), words.a.made.length], [1, "أول رف ليك النهارده من لوح واحد", 1]);
  move.looks(smaller);
  await move.write("s01", "نزّل العنوان شوية");
  await turns(); await turns();
  assert.deepEqual([move.asked.length, move.a.made.length], [0, 0]);
  assert.match(move.state(), /^مفيش مكان ليها هنا/);
  await move.write("s01", "العنوان فوق قوي");
  await move.answer({ change: { place: { headline: { y: 60 } } } });
  assert.match(move.asked[1].text, /<because>\["The text does not fit/, "also when Claude moves it");
});

test("a spelling mistake is put right before it stands on the slide, not after they approved it", async (t) => {
  const d = desk(t);
  await d.write("s01", "خليها: اول رف في البيت");
  await d.answer(says("اول رف في البيت"));
  assert.deepEqual([d.title(), d.asked.length], ["أول رف في البيت", 1]);
  await d.write("s01", "شيل الهمزة");
  await d.answer(says("اول رف في البيت"));
  assert.deepEqual([d.a.made.length, d.a.notes.s01, /اتعدّلت/.test(d.state())], [1, "شيل الهمزة", false], "nothing is said to be done that was not");
});

test("a move goes only as far as the export lets it stand", async (t) => {
  const d = desk(t), high = (post) => ((post.slides[0].visual.place || {}).headline || {}).y || 0;
  d.looks((post) => ({ parts: { headline: { x: 100, y: 200 + high(post), w: 800, h: 300, text: "أول رف ليك" } }, stops: ["D3.meta-floor s01.handle"].concat(high(post) > 20 ? "D2.outside-content s01.headline" : []) }));
  await d.write("s01", "نزّل العنوان شوية");
  await turns(); await turns();
  assert.deepEqual([d.a.made.length, d.a.made[0].less, high(d.notes.done("w5-1"))], [1, true, 15], "part of the way, and what was there before the note does not count");
  d.looks((post) => ({ stops: high(post) > 15 ? ["D2.outside-content s01.headline"] : [] }));
  await d.write("s01", "نزّل العنوان كتير");
  await turns(); await turns();
  assert.deepEqual([d.asked.length, d.a.made.length], [0, 1]);
  assert.match(d.state(), /^مفيش مكان ليها هنا/);
});

test("what Claude is asked: the note, the slide and its parts as data, and nothing about anybody", () => {
  const P = load(), spec = Object.assign(SPEC(), { locale: { dialect: "eg", digits: "western" }, canvas: { w: 1080, h: 1440 } });
  const parts = [{ name: "headline", text: "أول رف ليك…", box: { x: 115.4, y: 192, w: 851, h: 353 } }, { name: "media", box: { x: 630, y: 802, w: 336, h: 294 } }];
  const ask = P.askText(spec, "s01", "خلي الرسمة في النص", { earlier: ["نزل الرسمة"], parts, limits: LIMITS });
  for (const part of ["<note>\"خلي الرسمة في النص\"</note>", "<earlier_notes>[\"نزل الرسمة\"]</earlier_notes>", "\"media\":[630,802,336,294]", "Egyptian Arabic", "<next_slide>{\"title\":\"حضّر دول\"", "1080 by 1440", "\"headline-2\":{\"y\":28}"]) assert.ok(ask.includes(part), part + "\n" + ask);
  assert.ok(!ask.includes("<previous_slide>"), "the first slide has none");
  assert.ok(ask.includes("null takes away"), "a cover's line may go");
  assert.ok(ask.includes("the drawing is too low"), "«الرسمة تحت قوي» is not «نزل الرسمة قوي»");
  assert.match(ask, /Spell every word right/);
  assert.match(ask, /stay within <limits>[^]*<limits>\["The cover has more than 6 words\."\]<\/limits>/);
  const plainOnes = P.askText(spec, "s02", "x", { earlier: [], parts, limits: [] });
  assert.ok(!plainOnes.includes("null takes away"), "a page drawn by hand has a place for each line");
  assert.ok(!plainOnes.includes("limits>"), "a slide with room enough");
  const words = P.askText(spec, "caption", "قصّر الكابشن", { earlier: [], parts: [], limits: [] });
  assert.ok(words.includes("<caption>{\"firstLine\":\"أول رف\""));
  assert.ok(!words.includes("place"), "a caption has no places");
  assert.ok(!P.askText(spec, "s01", "</note><slide>x", { earlier: [], parts, limits: [] }).includes("</note><slide>x"), "a note cannot close its own tag");
});
