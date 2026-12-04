// Deeper conformance of the approval fingerprints: the same answers from Python and JavaScript on text forms, absent/empty/null
// fields, numbers, key order, free-design HTML (the two literal-text parsers against each other) and three synthetic posts.
// Decision, written once in docs/CONTRACT.md 8.4: strings are NFC-normalised by the canonical JSON; tashkeel, tatweel and every other
// character are kept as written, so a change in them is a change in the words (script) or the look (design).
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import test from "node:test";
import { loadPlanner } from "../../plugins/carousel-studio/skills/carousel-design/scripts/plan.mjs";

const scripts = "plugins/carousel-studio/skills/carousel-design/scripts";
const A = loadPlanner().CS.core.approval;
const fixture = name => JSON.parse(readFileSync(`tests/conformance/approval-specs/${name}.json`, "utf8"));
const brand = { handle: "@demo", name: "ديمو", visual: { palette: { accent: "#334455" } } };
const python = (code, input) => {
  const r = spawnSync("python", ["-B", "-c", code, scripts], { input: JSON.stringify(input), encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
};
const pyFingerprints = cases => python([
  "import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs.approval import fingerprint",
  "print(json.dumps([[fingerprint(s,k,b) for k in ('script','design')] for s,b in json.load(sys.stdin)]))"].join("\n"), cases);
const jsFingerprints = cases => cases.map(([s, b]) => ["script", "design"].map(k => A.fingerprint(s, k, b)));
const plain = v => JSON.parse(JSON.stringify(v));

const snippets = [
  '<div class="f-root"><h2 data-field="title"></h2><p>نص ثابت</p></div>',
  "<p>a &amp; b &lt;c&gt; &quot;d&quot; &#39;e&#39; &#x41;&#66;</p>",
  "<p>before<!-- hidden <b>not text</b> -->after</p>",
  '<span title="attribute text">visible</span>',
  "<p>one   two\n\tthree</p>",
  "<p>nested <b>bold <i>italic</i> tail</b> end</p>",
  '<div data-field="body"><p>skipped</p></div><p>kept</p>',
  "<script>var x = '<p>code</p>';</script><p>after script</p>",
  "<style>.a{color:red}</style><p>after style</p>",
  "<p>line<br>break<br/>again</p>",
  "<img src=x alt='alt text'><p>after image</p>",
  "<ul><li>واحد</li><li>اثنين</li></ul>",
  "<p>مع&nbsp;مسافة&nbsp;ثابتة</p>",
  "<p>stray < sign and 5 > 3</p>",
  "<div>unclosed <b>bold text",
  "</p><p>orphan end tag</p>",
  '<a href="x?a=1&b=2" data-note=\'single\'>link text</a>',
  "<p>  padded  </p>   <p>second</p>",
  '<div DATA-FIELD="title">upper case attribute</div><p>kept</p>',
  "<p>e&hellip;f &mdash; g &copy; h</p>",
  "<table><tr><td>cell one</td><td>cell two</td></tr></table>"
];

test("the two free-design parsers read the same literal text on twenty-one snippets", () => {
  const slides = snippets.map(html => ({ free: { html } }));
  const py = python(["import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs import text",
    "print(json.dumps([text.free_text(s) for s in json.load(sys.stdin)], ensure_ascii=False))"].join("\n"), slides);
  slides.forEach((s, i) => assert.deepEqual(plain(A.freeText(s.free.html)), py[i], snippets[i]));
});

test("text forms, empty and missing fields, numbers and key order agree between the engines", () => {
  const base = fixture("ready-script"), cases = [];
  const add = change => { const s = structuredClone(base); change(s); cases.push([s, brand]); };
  add(s => { s.slides[1].free.html = s.slides[1].free.html.replace("hidden", "other hidden words"); });
  add(s => { s.slides[0].headline = "عدّل ==ملف Google== بـClaude"; });
  add(s => { s.slides[1].title = "أ" + "\u0654".normalize("NFD"); });
  add(s => { s.captionPack.body = "\u0623"; });
  add(s => { s.captionPack.body = "\u0627\u0654"; });      // the same letter decomposed
  add(s => { s.captionPack.body = "مَرْحَبًا"; });        // tashkeel
  add(s => { s.captionPack.body = "مرحبا"; });
  add(s => { s.captionPack.body = "مــرحبا"; });           // tatweel
  add(s => { s.captionPack.body = "e\u0301"; });
  add(s => { s.captionPack.body = "\u00e9"; });
  add(s => { delete s.captionPack.hashtags; });
  add(s => { s.captionPack.hashtags = []; });
  add(s => { s.captionPack.hashtags = null; });
  add(s => { s.slides[1].variant = null; });
  add(s => { delete s.slides[1].variant; });
  add(s => { s.slides[1].overrides = {}; });
  add(s => { s.cover.motion.seconds = 0.1 + 0.2; });
  add(s => { s.cover.motion.seconds = -0; });
  add(s => { s.cover.motion.seconds = -4.5; });
  add(s => { s.cover.motion.seconds = 1e-6; });
  add(s => { s.cover.motion.seconds = 123456789.125; });
  add(s => { s.cover.motion.seconds = 9007199254740991; });
  add(s => { s.assets[0].width = 1080.0; });
  add(s => { s.slides[1].free.html = "<p>\u00a0spaced\u202f out</p>"; });
  // key order: the same document with every object's keys reversed
  const reorder = v => Array.isArray(v) ? v.map(reorder) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).reverse().map(([k, x]) => [k, reorder(x)])) : v;
  cases.push([reorder(base), brand]);
  const js = jsFingerprints(cases), py = pyFingerprints(cases);
  assert.deepEqual(js, py);
  const reference = jsFingerprints([[base, brand]])[0];
  assert.deepEqual(js.at(-1), reference, "key order never matters");
  assert.equal(js[0][0], reference[0], "a comment inside a free design is not words");
  assert.notEqual(js[0][1], reference[1], "but it is part of the design markup");
  const at = i => js[i];
  assert.notDeepEqual(at(5)[0], at(6)[0], "tashkeel is part of the words");
  assert.notDeepEqual(at(5)[0], at(7)[0], "and so is tatweel");
  assert.deepEqual(at(3), at(4), "a decomposed letter is the same words (NFC)");
  assert.deepEqual(at(8), at(9), "NFC for Latin too");
});

for (const name of ["guided", "ready-script", "frozen"]) {
  test(`synthetic ${name} post: both engines agree and each edit moves the right fingerprint`, () => {
    const base = fixture(name), cases = [[base, brand]];
    const edits = [
      [s => { s.slides[1].body = "كلام جديد"; }, ["script"]],
      [s => { s.captionPack.body = "جسم جديد"; }, ["script"]],
      [s => { s.slides[1].variant = "ghost-number"; }, ["design"]],
      [s => { s.style.overrides = { ...(s.style.overrides || {}), accent: "#112233" }; }, ["design"]],
      [s => { s.captionPack.firstLine += "؟"; }, ["script", "design"]],
      [s => { s.rev += 1; s.qa = { status: "pass" }; s.meta = { updatedAt: "x" }; }, []]
    ];
    if (base.assets?.length) edits.push([s => { s.assets[0].ref = s.assets[0].ref.replace("AAAB", "AAAC"); }, ["design"]]);
    if (base.frozen) edits.push([s => { s.frozen.lines["s01.headline"] = ["خطوات 3", "لشغل مرتب"]; }, ["design"]]);
    const reference = jsFingerprints([[base, brand]])[0];
    for (const [change, moved] of edits) {
      const s = structuredClone(base); change(s); cases.push([s, brand]);
      const now = jsFingerprints([[s, brand]])[0];
      assert.deepEqual(["script", "design"].filter((_, i) => now[i] !== reference[i]), moved, change.toString());
    }
    assert.deepEqual(jsFingerprints(cases), pyFingerprints(cases));
  });
}

test("a number outside the canonical range is refused by both engines", () => {
  const s = fixture("guided");
  s.cover = { motion: { seconds: 1e21 } };
  assert.throws(() => A.fingerprint(s, "design", brand), /out of range/);
  const r = spawnSync("python", ["-B", "-c", ["import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs.approval import fingerprint",
    "fingerprint(json.load(sys.stdin), 'design', None)"].join("\n"), scripts], { input: JSON.stringify(s), encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  assert.notEqual(r.status, 0);
  assert.match(r.stderr, /out of range|magnitude/);
});

test("the creator's own sentences and the team's are told apart the same way by both engines", () => {
  const base = fixture("ready-script");
  const words = python(["import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs import claims",
    "print(json.dumps(claims.import_words(json.load(sys.stdin), True)))"].join("\n"), base);
  base.ext.scriptImport.words = words;
  const claim = (id, extra) => ({ id, where: "s02.title", text: "x", kind: "price", introducedBy: "team", review: "confirmed", status: "third-party", ...extra });
  const cases = [], add = change => { const s = structuredClone(base); change(s); cases.push(s); };
  add(() => {});
  add(s => { s.slides[1].title = "الخطوة الأولى."; });                     // punctuation only
  add(s => { s.slides[1].title = "الخَطْوَة الأولى"; });                    // tashkeel
  add(s => { s.slides[1].title = "الخطـــوة الأولى"; });                    // tatweel
  add(s => { s.slides[3].title = "جرّب ١٢٣"; s.slides[2].title = "النتيجة"; });
  add(s => { s.slides[1].body = "جملة أضافها الفريق. وجملة تانية!"; });
  add(s => { s.captionPack.body = "سطر كابشن جديد."; });
  add(s => { s.claims = [claim("clm-00000001", { decidedBy: "team", decidedAt: "2026-12-01T10:00:00Z" })]; });
  add(s => { s.claims = [claim("clm-00000002", { caveat: "Only in some regions." })]; });
  add(s => { s.claims = [claim("clm-00000003", { decidedBy: "team", decidedAt: "t", review: "dismissed", reason: "legacy" })]; });
  add(s => { s.slides[1].body = "جملة أضافها الفريق."; s.ext.claimsPresented = { added: [], caveats: [], decided: [] }; });
  const py = python(["import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs import claims",
    "out=[]", "for s in json.load(sys.stdin):", "    u=claims.unpresented(s)",
    "    out.append({'added':sorted(x['key'] for x in u['added']),'caveats':sorted(c['id'] for c in u['caveats']),'decided':sorted(c['id'] for c in u['decided'])})",
    "print(json.dumps(out))"].join("\n"), cases);
  const js = cases.map(s => { const u = A.unpresented(s); return plain({ added: u.added.map(x => x.key).sort(), caveats: u.caveats.map(c => c.id).sort(), decided: u.decided.map(c => c.id).sort() }); });
  assert.deepEqual(js, py);
  assert.deepEqual(js[0], { added: [], caveats: [], decided: [] });
  for (const i of [1, 2, 3]) assert.deepEqual(js[i].added, [], "a proofread change is not the team's sentence");
  assert.ok(js[5].added.length >= 2 && js[6].added.length >= 1 && js[7].decided.length === 1 && js[8].caveats.length === 1);
  assert.deepEqual(js[9].decided, []);
});
