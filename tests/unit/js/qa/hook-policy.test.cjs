const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { load, cleanSpec } = require("./support/env.cjs");
const root = path.resolve(__dirname, "../../../..");

test("cover measurements follow the source in both compact lanes", () => {
  const { CS } = load();
  const spec = cleanSpec();
  spec.mode = "fast";
  spec.slides[0] = { id: "s01", n: 1, type: "cover", headline: "one two three four five six seven eight", sub: "nine ten eleven twelve thirteen fourteen" };
  for (const [source, severity] of [["creator-script", "NOTE"], ["team-script", "BLOCK"]]) {
    spec.ext = { source };
    const findings = CS.qa.runText({ spec }, { gates: ["C1"] });
    for (const [rule, size] of [["C1.hero-words", 8], ["C1.total-words", 14]]) {
      const finding = findings.find(r => r.rule === rule);
      assert.equal(finding.sev, severity);
      assert.match(finding.msg.en, new RegExp(String(size)));
    }
  }
});

test("comment keyword is topical, delivered by auto-reply and checked against other posts", () => {
  const { CS } = load();
  const spec = cleanSpec();
  spec.intent = "sell";
  spec.brief = { topic: "organize a shelf" };
  spec.slides.at(-1).cta = { kind: "keyword-dm", text: "Comment shelf for the drawer chart" };
  spec.captionPack = { asset: { keyword: "shelf", description: "drawer chart", delivery: "instant" } };
  const brand = { ext: { commentAutoReply: true, hookHistory: { previous: { keyword: "Shelf" } } },
    hooks: { history: [{ postId: "previous" }] } };
  const run = () => CS.qa.runText({ spec, brand }, { gates: ["C4"] }).map(f => f.rule);
  assert.ok(run().includes("C4.keyword-repeat"));
  assert.ok(!run().includes("C4.keyword-promise"));
  brand.ext.commentAutoReply = false;
  assert.ok(run().includes("C4.keyword-promise"));
  brand.ext.commentAutoReply = true;
  spec.slides.at(-1).cta.text = "Comment shelf for a file";
  assert.ok(run().includes("C4.keyword-promise"));
  spec.captionPack.asset.keyword = "stamp";
  spec.slides.at(-1).cta.text = "Comment stamp for the drawer chart";
  assert.ok(run().includes("C4.keyword-promise"));
});

test("keyword guidance follows intent on each individual CTA", () => {
  const { CS } = load(), spec = cleanSpec();
  spec.captionPack = { asset: { keyword: "shelf", description: "drawer chart", delivery: "instant" } };
  spec.slides.at(-1).cta = { kind: "keyword-dm", text: "Comment shelf" };
  spec.slides.at(-2).cta = { kind: "send", text: "Send it to a friend" };
  const brand = { hooks: { history: [{ postId: "previous" }] }, ext: { hookHistory: { previous: { keyword: "shelf" } } } };
  const rules = () => Array.from(CS.qa.runText({ spec, brand }, { gates: ["C4"] }))
    .filter(f => ["C4.intent", "C4.keyword-promise", "C4.keyword-repeat"].includes(f.rule))
    .map(f => f.el + " " + f.rule).sort();
  spec.intent = "save";
  assert.deepEqual(rules(), ["s08.cta C4.intent", "s09.cta C4.intent"]);
  spec.intent = "sell";
  assert.deepEqual(rules(), ["s08.cta C4.intent", "s09.cta C4.keyword-promise", "s09.cta C4.keyword-repeat"]);
});

test("the comment keyword is a topic word even when the topic writes it with the definite article", () => {
  const { CS } = load();
  const spec = cleanSpec();
  spec.intent = "sell";
  const word = "هوك";
  spec.brief = { topic: "تعديلات في ال" + word };
  spec.slides.at(-1).title = "عايز ورقة ال" + word + "؟";
  spec.slides.at(-1).cta = { kind: "keyword-dm", text: "ابعتلي كلمة " + word + " في الخاص" };
  spec.captionPack = { asset: { keyword: word, description: "ورقة ال" + word, delivery: "instant" } };
  const brand = { ext: { commentAutoReply: true } };
  const rules = () => CS.qa.runText({ spec, brand }, { gates: ["C4"] }).map(f => f.rule);
  assert.ok(!rules().includes("C4.keyword-promise"));
  spec.brief.topic = "تعديلات في الأول";
  assert.ok(rules().includes("C4.keyword-promise"), "a topic without the word still fails");
});

test("the publishing kit includes both alternate covers in its caption notes and ZIP", () => {
  const { CS, ctx } = load(undefined, { location: { search: "" }, URLSearchParams });
  const chunk = path.join(root, "plugins/carousel-studio/skills/carousel-design/runtime/cs-export.js");
  vm.runInContext(fs.readFileSync(chunk, "utf8"), ctx);
  const spec = cleanSpec();
  spec.hook.alternates = [{ cover: "Which ==tray== fits?" }, { cover: "Which drawer jams?" }];
  const file = CS.export.text.slideCaptions(spec);
  assert.equal(file.path, "slide-captions.txt");
  assert.ok(new TextDecoder().decode(file.bytes).includes("أغلفة بديلة\n1. Which tray fits?\n2. Which drawer jams?"));
  const zip = CS.export.zip([file], { name: "sample.zip" });
  assert.ok(Buffer.from(zip.bytes).includes(Buffer.from("أغلفة بديلة")));
  spec.locale.dialect = "en";
  const english = CS.export.text.slideCaptions(spec);
  assert.match(new TextDecoder().decode(english.bytes), /Alternate covers\n1\. Which tray fits\?\n2\. Which drawer jams\?/);
  const englishZip = Buffer.from(CS.export.zip([english], { name: "sample.zip" }).bytes);
  assert.ok(englishZip.includes(Buffer.from("Alternate covers")));
  assert.ok(!englishZip.includes(Buffer.from("أغلفة بديلة")));
  delete spec.hook.alternates;
  assert.ok(!new TextDecoder().decode(CS.export.text.slideCaptions(spec).bytes).includes("Alternate covers"));
  spec.locale.dialect = "eg";
  assert.ok(!new TextDecoder().decode(CS.export.text.slideCaptions(spec).bytes).includes("أغلفة بديلة"));
});

test("two Studio swaps retain the measured fields, template ID and source of all three", () => {
  const choice = (name, family, source) => ({ id: name, candidateId: "draft-" + name, templateId: name, family, source, cover: name,
    fitted: { headline: name, ...(family === "P1" ? { sub: "second beat" } : {}) } });
  const first = choice("paper-tray", "P1", "pack"), second = choice("drawer-label", "P2", "library");
  const third = choice("pen-stand", "P3", "pack");
  let spec = { hook: { ...first, alternates: [second, third] }, slides: [{ id: "s01", ...first.fitted }] };
  const editor = { commit(fn) { spec = fn(spec); return true; } };
  const CS = { ui: { mountStudio() { return { _ctx: editor }; } } };
  vm.runInNewContext(fs.readFileSync(path.join(root, "src/brandbook/hooks.js"), "utf8"), { CS });
  CS.ui.mountStudio();
  for (const expected of [second, first]) {
    editor.commit(previous => ({ ...previous, hook: { id: expected.id } }), { path: "/hook" });
    assert.equal(spec.hook.source, expected.source);
    assert.equal(spec.hook.candidateId, expected.candidateId);
    assert.equal(spec.hook.templateId, expected.id);
    assert.equal(spec.slides[0].sub, expected.fitted.sub);
    assert.ok(spec.hook.alternates.every(a => a.source && a.templateId && a.fitted));
  }
});
