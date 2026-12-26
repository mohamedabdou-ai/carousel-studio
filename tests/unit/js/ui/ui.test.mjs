// Unit tests for the pure parts of cs-ui.js and cs-brandbook.js. Run: node --test tests/unit/js/ui/*.test.mjs
// The chunks are evaluated in a vm context with the smallest possible DOM, so no browser or package is needed.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import os from "node:os";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import { buildPresetIds } from "../../../parity/lib/studio.mjs";

const { load: loadQa, cleanSpec } = createRequire(import.meta.url)("../qa/support/env.cjs");
const qa = loadQa().CS.qa;

const here = path.dirname(fileURLToPath(import.meta.url));
const skill = path.resolve(here, "../../../../plugins/carousel-studio/skills/carousel-design");
const root = path.resolve(here, "../../../..");
const scratch = path.join(os.tmpdir(), "cs-r3", "U1");
fs.mkdirSync(scratch, { recursive: true });
const built = fs.mkdtempSync(path.join(scratch, "unit-"));
const build = (out) => {
  const result = spawnSync(process.execPath, ["tools/build.mjs", "--module", "approval", "--module", "ui", "--module", "brandbook", "--module", "visual-ui", "--module", "export", "--out", out], { cwd: root, encoding: "utf8" });
  assert.equal(result.status, 0, result.stderr || result.stdout);
};
build(built);
const chunkText = (name) => fs.readFileSync(path.join(built, name), "utf8");

class Element {
  constructor(tag) { this.tagName = tag; this.nodeType = 1; this.children = []; this.style = {}; this.dataset = {}; this.attrs = {}; }
  appendChild(node) { this.children.push(node); return node; }
  removeChild(node) { this.children.splice(this.children.indexOf(node), 1); }
  get firstChild() { return this.children[0] || null; }
  setAttribute(key, value) { this.attrs[key] = value; }
  addEventListener(type, fn) { (this.listeners ||= {})[type] = fn; }
  insertBefore(node, before) { this.children.splice(this.children.indexOf(before), 0, node); }
}
const strings = JSON.parse(fs.readFileSync(path.join(skill, "runtime", "ui-strings.json"), "utf8"));
Object.assign(strings.strings, JSON.parse(fs.readFileSync(path.join(skill, "runtime", "ui-strings-studio.json"), "utf8")).strings);

/** A context with just enough of a browser for the chunk to load and for the pure helpers to run. */
function loadChunks(extra = {}) {
  const attrs = {};
  const blocks = { "cs-ui-strings": { textContent: JSON.stringify(strings) }, ...extra.blocks };
  const sandbox = {
    console: extra.console || console,
    TextDecoder, TextEncoder, AbortController,
    setTimeout, clearTimeout,
    navigator: {},
    requestAnimationFrame: (fn) => setTimeout(fn, 0),
    document: {
      documentElement: { setAttribute: (k, v) => { attrs[k] = v; }, getAttribute: (k) => attrs[k] ?? null },
      getElementById: (id) => blocks[id] ?? null,
      createElement: (tag) => new Element(tag),
      createElementNS: (ns, tag) => new Element(tag),
      createTextNode: (t) => ({ nodeType: 3, nodeValue: t }),
      addEventListener() {},
      head: { querySelectorAll: () => [] },
    },
    CS: {
      qa,
      emit() {},
      CSError: class extends Error { constructor(code, msg) { super(msg); this.code = code; } },
      core: {
        text: {
          wordCount: (s) => String(s || "").replace(/==/g, "").split(/\s+/).filter(Boolean).length,
          digits: { convert: (s, to) => (to === "arabic-indic" ? s.replace(/[0-9]/g, (d) => String.fromCharCode(0x660 + +d)) : s.replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660))) },
        },
      },
    },
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} },
    sessionStorage: { getItem: () => null, setItem() {}, removeItem() {} },
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  let ui = chunkText("cs-ui.js");
  if (extra.internals) ui = ui.replace(/\}\)\(\);\s*$/, "CS.ui.__test = { slideEditors, SlideTab, VisualTab, CheckScreen, ensureExport, lateScreen, createCtx, attachPersist, attachQa };\n})();");
  if (extra.toasts) { sandbox.__toasts = extra.toasts; ui = ui.replace(/\}\)\(\);\s*$/, "toast = function (message) { window.__toasts.push(message); };\n})();"); }
  // The approval code is the real one: the real canon source (read from src/lib, not copied) and the real cs-approval.js chunk, in the page's order.
  vm.runInContext("(function () { var CS = window.CS;\n" + fs.readFileSync(path.join(root, "src", "lib", "canon.js"), "utf8") + "\n})();", sandbox, { filename: "canon.js" });
  vm.runInContext(chunkText("cs-approval.js"), sandbox, { filename: "cs-approval.js" });
  vm.runInContext(ui, sandbox, { filename: "cs-ui.js" });
  if (!extra.coreOnly) {
    // The Brand Book's stylesheet is part of cs-export.js (src/bookcss): the real source is read, not copied, and runs before the book like it does in a page.
    if (!extra.noBookCss) vm.runInContext("(function () { var CS = window.CS;\n" + fs.readFileSync(path.join(root, "src", "bookcss", "bookcss.js"), "utf8") + "\n})();", sandbox, { filename: "bookcss.js" });
    let book = chunkText("cs-brandbook.js");
    if (extra.bookInternals) book = book.replace(/\}\)\(\);\s*$/, "CS.ui.__book = { ensureStyle, printableHtml };\n})();");
    vm.runInContext(book, sandbox, { filename: "cs-brandbook.js" });
    vm.runInContext(chunkText("cs-visual-ui.js"), sandbox, { filename: "cs-visual-ui.js" });
  }
  return sandbox;
}

const sha256 = (text) => createHash("sha256").update(text, "utf8").digest("hex");
const BOOK_CSS_SHA = "7d8216d3341b4870882e2e9cbeece8e37f6e896c1628558fc426f9d3bb2a2a7a";
const PRINTABLE_PREFIX = '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Fixture Brand</title><style>\n';
const PRINTABLE_SUFFIX = "\nbody{margin:0;padding:clamp(12px,3vw,32px);background:#FFFFFF}</style></head><body><article class=\"bb\">book</article></body></html>";
const PRINTABLE_SHA = "d4bc083e31eed7603a7dcd975eec8722806b9f021eb42a54a8d65d2f105deb0d";

const win = loadChunks();
const U = win.CS.ui._;
const P = win.CS.ui._pure;
const plain = (v) => JSON.parse(JSON.stringify(v)); // vm objects have another prototype; compare as plain data

test("Studio add, duplicate and split refuse the eleventh slide with a localized message", () => {
  for (const dialect of ["msa-white", "en"]) {
    const messages = [], w = loadChunks({ internals: true, toasts: messages, coreOnly: true });
    vm.runInContext(fs.readFileSync(path.join(root, "src/core/spec.js"), "utf8"), w);
    w.CS.ui._pure.loadUiStrings();
    w.CS.ui.setUiDialect(dialect);
    const spec = { locale: { dialect }, slides: Array.from({ length: 10 }, (_, i) => ({ id: "s" + String(i + 1).padStart(2, "0"), n: i + 1, type: "item", body: "one two three four" })) };
    const ctx = w.CS.ui.__test.createCtx(new Element("div"), { spec }, {});
    assert.equal(ctx.insertSlide("item", 10), null);
    assert.equal(ctx.duplicateSlide("s01"), null);
    assert.equal(ctx.splitSlide("s01"), false);
    assert.equal(ctx.slides().length, 10);
    assert.equal(ctx.past.length, 0);
    assert.equal(messages.length, 3);
    for (const m of messages) { assert.match(m, /10/); assert.match(m, dialect === "en" ? /cover/i : /الغلاف/); }
  }
});

test("a failure offers the form for reporting it, and its address says nothing about the post", () => {
  const page = "https://store.pyraai.cloud/carousel-studio/problem/";
  const quiet = loadChunks({ coreOnly: true, console: { ...console, error() {} } });
  quiet.CS.version = "cs-9.8.7";
  quiet.CS.ui._.loadUiStrings();
  const link = quiet.CS.ui._.problemLink("ui-link", "brand save", "E_CONFLICT");
  assert.equal(link.attrs.href, page + "?v=9.8.7&c=E_CONFLICT&at=studio_brand_save");
  assert.deepEqual([link.attrs.target, link.attrs.rel], ["_blank", "noopener noreferrer"]);
  assert.equal(quiet.CS.ui._.problemLink("ui-link", "", "not a code: \u0643\u0644\u0627\u0645").attrs.href, page + "?v=9.8.7&at=studio");
  quiet.CS.ui._.setUiDialect("en"); assert.equal(quiet.CS.ui._.problemLink("ui-link", "save", "E_WRITE").attrs.href, page + "?v=9.8.7&c=E_WRITE&at=studio_save&l=en");
  quiet.CS.ui._.setUiDialect("eg");
  // an error toast carries the code and the place of the failure that was just reported; another kind of toast has no link
  const layer = new Element("div"); layer.querySelector = () => layer.host || null;
  quiet.document.querySelector = () => null; quiet.setTimeout = () => 0; quiet.CS.ui._.setLayer(layer);
  const add = layer.appendChild.bind(layer); layer.appendChild = (node) => { layer.host = node; return add(node); };
  const links = () => layer.host.children.at(-1).children.filter((n) => n.tagName === "a").map((n) => n.attrs.href);
  quiet.CS.ui._.reportError("save", Object.assign(new Error("a private sentence"), { code: "E_WRITE" }));
  quiet.CS.ui.toast("x", "warn"); assert.deepEqual(links(), []);
  layer.host = null; quiet.CS.ui.toast("x", "error"); assert.deepEqual(links(), [page + "?v=9.8.7&c=E_WRITE&at=studio_save"]);
  // a credit-free build drops every about.* string, the address with them
  const bare = { schemaVersion: 1, strings: Object.fromEntries(Object.entries(strings.strings).filter(([k]) => !k.startsWith("about."))) };
  const free = loadChunks({ coreOnly: true, blocks: { "cs-ui-strings": { textContent: JSON.stringify(bare) } } });
  free.CS.ui._.loadUiStrings();
  assert.equal(free.CS.ui._.problemLink("ui-link", "save", "E_WRITE"), null);
});

test("Design split at ten slides shows only the limit toast", () => {
  const messages = [], w = loadChunks({ internals: true, toasts: messages, coreOnly: true });
  vm.runInContext(fs.readFileSync(path.join(root, "src/core/spec.js"), "utf8"), w);
  w.CS.ui._pure.loadUiStrings();
  w.CS.ui.setUiDialect("en");
  const spec = { locale: { dialect: "en" }, slides: Array.from({ length: 10 }, (_, i) => ({ id: "s" + String(i + 1).padStart(2, "0"), n: i + 1, type: "item", body: "one two three four" })) };
  const c = w.CS.ui.__test.createCtx(new Element("div"), { spec }, {});
  c.preset = () => null;
  const tab = w.CS.ui.__test.SlideTab(c);
  const nodes = (n) => [n, ...(n.children || []).flatMap(nodes)];
  const split = nodes(tab.el).find((n) => n.tagName === "button" && n.children.some((s) => s.nodeValue === w.CS.ui.t("slide.split")));
  assert.ok(split);
  split.listeners.click();
  assert.equal(messages.length, 1, messages.join(" | "));
  assert.match(messages[0], /10/);
  assert.equal(c.slides().length, 10);
});

test("both chunks load and publish the contract surface", () => {
  const ui = win.CS.ui;
  for (const name of ["mountStudio", "mountBrandHome", "t", "setUiDialect", "capabilities", "serializeSource", "serializeForPublish", "toast"]) {
    assert.equal(typeof ui[name], "function", name);
  }
  assert.equal(typeof ui.brandBook.mount, "function");
  assert.deepEqual(plain(ui.CAPABILITY_NAMES), { downloads: "downloads", assets: "assets", sample: "sample", user: "user", publish: "artifact", comments: "comments", db: "db" });
  assert.deepEqual(Object.keys(ui._.screens).sort(), ["about", "copy", "export", "motion", "preview"]);
});

test("t() follows the dialect chain and never returns blank", () => {
  P.loadUiStrings();
  win.CS.ui.setUiDialect("gulf");
  assert.equal(win.CS.ui.t("nav.design"), "التصميم");
  win.CS.ui.setUiDialect("en");
  assert.equal(win.CS.ui.t("nav.design"), "Design");
  assert.equal(win.CS.ui.t("top.qa.fix", { n: 3 }), "To review: 3");
  assert.equal(win.CS.ui.t("no.such.key"), "no.such.key");
  win.CS.ui.setUiDialect("klingon"); // unknown dialects fall back to white Arabic
  assert.equal(win.CS.ui.t("nav.design"), strings.strings["nav.design"]["msa-white"]);
  win.CS.ui.setUiDialect("eg");
});

test("setUiDialect sets lang and dir on the root", () => {
  win.CS.ui.setUiDialect("en");
  assert.equal(win.document.documentElement.getAttribute("dir"), "ltr");
  win.CS.ui.setUiDialect("levant");
  assert.equal(win.document.documentElement.getAttribute("dir"), "rtl");
  assert.equal(win.document.documentElement.getAttribute("lang"), "ar");
});

test("bidi() escapes text and isolates LTR runs without eating punctuation", () => {
  assert.equal(U.bidi("حمّل ملف MP4."), 'حمّل ملف <bdi dir="ltr">MP4</bdi>.');
  assert.equal(U.bidi("ChatGPT Plus و Claude"), '<bdi dir="ltr">ChatGPT Plus</bdi> و <bdi dir="ltr">Claude</bdi>');
  assert.equal(U.bidi("a < b & c"), '<bdi dir="ltr">a</bdi> &lt; <bdi dir="ltr">b</bdi> &amp; <bdi dir="ltr">c</bdi>');
  assert.equal(U.bidi("الحساب: @warsha.tarek"), 'الحساب: <bdi dir="ltr">@warsha.tarek</bdi>', "a handle keeps its @ in front");
  assert.equal(U.bidi("#قهوة #coffee"), '#قهوة <bdi dir="ltr">#coffee</bdi>');
  assert.equal(U.bidi("3 من 8"), '<bdi dir="ltr">3</bdi> من <bdi dir="ltr">8</bdi>');
  assert.equal(U.bidi("<img src=x onerror=1>"), '&lt;<bdi dir="ltr">img src</bdi>=<bdi dir="ltr">x onerror</bdi>=<bdi dir="ltr">1</bdi>&gt;');
  assert.equal(U.bidi("Claude for Google Workspace: التفعيل"), '<bdi dir="ltr">Claude for Google Workspace:</bdi> التفعيل');
  assert.equal(U.bidi(null), "");
  assert.equal(U.bidi("٣ شرايح بمقاس 1080×1440"), '٣ شرايح بمقاس <bdi dir="ltr">1080×1440</bdi>');   // a size is one left-to-right run, not two numbers around a sign
  assert.equal(U.esc('"q"'), "&quot;q&quot;");
});

test("setPath is immutable and shares untouched branches", () => {
  const doc = { slides: [{ id: "s01", t: "a" }, { id: "s02", t: "b" }], style: { x: 1 } };
  const next = U.setPath(doc, ["slides", 1, "t"], "B");
  assert.equal(doc.slides[1].t, "b");
  assert.equal(next.slides[1].t, "B");
  assert.equal(next.slides[0], doc.slides[0]);
  assert.equal(next.style, doc.style);
  const gone = U.setPath(doc, ["style", "x"], undefined);
  assert.deepEqual(plain(gone.style), {});
  assert.deepEqual(plain(U.setPath({}, ["a", "b"], 1)), { a: { b: 1 } });
});

test("jsonForScript is safe inside a script element", () => {
  const text = U.jsonForScript({ a: "x</script><!-- y z" });
  assert.ok(!text.includes("</"));
  assert.ok(!text.includes("<!--"));
  assert.ok(!text.includes(" "));
  assert.deepEqual(JSON.parse(text), { a: "x</script><!-- y z" });
  assert.match(P.jsonBlock("cs-spec", { a: 1 }), /^<script type="application\/json" id="cs-spec">\{"a":1\}<\/script>$/);
});

test("htmlComment never contains a closing sequence inside its text", () => {
  assert.equal(P.htmlComment("a b"), "<!-- a b -->");
});

/* ---- reading edited slides back into stored markup ------------------------------------------------------------------------ */
const node = (tag, classes, ...kids) => ({ nodeType: 1, tagName: tag.toUpperCase(), classList: { contains: (c) => classes.includes(c) }, childNodes: kids });
const text = (s) => ({ nodeType: 3, nodeValue: s });

test("readSlotText restores ==emphasis==, forced breaks and drops engine characters", () => {
  const el = node("h1", [],
    node("span", ["cs-ln"], node("span", ["w"], text("6")), text(" "), node("span", ["w"], text("أدوات"))),
    node("br", []),
    node("span", ["cs-ln"], node("span", ["w"], text("بتغنيك عن")), text(" "),
      node("mark", ["cs-em"], node("span", ["w", "cs-kashida"], text("المصــمم")))));
  assert.equal(U.readSlotText(el), "6 أدوات\nبتغنيك عن ==المصمم==");
});

test("readSlotText treats typed blocks as line breaks and strips direction marks", () => {
  const root = node("p", [], text("سطر‏ أول"), node("div", [], text("سطر ثانٍ")));
  assert.equal(U.readSlotText(root), "سطر أول\nسطر ثانٍ");
});

test("an inline edit keeps a literal Arabic prefix stretch outside generated kashida", () => {
  const root = node("p", [], text("عدّل بـ"), node("bdi", [], text("Claude")));
  assert.equal(U.readSlotText(root), "عدّل بـClaude");
});

/* ---- limits and totals ------------------------------------------------------------------------------------------------------ */
const plugin = {
  cover: { heroMaxWords: 6, totalMaxWords: 12 }, slide2: { maxWords: 12 },
  text: { titleMaxWords: 6, bodyMaxWords: 25, bodyHardMaxWords: 35, bridgeMaxWords: 8, shareMaxWords: 12, denseTypes: ["checklist", "summary"], denseMaxWords: 45, slideMaxWords: 50, ctaMaxWords: 12 },
};
const ctx = { plugin, words: (s) => win.CS.core.text.wordCount(s) };

test("fieldLimit picks the platform limit that applies to the field", () => {
  assert.deepEqual(plain(P.fieldLimit(ctx, { type: "cover", n: 1 }, "headline")), { soft: 6 });
  assert.deepEqual(plain(P.fieldLimit(ctx, { type: "rehook", n: 2 }, "headline")), { soft: 12 });
  assert.equal(P.fieldLimit(ctx, { type: "item", n: 3 }, "headline"), null);
  assert.deepEqual(plain(P.fieldLimit(ctx, { type: "item", n: 3 }, "body")), { soft: 25, hard: 35 });
  assert.deepEqual(plain(P.fieldLimit(ctx, { type: "item", n: 3 }, "title")), { soft: 6 });
  assert.equal(P.fieldLimit({ plugin: null }, { type: "item" }, "body"), null);
});

test("slideTotals counts every text of a slide against the right whole-slide limit", () => {
  const cover = P.slideTotals(ctx, { type: "cover", n: 1, kicker: "للمبتدئين", headline: "6 أدوات ==ببلاش==", sub: "من غير مصمم" });
  assert.deepEqual(plain(cover), { words: 7, limit: 12 });
  const dense = P.slideTotals(ctx, { type: "summary", n: 7, title: "الخلاصة", bullets: ["أ ب", "ج"] });
  assert.deepEqual(plain(dense), { words: 4, limit: 45 });
  assert.equal(P.slideTotals(ctx, { type: "item", n: 3, title: "x" }).limit, 50);
});

/* ---- QA bookkeeping ------------------------------------------------------------------------------------------------------------ */
test("summarizeFindings ignores overridden items and ranks the status", () => {
  const sum = (list) => plain(P.summarizeFindings(list));
  assert.deepEqual(sum([]), { status: "pass", counts: { block: 0, fix: 0, note: 0 }, exitCode: 0 });
  assert.equal(sum([{ sev: "NOTE" }]).status, "pass");
  assert.equal(sum([{ sev: "FIX" }, { sev: "NOTE" }]).status, "fix");
  assert.equal(sum([{ sev: "BLOCK" }, { sev: "FIX" }]).exitCode, 2);
  assert.equal(sum([{ sev: "BLOCK", overridden: { reason: "x", at: "t" } }]).status, "pass");
});

test("carryOverrides keeps an override on the same rule and slide through a re-run", () => {
  const prev = [{ rule: "C1.hero-words", slide: "s01", sev: "BLOCK", overridden: { reason: "r", at: "t" } }];
  const fresh = [{ rule: "C1.hero-words", slide: "s01", el: "s01.headline", sev: "BLOCK" }, { rule: "C1.hero-words", slide: "s02", sev: "BLOCK" }];
  const out = plain(P.carryOverrides(prev, fresh));
  assert.equal(out[0].overridden.reason, "r");
  assert.equal(out[1].overridden, undefined);
  const sib = plain(P.carryOverrides(prev, [{ rule: "C1.total-words", slide: "s01", sev: "BLOCK" }, { rule: "C1.gap-answered", slide: "s01", sev: "BLOCK" }]));
  assert.equal(sib[0].overridden.reason, "r", "a hero-words override also covers total-words on the same slide");
  assert.equal(sib[1].overridden, undefined, "but not an unrelated cover rule");
});

test("lengthSiblings: one override of the cover's length covers its open siblings on that slide", () => {
  const hero = { rule: "C1.hero-words", slide: "s01", sev: "BLOCK" };
  const total = { rule: "C1.total-words", slide: "s01", sev: "BLOCK" };
  const lines = { rule: "C1.lines", slide: "s01", sev: "FIX", overridden: { reason: "r", at: "t" } };
  const other = { rule: "C1.total-words", slide: "s09", sev: "BLOCK" };
  const gap = { rule: "C1.gap-answered", slide: "s01", sev: "BLOCK" };
  assert.deepEqual(plain(P.lengthSiblings([hero, total, lines, other, gap], hero)).map((r) => r.rule + "@" + r.slide), ["C1.total-words@s01"]);
  assert.deepEqual(plain(P.lengthSiblings([hero, total], gap)), []);
});

test("placeCover: the same first beat as C1 becomes the headline even below six total words", () => {
  const wc = (x) => x.trim().split(/\s+/).filter(Boolean).length;
  const NL = String.fromCharCode(10);
  const twoBeats = "وكلاء AI اتواصلوا…" + NL + "من غير إنترنت!";
  assert.deepEqual(plain(P.placeCover(twoBeats, 6, wc)), { headline: "وكلاء AI اتواصلوا", sub: "من غير إنترنت!" });
  assert.deepEqual(plain(P.placeCover("5 تطبيقات ببلاش… بتخليك تتحكم في مصاريفك", 6, wc)), { headline: "5 تطبيقات ببلاش", sub: "بتخليك تتحكم في مصاريفك" });
  const question = "إزاي وكلاء AI" + NL + "اتواصلوا من غير شبكة؟";
  assert.deepEqual(plain(P.placeCover(question, 6, wc)), { headline: "إزاي وكلاء AI", sub: "اتواصلوا من غير شبكة؟" });
  for (const mark of ["؟", "?", "!", ":", "\n"]) {
    const head = "كيف تبدأ مشروعك اليوم";
    const suffix = /[؟?!]/.test(mark) ? mark : "";
    assert.deepEqual(plain(P.placeCover(head + mark + " بخطوات واضحة من البداية", 6, wc)), { headline: head + suffix, sub: "بخطوات واضحة من البداية" });
  }
  const long = "one two three four five six seven? next beat";
  assert.deepEqual(plain(P.placeCover(long, 6, wc)), { headline: long });
});

test("cover headline meter measures the C1 hero while total words keep both beats", () => {
  const w = loadChunks({ internals: true, coreOnly: true });
  const slide = { id: "s01", type: "cover", n: 1, headline: "كيف تبدأ مشروعك اليوم؟ بخطوات واضحة من البداية" };
  const c = { plugin, words: ctx.words, isEn: () => false, slide: () => slide };
  const fields = w.CS.ui.__test.slideEditors(c, slide);
  const nodes = (n) => [n, ...(n.children || []).flatMap(nodes)];
  const field = fields.find((f) => nodes(f).some((n) => n.dataset?.field === "headline"));
  const count = () => nodes(field).find((n) => n.className === "ui-meter-n").children[0].nodeValue;
  assert.equal(count(), "4");
  assert.equal(P.slideTotals(c, slide).words, 8);
  const ta = nodes(field).find((n) => n.tagName === "textarea");
  ta.value = "كيف تبدأ؟ خطوة واضحة";
  ta.listeners.input();
  assert.equal(count(), "2");
  ta.value = "==كيف تبدأ؟ بخطوة واضحة== قبل نهاية اليوم";
  ta.listeners.input();
  assert.equal(count(), "7", "C1 does not split inside an emphasis span");
});

test("renumber shares ordinals across item and step layouts so C6 counts every member", () => {
  const w = loadChunks({ coreOnly: true });
  vm.runInContext(fs.readFileSync(path.join(root, "src/core/spec.js"), "utf8"), w);
  const spec = cleanSpec();
  spec.slides.filter((s) => s.type === "item").forEach((s, i) => { if (i >= 3) s.type = "step"; });
  const next = w.CS.core.spec.renumber(spec);
  assert.deepEqual(plain(next.slides.filter((s) => ["item", "step"].includes(s.type)).map((s) => s.ord)), [1, 2, 3, 4, 5]);
  assert.equal(qa.runText({ spec: next, gates: ["C6"] }).filter((r) => r.rule === "C6.list-count").length, 0);
  assert.equal(w.CS.core.spec.renumber(next), next, "stable on the second pass");
  assert.deepEqual(spec.slides.filter((s) => s.type === "step").map((s) => s.ord), [4, 5], "input untouched");
});

const registryFamilies = JSON.parse(fs.readFileSync(path.join(skill, "fonts", "registry.json"), "utf8")).families;
const loadedPresetIds = buildPresetIds();
const presetOwn = (id) => {
  const type = JSON.parse(fs.readFileSync(path.join(skill, "styles", id, "preset.json"), "utf8")).type;
  return { display: type.display.family, body: type.body.family, latin: type.latin.family };
};

test("fontPairings: the preset's own pairing leads, three distinct display faces, no stock face on the Style tab", () => {
  for (const id of loadedPresetIds) {
    const out = plain(P.fontPairings(registryFamilies, presetOwn(id), id, false));
    assert.ok(out.length >= 2 && out.length <= 3, id + ": two or three pairings");
    assert.deepEqual(out[0], presetOwn(id), id + ": its own pairing first");
    assert.equal(new Set(out.map((p) => p.display)).size, out.length, id + ": one pairing per display face");
    for (const p of out) {
      assert.ok(registryFamilies.find((f) => f.id === p.display).scripts.includes("arabic"), "display covers Arabic");
      assert.ok(registryFamilies.find((f) => f.id === p.body).roles.includes("body"), "body face has the body role");
      assert.ok(registryFamilies.find((f) => f.id === p.latin).scripts.includes("latin"), "Latin face has Latin glyphs");
    }
    assert.ok(out.slice(1).every((p) => !registryFamilies.find((f) => f.id === p.display).defaultLook), id + ": stock faces stay out");
  }
});

test("fontPairings: the Brand Book may offer the stock faces, and a page with no pair to offer gets none", () => {
  const out = plain(P.fontPairings(registryFamilies, presetOwn("swiss"), "swiss", true));
  assert.equal(out.length, 3);
  assert.deepEqual(plain(P.fontPairings([], presetOwn("swiss"), "swiss", true)), []);
  const only = registryFamilies.filter((f) => f.id === "ibm-plex-sans-arabic");
  assert.deepEqual(plain(P.fontPairings(only, presetOwn("swiss"), "swiss", false)), [], "no body or Latin face to pair with");
});

test("sortFindings orders by severity, slide position and rule", () => {
  const spec = { slides: [{ id: "s01" }, { id: "s02" }] };
  const out = P.sortFindings([
    { sev: "NOTE", slide: "s01", gate: "T1" }, { sev: "FIX", slide: "s02", gate: "C2", rule: "C2.body-words" },
    { sev: "BLOCK", slide: "s02", gate: "C1", rule: "C1.hero-words" }, { sev: "FIX", slide: "s01", gate: "C2", rule: "C2.title-words" }], spec);
  assert.deepEqual(plain(out).map((r) => r.sev + (r.slide || "")), ["BLOCKs02", "FIXs01", "FIXs02", "NOTEs01"]);
});

/* ---- spec edits ------------------------------------------------------------------------------------------------------------------ */
const spec3 = () => ({
  slides: [{ id: "s01" }, { id: "s02" }, { id: "s03" }],
  captionPack: { perSlide: ["أ", "ب", "ج"], alt: ["١", "٢", "٣"], firstLine: "x" },
});

test("realignCaption follows slides by id when they are moved, removed or added", () => {
  const old = spec3();
  const moved = { ...old, slides: [{ id: "s03" }, { id: "s01" }, { id: "s02" }] };
  assert.deepEqual(plain(P.realignCaption(old, moved).captionPack.perSlide), ["ج", "أ", "ب"]);
  const removed = { ...old, slides: [{ id: "s01" }, { id: "s03" }] };
  assert.deepEqual(plain(P.realignCaption(old, removed).captionPack.alt), ["١", "٣"]);
  const added = { ...old, slides: [{ id: "s01" }, { id: "s09" }, { id: "s02" }, { id: "s03" }] };
  const out = P.realignCaption(old, added).captionPack;
  assert.deepEqual(plain(out.perSlide), ["أ", "", "ب", "ج"]);
  assert.equal(out.firstLine, "x");
  const noPack = { slides: [{ id: "s01" }] };
  assert.equal(P.realignCaption(noPack, noPack), noPack);
});

test("convertSpecDigits converts copy and caption but not number values or the input", () => {
  const spec = {
    locale: { digits: "western" }, hook: { cover: "6 أدوات" },
    slides: [{ id: "s01", headline: "6 أدوات", number: { value: "5", unit: "ساعات" }, bullets: ["1 أ"], sides: [{ text: "2 ب" }], cta: { text: "3 ج" } }],
    captionPack: { firstLine: "7 نقاط", alt: ["8"], hashtags: ["#9"] },
  };
  const out = plain(P.convertSpecDigits(spec, "arabic-indic"));
  assert.equal(out.slides[0].headline, "٦ أدوات");
  assert.equal(out.slides[0].number.value, "5");
  assert.equal(out.slides[0].bullets[0], "١ أ");
  assert.equal(out.slides[0].sides[0].text, "٢ ب");
  assert.equal(out.slides[0].cta.text, "٣ ج");
  assert.equal(out.captionPack.firstLine, "٧ نقاط");
  assert.equal(out.captionPack.hashtags[0], "#9");
  assert.equal(out.locale.digits, "arabic-indic");
  assert.equal(spec.slides[0].headline, "6 أدوات");
});

test("fallbackDiff produces top-level operations", () => {
  const ops = plain(P.fallbackDiff({ a: 1, b: 2, c: 3 }, { a: 1, b: 5, d: 4 }));
  assert.deepEqual(ops, [{ op: "replace", path: "/b", value: 5 }, { op: "add", path: "/d", value: 4 }, { op: "remove", path: "/c" }]);
});

test("highlight requires an explicit single-line selection and moves or removes just that phrase", () => {
  const toggle = (value, start, end) => P.toggleEmphasis({ value, selectionStart: start, selectionEnd: end });
  assert.equal(toggle("ا ب ج", 2, 2), "ا ب ج");
  assert.equal(toggle("ا ==ب== ج", 0, 0), "ا ==ب== ج");
  assert.equal(toggle("ا ب ج", 2, 3), "ا ==ب== ج");
  assert.equal(toggle("ا ==ب== ج", 1, 4), "ا ب ج", "trimmed selection matches the marked phrase");
  assert.equal(toggle("ا ==ب== ج", 4, 5), "ا ب ==ج==");
  assert.equal(toggle("ا ==ب==\nج", 2, 5), "ا ==ب==\nج", "one stored span cannot cross a deliberate break");
  assert.equal(toggle("💡 من ==ملف Google==", 3, 5), "💡 ==من== ملف Google", "native selection offsets are UTF-16");
  assert.equal(toggle("x == y", 0, 0), "x == y", "an unmatched marker is literal");
});

test("the native field displays plain copy, preserves its mark across edits and native undo, and commits on change", () => {
  const w = loadChunks({ internals: true });
  let stored = "💡 عدّل ==ملف Google== بـClaude";
  const wrap = w.CS.ui._.textEditor({ words: ctx.words, isEn: () => false }, {
    label: "العنوان", field: "headline", emphasis: true, getValue: () => stored, commit: v => { stored = v; }
  });
  const nodes = n => [n, ...(n.children || []).flatMap(nodes)];
  const ta = nodes(wrap).find(n => n.tagName === "textarea");
  const button = nodes(wrap).find(n => n.tagName === "button");
  ta.focus = () => {};
  const plain = ta.value;
  assert.equal(plain, "💡 عدّل ملف Google بـClaude");
  assert.equal(button.attrs["aria-pressed"], "true");
  ta.selectionStart = 0; ta.selectionEnd = 0;
  button.listeners.click();
  assert.equal(stored, "💡 عدّل ==ملف Google== بـClaude", "empty selection cannot remove formatting");
  ta.listeners.beforeinput({ inputType: "insertText" });
  ta.value = "جديد " + plain;
  ta.listeners.input({ inputType: "insertText" });
  assert.equal(ta.draftValue(), "جديد 💡 عدّل ==ملف Google== بـClaude");
  assert.equal(stored, "💡 عدّل ==ملف Google== بـClaude", "typing a draft is not a history step");
  ta.listeners.change();
  assert.equal(stored, ta.draftValue());
  ta.selectionStart = 0; ta.selectionEnd = ta.value.length;
  ta.listeners.beforeinput({ inputType: "deleteContentBackward" });
  ta.value = ""; ta.listeners.input({ inputType: "deleteContentBackward" });
  ta.value = "جديد " + plain; ta.listeners.input({ inputType: "historyUndo" });
  assert.equal(ta.draftValue(), stored, "undoing deletion of the whole phrase restores the mark");
});

/* ---- regenerate: validating what the model sends back --------------------------------------------------------------------------------- */
test("validateVariant accepts only the slide's own text fields within the schema limits", () => {
  const slide = { id: "s03", type: "item", title: "أداة التصميم", body: "تكتب الفكرة وتطلع السلايدات.", bridge: "الأداة اللي بعدها" };
  assert.deepEqual(plain(P.validateVariant(slide, { title: "تصميم بدون مصمم", extra: "x" })), { title: "تصميم بدون مصمم" });
  assert.equal(P.validateVariant(slide, { title: "أداة التصميم" }), null, "no change");
  assert.equal(P.validateVariant(slide, { title: "x".repeat(161) }), null, "too long");
  assert.equal(P.validateVariant(slide, { number: { value: "9" } }), null, "not a field of this slide");
  assert.equal(P.validateVariant(slide, "text"), null);
  assert.equal(P.validateVariant(slide, [1]), null);
  assert.deepEqual(plain(P.validateVariant(slide, { body: "  جملة   مضغوطة ‏ " })), { body: "جملة مضغوطة" });
});

test("validateVariant checks lists, sides and calls to action", () => {
  const list = { id: "s07", type: "summary", title: "ت", bullets: ["أ", "ب"] };
  assert.deepEqual(plain(P.validateVariant(list, { bullets: ["ج", "د", "هـ"] })).bullets.length, 3);
  assert.equal(P.validateVariant(list, { bullets: [] }), null);
  assert.equal(P.validateVariant(list, { bullets: ["ج", ""] }), null);
  const versus = { id: "s06", type: "myth-fact", sides: [{ label: "خرافة", text: "أ" }, { label: "حقيقة", text: "ب" }] };
  const ok = plain(P.validateVariant(versus, { sides: [{ label: "خرافة", text: "جديد" }, { text: "ب" }] }));
  assert.equal(ok.sides[0].text, "جديد");
  assert.equal(ok.sides[1].label, "حقيقة", "a missing label keeps the old one");
  assert.equal(P.validateVariant(versus, { sides: [{ text: "x" }] }), null);
  const cta = { id: "s08", type: "cta", title: "ت", cta: { kind: "save", text: "احفظ" } };
  assert.deepEqual(plain(P.validateVariant(cta, { cta: { text: "احفظه الآن" } })), { cta: { kind: "save", text: "احفظه الآن" } });
});

test("fillTemplate leaves unknown placeholders alone", () => {
  assert.equal(P.fillTemplate("{a} و {b}", { a: 1 }), "1 و {b}");
  assert.equal(P.fillTemplate("لا شيء", null), "لا شيء");
});

test("every dynamic key family used by the UI has an entry for each value the data can take", () => {
  const keys = Object.keys(strings.strings);
  const have = (k) => keys.includes(k);
  for (const type of ["cover", "rehook", "item", "step", "stat", "compare", "myth-fact", "quote", "story-beat", "checklist", "summary", "setup", "proof", "share", "cta", "offer", "testimonial", "poster", "grid", "timeline"]) assert.ok(have("type." + type), type);
  for (const k of ["reach", "save", "send", "sell"]) assert.ok(have("intent." + k), k);
  for (const k of ["listicle", "steps", "myth-fact", "story", "case-study", "framework", "comparison", "opinion", "news", "offer", "results", "lead-magnet"]) assert.ok(have("arch." + k), k);
  for (const k of ["western", "arabic-indic"]) assert.ok(have("digits." + k), k);
  for (const k of ["arrow-rtl", "arrow-ltr", "neutral"]) { assert.ok(have("cue." + k), k); assert.ok(have("cue.reason." + k), k); }
  for (const k of ["idea", "angled", "scripted", "designed", "exported", "posted"]) assert.ok(have("status." + k), k);
});

test("the text-check record of an AI image is written, replaced and cleared with its asset (gate A1.text-check)", () => {
  const spec = { slides: [], ext: { other: 1 } };
  const checked = P.withAssetCheck(spec, "plate1", { textChecked: true, at: "2026-10-22T10:00:00Z" });
  assert.deepEqual(plain(checked.ext), { other: 1, assetChecks: { plate1: { textChecked: true, at: "2026-10-22T10:00:00Z" } } });
  assert.equal(spec.ext.assetChecks, undefined, "the input is never modified");
  const twice = P.withAssetCheck(checked, "plate2", { textChecked: true, at: "2026-10-22T10:01:00Z" });
  assert.deepEqual(Object.keys(twice.ext.assetChecks).sort(), ["plate1", "plate2"]);
  const cleared = P.withAssetCheck(checked, "plate1", null);
  assert.deepEqual(plain(cleared.ext), { other: 1 }, "an emptied record leaves the rest of ext alone");
  const bare = P.withAssetCheck({ slides: [] }, "plate1", { textChecked: true, at: "x" });
  assert.equal("ext" in P.withAssetCheck(bare, "plate1", null), false, "ext disappears when nothing is left in it");
});

test("the controls that the gate messages point at have strings in every dialect", () => {
  for (const key of ["check.attest", "check.attested", "visual.textcheck", "visual.textcheck.hint", "check.override", "bb.uidialect", "bb.uidialect.white"]) {
    for (const lang of ["eg", "gulf", "levant", "msa-white", "en"]) {
      assert.ok(strings.strings[key] && strings.strings[key][lang], key + " / " + lang);
    }
  }
});

test("counted nouns take the Arabic form for 1, 2, 3-10, 11-99 and 100+ (and the English one / other)", () => {
  P.loadUiStrings();
  win.CS.ui.setUiDialect("msa-white");
  const slides = [1, 2, 3, 10, 11, 99, 100].map((n) => win.CS.ui.t("script.count", { n }));
  assert.deepEqual(slides, ["سلايد واحد", "سلايدين", "3 سلايدات", "10 سلايدات", "11 سلايد", "99 سلايد", "100 سلايد"]);
  assert.equal(win.CS.ui.t("export.blocked", { n: 2 }), "التصدير متوقف: ملاحظتان حاجبتان.");
  assert.equal(win.CS.ui.t("export.blocked", { n: 5 }), "التصدير متوقف: 5 ملاحظات حاجبة.");
  assert.equal(win.CS.ui.t("export.saved", { n: 4 }), "تم حفظ 4 ملفات");
  assert.equal(win.CS.ui.t("meter.words", { n: 6, max: 25 }), "6 كلمات، الحد 25");
  win.CS.ui.setUiDialect("eg");
  assert.equal(win.CS.ui.t("script.count", { n: 2 }), "سلايدين");
  assert.equal(win.CS.ui.t("export.saved", { n: 1 }), "اتحفظ ملف واحد");
  assert.equal(win.CS.ui.t("export.saved", { n: 12 }), "اتحفظ 12 ملف");
  win.CS.ui.setUiDialect("en");
  assert.equal(win.CS.ui.t("export.saved", { n: 1 }), "Saved 1 file");
  assert.equal(win.CS.ui.t("export.saved", { n: 3 }), "Saved 3 files");
  assert.equal(win.CS.ui.t("script.count", { n: 0 }), "0 slides");
  win.CS.ui.setUiDialect("eg");
});

test("every plural entry has the form a count can need, in every dialect", () => {
  for (const [key, entry] of Object.entries(strings.strings)) {
    for (const lang of ["eg", "gulf", "levant", "msa-white", "en"]) {
      const v = entry[lang];
      if (v && typeof v === "object") {
        assert.ok(typeof v.other === "string", key + " / " + lang + ": needs an 'other' form");
        assert.ok(typeof v.one === "string", key + " / " + lang + ": needs a 'one' form");
        if (lang !== "en") assert.ok(typeof v.two === "string" && typeof v.few === "string", key + " / " + lang + ": needs 'two' and 'few'");
      }
    }
  }
});

test("private UI builds are deterministic and remain under their ceilings", () => {
  const again = path.join(built, "again");
  build(again);
  for (const [file, ceiling] of [["cs-ui.js", 232 * 1024], ["cs-brandbook.js", 208000]]) {
    const bytes = fs.readFileSync(path.join(built, file));
    assert.ok(bytes.length <= ceiling, `${file}: ${bytes.length} > ${ceiling}`);
    assert.deepEqual(bytes, fs.readFileSync(path.join(again, file)));
  }
});

test("the core UI loads without optional chunks and addable items types follow live registration", () => {
  for (let run = 0; run < 2; run++) {
    const w = loadChunks({ coreOnly: true, internals: true });
    const u = w.CS.ui._;
    assert.equal(u.attachExport, undefined);
    assert.deepEqual(plain(u.checkExtras), []);
    assert.deepEqual(plain(u.panels), {});
    const before = plain(u.addableTypes());
    assert.ok(!before.includes("grid") && !before.includes("timeline"));
    u.editors.items = true;
    assert.deepEqual(plain(u.addableTypes()), before, "only a callable editor unlocks insertion");
    u.editors.items = () => null;
    assert.deepEqual(plain(u.addableTypes()).slice(-2), ["grid", "timeline"]);
    delete u.editors.items;
    assert.deepEqual(plain(u.addableTypes()), before);
    assert.throws(() => w.CS.ui.__test.ensureExport({}), { code: "E_DEP_LOAD" });
  }
});

test("panel, editor and Check hooks render on their real surfaces and refresh without duplicates", () => {
  const snapshots = [];
  for (let run = 0; run < 2; run++) {
    const w = loadChunks({ coreOnly: true, internals: true });
    const u = w.CS.ui._, api = w.CS.ui.__test;
    const slide = { id: "s03", n: 3, type: "unknown", media: { slot: "none" } };
    const ctx = {
      slide: () => slide, spec: { locale: { swipeCue: "neutral" } },
      anyAi: () => false, bus: { on() {} }, qa: { all: {}, stale: false },
      results: () => [], summary: () => ({ status: "pass", counts: { block: 0, fix: 0, note: 0 } }),
    };
    // The absent factories also work through the actual rendering paths.
    assert.deepEqual(plain(api.slideEditors(ctx, slide)), []);
    const visual = api.VisualTab(ctx);
    const original = visual.el.children.length;
    api.CheckScreen(ctx).show();
    u.panels.visual = [(c, s) => { assert.equal(c, ctx); assert.equal(s, slide); return { el: new Element("visual-extension") }; }];
    u.editors.items = (c, s, opts) => { assert.equal(c, ctx); assert.equal(s, slide); assert.equal(opts.origin, "test"); return [new Element("items-editor"), null]; };
    u.checkExtras.push(() => new Element("check-extension"));
    visual.refresh();
    visual.refresh();
    assert.equal(visual.el.children.length, original + 1);
    assert.equal(visual.el.children.at(-1).tagName, "visual-extension");
    const editors = api.slideEditors(ctx, slide, { origin: "test" });
    assert.equal(editors.length, 1);
    const check = api.CheckScreen(ctx);
    check.show(); check.show();
    assert.equal(check.el.children.at(-1).children.length, 1);
    snapshots.push([visual.el.children.at(-1).tagName, editors[0].tagName, check.el.children.at(-1).children[0].tagName]);
  }
  assert.deepEqual(snapshots[0], snapshots[1]);
});

test("a throwing optional factory is reported and later factories still render", () => {
  for (let run = 0; run < 2; run++) {
    const w = loadChunks({ coreOnly: true, console: { error() {} } });
    const errors = [];
    w.CS.emit = (type, detail) => errors.push([type, detail.detail]);
    const host = new Element("host");
    w.CS.ui._.runExtensions(host, [() => { throw new Error("broken"); }, () => new Element("healthy")], {}, {});
    assert.deepEqual(errors, [["cs:error", "ui-extension:0"]]);
    assert.equal(host.children[0].tagName, "healthy");
  }
});

test("visual string blocks merge by dialect and keep the existing fallback", () => {
  for (let run = 0; run < 2; run++) {
    const w = loadChunks({ blocks: { "cs-ui-strings-visual": { textContent: JSON.stringify({ strings: { "app.name": { eg: "extension name" }, "visual.new": { en: "Visual extension" } } }) } } });
    w.CS.ui._pure.loadUiStrings();
    w.CS.ui.setUiDialect("eg");
    assert.equal(w.CS.ui.t("app.name"), "extension name");
    assert.equal(w.CS.ui.t("visual.new"), "Visual extension");
    w.CS.ui.setUiDialect("en");
    assert.equal(w.CS.ui.t("app.name"), strings.strings["app.name"].en);
  }
});

test("design approval uses the current brand and explains which saved layouts need another look", () => {
  const w = loadChunks();
  const approval = w.CS.ui._.designApproval;
  w.CS.version = "cs-3.0.0";
  const spec = { frozen: { engine: w.CS.version, tokensHash: "blue" }, approvals: { design: {} } };
  const ctx = { spec, brand: { palette: "blue" }, tokens: { palette: "blue" } };
  w.CS.core.resolve = { post: (_, brand) => brand };
  const same = [w.CS.version, "cs-1.9.0"]; // the core decides which engines draw alike
  w.CS.core.freeze = { verify: (s, tokens) => {
    const reasons = [...(same.includes(s.frozen.engine) ? [] : ["engine"]), ...(s.frozen.tokensHash === tokens.palette ? [] : ["tokens"])];
    return { ok: !reasons.length, reasons };
  } };
  assert.equal(approval(ctx).ok, true);
  ctx.brand = { palette: "green" };
  assert.equal(approval(ctx).reason, "design.approve.changed", "brand changes apply even before the deck rerenders");
  spec.frozen.engine = "cs-1.2.0";
  assert.equal(approval(ctx).reason, "design.approve.older");
  spec.frozen.engine = "cs-1.9.0";
  assert.equal(approval(ctx).reason, "design.approve.changed", "an engine that draws the same is never the reason");
  spec.frozen.tokensHash = "green";
  assert.equal(approval(ctx).ok, true, "its approval stays");
  spec.frozen = { engine: w.CS.version, tokensHash: "green" };
  delete spec.approvals.design;
  assert.equal(approval(ctx).ok, false);
  delete spec.frozen;
  assert.equal(approval(ctx).ok, false);
});

test("late export registration keeps capability caching, current dialect, source, progress and delivery", async () => {
  const runs = [];
  for (let run = 0; run < 2; run++) {
    const w = loadChunks({ coreOnly: true, internals: true });
    w.CS.ui._.toast = () => {};
    let progressed = false, fileBlock = null, freezeOk = false;
    const ctx = {
      spec: { id: "post", mode: "fast", approvals: {}, frozen: {}, cover: { motion: { recipe: "stamp" } } }, brand: {}, assets: () => null,
      caps: { downloads: true }, bus: { on() {}, emit() { if (ctx.exp && ctx.exp.done === 1) progressed = true; } },
      qa: { all: [], stale: false, generation: 0 }, blockers() { return (this.qa.fileFindings || []).filter((r) => r.sev === "BLOCK"); },
      anyAi: () => false, commit(fn) { this.spec = fn(this.spec); },
    };
    vm.runInContext(chunkText("cs-brandbook.js"), w);
    const calls = [];
    let capsCalls = 0;
    w.CS.core.freeze = { verify: () => ({ ok: freezeOk }) };
    w.CS.core.resolve = { post: () => ({}) };
    w.document.querySelectorAll = () => [];
    w.CS.export = {
      capabilities: async () => { capsCalls++; return { videoEncoder: true }; },
      kit: async (spec, context, opts) => {
        calls.push([context.dialect, opts.dialect, /Feather and Tabler, MIT/.test(context.sourceHtml())]);
        context.onProgress({ done: 1, total: 1, label: "kit" });
        return { zip: { path: "kit.zip", bytes: new Uint8Array([1]) }, skipped: [],
          report: { status: fileBlock ? "block" : "pass", results: fileBlock ? [fileBlock] : [] } };
      },
      slides: async () => [{ path: "slide.png", bytes: new Uint8Array([1]) }],
      cover: async () => { throw Object.assign(new Error("cancelled"), { code: "E_ABORTED" }); },
      save: async (files) => ({ saved: files.map((f) => f.path), failed: [], declined: [] }),
      text: { postingGuide: (dialect) => ({ bytes: new TextEncoder().encode(dialect) }) },
    };
    w.CS.ui.__test.ensureExport(ctx);
    const state = ctx.exp;
    w.CS.ui.__test.ensureExport(ctx);
    assert.equal(ctx.exp, state, "attaching again preserves export state");
    await Promise.all([ctx.exportCaps(), ctx.exportCaps()]);
    assert.equal(capsCalls, 1);
    w.CS.ui.setUiDialect("eg");
    assert.equal(ctx.postingGuideText(), "eg");
    w.CS.ui.setUiDialect("en");
    assert.equal(ctx.postingGuideText(), "en");
    assert.equal((await ctx.exportKit()).failed[0].error, "script", "fast mode still needs explicit text approval");
    ctx.spec.approvals.script = { at: "2026-12-01" };
    assert.equal((await ctx.exportKit()).failed[0].error, "design", "a freeze alone is not approval");
    ctx.spec.approvals.design = { at: "2026-12-01" };
    assert.equal((await ctx.exportKit()).failed[0].error, "design", "a stale freeze cannot pass");
    assert.equal(calls.length, 0, "no file was prepared before approval");
    freezeOk = true;
    fileBlock = { rule: "V1.loop", gate: "V1", sev: "BLOCK", el: "3x4/01-cover.mp4" };
    assert.equal((await ctx.exportKit()).failed[0].error, "export-qa");
    assert.equal(ctx.exp.last.reason, "pack", "the file refusal survives job completion");
    assert.equal(ctx.exportReadiness().reason, "blocked");
    assert.notEqual(ctx.spec.checkpoint, "exported");
    ctx.setExportOption("video", false);
    assert.equal(ctx.blockers().length, 0, "a changed file selection gets a fresh file check");
    assert.equal(ctx.exp.last.reason, "pack", "the previous refusal stays visible while correcting it");
    fileBlock = null;
    const result = await ctx.exportKit();
    assert.deepEqual(plain(result.saved), ["kit.zip"]);
    assert.equal(ctx.spec.checkpoint, "exported");
    assert.equal(ctx.exp.running, false);
    assert.equal(progressed, true, "kit progress reaches the UI before the save job begins");
    assert.deepEqual(calls, [["en", "en", true], ["en", "en", true]]);
    assert.deepEqual(plain((await ctx.exportFiles("png")).saved), ["slide.png"]);
    assert.equal(await ctx.exportFiles("mp4"), null);
    assert.equal(ctx.exp.running, false);
    assert.equal(ctx.exp.ctrl, null);
    runs.push(calls);
  }
  assert.deepEqual(runs[0], runs[1]);
});

test("the still cover after a cover video that failed its file check: findings of the video file do not block a kit with no video, every other blocker still does", async () => {
  const w = loadChunks({ coreOnly: true, internals: true });
  w.CS.ui._.toast = () => {};
  const calls = [];
  const loop = { rule: "V1.loop", gate: "V1", sev: "BLOCK", el: "3x4/01-cover.mp4", slide: null };
  const ctx = {
    spec: { ...kitSpec({ cover: { motion: { recipe: "stamp" } } }), id: "post", mode: "fast", approvals: { script: { at: "2026-12-01" }, design: { at: "2026-12-01" } }, frozen: {} }, brand: {}, assets: () => null,   // a spec the schema accepts, three slides and a caption pack, as the card's own tests use
    caps: { downloads: true }, bus: { on() {}, emit() {} }, qa: { all: [], stale: false, generation: 0, fileFindings: [] },
    blockers() { return this.qa.fileFindings.filter((r) => r.sev === "BLOCK" && !r.overridden); },
    anyAi: () => false, commit(fn) { this.spec = fn(this.spec); },
  };
  vm.runInContext(chunkText("cs-brandbook.js"), w);
  w.CS.core.freeze = { verify: () => ({ ok: true }) };
  w.CS.core.resolve = { post: () => ({}) };
  w.document.querySelectorAll = () => [];
  w.CS.export = {
    capabilities: async () => ({ videoEncoder: true, h264: true }),
    kit: async (spec, context, opts) => {
      calls.push(opts.video);
      const results = opts.video === false ? [] : [loop];
      return { zip: { path: "kit.zip", bytes: new Uint8Array([1]) }, files: [1, 2, 3].map((n) => ({ path: `3x4/0${n}-slide.png`, w: 1080, h: 1440 })), skipped: [], video: opts.video === false ? [] : [{ loop: { source: "file" } }],
        report: { status: results.some((r) => r.sev === "BLOCK") ? "block" : "pass", results } };
    },
    save: async (files) => ({ mode: "anchor", saved: files.map((f) => f.path), failed: [], declined: [] }),
    text: { postingGuide: () => ({ bytes: new Uint8Array() }) },
  };
  w.CS.ui.__test.ensureExport(ctx);
  w.CS.ui.setUiDialect("eg");
  // the first export: the video file fails its check
  assert.equal((await ctx.exportKit()).failed[0].error, "export-qa");
  assert.deepEqual(plain(ctx.exp.made.items.find((x) => x.id === "video")).action, "still");
  assert.equal(ctx.qa.fileFindings.length, 1, "the failed video file's finding is among the findings");
  assert.equal(ctx.exportReadiness().reason, "blocked", "with the video, the failed file still blocks");
  assert.equal(ctx.exportReadiness({ video: false }).ok, true, "findings that belong to the video file do not block a kit with no video");
  // the button: the kit with the still cover is made and handed over
  const still = await ctx.exportKit({ video: false });
  assert.deepEqual(plain(still.saved), ["kit.zip"], "the kit zip is requested");
  assert.deepEqual(calls, [true, false], "the kit was made without the video");
  const made = ctx.exp.made.items.find((x) => x.id === "video");
  assert.deepEqual([made.ok, made.off, made.action], [true, true, undefined], "the card says the cover leaves as a still image, with no way out to offer");
  assert.equal(ctx.exp.fileLoop, null, "nothing says the video is broken, or fine, about a kit that has none");
  assert.equal(ctx.blockers().length, 0, "the failed video is no longer among the findings");
  // later with the video again: the video is checked again from its file
  assert.equal((await ctx.exportKit()).failed[0].error, "export-qa");
  assert.deepEqual(calls, [true, false, true]);
  // another blocker is not the video file's: it still stops the still-cover kit
  ctx.qa.fileFindings = [loop, { rule: "L1.overflow", gate: "L1", sev: "BLOCK", el: "s01.headline", slide: "s01" }];
  assert.equal(ctx.exportReadiness({ video: false }).reason, "blocked");
  const refused = await ctx.exportKit({ video: false });
  assert.equal(refused.failed[0].error, "blocked");
  assert.deepEqual(calls, [true, false, true], "no kit was made");
});

test("serialized HTML notice agrees byte for byte with the Python builder", () => {
  const source = fs.readFileSync(path.join(root, "src/ui/serialize.js"), "utf8");
  const notice = JSON.parse(source.match(/var NOTICE_TEXT = (".*");/)[1]);
  const py = fs.readFileSync(path.join(skill, "scripts/build_studio.py"), "utf8");
  const parts = py.match(/NOTICE = \(([^]*?)\)\r?\n/)[1].match(/"[^"]*"/g).map((part) => JSON.parse(part));
  assert.equal(notice, parts.join(""));
});

function draftHarness(disk = new Map(), base = cleanSpec()) {
  const w = loadChunks({ internals: true, coreOnly: true, toasts: [] });
  for (const source of ["src/lib/patch.js", "src/core/spec.js"]) {
    vm.runInContext(fs.readFileSync(path.join(root, source), "utf8"), w);
  }
  w.localStorage = { getItem: (k) => disk.get(k) ?? null, setItem: (k, v) => disk.set(k, v), removeItem: (k) => disk.delete(k) };
  w.document.querySelectorAll = () => [];
  const ctx = w.CS.ui.__test.createCtx(new Element("div"), { spec: plain(base) });
  w.CS.ui.__test.attachPersist(ctx);
  return { ctx, w };
}

test("a local draft survives tab closure and a saved chat patch keeps its original base revision", async () => {
  const disk = new Map();
  const first = draftHarness(disk);
  const base = plain(first.ctx.base);
  first.ctx.setStyle({ presetId: "notebook@1.0" });
  first.ctx.setMotion({ recipe: "stamp", seconds: 5 });
  const reopened = draftHarness(disk, base);
  await reopened.ctx.restoreStash();
  assert.equal(reopened.ctx.spec.style.presetId, "notebook@1.0");
  assert.equal(reopened.ctx.spec.cover.motion.recipe, "stamp");
  assert.equal(reopened.ctx.dirty, true);
  let clip;
  reopened.w.navigator.clipboard = { writeText: async (text) => { clip = JSON.parse(text); } };
  const result = await reopened.ctx.save("manual");
  assert.ok(result.local && result.copied);
  assert.equal(clip.baseRev, base.rev);
  const applied = reopened.w.CS.core.patch.apply(base, clip.patch);
  assert.deepEqual(plain(applied.cover.motion), plain(reopened.ctx.spec.cover.motion));
  assert.equal(applied.style.presetId, "notebook@1.0");
  const nextTab = draftHarness(disk, base);
  await nextTab.ctx.restoreStash();
  assert.ok(nextTab.ctx.deviceSavedAt());
  nextTab.ctx.setMotion({ seconds: 6 });
  assert.equal(nextTab.ctx.deviceSavedAt(), null);
});

test("edits during hosted publishing survive both host reload and a successful in-place response", async () => {
  const disk = new Map(), { w, ctx } = draftHarness(disk);
  let submitted, finish, notify;
  const started = new Promise((resolve) => { notify = resolve; });
  w.CS.emit = (name, event) => { if (name === "cs:save-request") submitted = event.spec; };
  w.claude = { use: async (name) => name === "artifact" ? { publish: () => new Promise((resolve) => { finish = resolve; notify(); }) } : null };
  ctx.setStyle({ presetId: "poster@1.0" });
  const saving = ctx.save("manual");
  await started;
  ctx.setMotion({ seconds: 5 });
  const reloaded = draftHarness(new Map(disk), submitted);
  await reloaded.ctx.restoreStash();
  assert.equal(reloaded.ctx.base.rev, submitted.rev);
  assert.equal(reloaded.ctx.spec.cover.motion.seconds, 5);
  assert.equal(reloaded.ctx.dirty, true);
  finish();
  assert.equal((await saving).mode, "publish");
  assert.equal(ctx.base.rev, submitted.rev);
  assert.equal(ctx.spec.cover.motion.seconds, 5);
  assert.equal(ctx.dirty, true);
});

test("a changed script needs its own approval again while a restyle keeps the reviewed words", () => {
  const { ctx } = draftHarness();
  ctx.spec.approvals = { script: { at: "2026-01-01T00:00:00Z" } };
  ctx.setStyle({ presetId: "poster@1.0" });
  assert.ok(ctx.spec.approvals.script);
  ctx.setSlide(ctx.slides()[0].id, { headline: "كلام جديد" });
  assert.equal(ctx.spec.approvals.script, undefined);
  assert.equal(ctx.spec.checkpoint, "script");
});

/* ---- Studio part 2a: first-run hint, switch markup and the stylesheet's system ----------------------------------------------------------- */
const nodesOf = (n) => [n, ...(n.children || []).flatMap(nodesOf)];
const fakeStore = (blocked = false) => {
  const m = new Map();
  return { getItem: (k) => { if (blocked) throw new Error("blocked"); return m.has(k) ? m.get(k) : null; }, setItem: (k, v) => { if (blocked) throw new Error("blocked"); m.set(k, String(v)); }, removeItem: (k) => m.delete(k), _m: m };
};

test("the first-run hint shows three steps, is dismissible and is remembered on the device", () => {
  const store = fakeStore();
  const w = loadChunks();
  w.localStorage = store;
  w.CS.ui._.loadUiStrings();
  w.CS.ui.setUiDialect("eg");
  const hint = w.CS.ui._.firstRunHint({});
  assert.ok(hint, "a first visit shows the hint");
  assert.equal(hint.attrs.role, "region");
  assert.equal(nodesOf(hint).filter((n) => n.tagName === "li").length, 3);
  const buttons = nodesOf(hint).filter((n) => n.tagName === "button");
  assert.ok(buttons.length >= 2, "an icon close and a text button");
  assert.ok(buttons.some((b) => b.attrs["aria-label"]), "the icon-only close has a label");
  assert.equal(store._m.size, 0, "showing the hint writes nothing");
  buttons[buttons.length - 1].listeners.click();
  assert.equal(store.getItem("cs-hint-done"), "1");
  assert.equal(w.CS.ui._.firstRunHint({}), null, "a rebuild in the same page does not bring it back");
  // a new page on the same device
  const next = loadChunks();
  next.localStorage = store;
  next.CS.ui._.loadUiStrings();
  assert.equal(next.CS.ui._.firstRunHint({}), null, "a later visit never shows it again");
});

test("the first-run hint stays closed for the page when storage is blocked", () => {
  const w = loadChunks();
  w.localStorage = fakeStore(true);
  w.CS.ui._.loadUiStrings();
  const hint = w.CS.ui._.firstRunHint({});
  assert.ok(hint);
  nodesOf(hint).filter((n) => n.tagName === "button").pop().listeners.click();
  assert.equal(w.CS.ui._.firstRunHint({}), null);
});

test("the first-run hint has its words in every dialect", () => {
  for (const key of ["hint.title", "hint.1", "hint.2", "hint.3", "hint.done", "frame.failed"]) {
    for (const d of ["eg", "gulf", "levant", "msa-white", "en"]) {
      const v = strings.strings[key]?.[d];
      assert.ok(typeof v === "string" && v.trim().length > 2, `${key} / ${d}`);
      if (d !== "en") assert.match(v, /[؀-ۿ]/, `${key} / ${d} is Arabic`);
    }
  }
});

test("a switch keeps its input first and puts the state word next to the track", () => {
  const sw = win.CS.ui._.switchBox("Label", true, () => {}, "hint");
  const kids = sw.children;
  assert.equal(kids[0].tagName, "input");
  const ctl = kids.find((k) => k.className === "ui-switch-ctl");
  assert.ok(ctl, "the track and its state word share one control group");
  const inner = nodesOf(ctl);
  assert.ok(inner.some((n) => /ui-switch-value/.test(n.className || "")), "state word inside the control group");
  assert.ok(inner.some((n) => /ui-switch-track/.test(n.className || "")), "track inside the control group");
});

const css = fs.readFileSync(path.join(skill, "runtime", "studio.css"), "utf8");
test("the stylesheet works from one type scale, one radius set and one motion rule", () => {
  for (const token of ["--ui-fs-title", "--ui-fs-section", "--ui-fs-body", "--ui-fs-meta", "--ui-s-4", "--ui-r-0", "--ui-r-3", "--ui-r-pill", "--ui-shadow-sm", "--ui-shadow-lg", "--ui-t-fast", "--ui-t", "--ui-ctl"]) {
    assert.match(css, new RegExp(token + ":"), token);
  }
  const literal = [...css.matchAll(/(?<![-\w])font-size:\s*(\d+(?:\.\d+)?)px/g)].map((m) => m[1]);
  assert.deepEqual([...new Set(literal)].sort(), ["16", "20", "22", "24"].filter((v) => literal.includes(v)), "type sizes come from the scale; only specimens keep a literal");
  assert.match(css, /@media \(prefers-reduced-motion: reduce\)/);
  assert.match(css, /\.ui-app :focus-visible \{ outline: 3px solid var\(--ui-accent\)/);
  assert.match(css, /\.ui-btn\[aria-busy="true"\]/);
});

test("both dark blocks define every colour token the light theme defines", () => {
  const tokens = (block) => new Set([...block.matchAll(/(--ui-[a-z0-9-]+):/g)].map((m) => m[1]));
  const light = tokens(css.slice(css.indexOf(":root {"), css.indexOf("@media (prefers-color-scheme: dark)")));
  const mediaDark = tokens(css.slice(css.indexOf("@media (prefers-color-scheme: dark)"), css.indexOf(':root[data-theme="dark"]')));
  const forcedDark = tokens(css.slice(css.indexOf(':root[data-theme="dark"]'), css.indexOf("html, body {")));
  const colours = [...light].filter((k) => /^--ui-(bg|surface|surface-2|well|ink|ink-2|muted|line|line-2|accent|accent-ink|accent-text|accent-soft|ok|ok-soft|warn|warn-soft|bad|bad-soft|info|info-soft|shadow|shadow-sm|shadow-lg|toast-ok|toast-hl|toast-bad)$/.test(k));
  assert.ok(colours.length >= 24, "the colour tokens were found");
  for (const k of colours) { assert.ok(mediaDark.has(k), "auto dark: " + k); assert.ok(forcedDark.has(k), "forced dark: " + k); }
});

test("the Text screen shows no internal hook code, and the Brand Home names a motion recipe instead of its id", () => {
  const src = fs.readFileSync(path.join(root, "src/ui/screen-script.js"), "utf8");
  const hookBlock = src.slice(src.indexOf("function hookBlock"), src.indexOf("/* ---- cards"));
  assert.ok(hookBlock.length > 200 && !/\.family|\.score|pill\(/.test(hookBlock) && !/ui-score|ui-hook-meta/.test(src), "no hook family or score reaches the creator's Text screen");
  assert.ok(!/ui-score|ui-hook-meta/.test(css), "no dead rule for the removed codes");
  const home = fs.readFileSync(path.join(root, "src/brandbook/home.js"), "utf8");
  assert.ok(!/team\.k\.family/.test(home), "the team memory never lists a family code");
  const w = loadChunks();
  w.CS.motion = { list: () => [{ id: "stamp", label: { ar: "ختم", en: "Stamp" } }] };
  w.CS.ui._.loadUiStrings();
  w.CS.ui.setUiDialect("eg");
  assert.equal(w.CS.ui._pure.motionLabel("stamp"), "ختم");
  assert.equal(w.CS.ui._pure.motionLabel("highlight-sweep"), "", "an unknown id shows nothing, never the id");
  w.CS.ui.setUiDialect("en");
  assert.equal(w.CS.ui._pure.motionLabel("stamp"), "Stamp");
});

test("the hint card is named by its heading, control sizes read one token and transitions read the motion tokens", () => {
  const hint = fs.readFileSync(path.join(root, "src/brandbook/firstrun.js"), "utf8");
  assert.ok(/aria-labelledby/.test(hint) && !/"aria-label": t\("hint.title"\)/.test(hint));
  assert.ok(!/min-(height|width|block-size|inline-size):\s*4[024]px/.test(css), "no literal 40/42/44 px control size");
  assert.ok(!/transition:[^;}]*\.\d+s/.test(css), "transitions read the motion tokens");
});

/* ---- Studio part 2b-1: the phone editor, the looks, the three covers ------------------------------------------------------------------ */
const ed = loadChunks();
ed.CS.ui._.loadUiStrings();
ed.CS.ui.setUiDialect("eg");
const E = ed.CS.ui._pure;
const strip = (v) => JSON.parse(JSON.stringify(v));

test("the tools sheet opens and closes by tap, flick, drag and Escape, and a small slip changes nothing", () => {
  assert.equal(E.sheetNext(false, { type: "toggle" }), true);
  assert.equal(E.sheetNext(true, { type: "toggle" }), false);
  assert.equal(E.sheetNext(false, { type: "open" }), true);
  assert.equal(E.sheetNext(true, { type: "close" }), false);
  assert.equal(E.sheetNext(false, { type: "drag", dy: -80, vy: -0.1 }), true, "pulled up");
  assert.equal(E.sheetNext(true, { type: "drag", dy: 80, vy: 0.1 }), false, "pulled down");
  assert.equal(E.sheetNext(false, { type: "drag", dy: -10, vy: -0.9 }), true, "a short flick up");
  assert.equal(E.sheetNext(true, { type: "drag", dy: 10, vy: 0.9 }), false, "a short flick down");
  assert.equal(E.sheetNext(true, { type: "drag", dy: 8, vy: 0.05 }), true, "a slip keeps the state");
  assert.equal(E.sheetNext(false, { type: "drag", dy: -8, vy: -0.05 }), false);
  assert.equal(E.sheetNext(true, { type: "nothing" }), true);
});

test("the keyboard inset comes from the visual viewport and ignores browser-bar changes", () => {
  assert.equal(E.keyboardInset(844, { height: 844, offsetTop: 0 }), 0);
  assert.equal(E.keyboardInset(844, { height: 520, offsetTop: 0 }), 324);
  assert.equal(E.keyboardInset(844, { height: 500, offsetTop: 40 }), 304, "a scrolled visual viewport counts its offset");
  assert.equal(E.keyboardInset(844, { height: 790, offsetTop: 0 }), 0, "a retracting address bar is not a keyboard");
  assert.equal(E.keyboardInset(844, null), 0);
});

test("the save indicator tells its states apart by shape and never by colour alone", () => {
  const keys = ["save.saving", "top.unsaved", "save.file-unsaved", "save.no-storage", "save.device-time", "save.host-time", "save.original"];
  const shapes = Object.fromEntries(keys.map((k) => [k, E.saveIndicator(k).shape]));
  assert.equal(shapes["save.saving"], "spinner");
  assert.equal(shapes["top.unsaved"], "dot");
  assert.equal(shapes["save.file-unsaved"], "dot");
  assert.equal(shapes["save.no-storage"], "slash");
  assert.equal(shapes["save.device-time"], "check");
  assert.equal(shapes["save.host-time"], "check");
  assert.equal(shapes["save.original"], "ring");
  assert.notEqual(shapes["top.unsaved"], shapes["save.device-time"]);
  assert.notEqual(shapes["save.original"], shapes["top.unsaved"]);
});

const preset = (id, extra = {}) => ({ id, version: "1.0", name: { ar: "ن-" + id, en: id[0].toUpperCase() + id.slice(1) }, bestFor: ["x"], description: { ar: "وصف", en: "A look. And more." }, variants: { cover: ["top"] }, ...extra });
const SEVEN = ["swiss", "creator", "notebook", "poster", "interface", "heritage", "presence"];
const sevenPresets = () => SEVEN.map((id) => preset(id, id === "presence" ? { variants: { cover: ["presenter", "top"] } } : {}));
const specWith = (presetId, extra = {}) => ({ style: { presetId: presetId + "@1.0", ...extra }, slides: [{ id: "s01", type: "cover", headline: "ط" }], locale: { dialect: "eg" } });

test("the Style tab lists seven looks in the order creators know, with a plain Arabic one-liner each", () => {
  const list = E.lookEntries({ presets: sevenPresets(), spec: specWith("creator"), brand: null });
  assert.deepEqual(strip(list.map((e) => e.id)), ["creator", "notebook", "poster", "swiss", "interface", "heritage", "presence"]);
  for (const e of list) { assert.ok(e.best && !/^look\.best\./.test(e.best), e.id + " has a one-liner"); assert.ok(!/[A-Za-z]/.test(e.best), e.id + " is Arabic: " + e.best); }
  assert.deepEqual(strip(list.filter((e) => e.current).map((e) => e.id)), ["creator"], "exactly one look is current");
  ed.CS.ui.setUiDialect("en");
  assert.equal(E.lookEntries({ presets: sevenPresets(), spec: specWith("creator"), brand: null })[0].name, "Creator");
  assert.match(E.lookEntries({ presets: sevenPresets(), spec: specWith("creator"), brand: null })[1].best, /study notes/);
  ed.CS.ui.setUiDialect("eg");
});

test("the shipping build shows only the looks it loaded, and an unknown look keeps its own description", () => {
  const shipping = ["creator", "notebook", "poster"].map((id) => preset(id));
  assert.deepEqual(strip(E.lookEntries({ presets: shipping, spec: specWith("poster"), brand: null }).map((e) => e.id)), ["creator", "notebook", "poster"]);
  const odd = E.lookEntries({ presets: [preset("zebra", { description: { ar: "خطوط بيضا وسودا. وكمان حاجات.", en: "Stripes. More." } })], spec: specWith("zebra"), brand: null })[0];
  assert.equal(odd.best, "خطوط بيضا وسودا.");
});

test("a look that needs a photo says so in one plain line, until the brand has one", () => {
  const find = (spec, brand) => E.lookEntries({ presets: sevenPresets(), spec, brand }).find((e) => e.id === "presence");
  const none = find(specWith("creator"), { visual: {} });
  assert.equal(none.needs, "photo");
  assert.match(none.needsText, /صورتك/);
  assert.equal(find(specWith("creator"), null).needs, "photo");
  assert.equal(find(specWith("creator"), { visual: { presenter: { version: 1, poses: { thinking: { portraitAssetId: "p-1" } } } } }).needs, null, "a pose library is enough");
  assert.equal(find(specWith("creator"), { visual: { presenter: { version: 1, avatarAssetId: "p-2" } } }).needs, null);
  const withPortrait = { ...specWith("creator"), cover: { presenter: { assetId: "pose-1", treatment: "cutout" } } };
  assert.equal(find(withPortrait, null).needs, null, "a portrait already on the cover is enough");
  assert.equal(E.lookEntries({ presets: sevenPresets(), spec: specWith("creator"), brand: null }).filter((e) => e.needs).length, 1, "only the look that needs it says so");
});

const personalBrand = (extra = {}) => ({ ext: { savedLook: { name: "ستايل محمد", presetId: "poster", overrides: { "roles.accent": "#E2620E" }, ...extra } } });

test("a personal look saved in the brand comes first, and the older reference-only look is never one", () => {
  assert.deepEqual(strip(E.personalLookOf(personalBrand(), () => true)), { id: "personal", kind: "personal", name: "ستايل محمد", presetId: "poster", overrides: { "roles.accent": "#E2620E" } });
  assert.equal(E.personalLookOf({ ext: { savedLook: { palette: { accent: "#E2620E" }, fonts: { display: "cairo" }, note: "مرجع" } } }, () => true), null, "palette, fonts and a note alone are a reference");
  assert.equal(E.personalLookOf(personalBrand({ presetId: "nope" }), (id) => id !== "nope"), null, "a base that is not loaded is not offered");
  assert.equal(E.personalLookOf(personalBrand({ name: "" }), () => true), null);
  assert.equal(E.personalLookOf(null, () => true), null);
  const list = E.lookEntries({ presets: sevenPresets(), spec: specWith("creator"), brand: personalBrand() });
  assert.equal(list.length, 8);
  assert.equal(list[0].id, "personal");
  assert.equal(list[0].best, "ستايلك الخاص");
  assert.equal(list.filter((e) => e.current).length, 1);
  assert.equal(list[1].current, true, "creator stays current until the personal look is applied");
  const applied = E.lookEntries({ presets: sevenPresets(), spec: specWith("poster", { overrides: { "roles.accent": "#E2620E" } }), brand: personalBrand() });
  assert.deepEqual(strip(applied.filter((e) => e.current).map((e) => e.id)), ["personal"], "the personal look is current only with its own values");
});

test("choosing a look replaces only what the personal look wrote and keeps the creator's own overrides", () => {
  const personal = E.personalLookOf(personalBrand(), () => true);
  const own = { "roles.accent": "#E2620E", "type.display.family": "cairo" };
  const toPersonal = strip(E.styleForLook({ presetId: "creator@1.0", occasionId: "ramadan-2027", overrides: { "type.display.family": "cairo" } }, personal, personal, "1.0"));
  assert.deepEqual(toPersonal, { presetId: "poster@1.0", occasionId: "ramadan-2027", overrides: own });
  const away = strip(E.styleForLook({ presetId: "poster@1.0", overrides: own }, { id: "swiss", kind: "preset", presetId: "swiss" }, personal, "1.2"));
  assert.deepEqual(away, { presetId: "swiss@1.2", overrides: { "type.display.family": "cairo" } }, "the personal accent leaves, the creator's font stays");
  const plain = strip(E.styleForLook({ presetId: "creator@1.0" }, { id: "swiss", kind: "preset", presetId: "swiss" }, personal, "1.2"));
  assert.deepEqual(plain, { presetId: "swiss@1.2" }, "no empty overrides object is left behind");
});

test("looks: a post in the saved identity offers that look alone, and its preview carries the identity", () => {
  const spec = specWith("identity", { identity: { id: "raihan", rev: 2 } });
  const list = E.lookEntries({ presets: [...sevenPresets(), preset("identity")], spec, brand: personalBrand() });
  assert.deepEqual(strip(list.map((e) => [e.id, e.current])), [["identity", true]]);
  assert.deepEqual(strip(E.lookPreviewSpec(spec, list[0], null).style.identity), { id: "raihan", rev: 2 });
  assert.equal(E.lookEntries({ presets: sevenPresets(), spec: specWith("poster"), brand: null }).length, 7, "every other post keeps the seven looks");
});

test("a look preview shows the creator's own cover in that look, the personal one with its values", () => {
  const spec = specWith("creator", { overrides: { "roles.accent": "#111111" }, metaLabel: "م" });
  const [personal, creator] = E.lookEntries({ presets: sevenPresets(), spec, brand: personalBrand() });
  assert.deepEqual(strip(E.lookPreviewSpec(spec, creator).style), { presetId: "creator@1.0", metaLabel: "م" });
  assert.deepEqual(strip(E.lookPreviewSpec(spec, personal).style), { presetId: "poster@1.0", metaLabel: "م", overrides: { "roles.accent": "#E2620E" } });
});

test("a look whose fonts this page does not carry keeps its card, and the page still opens", () => {
  const { CS } = loadChunks({ console: { error() {}, warn() {}, log() {} } });   // a page built with one look's fonts (build_studio.py --fonts current)
  CS.motion = { presenter: { excluded: () => true, defaultRecipe: () => "breathe" }, recipes: { breathe: { feel: "calm" } } };
  CS.core.compose = { presenterCover() { throw new CS.CSError("E_FONT_MISSING", 'The font "inter" is not in the font registry.'); } };
  const spec = { ...specWith("creator"), cover: { motion: { recipe: "stamp" } } };
  const shown = CS.ui._pure.lookPreviewSpec(spec, { id: "presence", kind: "preset", presetId: "presence" }, null);
  assert.deepEqual([shown.style.presetId, shown.cover.motion.recipe], ["presence@1.0", "stamp"]);
});

const hookSpec = () => ({
  slides: [{ id: "s01", type: "cover", headline: "قديم ==مهم==", sub: "فرعي", kicker: "تمهيد", variant: "top" }, { id: "s02", type: "item", title: "ب" }],
  hook: {
    id: "h01", family: "P4", cover: "قديم مهم", source: "library", candidateId: "c1", fitted: { headline: "قديم ==مهم==", sub: "فرعي", kicker: "تمهيد" },
    alternates: [
      { id: "h02", family: "P7", cover: "بديل أول", source: "pack", pack: "my-hooks", candidateId: "c2", fitted: { headline: "بديل ==أول==", sub: "سطره" } },
      { id: "h03", family: "P2", cover: "بديل تاني", source: "free", freeReason: "سؤال", candidateId: "c3", fitted: { headline: "بديل تاني" } }
    ]
  }
});

test("the three covers are the chosen one and the two alternates, in a fixed order that survives a choice", () => {
  const spec = hookSpec();
  const list = E.coverCandidates(spec);
  assert.deepEqual(strip(list.map((c) => [c.id, c.role, c.source])), [["h01", "chosen", "library"], ["h02", "alternate", "pack"], ["h03", "alternate", "free"]]);
  const order = strip(E.coverOrder(list, null));
  assert.deepEqual(order, ["h01", "h02", "h03"]);
  const after = E.coverCandidates(E.coverPreviewSpec(spec, "h02", { heroMax: 6, words: (s) => String(s).split(/\s+/).length }));
  assert.deepEqual(strip(after.map((c) => c.id)).sort(), ["h01", "h02", "h03"], "the same three covers");
  assert.equal(after.find((c) => c.role === "chosen").id, "h02");
  assert.deepEqual(strip(E.coverOrder(after, order)), ["h01", "h02", "h03"], "cards do not move when one is chosen");
  assert.deepEqual(strip(E.coverOrder(after, ["x", "y", "z"])), ["h02", "h01", "h03"], "a different set starts over, chosen first");
  assert.deepEqual(strip(E.coverCandidates({ slides: [], hook: { id: "h01", family: "P4", cover: "ك" } }).map((c) => c.id)), ["h01"]);
  assert.deepEqual(strip(E.coverCandidates({ slides: [] })), []);
});

test("the preview of a cover is the spec the choice will write: fitted fields, the old cover kept with where it came from", () => {
  const spec = hookSpec();
  const next = strip(E.coverPreviewSpec(spec, "h02", { heroMax: 6, words: () => 3 }));
  assert.equal(next.slides[0].headline, "بديل ==أول==");
  assert.equal(next.slides[0].sub, "سطره");
  assert.equal("kicker" in next.slides[0], false, "a field the fitted cover does not have is gone");
  assert.equal(next.slides[0].variant, "top", "the layout stays");
  assert.equal(next.hook.id, "h02");
  assert.equal(next.hook.source, "pack");
  assert.equal(next.hook.pack, "my-hooks");
  assert.equal(next.hook.candidateId, "c2");
  assert.deepEqual(next.hook.alternates.map((a) => [a.id, a.source, a.candidateId]), [["h01", "library", "c1"], ["h03", "free", "c3"]]);
  assert.equal("alternates" in next.hook.alternates[0], false);
  assert.equal(next.slides[1].title, "ب", "the other slides are untouched");
  assert.equal(strip(spec).slides[0].headline, "قديم ==مهم==", "the original spec is not changed");
});

test("an older alternate without a fitted record is placed with the shared cover rule", () => {
  const spec = hookSpec();
  spec.hook.alternates[0] = { id: "h02", family: "P7", cover: "واحد اتنين: ثلاثة أربعة" };
  const words = (s) => String(s).trim().split(/\s+/).length;
  const next = strip(E.coverPreviewSpec(spec, "h02", { heroMax: 6, words }));
  assert.equal(next.hook.id, "h02");
  assert.equal(next.slides[0].headline, "واحد اتنين", "the first beat is the headline");
  assert.equal(next.slides[0].sub, "ثلاثة أربعة", "the rest is the sub line");
  assert.deepEqual(next.hook.alternates.map((a) => a.id), ["h01", "h03"]);
  assert.equal(next.hook.alternates[0].source, "library", "what the swap knows about the old cover is kept");
});

const coverCtx = (spec) => {
  const calls = { commits: [], toasts: [], qa: 0 };
  const ctx = {
    spec, plugin: { cover: { heroMaxWords: 6 } }, words: (s) => String(s).trim().split(/\s+/).length,
    slides: () => ctx.spec.slides,
    commit(fn, opts) { calls.commits.push(opts); const next = fn(ctx.spec); if (next === ctx.spec) return false; ctx.spec = next; return true; },
    runTextQa() { calls.qa++; }, undo() {}
  };
  ed.CS.ui._.toast = (m, kind, o) => calls.toasts.push([m, kind, !!(o && o.action)]);
  return { ctx, calls };
};

test("choosing a cover goes through the one commit path as a hook change, with an undo", () => {
  const { ctx, calls } = coverCtx(hookSpec());
  assert.equal(ed.CS.ui._.chooseCover(ctx, "h03"), true);
  assert.deepEqual(strip(calls.commits[0]), { path: "/hook", slides: ["s01"] });
  assert.equal(ctx.spec.hook.id, "h03", "the picked id is the hook id, which the hook workflow keys on");
  assert.equal(calls.qa, 1);
  assert.deepEqual(calls.toasts[0].slice(1), ["ok", true]);
  assert.equal(ed.CS.ui._.chooseCover(ctx, "h03"), false, "choosing the chosen cover does nothing");
  assert.equal(ed.CS.ui._.chooseCover(ctx, "nope"), false);
  assert.equal(calls.commits.length, 1);
});

test("the quick row of each tool offers that tool's main choices and runs them through the same actions", () => {
  const log = [];
  const slide = { id: "s02", type: "item", variant: undefined, media: { slot: "photo" } };
  const spec = { ...hookSpec(), slides: [hookSpec().slides[0], slide], style: { presetId: "poster@1.0" }, locale: { dialect: "eg", digits: "western" } };
  const ctx = {
    spec, brand: null, sel: "s02", presets: () => sevenPresets(), preset: () => preset("poster", { variants: { item: ["base", "wide"] } }),
    slide: () => slide, slides: () => spec.slides, index: () => 1,
    applyLook: (e) => log.push(["look", e.id]), setDigits: (v) => log.push(["digits", v]), setDialect: (v) => log.push(["dialect", v]),
    setSlide: (id, patch) => log.push(["slide", id, strip(patch)]), focusSlot: (k) => log.push(["focus", k]), attachFile: () => {}
  };
  const style = E.quickChoices(ctx, "style");
  assert.equal(style.length, 7);
  assert.equal(style.find((c) => c.pressed).key, "look:poster");
  style[0].run(); assert.deepEqual(log.pop(), ["look", "creator"]);
  const text = E.quickChoices(ctx, "text");
  assert.deepEqual(strip(text.map((c) => c.key)).slice(0, 3), ["edit", "digits:western", "digits:arabic-indic"]);
  assert.equal(text.find((c) => c.key === "digits:western").pressed, true);
  text.find((c) => c.key === "digits:arabic-indic").run(); assert.deepEqual(log.pop(), ["digits", "arabic-indic"]);
  const visual = E.quickChoices(ctx, "visual");
  assert.equal(visual.find((c) => c.pressed).key, "slot:photo");
  visual.find((c) => c.key === "slot:icon").run(); assert.deepEqual(log.pop(), ["slide", "s02", { media: { slot: "icon" } }]);
  const slideTool = E.quickChoices(ctx, "slide");
  assert.deepEqual(strip(slideTool.map((c) => c.key)), ["variant:base", "variant:wide", "move:-1", "move:1", "duplicate"]);
  assert.equal(slideTool[0].pressed, true);
  assert.equal(slideTool.find((c) => c.key === "move:1").disabled, true, "the last slide cannot move later");
  slideTool[1].run(); assert.deepEqual(log.pop(), ["slide", "s02", { variant: "wide" }]);
  ctx.index = () => 0; ctx.slide = () => spec.slides[0]; ctx.sel = "s01";
  const cover = E.quickChoices(ctx, "slide");
  assert.deepEqual(strip(cover.filter((c) => c.kind === "cover").map((c) => c.key)), ["cover:h01", "cover:h02", "cover:h03"], "on the cover the slide tool offers the three covers");
  assert.equal(cover[0].pressed, true);
});

test("the new words exist in all five dialects and no look line or cover line shows a code", () => {
  const keys = Object.keys(strings.strings).filter((k) => /^(sheet|look|covers|quick)\./.test(k) || k === "design.approve.short");
  assert.ok(keys.length >= 24, "the new keys are there");
  for (const k of keys) for (const d of ["eg", "gulf", "levant", "msa-white", "en"]) {
    const v = strings.strings[k][d];
    assert.ok(typeof v === "string" && v.length > 0, k + " in " + d);
    assert.ok(!/\b(P\d+|F\d+|S\d+)\b/.test(v), k + " shows a code");
  }
  for (const id of loadedPresetIds) assert.ok(strings.strings["look.best." + id], id);
});

test("a pinch is not a keyboard: zoom is ignored, and only an editable element counts", () => {
  assert.equal(E.keyboardInset(844, { height: 422, offsetTop: 0, scale: 2 }), 0, "zoomed in: the visual viewport is half as tall");
  assert.equal(E.keyboardInset(844, { height: 520, offsetTop: 0, scale: 1 }), 324, "a keyboard at normal zoom");
  const el = (tag, extra = {}) => ({ tagName: tag, ...extra });
  assert.equal(E.isEditableEl(el("TEXTAREA")), true);
  assert.equal(E.isEditableEl(el("INPUT", { type: "text" })), true);
  assert.equal(E.isEditableEl(el("INPUT", { type: "checkbox" })), false);
  assert.equal(E.isEditableEl(el("DIV", { isContentEditable: true })), true, "the slide's own text");
  assert.equal(E.isEditableEl(el("BUTTON")), false);
  assert.equal(E.isEditableEl(null), false);
});

test("the cover swap keeps every field of all three covers, in both directions, through the hook workflow's own function", () => {
  const spec = hookSpec();
  spec.hook.templateId = "tpl-1"; spec.hook.alternates[0].templateId = "tpl-2"; spec.hook.alternates[1].templateId = "tpl-3";
  const opts = { heroMax: 6, words: () => 3 };
  const fields = ["candidateId", "templateId", "source", "pack", "freeReason", "fitted"];
  const own = (spec0) => Object.fromEntries([spec0.hook, ...spec0.hook.alternates].map((c) => [c.id, strip(Object.fromEntries(fields.filter((k) => c[k] !== undefined).map((k) => [k, c[k]])))]));
  const first = own(spec);
  const there = E.swapHookSpec(spec, "h03", opts);
  assert.deepEqual(own(there), first, "after the swap each cover still has its own record");
  assert.equal(there.hook.id, "h03");
  const back = E.swapHookSpec(there, "h01", opts);
  assert.deepEqual(own(back), first, "and after swapping back");
  const norm = (hook) => { const h0 = strip(hook); h0.alternates.sort((x, y) => x.id.localeCompare(y.id)); return JSON.stringify(h0, (k, v) => (v && typeof v === "object" && !Array.isArray(v) ? Object.fromEntries(Object.keys(v).sort().map((x) => [x, v[x]])) : v)); };
  assert.equal(norm(back.hook), norm(spec.hook), "swapping back restores the same three covers (the workflow may reorder the two alternates)");
  assert.equal(back.slides[0].headline, spec.slides[0].headline);
  assert.equal(E.coverPreviewSpec(spec, "h03", opts).hook.id, "h03", "the preview is the same function");
});

test("a look or cover thumbnail depends on the cover and style only, never on the other slides", () => {
  const base = { ...specWith("creator"), slides: [{ id: "s01", type: "cover", headline: "ط" }, { id: "s02", type: "item", title: "ب" }], canvas: { w: 1080, h: 1440 } };
  const edited = { ...base, slides: [base.slides[0], { ...base.slides[1], title: "تعديل" }], rev: 9 };
  assert.equal(E.thumbKey("look:poster", base), E.thumbKey("look:poster", edited), "an inner edit reuses the thumbnail");
  const cover = { ...base, slides: [{ ...base.slides[0], headline: "جديد" }, base.slides[1]] };
  assert.notEqual(E.thumbKey("look:poster", base), E.thumbKey("look:poster", cover), "a cover edit renders again");
  assert.notEqual(E.thumbKey("look:poster", base), E.thumbKey("look:swiss", base));
});

/* ---- Studio 2b-2: the facts panel, what the team added, the sketch ---------------------------------------------------------------------- */
const slidesOf = (n) => Array.from({ length: n }, (_, i) => ({ id: "s" + String(i + 1).padStart(2, "0"), n: i + 1, type: i ? "item" : "cover", headline: "عنوان " + (i + 1), body: "نص الشريحة " + (i + 1) }));
const claim = (id, where, text, extra = {}) => ({ id, where, text, kind: "number", introducedBy: "team", review: "confirmed", status: "not-checked", ...extra });

test("the facts model: states in a creator's terms, reading order, stale words hidden, no codes", () => {
  const spec = { locale: { dialect: "eg" }, slides: slidesOf(4), captionPack: { firstLine: "أول سطر", body: "الكابشن فيه 40% زيادة." } };
  spec.slides[1].body = "زادت 40% في ==شهر==.";
  spec.slides[2].body = "السعر يبدأ من 99 جنيه. وتاريخ الإطلاق 2026.";
  spec.slides[3].body = "قال المدير إن الخدمة مجانية.";
  spec.claims = [
    claim("clm-00000004", "s04.body", "قال المدير إن الخدمة مجانية.", { kind: "attribution", status: "creator-word", creatorWords: "[Studio] ده كلامي", decidedBy: "creator" }),
    claim("clm-00000002", "s03.body", "السعر يبدأ من 99 جنيه.", { status: "official", source: { type: "official", url: "https://example.test/p", title: "صفحة الأسعار", pageDate: "2026-11-01" }, caveat: "في بعض الدول فقط" }),
    claim("clm-00000001", "s02.body", "زادت 40% في شهر.", { introducedBy: "creator-script", review: "proposed" }),
    claim("clm-00000005", "caption.body", "الكابشن فيه 40% زيادة.", { status: "third-party", source: { type: "third-party", url: "javascript:alert(1)", title: "مقال" } }),
    claim("clm-00000006", "s03.body", "كلام اتمسح من الشريحة.", {}),
    claim("clm-00000007", "s09.body", "شريحة مش موجودة.", {}),
    claim("clm-00000008", "s03.body", "وتاريخ الإطلاق 2026.", { review: "dismissed", reason: "date-line", decidedBy: "team", decidedAt: "2026-12-01T10:00:00Z" }),
    claim("clm-00000009", "s02.body", "زادت", { review: "dismissed", reason: "legacy", decidedBy: "team" })
  ];
  const m = P.factsModel(spec, [{ slide: "s02", text: "٣٠٠ ألف", finding: { rule: "SRC1.missing" } }]);
  assert.deepEqual(plain(m.rows.map((r) => [r.id, r.state, r.place.n || "caption"])),
    [["clm-00000001", "open", 2], ["clm-00000002", "official", 3], ["clm-00000004", "own", 4], ["clm-00000005", "other", "caption"]], "reading order, and only claims whose words are still on the post");
  assert.equal(m.rows[1].title, "صفحة الأسعار");
  assert.equal(m.rows[1].date, "2026-11-01");
  assert.equal(m.rows[1].url, "https://example.test/p");
  assert.equal(m.rows[1].caveat, "في بعض الدول فقط");
  assert.equal(m.rows[3].url, "", "only an http(s) address opens");
  assert.deepEqual(plain(m.quiet.map((q) => [q.id, q.reason])), [["clm-00000008", "date-line"]], "a team decision is listed quietly; an old post's legacy set-aside is not a decision");
  assert.equal(m.figures.length, 1);
  assert.equal(m.figures[0].state, "open");
  assert.equal(m.open, 2);
  assert.equal(m.done, 3);
  assert.equal(P.factsModel({ slides: slidesOf(2) }, []).rows.length, 0, "a post with no claims record has an empty panel, not an error");
});

test("the facts panel draws plain words only, one tap decides, and nothing leaks", () => {
  const spec = { locale: { dialect: "eg" }, slides: slidesOf(3) };
  spec.slides[1].body = "زادت 40% في شهر.";
  spec.claims = [claim("clm-00000001", "s02.body", "زادت 40% في شهر.", { introducedBy: "creator-script", review: "proposed" }),
    claim("clm-00000002", "s03.body", "نص الشريحة 3", { status: "official", source: { type: "official", url: "https://example.test/x", title: "المصدر" }, caveat: "تنبيه" }),
    claim("clm-00000003", "s01.headline", "عنوان 1", { review: "dismissed", reason: "count", decidedBy: "team" })];
  const w = loadChunks({ internals: true, coreOnly: false });
  vm.runInContext(fs.readFileSync(path.join(root, "src/core/spec.js"), "utf8"), w);
  w.CS.ui._pure.loadUiStrings();
  const calls = [], committed = [], told = [];
  w.CS.ui._.toast = (message) => told.push(message);
  const nodes = (n) => [n, ...(n.children || []).flatMap(nodes)];
  const textOf = (n) => nodes(n).map((x) => x.nodeValue || x.textContent || "").join(" ");
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    w.CS.ui.setUiDialect(dialect);
    const ctx = { spec, results: () => [], slide: () => null, go: (s) => calls.push(s), select() {}, runTextQa() {}, root: new Element("div"),
      commit: (fn, o) => { committed.push([fn(spec), o]); return true; }, undo() {} };
    const panel = w.CS.ui._.factsPanel(ctx);
    panel.paint();
    const all = textOf(panel.el);
    const codes = dialect === "en" ? /clm-|SRC1|not-checked|creator-word|third-party|introducedBy|dismissed|legacy|date-line/ : /clm-|SRC1|not-checked|creator-word|third-party|official|introducedBy|dismissed|legacy|date-line|[A-Za-z]{3,}/;
    assert.ok(!codes.test(all.replace(/https?:\S+/g, "")), "no id, code or status word on the screen (" + dialect + "): " + all);
    assert.ok(!/facts\.|team\.|sketch\./.test(all), "every string exists in " + dialect + ": " + all);
    const mine = nodes(panel.el).find((n) => n.dataset && n.dataset.csAction === "attest-claim");
    assert.ok(mine, "an open claim has «ده كلامي» (" + dialect + ")");
    assert.equal(nodes(panel.el).filter((n) => n.dataset && n.dataset.csAction === "attest-claim").length, 1, "only the open claim has it");
  }
  w.CS.ui.setUiDialect("eg");
  const ctx = { spec, results: () => [], slide: () => null, go() {}, select() {}, runTextQa() {}, root: new Element("div"), commit: (fn, o) => { committed.push([fn(spec), o]); return true; }, undo() {} };
  const panel = w.CS.ui._.factsPanel(ctx);
  panel.paint();
  const btn = nodes(panel.el).find((n) => n.dataset && n.dataset.csAction === "attest-claim");
  committed.length = 0;
  btn.listeners.click();
  assert.equal(committed.length, 1);
  const row = committed[0][0].claims.find((c) => c.id === "clm-00000001");
  assert.deepEqual(plain([row.status, row.review, row.decidedBy, row.creatorWords]), ["creator-word", "confirmed", "creator", "[Studio] ده كلامي"], "his own word, recorded as a Studio confirmation");
  assert.match(row.decidedAt, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);
  assert.equal(committed[0][1].origin, undefined, "never an approval commit");
  assert.deepEqual(told, [w.CS.ui.t("facts.done")]);
});

test("what the team added: the three lists, each with its slide", () => {
  const spec = { locale: { dialect: "eg" }, slides: slidesOf(3), captionPack: { body: "كابشن" } };
  const pending = {
    added: [{ where: "s02.body", text: "جملة ضافها الفريق.", key: "aaaa1111" }, { where: "caption.body", text: "سطر كابشن جديد.", key: "bbbb2222" }],
    caveats: [claim("clm-00000002", "s03.body", "السعر 99.", { caveat: "في بعض الدول فقط" })],
    decided: [claim("clm-00000003", "s02.body", "إصدار 3", { review: "dismissed", reason: "name", decidedBy: "team" }), claim("clm-00000004", "s03.body", "99 جنيه", { status: "official", decidedBy: "team" })]
  };
  const m = P.teamAddsModel(spec, pending);
  assert.deepEqual(plain(m.added.map((a) => [a.text, a.place.n, a.place.caption])), [["جملة ضافها الفريق.", 2, false], ["سطر كابشن جديد.", 0, true]]);
  assert.deepEqual(plain(m.caveats.map((c) => [c.text, c.note, c.place.n])), [["السعر 99.", "في بعض الدول فقط", 3]]);
  assert.deepEqual(plain(m.decided.map((c) => [c.how, c.reason, c.place.n])), [["set-aside", "name", 2], ["official", "other", 3]]);
  assert.equal(m.count, 5);
  assert.equal(P.teamAddsModel(spec, { added: [], caveats: [], decided: [] }).count, 0);
});

test("the sketch model: every slide type has its own honest composition", () => {
  const types = ["cover", "rehook", "item", "step", "stat", "compare", "myth-fact", "quote", "story-beat", "checklist", "summary", "setup", "proof", "share", "cta", "offer", "testimonial", "poster", "grid", "timeline"];
  const spec = { locale: { dialect: "eg" }, canvas: { w: 1080, h: 1440 }, slides: types.map((type, i) => ({ id: "s" + String(i + 1).padStart(2, "0"), n: i + 1, type, headline: "عنوان طويل شوية لسلايد " + type, title: "عنوان", body: "نص شرح طويل نوعاً ما يكفي لسطرين على الأقل في الاسكتش", sub: "سطر فرعي",
    items: [{ title: "واحد" }, { title: "اتنين" }, { title: "تلاتة" }], sides: [{ text: "الأول" }, { text: "التاني" }], number: type === "stat" ? { value: "40", unit: "%" } : undefined })) };
  const m = P.sketchModel(spec);
  assert.equal(m.w, 100);
  assert.equal(m.h, 133);
  assert.equal(m.rtl, true);
  assert.equal(m.slides.length, 20);
  for (const s of m.slides) {
    assert.equal(s.title, "عنوان طويل شوية لسلايد " + s.type, "the card carries the slide's own words");
    assert.equal(s.role, ["rehook", "setup", "share", "proof", "story-beat"].includes(s.type) ? "sketch.does." + s.type : "");
    assert.ok(s.shapes.length >= 4, s.type + " is more than a blank frame");
    for (const p of s.shapes) {
      const box = p.t === "c" ? [p.x - p.r, p.y - p.r, p.x + p.r, p.y + p.r] : p.t === "l" ? [Math.min(p.x1, p.x2), Math.min(p.y1, p.y2), Math.max(p.x1, p.x2), Math.max(p.y1, p.y2)] : [p.x, p.y, p.x + p.w, p.y + p.h];
      assert.ok(box[0] >= -0.01 && box[2] <= 100.01 && box[1] >= -0.01, s.type + " stays inside the slide's width and starts inside it: " + JSON.stringify(p));
      assert.ok(Number.isFinite(box[0] + box[1] + box[2] + box[3]), s.type + " has finite shapes");
    }
  }
  const of = (type) => m.slides.find((s) => s.type === type).shapes;
  const kind = (shapes, t, f) => shapes.filter((p) => p.t === t && (f === undefined || p.f === f));
  assert.equal(kind(of("compare"), "r", "panel").length, 2, "compare: two panels side by side");
  assert.equal(kind(of("myth-fact"), "r", "panel").length, 2, "myth and fact: two panels");
  assert.equal(kind(of("checklist"), "r", "none").length, 3, "checklist: one box per item (three items)");
  assert.equal(kind(of("grid"), "r", "panel").length, 3, "grid: one cell per item");
  assert.equal(kind(of("timeline"), "c").length, 3, "timeline: one node per step");
  assert.ok(kind(of("stat"), "r", "accent").length >= 1, "stat: the big number block");
  assert.ok(kind(of("cta"), "r", "accent").length >= 1, "cta: a button");
  assert.ok(kind(of("proof"), "l").length >= 2, "proof: a picture frame with its two diagonals");
  // a person on the side, a picture box, a number: from the slide's own fields
  const cover = (extra) => P.sketchModel({ locale: { dialect: "eg" }, slides: [{ id: "s01", n: 1, type: "cover", headline: "عنوان الغلاف", ...extra }] }).slides[0].shapes;
  const head = (shapes) => shapes.filter((p) => p.t === "c" && p.f === "strong");
  assert.equal(head(cover({})).length, 0);
  assert.equal(head(cover({ variant: "presenter" })).length, 1, "a presenter cover shows a person");
  assert.ok(head(cover({ variant: "presenter" }))[0].x < 50, "in a right-to-left post the person stands on the left, the text on the right");
  assert.ok(kind(cover({ media: { slot: "photo" } }), "l").length >= 2, "a photo cover shows a picture box");
  assert.ok(kind(cover({ number: { value: "5" } }), "r", "accent").some((p) => p.h > 20), "a number cover shows the number");
  const ltr = P.sketchModel({ locale: { dialect: "en" }, slides: [{ id: "s01", n: 1, type: "cover", headline: "A cover headline", variant: "presenter" }] });
  assert.equal(ltr.rtl, false);
  assert.ok(ltr.slides[0].shapes.filter((p) => p.t === "c" && p.f === "strong")[0].x > 50, "mirrored for an English post");
  assert.equal(P.sketchModel({ slides: [{ id: "s01", n: 1, type: "item" }], canvas: { w: 1080, h: 1350 } }).h, 125, "the canvas ratio");
  // cheap: no text, no image, no font in what is drawn, and the same spec always draws the same bytes
  const svg = P.sketchSvg(m.slides[0], m);
  assert.ok(svg.startsWith("<svg") && !/<text|<image|<foreignObject|font/i.test(svg));
  assert.equal(P.sketchSvg(m.slides[0], P.sketchModel(spec)), svg);
  assert.ok(Buffer.byteLength(JSON.stringify(m.slides)) < 40000, "a sketch of twenty slides is a few kilobytes");
});

test("the sketch leads only while the script is approved and no design is built", () => {
  const base = { approvals: { script: { at: "t" } }, slides: [{ id: "s01", type: "cover" }], style: {} };
  assert.equal(P.needsSketch(base), true);
  assert.equal(P.needsSketch({ ...base, approvals: {} }), false, "before the script is approved the Script screen is the work");
  assert.equal(P.needsSketch({ ...base, approvals: { script: {}, design: { at: "t" } } }), false);
  assert.equal(P.needsSketch({ ...base, frozen: { lines: {} } }), false);
  assert.equal(P.needsSketch({ ...base, style: { planV: "v1" } }), false);
  assert.equal(P.needsSketch({ ...base, slides: [{ id: "s01", type: "cover", visual: { tone: "base" } }] }), false);
  assert.equal(P.needsSketch({ ...base, slides: [{ id: "s01", type: "cover", free: { html: "<p></p>" } }] }), false);
  assert.equal(P.needsSketch(null), false);
});

test("the strings of 2b-2 exist in every dialect and say no English where Arabic belongs", () => {
  const keys = Object.keys(strings.strings).filter((k) => /^(facts|team\.adds|team\.decided|sketch|preview\.sketch)/.test(k));
  assert.ok(keys.length >= 40);
  for (const k of keys) {
    for (const d of ["eg", "gulf", "levant", "msa-white", "en"]) assert.ok(strings.strings[k][d], k + " in " + d);
    for (const d of ["eg", "gulf", "levant", "msa-white"]) {
      const text = typeof strings.strings[k][d] === "string" ? strings.strings[k][d] : Object.values(strings.strings[k][d]).join(" ");
      assert.ok(!/[A-Za-z]{3,}/.test(text.replace(/\{\w+\}/g, "")), k + " in " + d + " has English: " + text);
    }
  }
  assert.equal(strings.strings["approve.script.unpresented"], undefined, "the refusal toast is gone");
  for (const type of ["rehook", "story-beat", "setup", "proof", "share"]) assert.ok(strings.strings["sketch.does." + type], type);
  assert.ok(strings.strings["sketch.type.unknown"]);
});

test("approving the script with what the team added: the sheet shows it, «شفتهم» approves and marks it presented, «أراجع الأول» only scrolls", async () => {
  const build = () => {
    const w = loadChunks({ internals: true, coreOnly: true, toasts: [] });
    vm.runInContext(fs.readFileSync(path.join(root, "src/core/spec.js"), "utf8"), w);
    w.CS.core.text.stripMarkup = (x) => String(x).replace(/==/g, "");
    w.CS.core.text.visualFields = () => [];
    w.CS.ui._pure.loadUiStrings();
    const spec = { id: "post-1", rev: 3, mode: "guided", checkpoint: "script", locale: { dialect: "eg", digits: "western" }, slides: slidesOf(3), captionPack: { body: "كابشن" },
      claims: [claim("clm-00000002", "s02.body", "نص الشريحة 2", { status: "official", source: { type: "official", url: "https://example.test/x" }, caveat: "في بعض الدول فقط" })] };
    const ctx = w.CS.ui.__test.createCtx(new Element("div"), { spec }, {});
    w.CS.ui.__test.attachQa(ctx);
    const seen = { sheets: [], went: [], revealed: [], saves: 0 };
    ctx.runTextQa = () => [];
    ctx.go = (s) => seen.went.push(s);
    ctx.requestSave = () => { seen.saves++; };
    return { w, ctx, seen };
  };
  for (const [answer, approved] of [["go", true], ["review", false], [null, false]]) {
    const { w, ctx, seen } = build();
    w.CS.ui._.presentTeamAdds = async (c, pending) => { seen.sheets.push(pending); return answer; };
    w.CS.ui._.revealTeamAdds = (c, pending) => seen.revealed.push(pending);
    assert.equal(w.CS.core.approval.unpresented(ctx.spec).caveats.length, 1);
    await ctx.approve("script");
    assert.equal(seen.sheets.length, 1, "the sheet is shown instead of a refusal");
    assert.equal(seen.sheets[0].caveats.length, 1);
    assert.equal(Boolean(ctx.spec.approvals && ctx.spec.approvals.script), approved, String(answer));
    assert.equal(w.CS.core.approval.unpresented(ctx.spec).caveats.length, approved ? 0 : 1, "approving marks what he saw as presented, in the same commit");
    assert.equal(seen.revealed.length, answer === "review" ? 1 : 0);
    assert.equal(seen.went.includes("design"), approved);
    if (approved) {
      assert.equal(ctx.past.length, 1, "one commit, one undo");
      assert.equal(ctx.spec.approvals.script.via, "studio");
      assert.equal(ctx.spec.approvals.script.fingerprint, w.CS.core.approval.fingerprint(ctx.spec, "script"), "the stamp covers the words he saw");
    }
  }
  const { w, ctx, seen } = build();
  ctx.spec = Object.assign({}, ctx.spec, { claims: [] });
  w.CS.ui._.presentTeamAdds = async () => { throw new Error("nothing to show"); };
  await ctx.approve("script");
  assert.ok(ctx.spec.approvals.script, "nothing added: the approval goes straight through");
});

test("the sketch reads what the slide itself holds: free-design pictures, real list counts, a person from the brand, and never throws", () => {
  const spec = { locale: { dialect: "eg" }, style: { presetId: "presence@1.0" }, slides: [
    { id: "s01", type: "cover", headline: "غلاف" },
    { id: "s02", type: "item", title: "لقطة شاشة", free: { html: '<div class="f-root"><h2 data-field="title"></h2><div class="f-shot" data-picture="a" data-fit="contain"></div><p data-field="body"></p></div>' }, body: "شرح" },
    { id: "s03", type: "item", title: "لقطتين", free: { html: '<div class="f-root"><h2 data-field="title"></h2><div class="f-panel"><div data-picture="a"></div><div data-picture="b"></div></div></div>' } },
    { id: "s04", type: "checklist", title: "ست نقط", bullets: ["١", "٢", "٣", "٤", "٥", "٦"] },
    { id: "s05", type: "checklist", title: "نقطتين", bullets: ["١", "٢"] },
    { id: "s06", type: "item", title: "برقم", number: { value: "5" } },
    { id: "s07", type: "item", title: "عادي", body: "نص" },
    { id: "s08", type: "story-beat", title: "حوار", demo: { lines: [null, { who: "me", text: "أهلا" }, undefined] } },
    { id: 's"<x>', type: "mystery", title: "<b>x</b>" },
    null, { id: "s10", type: "cta", title: "اعمل", sides: [null, { text: null }], items: [null] }
  ] };
  const brand = { visual: { presenter: { version: 1, frequency: "cover-closing" } } };
  const m = P.sketchModel(spec, brand);
  assert.equal(m.slides.length, 10, "a null slide is skipped, nothing throws");
  const pics = (sl) => sl.shapes.filter((p) => p.t === "r" && p.f === "pic").length;
  assert.equal(pics(m.slides[1]), 1, "a free design's picture is drawn");
  assert.equal(pics(m.slides[2]), 2, "two pictures that share a parent sit side by side");
  const boxes = (sl) => sl.shapes.filter((p) => p.t === "r" && p.f === "none" && p.s === "accent").length;
  assert.equal(boxes(m.slides[3]), 6, "six rows");
  assert.equal(boxes(m.slides[4]), 2, "two rows");
  assert.ok(m.slides[5].shapes.some((p) => p.f === "accent" && p.h > 10), "a number is drawn");
  assert.notDeepEqual(m.slides[6].shapes, m.slides[5].shapes, "two slides of one type with different content differ");
  assert.ok(m.slides[0].shapes.some((p) => p.t === "c" && p.f === "strong"), "the cover takes the presence person");
  assert.ok(m.slides[9].shapes.some((p) => p.t === "c" && p.f === "strong"), "the closing slide takes one under cover-closing");
  assert.ok(!m.slides[6].shapes.some((p) => p.t === "c" && p.f === "strong"), "inner slides do not");
  assert.equal(m.slides[8].type, "mystery");
  assert.ok(!/[<>"]/.test(P.sketchSvg(m.slides[8], m).replace(/<[^<>]*>/g, "")), "an id with markup in it never reaches the markup");
  assert.ok(!/id="[^"]*[<>]/.test(P.sketchSvg(m.slides[8], m)));
  assert.equal(P.sketchModel({ slides: "nope", locale: null }).slides.length, 0);
});

test("the facts panel leads with what is open, keeps settled items in one closed compact group, and writes only over an open claim", () => {
  const spec = { locale: { dialect: "eg" }, slides: slidesOf(4) };
  spec.slides[1].body = "الأولى 40% زيادة."; spec.slides[2].body = "التانية 50% زيادة."; spec.slides[3].body = "التالتة 60% زيادة.";
  spec.claims = [claim("clm-00000001", "s02.body", "الأولى 40% زيادة.", { status: "creator-word", decidedBy: "creator" }),
    claim("clm-00000002", "s03.body", "التانية 50% زيادة.", { status: "official", source: { type: "official", url: "https://example.test/x", title: "المصدر" }, caveat: "تنبيه" }),
    claim("clm-00000003", "s04.body", "التالتة 60% زيادة.", {})];
  const w = loadChunks({ internals: true });
  vm.runInContext(fs.readFileSync(path.join(root, "src/core/spec.js"), "utf8"), w);
  w.CS.ui._pure.loadUiStrings();
  w.CS.ui._.toast = () => {};
  const nodes = (n) => [n, ...(n.children || []).flatMap(nodes)];
  const writes = [];
  const mk = (s) => ({ spec: s, results: () => [], slide: () => null, go() {}, select() {}, runTextQa() {}, root: new Element("div"), commit: (fn) => { writes.push(fn(s)); return true; }, undo() {} });
  const panel = w.CS.ui._.factsPanel(mk(spec));
  panel.paint();
  const list = nodes(panel.el).find((n) => n.attrs && n.attrs.class === undefined && n.className === "ui-fact-list");
  assert.equal(list.children.length, 1, "only the open one is a card");
  const group = nodes(panel.el).find((n) => n.tagName === "details" && n.className === "ui-fact-settled");
  assert.ok(group && !group.open, "settled items sit in a closed group");
  assert.equal(group.children[1].children.length, 2, "both settled items are in it");
  const settled = nodes(group).filter((n) => n.className && /ui-fact--settled/.test(n.className));
  assert.equal(settled.length, 2);
  assert.ok(nodes(group).some((n) => n.className === "ui-fact-caveat"), "a caveat stays under its claim");
  // nothing open: one calm line and the closed group
  const calm = Object.assign({}, spec, { claims: spec.claims.slice(0, 2) });
  const p2 = w.CS.ui._.factsPanel(mk(calm)); p2.paint();
  assert.ok(nodes(p2.el).some((n) => n.className === "ui-fchk-clear"));
  assert.ok(!nodes(p2.el).some((n) => n.className === "ui-fact-list"));
  // a claim that is no longer open is never overwritten by a late tap
  const attest = nodes(panel.el).find((n) => n.dataset && n.dataset.csAction === "attest-claim");
  writes.length = 0;
  attest.listeners.click();
  assert.equal(writes.length, 1);
  const stale = mk(Object.assign({}, spec, { claims: spec.claims.map((c) => c.id === "clm-00000003" ? { ...c, status: "official" } : c) }));
  const again = w.CS.ui._.factsPanel(stale); again.paint();
  writes.length = 0;
  attest.listeners.click.call(null);
  assert.equal(writes.length, 1, "the first panel still saw it open");
});

/* ------------------------------------------------------------------ the cover-motion gallery */
const GALLERY_RECIPES = ["calm", "counter", "highlight-sweep", "stamp", "reorder", "story", "map-dots", "drop-clock", "curtain", "zoom", "notify", "split", "tally", "read-along", "arrive"]
  .map((id) => ({ id, label: { ar: id, en: id }, feel: "calm", requires: id === "counter" || id === "tally" ? ["headline", "number"] : id === "arrive" ? ["headline", "presenter"] : ["headline"] }))
  .concat([{ id: "none", label: { ar: "من غير حركة", en: "No motion" }, feel: "calm" }]);
const galleryOf = (o) => plain(P.galleryModel({ recipes: GALLERY_RECIPES, allowed: null, excluded: [], onPresenter: false, inspect: { number: true, presenter: true }, rec: null, current: "calm", ...o }));
const reasonsOf = (m) => Object.fromEntries(m.tiles.filter((x) => x.reason).map((x) => [x.id, x.reason]));

test("gallery model: every recipe is a tile; the suggestion comes first with its reason, the cover's choice is marked, 'no motion' closes the usable ones", () => {
  const why = { ar: "الموضوع قرار", en: "A decision" };
  const m = galleryOf({ rec: { recipe: "stamp", why }, current: "highlight-sweep" });
  assert.deepEqual(m.tiles.map((x) => x.id).sort(), GALLERY_RECIPES.map((x) => x.id).sort(), "no recipe is missing and none is doubled");
  assert.equal(m.tiles[0].id, "stamp");
  assert.deepEqual([m.tiles[0].suggested, m.tiles[0].why], [true, why]);
  assert.equal(m.tiles.filter((x) => x.suggested).length, 1);
  assert.deepEqual(m.tiles.filter((x) => x.chosen).map((x) => x.id), ["highlight-sweep"]);
  assert.equal(m.tiles[m.tiles.length - 1].id, "none", "with every recipe usable, 'no motion' is last");
  assert.equal(m.available, GALLERY_RECIPES.length);
  assert.equal(galleryOf({}).tiles[0].id, "highlight-sweep", "without a suggestion the default word cascade leads");
});

test("gallery model: what the cover cannot use comes last and says why (look, face, number, person), the look's reason first", () => {
  const m = galleryOf({ allowed: ["calm", "highlight-sweep", "counter", "zoom", "story", "arrive", "tally"], onPresenter: true, excluded: ["zoom", "story"], inspect: { number: false, presenter: true }, rec: { recipe: "highlight-sweep", why: { ar: "x", en: "x" } } });
  assert.deepEqual(reasonsOf(m), { stamp: "look", reorder: "look", "map-dots": "look", "drop-clock": "look", curtain: "look", notify: "look", split: "look", "read-along": "look", zoom: "face", story: "face", counter: "number", tally: "number" });
  const firstOff = m.tiles.findIndex((x) => x.reason);
  assert.ok(m.tiles.slice(firstOff).every((x) => x.reason) && m.tiles.slice(0, firstOff).every((x) => !x.reason), "unavailable tiles are one block at the end");
  assert.equal(m.available, m.tiles.length - Object.keys(reasonsOf(m)).length);
  assert.deepEqual(m.tiles.slice(0, firstOff).map((x) => x.id), ["highlight-sweep", "arrive", "calm", "none"], "available: the suggestion, then the order of the gallery, 'no motion' last");
  assert.equal(galleryOf({ inspect: { number: true, presenter: false } }).tiles.find((x) => x.id === "arrive").reason, "person", "a cover with no person cannot arrive");
  assert.equal(galleryOf({ allowed: ["calm"], inspect: { number: false, presenter: true } }).tiles.find((x) => x.id === "tally").reason, "look", "the look's reason wins over a missing number");
  assert.equal(galleryOf({ onPresenter: true, excluded: ["zoom"], rec: { recipe: "zoom", why: { ar: "x", en: "x" } } }).tiles.find((x) => x.id === "zoom").suggested, false, "a recipe the cover cannot use is never the suggestion");
  assert.equal(galleryOf({ allowed: ["calm"] }).tiles.find((x) => x.id === "none").reason, null, "'no motion' is always possible");
});

test("tile scheduler: at most `max` loops at once, a finished tile goes to the back, a tile that leaves the screen frees its slot", () => {
  const s = P.tileScheduler(3);
  ["a", "b", "c", "d", "e"].forEach((id) => s.show(id));
  assert.deepEqual([plain(s.playing()), plain(s.waiting())], [["a", "b", "c"], ["d", "e"]]);
  s.show("a"); assert.deepEqual(plain(s.playing()), ["a", "b", "c"], "showing a tile twice changes nothing");
  s.finish("a"); assert.deepEqual([plain(s.playing()), plain(s.waiting())], [["b", "c", "d"], ["e", "a"]], "a finished loop gives way to the next tile");
  s.finish("zz"); assert.deepEqual(plain(s.playing()), ["b", "c", "d"], "a tile that is not playing cannot finish");
  s.hide("c"); assert.deepEqual([plain(s.playing()), plain(s.waiting())], [["b", "d", "e"], ["a"]], "leaving the screen frees a slot at once");
  s.hide("a"); s.hide("e"); assert.deepEqual([plain(s.playing()), plain(s.waiting())], [["b", "d"], []]);
  s.finish("b"); assert.deepEqual(plain(s.playing()), ["d", "b"], "with room to spare a tile simply loops again");
  for (let i = 0; i < 40; i++) { s.show("t" + i); if (i % 3 === 0) s.finish(s.playing()[0]); assert.ok(s.playing().length <= 3, "never more than max at once"); }
  s.reset(); assert.deepEqual([plain(s.playing()), plain(s.waiting())], [[], []]);
  assert.deepEqual(plain(P.TILE_LOOPS), { phone: 2, desktop: 6 }, "the measured numbers of simultaneous loops (a phone, measured in the real Studio at 390 by 844, 4x CPU throttle, 3 rounds each: with 3 tile loops 36.5 to 58 fps and a median of 38, with 2 loops 45.5 to 52 and a median of 49; 3 did not hold 40 in every round)");
});

test("gallery strings: every recipe has its one-line fit, every reason its text, in all five dialect fields", () => {
  const src = fs.readFileSync(path.join(root, "src/motion/recipes.js"), "utf8");
  const ids = [...src.matchAll(/defineRecipe\(\{ id: "([a-z-]+)"/g)].map((m) => m[1]).filter((id) => !["morph", "cash-wipe", "scale"].includes(id));
  assert.ok(ids.includes("tally") && ids.includes("read-along") && ids.includes("arrive"));
  const keys = [...ids.map((id) => "motion.fit." + id), ...["look", "face", "number", "person", "short", "fit"].map((r) => "motion.reason." + r), "motion.off.title", "motion.tile.play", "motion.recommended", "motion.applied"];
  for (const key of keys) {
    const entry = strings.strings[key];
    assert.ok(entry, key + " exists");
    for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) assert.ok(typeof entry[dialect] === "string" && entry[dialect].trim(), key + " has " + dialect);
    assert.ok(!/[A-Za-z]/.test(entry.eg.replace(/\{name\}/g, "")), key + " has no English leaking into the Arabic");
  }
});

/* ------------------------------------------------------------------ the Export screen says what was made */
/** A spec the schema accepts (the unit tests of this card once used one it refuses, and so never saw the card tell every kit its caption was missing). */
const kitSpec = (over = {}) => { const s = cleanSpec(); s.slides = s.slides.slice(0, 3); s.cover = { motion: { recipe: "highlight-sweep", seconds: 6 } };
  s.captionPack = { firstLine: "أول سطر", keywordLine: "كلمة مفتاحية", body: "كابشن قصير للنشر", cta: "احفظه", hashtags: ["#أدوات"], perSlide: ["أ", "ب", "ج"], alt: ["وصف الغلاف", "وصف الثانية", "وصف الثالثة"] };
  return { ...s, ...over }; };
function kitFixture(over = {}) {
  const spec = kitSpec(over.spec);
  const png = ["01-cover", "02-item", "03-item"].map((n) => ({ path: `3x4/${n}.png`, w: 1080, h: 1440 })), crop = ["01-cover", "02-item", "03-item"].map((n) => ({ path: `4x5/${n}.jpg`, w: 1080, h: 1350 }));
  const files = over.files || [...png, ...crop, { path: "3x4/01-cover.mp4" }, { path: "caption.txt" }];
  return { spec, kit: { files, skipped: over.skipped || [], report: { results: over.results || [] } } };
}
const summaryIn = (dialect, { spec, kit }, o) => {
  const w = loadChunks(); vm.runInContext(chunkText("cs-export.js"), w);   // the real text files of the kit
  w.CS.ui._pure.loadUiStrings(); w.CS.ui.setUiDialect(dialect);
  return plain(w.CS.ui._.kitSummary(spec, kit, { finding: (r) => r.text, ...o }));
};
const itemOf = (s, id) => s.items.find((x) => x.id === id);

test("export summary: a sound kit says what it holds in plain words, and nothing is invented", () => {
  const s = summaryIn("eg", kitFixture());
  assert.equal(s.ok, true);
  assert.deepEqual(s.items.map((x) => x.id), ["slides", "video", "caption", "alt"]);
  assert.ok(s.items.every((x) => x.ok && !x.fix && !x.action));
  assert.match(itemOf(s, "slides").text, /3/); assert.match(itemOf(s, "slides").text, /1080×1440/); assert.match(itemOf(s, "slides").text, /1080×1350/);
  const written = ["أول سطر"+'\n'+"كلمة مفتاحية", "كابشن قصير للنشر", "احفظه", "#أدوات"].join('\n\n');   // what caption.txt holds for this spec: the kit writes the pieces the schema allows, not a field of its own
  assert.match(itemOf(s, "caption").text, new RegExp("(^|[^0-9])" + Array.from(written).length + "([^0-9]|$)"), "the length stated is the length of the caption the kit writes");
  assert.equal(itemOf(s, "caption").ok && itemOf(s, "alt").ok, true, "a good kit's caption and alt lines are ticked");
  assert.equal(itemOf(summaryIn("eg", kitFixture({ spec: { cover: { motion: { recipe: "none" } } }, files: kitFixture().kit.files.filter((f) => !/mp4$/.test(f.path)) })), "video").off, true, "a still cover has no video to check, and says so");
});

test("export summary: the video line says it was checked only when the encoded file itself was measured", () => {
  const measured = (source) => { const f = kitFixture(); f.kit.video = [{ file: "3x4/01-cover.mp4", loop: { source, frame0VsPoster: { ssim: 0.995, psnr: 41 }, lastVsFrame0: { ssim: 1, psnr: 100 } } }]; return f; };
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    const file = itemOf(summaryIn(dialect, measured("file")), "video"), canvas = itemOf(summaryIn(dialect, measured("canvas")), "video"), none = itemOf(summaryIn(dialect, kitFixture()), "video");
    assert.equal(file.ok, true); assert.match(file.text, dialect === "en" ? /checked from the file itself/ : dialect === "msa-white" ? /من الملف نفسه/ : /من الملف نفسه/, dialect + ": a file that was measured says so");
    for (const x of [canvas, none]) { assert.equal(x.ok, true, dialect + ": made is still fine"); assert.doesNotMatch(x.text, dialect === "en" ? /^The cover video was checked/ : /^(فيديو الغلاف (اتفحص|انفحص)|فُحص فيديو الغلاف)/, dialect + ": a video nobody measured on the file is not called checked: " + x.text); }
    assert.notEqual(file.text, none.text);
  }
});

test("export summary: a video file that could not be measured is drawn as a caution, not as a green line, and still ships", () => {
  const kitWith = (loop) => { const f = kitFixture(); if (loop) f.kit.video = [{ file: "3x4/01-cover.mp4", loop }]; return f; };
  const numbers = { frame0VsPoster: { ssim: 0.995, psnr: 41 }, lastVsFrame0: { ssim: 1, psnr: 100 } };
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    const unmeasured = summaryIn(dialect, kitWith({ source: "canvas", ...numbers })), measured = summaryIn(dialect, kitWith({ source: "file", ...numbers }));
    const u = itemOf(unmeasured, "video"), m = itemOf(measured, "video");
    assert.equal(u.caution, true, dialect + ": the card draws it in its caution state"); assert.equal(u.ok, true, dialect + ": the kit still ships, the video is only unproven");
    assert.equal(unmeasured.ok, true); assert.ok(!m.caution, dialect + ": a measured file is not a caution"); assert.notEqual(u.text, m.text);
    assert.ok(!itemOf(summaryIn(dialect, kitWith(null)), "video").caution, dialect + ": no loop information at all (another lane) keeps its line as it was");
  }
});

test("export summary: when any line is a caution the header says so (the kit was made, one thing could not be checked), not the green tick and not the missing sentence", () => {
  const numbers = { frame0VsPoster: { ssim: 0.995, psnr: 41 }, lastVsFrame0: { ssim: 1, psnr: 100 } };
  const kitWith = (...loops) => { const f = kitFixture(); f.kit.video = loops.map((loop, i) => ({ file: i ? "4x5/01-cover.mp4" : "3x4/01-cover.mp4", loop })); return f; };
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    const sound = summaryIn(dialect, kitWith({ source: "file", ...numbers })), canvas = summaryIn(dialect, kitWith({ source: "canvas", ...numbers }));
    assert.deepEqual([canvas.ok, canvas.caution], [true, true], dialect + ": made, and the header must not be the green one");
    assert.deepEqual([sound.ok, !!sound.caution], [true, false], dialect + ": a fully measured kit keeps the green header");
    assert.equal(summaryIn(dialect, kitWith(null)).caution, false, dialect + ": a kit with no loop information has nothing to caution");
    const jpeg = summaryIn(dialect, kitWith({ source: "file", ...numbers }, { source: "file", jpegUnread: true, ...numbers }));
    assert.equal(itemOf(jpeg, "video").caution, true, dialect + ": a 4:5 file whose JPEG reading failed is a caution"); assert.equal(jpeg.caution, true);
    assert.notEqual(itemOf(jpeg, "video").text, itemOf(sound, "video").text, dialect + ": and its line does not claim a file check");
    const red = summaryIn(dialect, kitFixture({ results: [{ rule: "V1.loop", sev: "BLOCK", text: "x" }] }));
    assert.deepEqual([red.ok, !!red.caution], [false, false], dialect + ": a failed line is the missing sentence's job, not the caution's");
    const text = (key) => strings.strings[key][dialect];
    assert.ok(text("export.made.caution") && text("export.made.caution") !== text("export.made.green") && text("export.made.caution") !== text("export.made.red"), dialect + ": the caution sentence is its own");
  }
});

test("the strings the card and the findings show for the cover video read right in every dialect", () => {
  const e = (key, d) => strings.strings[key][d];
  assert.match(e("finding.V1.loop", "levant"), /بيرجع/, "the Levantine line talks about the video in the third person");
  assert.doesNotMatch(e("finding.V1.loop", "levant"), /(^| )برجع/, "no first person");
  for (const d of ["eg", "gulf", "levant", "msa-white"]) assert.doesNotMatch(e("export.made.fix.video", d), /الكمبيوتر|الحاسوب/, d + ": the way out is not worded for a phone only");
  assert.match(e("export.made.fix.video", "en"), /still cover.*another browser or device/);
  for (const d of ["eg", "gulf", "levant", "msa-white"]) assert.ok(e("export.made.fix.video", d).indexOf("الثابتة") < e("export.made.fix.video", d).search(/متصفح/), d + ": the still cover comes first");
});

test("export summary: every failed item says what to do; a video that does not loop or was not made also offers the still cover", () => {
  const loop = { rule: "V1.loop", sev: "BLOCK", text: "الفيديو مش بيرجع للغلاف بدقة" };
  let s = summaryIn("eg", kitFixture({ results: [loop] }));
  assert.equal(s.ok, false);
  assert.deepEqual([itemOf(s, "video").ok, itemOf(s, "video").action], [false, "still"]);
  assert.match(itemOf(s, "video").text, /مش بيرجع للغلاف بدقة/); assert.ok(itemOf(s, "video").fix.length > 10);
  s = summaryIn("eg", kitFixture({ results: [{ ...loop, overridden: true }] }));
  assert.equal(itemOf(s, "video").ok, true, "an overridden finding is not a failure");
  s = summaryIn("eg", kitFixture({ results: [{ rule: "V1.still-hold", sev: "NOTE", text: "x" }] }));
  assert.equal(itemOf(s, "video").ok, true, "a note is not a failure");
  s = summaryIn("en", kitFixture({ files: kitFixture().kit.files.filter((f) => !/mp4$/.test(f.path)), skipped: [{ path: "3x4/01-cover.mp4", reason: "no H.264 encoder" }] }));
  assert.deepEqual([itemOf(s, "video").ok, itemOf(s, "video").action, itemOf(s, "video").text], [false, "still", "The animated cover is missing"]);
  assert.match(itemOf(s, "video").fix, /still cover/);
  s = summaryIn("eg", kitFixture({ spec: { captionPack: {} }, files: kitFixture().kit.files.slice(0, 2) }));
  assert.deepEqual(["slides", "caption", "alt"].map((id) => itemOf(s, id).ok), [false, false, false]);
  assert.match(itemOf(s, "slides").text, /المفروض 3 والموجود 2/);
  for (const id of ["slides", "caption", "alt"]) assert.ok(itemOf(s, id).fix, id + " says what to do");
  assert.equal(itemOf(s, "caption").action, undefined);
});

test("export summary: the specs of these tests are ones the schema accepts, with and without a caption", () => {
  for (const [name, spec] of [["with a caption", kitSpec()], ["no caption at all", kitSpec({ captionPack: {} })], ["alt text only", kitSpec({ captionPack: { alt: ["وصف"] } })]]) {
    const file = path.join(scratch, "kit-spec-" + name.replace(/\W/g, "-") + ".json");
    fs.writeFileSync(file, JSON.stringify(spec));
    const r = spawnSync("python", [path.join(skill, "scripts", "validate.py"), "spec", file, "--format", "json"], { encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
    const out = JSON.parse(r.stdout || "{}");
    assert.equal(out.ok, true, name + " is a valid spec: " + JSON.stringify(out.errors || r.stderr));
  }
});

test("export summary: the caption and alt lines read what the kit writes; a spec with no caption is told so, and only then", () => {
  const none = summaryIn("eg", kitFixture({ spec: { captionPack: {} } }));
  assert.deepEqual(["caption", "alt"].map((id) => itemOf(none, id).ok), [false, false]);
  assert.equal(none.ok, false);
  const altOnly = summaryIn("eg", kitFixture({ spec: { captionPack: { alt: ["وصف"] } } }));
  assert.deepEqual(["caption", "alt"].map((id) => itemOf(altOnly, id).ok), [false, true], "alt-text.txt holds a description, caption.txt is empty");
  const pieces = summaryIn("en", kitFixture({ spec: { captionPack: { firstLine: "Hook", alt: ["a", "b", "c"] } } }));
  assert.equal(pieces.ok, true, "a first line alone is a caption: the kit writes it");
  assert.match(itemOf(pieces, "caption").text, /(^|[^0-9])4([^0-9]|$)/);
  const good = summaryIn("en", kitFixture());
  assert.equal(good.ok, true); assert.ok(good.items.every((x) => x.ok && !x.fix));
});

test("export summary: the words for a video that fails its file check are true when only its first frame is off the cover (a 4:5 file on a photo cover, a Presence cover on the software encoder)", () => {
  // the numbers of such a file: the closing frame equals the first (no jump when it loops), the first frame is a little coarser than the still cover
  const kit = (loop) => { const f = kitFixture({ results: [{ rule: "V1.loop", sev: "BLOCK", el: "4x5/01-cover.mp4" }] }); f.kit.video = [{ file: "4x5/01-cover.mp4", loop }]; return f; };
  const loop = { source: "file", poster: "jpeg", frame0VsPoster: { ssim: 0.97977, psnr: 40.78 }, lastVsFrame0: { ssim: 1, psnr: 100 } };
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    const w = loadChunks(); vm.runInContext(chunkText("cs-export.js"), w); w.CS.ui._pure.loadUiStrings(); w.CS.ui.setUiDialect(dialect);
    const text = plain(w.CS.ui._.kitSummary(kitFixture().spec, kit(loop).kit, { finding: (r) => w.CS.ui.t("finding." + r.rule) })).items.find((x) => x.id === "video").text;
    assert.doesNotMatch(text, dialect === "en" ? /jumps|loops/ : /قفزة|يقفز|تكرر|يتكرر/, dialect + ": no jump is claimed for a file whose loop is exact: " + text);
    assert.match(text, dialect === "en" ? /cover/ : /غلاف/, dialect + ": it speaks of the cover");
  }
});

test("export summary: all five dialect fields read as finished text (no placeholder left, no English in the Arabic)", () => {
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    for (const fixture of [kitFixture(), kitFixture({ results: [{ rule: "V1.loop", sev: "BLOCK", text: "x" }], spec: { captionPack: {} }, files: kitFixture().kit.files.slice(0, 4) })]) {
      const s = summaryIn(dialect, fixture);
      for (const it of s.items) for (const text of [it.text, it.fix].filter(Boolean)) {
        assert.ok(!/\{[a-z]+\}/.test(text), dialect + " " + it.id + " has a placeholder: " + text);
        if (dialect !== "en") assert.ok(!/[A-Za-z]{3,}/.test(text.replace(/<[^>]+>/g, "").replace(/\d+×\d+/g, "").replace(/\bPNG\b|4:5/g, "")), dialect + " " + it.id + " has English in it: " + text);
      }
    }
  }
});

test("the Brand Book style it mounts and the printable copy it returns keep their exact bytes", () => {
  // The page carries the stylesheet of src/bookcss byte for byte, in the book and in the printable copy. A change of the stylesheet changes both hashes.
  const w = loadChunks({ bookInternals: true }), mounted = [];
  w.document.head.appendChild = (node) => mounted.push(node);
  w.CS.ui.__book.ensureStyle();
  assert.equal(mounted.length, 1);
  assert.equal(mounted[0].attrs.id ?? mounted[0].id, "cs-bb-css");
  assert.equal(sha256(mounted[0].textContent), BOOK_CSS_SHA);
  const el = { cloneNode: () => ({ querySelectorAll: () => [], outerHTML: "<article class=\"bb\">book</article>" }), querySelectorAll: () => [] };
  const html = w.CS.ui.__book.printableHtml(el, { name: "Fixture Brand" }, { display: "", body: "", latin: "", roles: { bg: "#FFFFFF" } }, { slides: [] });
  assert.ok(html === PRINTABLE_PREFIX + mounted[0].textContent + PRINTABLE_SUFFIX, "the printable copy is the head, the stylesheet, the body rule and the book");
  assert.equal(sha256(html), PRINTABLE_SHA);
});

test("without cs-export.js the book fails with E_DEP_LOAD instead of an unstyled book or an unstyled printable copy", () => {
  const w = loadChunks({ bookInternals: true, noBookCss: true }), mounted = [];
  w.document.head.appendChild = (node) => mounted.push(node);
  const el = { cloneNode: () => ({ querySelectorAll: () => [], outerHTML: "<article></article>" }), querySelectorAll: () => [] };
  const theme = { display: "", body: "", latin: "", roles: { bg: "#FFFFFF" } };
  for (const run of [() => w.CS.ui.__book.ensureStyle(), () => w.CS.ui.__book.printableHtml(el, { name: "Fixture Brand" }, theme, { slides: [] })]) {
    assert.throws(run, (e) => e.code === "E_DEP_LOAD" && /cs-export\.js/.test(e.message));
  }
  assert.equal(mounted.length, 0, "no empty style element is left behind");
});

test("every shape a look offers for a slide has a name in the five dialects", () => {
  const names = ["ui-strings", "ui-strings-visual", "ui-strings-studio"].map((n) => JSON.parse(fs.readFileSync(path.join(skill, "runtime", n + ".json"), "utf8")).strings);
  const missing = [];
  for (const id of fs.readdirSync(path.join(skill, "styles"), { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name)) {
    const { variants } = JSON.parse(fs.readFileSync(path.join(skill, "styles", id, "preset.json"), "utf8"));
    for (const v of new Set(Object.values(variants).flat())) {
      const row = names.map((s) => s["variant." + v]).find(Boolean);
      if (!row || !["eg", "gulf", "levant", "msa-white", "en"].every((d) => row[d])) missing.push(id + ": " + v);
    }
  }
  assert.deepEqual(missing, []);
});

test("the Studio translates numeric controls without touching names or the plural category", () => {
  const w = loadChunks(), ui = w.CS.ui;
  ui._pure.loadUiStrings();
  ui.setUiDialect("msa-white");
  ui._.setUiDigits("arabic-indic");
  assert.equal(ui.t("design.count",{i:1,n:7}),"١ من ٧");
  assert.equal(ui.t("export.saved",{n:4}),"تم حفظ ٤ ملفات");
  assert.ok(ui.t("style.preset.applied",{name:"Paper 23"}).includes("Paper 23"));
  assert.doesNotMatch(ui.t("tab.style") + ui.t("nav.copy"),/ستايل|كابشن/);
  for (const d of ["eg","gulf","levant","msa-white","en"]) {
    ui.setUiDialect(d);
    assert.ok(ui._.hasStr("style.identity.description"));
    assert.doesNotMatch(ui.t("style.identity.description"),/شكلك إنت/);
  }
});
