import assert from "node:assert/strict";
import fs from "node:fs";
import { spawnSync } from "node:child_process";
import test from "node:test";
import * as L from "../../../../plugins/carousel-studio/skills/carousel-design/scripts/shots-lib.mjs";

const SK = "plugins/carousel-studio/skills/carousel-design";
const original = { file: "shots/original/shot-1.png", sha256: "a".repeat(64), width: 1440, height: 1080 };
const mk = (over = {}) => ({
  id: "shot-1", kind: "image", ref: "data:image/png;base64,AAAA", width: 1000, height: 600, aiGenerated: false,
  shot: { v: 1, kind: "screenshot", step: 1, source: { by: "creator" }, original, textPx: 38, steps: [], callouts: [{ id: "c1", kind: "box", at: { x: 0.1, y: 0.4, w: 0.5, h: 0.12 }, n: 1, label: "اختار الزرار" }], ...over }
});
const slide = { id: "s02", type: "step", ord: 1, title: "افتح الإعدادات", body: "ادخل على القايمة.", bridge: "الخطوة الجاية" };

test("callouts are kept in the original, so a re-crop moves them with the picture or flags them", () => {
  const a = mk(), s = a.shot;
  const whole = L.toPicture(s, s.callouts[0].at);
  assert.deepEqual([whole.x, whole.y, whole.w, whole.h, whole.inside], [0.1, 0.4, 0.5, 0.12, true]);
  s.steps = L.setStep(s.steps, { op: "crop", rect: { x: 0, y: 216, w: 1440, h: 648 } });
  const tight = L.toPicture(s, s.callouts[0].at);
  assert.ok(tight.inside && Math.abs(tight.y - (0.4 * 1080 - 216) / 648) < 1e-3, "the box follows the pixels it points at");
  assert.deepEqual(L.flagged(s), []);
  s.steps = L.setStep(s.steps, { op: "crop", rect: { x: 800, y: 0, w: 640, h: 1080 } });
  assert.deepEqual(L.flagged(s), ["c1"], "a crop that leaves the box out is flagged");
  s.steps = L.dropSteps(s.steps, "crop");
  assert.deepEqual(L.flagged(s), []);
});

test("steps keep one canonical order and one crop and one scale", () => {
  let steps = [];
  steps = L.setStep(steps, { op: "scale", width: 900, limit: 1 });
  steps = L.setStep(steps, { op: "crop", rect: { x: 1, y: 1, w: 100, h: 100 } });
  steps = L.setStep(steps, { op: "cover", rect: { x: 2, y: 2, w: 10, h: 10 }, color: "#2B2B2B" });
  steps = L.setStep(steps, { op: "cover", rect: { x: 40, y: 2, w: 10, h: 10 }, color: "#2B2B2B" });
  steps = L.setStep(steps, { op: "crop", rect: { x: 5, y: 5, w: 90, h: 90 } });
  assert.deepEqual(steps.map(s => s.op), ["cover", "cover", "crop", "scale"]);
  assert.equal(steps[2].rect.x, 5);
});

test("scaling never upsamples past the stated limit and says so", () => {
  const s = mk().shot;
  assert.deepEqual([L.scaleStep(s, 900).reached, L.scaleStep(s, 900).held], [900, false]);
  const up = L.scaleStep(s, 3000);
  assert.deepEqual([up.reached, up.held], [1440, true]);
  assert.equal(L.scaleStep(s, 3000, 1.5).reached, 2160);
  s.steps = L.setStep(s.steps, { op: "crop", rect: { x: 0, y: 0, w: 600, h: 400 } });
  assert.equal(L.scaleStep(s, 900).reached, 600, "the limit counts what the crop shows, not the whole original");
});

test("the readability measure is text height times displayed width over the width shown, and the CLI and the gate share its numbers", () => {
  const s = mk().shot;
  const t = L.textOnSlide(s, 720);
  assert.equal(t.slidePx, 19, "38 px text in a 1440 px picture shown 720 px wide");
  assert.equal(t.phonePx, 6.9);
  assert.equal(L.textOnSlide({ ...s, textPx: undefined }, 1440).assumed, true);
  const rules = JSON.parse(fs.readFileSync(`${SK}/data/qa-rules.json`, "utf8")).gates.find(g => g.id === "SS1").checks;
  const read = rules.find(c => c.id === "SS1.unreadable").params;
  assert.deepEqual([read.minSlidePx, read.phoneWidth, read.textRatio], [L.MIN_TEXT_SLIDE_PX, L.PHONE_WIDTH, L.TEXT_RATIO]);
  assert.equal(rules.find(c => c.id === "SS1.too-many").params.max, L.MAX_CALLOUTS);
});

test("a crop can be widened to a ratio and stays inside the original", () => {
  for (const [rect, ratio] of [[{ x: 0, y: 0, w: 300, h: 300 }, 1.8], [{ x: 1300, y: 900, w: 140, h: 180 }, 2.4], [{ x: 10, y: 10, w: 1400, h: 100 }, 1]]) {
    const r = L.withRatio(rect, ratio, original);
    assert.ok(L.validRect(r, original), JSON.stringify(r));
    assert.ok(Math.abs(r.w / r.h - ratio) < 0.02, JSON.stringify(r));
  }
});

test("a record is checked: the original, the steps, the zoom picture and the captured page", () => {
  const spec = { assets: [] };
  assert.deepEqual(L.validateShot(mk(), spec), []);
  assert.match(L.validateShot(mk({ steps: [{ op: "crop", rect: { x: 1400, y: 0, w: 100, h: 10 } }] }), spec)[0], /leaves the original/);
  assert.match(L.validateShot(mk({ source: { by: "captured" } }), spec)[0], /names the page/);
  assert.match(L.validateShot(mk({ callouts: [{ id: "c1", kind: "zoom", at: { x: 0, y: 0, w: 0.1, h: 0.1 }, zoom: { asset: "gone" } }] }), spec)[0], /zoom picture gone is missing/);
  assert.match(L.validateShot({ ...mk(), aiGenerated: true }, spec)[0], /aiGenerated false/);
  assert.equal(L.validateShot({ id: "x", kind: "image" }, spec)[0], "x: no shot record");
});

test("the shot list and the page comparison", () => {
  assert.deepEqual(L.validateShotList({ version: 1, shots: [{ step: 1, screen: "الإعدادات", control: "الزرار", hide: ["الاسم"] }] }), []);
  assert.ok(L.validateShotList({ version: 1, shots: [{ step: 1, screen: "x" }] }).length);
  assert.ok(L.validateShotList({ version: 1, shots: [{ step: 1, screen: "a", control: "b" }, { step: 1, screen: "a", control: "b" }] }).length);
  assert.ok(L.samePage("https://a.example/x/?q=1#h", "https://a.example/x"));
  assert.ok(!L.samePage("https://a.example/x", "https://a.example/y"));
});

for (const rtl of [true, false]) {
  test(`a step slide is built from the slide's own fields, in ${rtl ? "Arabic" : "English"}, inside the free lane's limits`, () => {
    const a = mk(), byId = { [a.id]: a };
    a.shot.callouts.push({ id: "c2", kind: "arrow", at: { x: 0.7, y: 0.7, w: 0.1, h: 0.08 }, n: 2, label: "وهنا" });
    const built = L.buildSlide({ recipe: "step", slide, assets: [a], byId, stage: { w: 852, h: 650 }, rtl });
    assert.ok(Buffer.byteLength(built.html) <= 12000);
    assert.ok(Buffer.byteLength(built.css) <= 6000 - 380, "the free css leaves room for the shared base");
    for (const f of ["ord", "title", "body", "bridge"]) assert.equal((built.html.match(new RegExp(`data-field="${f}"`, "g")) || []).length, 1, f);
    assert.match(built.html, /data-picture="shot-1"/);
    assert.doesNotMatch(built.html + built.css, /\b(left|right)\s*:|<img|src=|url\(|style=/, "logical edges only, no img, no url");
    assert.equal(rtl, /dir="rtl"/.test(built.html), "labels carry their own direction");
    assert.deepEqual(L.labelsFromHtml(built.html), { c1: "اختار الزرار", c2: "وهنا" }, "the words are read back from the layout");
    const f = built.frames[0];
    for (const e of f.layout) {
      for (const r of [e.target, e.pin, e.arrowBox, e.inset].filter(Boolean)) {
        assert.ok(r.x >= -0.5 && r.y >= -0.5 && r.x + r.w <= f.w + 0.5 && r.y + r.h <= f.h + 0.5, `${e.id} stays inside the picture: ${JSON.stringify(r)}`);
      }
    }
    // the pictures are the same for both directions: only the reading side of the pins and labels differs
    const other = L.buildSlide({ recipe: "step", slide, assets: [a], byId, stage: { w: 852, h: 650 }, rtl: !rtl });
    assert.equal(other.frames[0].w, f.w);
    assert.deepEqual(other.frames[0].layout[0].target, f.layout[0].target);
  });
}

test("a long label wraps the legend into more lines and the picture gives them their room", () => {
  const a = mk(), byId = { [a.id]: a };
  a.shot.callouts.push({ id: "c2", kind: "box", at: { x: 0.1, y: 0.7, w: 0.3, h: 0.1 }, n: 2, label: "والوقت اللي هيسكت فيه الموبايل" });
  const wide = L.buildSlide({ recipe: "step", slide, assets: [a], byId, stage: { w: 852, h: 650 }, chips: { c1: 300, c2: 520 } });
  const one = L.buildSlide({ recipe: "step", slide, assets: [a], byId, stage: { w: 852, h: 650 }, chips: { c1: 200, c2: 200 } });
  assert.ok(wide.frames[0].band > one.frames[0].band);
  assert.ok(wide.frames[0].h + wide.frames[0].band <= 650 && one.frames[0].h + one.frames[0].band <= 650);
});

test("every recipe produces a layout the free-lane validator accepts", () => {
  const a = mk(), z = mk(); z.id = "shot-1-z1"; z.shot = { ...z.shot, zoomOf: "shot-1", steps: [{ op: "crop", rect: { x: 100, y: 100, w: 600, h: 400 } }], callouts: [{ id: "c1", kind: "box", at: { x: 0.1, y: 0.2, w: 0.2, h: 0.1 }, n: 1, label: "هنا" }] };
  a.shot.callouts = [{ id: "c1", kind: "zoom", at: { x: 0.1, y: 0.2, w: 0.2, h: 0.1 }, n: 1, label: "قرّب", zoom: { asset: z.id } }];
  const b = mk(); b.id = "shot-2"; b.shot = { ...b.shot, callouts: [{ id: "c1", kind: "box", at: { x: 0.3, y: 0.3, w: 0.3, h: 0.1 }, n: 1, label: "بعد" }] };
  const byId = { [a.id]: a, [z.id]: z, [b.id]: b }, stage = { w: 852, h: 650 };
  const slides = [
    ["step", [a]], ["zoom", [z]], ["pair", [mk({ callouts: [{ id: "c1", kind: "box", at: { x: 0.1, y: 0.4, w: 0.3, h: 0.1 }, n: 1, label: "قبل" }] }), b]]
  ].map(([recipe, assets], i) => {
    const built = L.buildSlide({ recipe, slide: { ...slide, id: "s0" + (i + 2) }, assets, byId, stage });
    return { id: "s0" + (i + 2), n: i + 2, type: "step", title: slide.title, body: slide.body, bridge: slide.bridge, ord: 1, free: { html: built.html, css: ".f-root{height:100%}" + built.css } };
  });
  const spec = { specVersion: 1, locale: { dialect: "eg" }, slides: [{ id: "s01", n: 1, type: "cover", headline: "x" }, ...slides], assets: [a, z, b] };
  const r = spawnSync("python", ["-B", "-c", "import json,sys\nsys.path.insert(0,sys.argv[1])\nfrom _cs.free import check_spec\ns,n=check_spec(json.load(sys.stdin))\nprint(json.dumps(s))", `${SK}/scripts`], { input: JSON.stringify(spec), encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  assert.equal(r.status, 0, r.stderr);
  assert.deepEqual(JSON.parse(r.stdout), []);
});

test("the shared rules printed in free-design.md are the ones place writes", () => {
  const doc = fs.readFileSync(`${SK}/references/free-design.md`, "utf8");
  const block = /\*\*Shared rules\*\*[^`]*```css\n([\s\S]*?)\n```/.exec(doc)[1].split("\n").map(l => l.trim()).filter(Boolean);
  const made = (L.SKELETON_CSS + L.SHOT_CSS).replace(/\}/g, "}\n").split("\n").map(l => l.trim()).filter(Boolean);
  assert.deepEqual(block, made);
});

const boxes = layout => layout.flatMap(e => [["target", e.target], ["pin", e.pin], ["arrow", e.arrowBox], ["inset", e.inset]].filter(x => x[1]).map(([k, r]) => ({ id: e.id, k, r })));
const hit = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

test("a pin sits outside its own box, never on another callout's target, and nothing leaves the frame (measured on the boxes)", () => {
  for (const rtl of [true, false]) for (const [W, H] of [[852, 520], [640, 400], [900, 640]]) {
    const a = mk();
    a.shot.callouts = [
      { id: "c1", kind: "box", at: { x: 0.06, y: 0.06, w: 0.5, h: 0.12 }, n: 1 },        // near the top-start corner
      { id: "c2", kind: "box", at: { x: 0.06, y: 0.24, w: 0.5, h: 0.12 }, n: 2 },        // right under the first
      { id: "c3", kind: "arrow", at: { x: 0.8, y: 0.5, w: 0.1, h: 0.1 }, n: 3 }];
    const layout = L.layoutCallouts(a.shot, { w: W, h: H }, { rtl });
    const all = boxes(layout);
    for (const e of layout) {
      for (const { id, k, r } of all.filter(x => x.id === e.id)) assert.ok(r.x >= 0 && r.y >= 0 && r.x + r.w <= W + 0.5 && r.y + r.h <= H + 0.5, `${e.id} ${k} stays in the frame`);
      if (e.target) assert.ok(!hit(e.pin, e.target), `${e.id}: the pin is outside its own box (${W}x${H}, ${rtl})`);
      for (const other of layout) if (other !== e) {
        if (other.target) assert.ok(!hit(e.pin, other.target), `${e.id}'s pin is not on ${other.id}'s target`);
        assert.ok(!hit(e.pin, other.pin), `${e.id} and ${other.id} pins do not touch`);
      }
    }
  }
});

test("a zoom inset takes free room, shrinking until no target, pin or arrow is under it", () => {
  const a = mk(); a.shot.callouts = [{ id: "c1", kind: "box", at: { x: 0.05, y: 0.05, w: 0.9, h: 0.5 }, n: 1 }, { id: "c2", kind: "zoom", at: { x: 0.1, y: 0.7, w: 0.1, h: 0.1 }, n: 2, zoom: { asset: "z" } }];
  const layout = L.layoutCallouts(a.shot, { w: 800, h: 500 }, { zoomRatios: { c2: 1.6 } });
  const inset = layout.find(e => e.id === "c2").inset;
  assert.ok(inset.clear, "a corner below the big box is free");
  for (const e of layout) { if (e.target) assert.ok(!hit(inset, e.target)); assert.ok(!hit(inset, e.pin)); }
  assert.ok(inset.x >= 0 && inset.y >= 0 && inset.x + inset.w <= 800 && inset.y + inset.h <= 500);
});

test("the smallest text is read from the pixels: the low percentile of the runs that look like lines of text", () => {
  assert.equal(L.estimateTextPx([2, 3, 38, 40, 41, 44, 300], 1080), 38);
  assert.equal(L.estimateTextPx([1, 2, 500], 1080), null, "borders and a big block are not text");
  const s = mk().shot, frame = 852;
  s.textPx = 38; s.textPxFrom = "measured";
  assert.deepEqual([L.textOnSlide(s, frame).source, L.textOnSlide(s, frame).assumed], ["measured", true]);
  s.textPxFrom = "stated"; assert.equal(L.textOnSlide(s, frame).assumed, false);
  assert.ok(L.BLOCK_TEXT_SLIDE_PX < L.MIN_TEXT_SLIDE_PX);
});

test("a pair goes side by side when that keeps the text of the pictures larger", () => {
  const a = mk(), b = mk(); b.id = "shot-2"; const byId = { [a.id]: a, [b.id]: b };
  a.shot.callouts = []; b.shot.callouts = [];
  const wide = L.buildSlide({ recipe: "pair", slide, assets: [a, b], byId, stage: { w: 960, h: 420 } });
  assert.match(wide.html, /f-stack f-side/);
  const tall = L.buildSlide({ recipe: "pair", slide, assets: [a, b], byId, stage: { w: 600, h: 900 } });
  assert.doesNotMatch(tall.html, /f-side/);
});

test("pins and legend numbers follow the brand's digit system", () => {
  const a = mk(), byId = { [a.id]: a };
  const western = L.buildSlide({ recipe: "step", slide, assets: [a], byId, stage: { w: 852, h: 650 } });
  const indic = L.buildSlide({ recipe: "step", slide, assets: [a], byId, stage: { w: 852, h: 650 }, digits: "arabic-indic" });
  assert.match(western.html, /f-pin f-c1p" data-role="small">1</);
  assert.match(indic.html, /f-pin f-c1p" data-role="small">١</);
  assert.doesNotMatch(indic.html, /f-mk[^>]*>[0-9]</);
});
