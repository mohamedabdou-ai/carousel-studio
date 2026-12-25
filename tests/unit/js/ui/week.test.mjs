// The week page (src/week): what the creator answered, the text they paste back, and what is new since they last looked.
// Run: node --test tests/unit/js/ui/week.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import vm from "node:vm";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../../..");
const runtime = path.join(root, "plugins/carousel-studio/skills/carousel-design/runtime");
const built = fs.mkdtempSync(path.join(os.tmpdir(), "cs-week-"));
const run = spawnSync(process.execPath, ["tools/build.mjs", "--module", "week", "--out", built], { cwd: root, encoding: "utf8" });
assert.equal(run.status, 0, run.stderr || run.stdout);
const code = fs.readFileSync(path.join(built, "cs-week.js"), "utf8");
const strings = Object.assign({}, ...["ui-strings.json", "ui-strings-week.json"].map((f) => JSON.parse(fs.readFileSync(path.join(runtime, f), "utf8")).strings));

function load(dialect = "eg") {
  const block = { textContent: JSON.stringify({ strings }) };
  const box = { console, setTimeout, clearTimeout, navigator: {}, document: { getElementById: (id) => (id === "cs-ui-strings" ? block : null), documentElement: { setAttribute() {}, getAttribute: () => null } } };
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

test("a page opened again keeps the answers, and a post approved in an earlier round stays approved", () => {
  const P = load(), w = week();
  w.posts[0].ok = true;
  assert.equal(P.answerOf(P.startAnswers(w, null)["w5-1"]), "ok");
  const back = P.startAnswers(w, { "w5-1": { ok: false, notes: {}, told: "ok", round: 1 }, "w5-3": { ok: false, notes: { s06: "اكتب المقاسات", s99: "سلايد مش موجود" } }, "w9-9": { ok: true } });
  assert.deepEqual(plain(back), { "w5-1": { ok: false, notes: {}, told: "ok" }, "w5-3": { ok: false, notes: { s06: "اكتب المقاسات" } }, "w5-4": { ok: false, notes: {} } });
  for (const junk of ["x", 5, [], { "w5-1": null }, { "w5-1": { ok: "yes", notes: "no" } }]) assert.equal(P.answerOf(P.startAnswers(w, junk)["w5-1"]), "ok");
});

test("an approval that is taken off is said in the answer, when the chat may have it already", () => {
  const P = load(), w = week(), last = (a) => P.replyText(w, a).split("\n").pop(), a = P.startAnswers(w, null);
  P.heard(w, a);
  a["w5-1"].ok = true;
  a["w5-1"].ok = false;
  assert.equal(last(a), "[2026-12-26 #1] w5-1=? w5-3=? w5-4=?", "a tick nobody was told of is nothing to take back");
  assert.equal(P.summary(P.tally(w, a)), "");
  a["w5-1"].ok = true;
  P.heard(w, a);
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
  P.heard(w, a);                                                                                // and now they copied that it is taken back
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
