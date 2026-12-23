// Run explicitly: node --test tests/shots/run.mjs (real engine and Chrome; the pages are drawn by the test itself, nothing is fetched).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { chromium } from "playwright-core";
import { findInstalledChromium } from "../../plugins/carousel-studio/skills/carousel-design/scripts/chromium.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const SK = path.join(root, "plugins/carousel-studio/skills/carousel-design/scripts");
// The browser: CS_CHROME, else the newest Chromium a Playwright install left on this machine (what CI installs), else Playwright's own.
const CHROME = process.env.CS_CHROME || findInstalledChromium() || null;
const env = { ...process.env, PYTHONIOENCODING: "utf-8", ...(CHROME ? { CS_CHROME: CHROME } : {}) };
const read = p => JSON.parse(fs.readFileSync(p, "utf8"));
const write = (p, v) => fs.writeFileSync(p, JSON.stringify(v, null, 2) + "\n", "utf8");
const run = (file, args, expected = 0) => {
  const r = spawnSync(process.execPath, [path.join(SK, file), ...args], { cwd: root, env, encoding: "utf8", timeout: 240000, windowsHide: true, maxBuffer: 2e7 });
  assert.ok([].concat(expected).includes(r.status), `${file} ${args.join(" ")}\n${r.stderr}\n${r.stdout.slice(0, 1500)}`);
  return r;
};

/** Two local screens drawn by the test: a settings list and a form, with large interface text. Returns the middle of the first row's text
 *  line in screen A, in image pixels: the fonts differ between systems (Segoe UI on Windows, Liberation Sans on Linux), so the line is measured. */
async function drawScreens(dir) {
  const browser = await chromium.launch(CHROME ? { executablePath: CHROME } : {});
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 480 }, deviceScaleFactor: 2, offline: true });
    const draw = rows => `<body style="margin:0;font:24px Segoe UI,Arial,Liberation Sans,sans-serif;background:#E9ECF2"><div style="background:#fff;padding:18px 28px;font-weight:700;font-size:26px">Local app</div>${rows.map(r => `<div style="background:#fff;margin:14px 24px;padding:22px 26px;border-radius:16px;display:flex;justify-content:space-between"><span>${r[0]}</span><b>${r[1]}</b></div>`).join("")}</body>`;
    await page.setContent(draw([["Account", ">"], ["Notifications", ">"], ["Privacy", ">"], ["Appearance", ">"]]));
    await page.screenshot({ path: path.join(dir, "screen-a.png") });
    const line = await page.evaluate(() => { const r = document.querySelector("body > div + div > span").getBoundingClientRect(); return r.top + r.height / 2; });
    await page.setContent(draw([["Quiet hours", "On"], ["From", "10:00 PM"], ["To", "7:00 AM"]]));
    await page.screenshot({ path: path.join(dir, "screen-b.png") });
    return { lineY: Math.round(line * 2) };
  } finally { await browser.close(); }
}

function makePost(dir, look = "poster@1.0") {
  const spec = {
    specVersion: 1, id: "post-shots-test", rev: 1, brand: { slug: "test-brand" }, format: "carousel", mode: "fast", checkpoint: "design",
    canvas: { preset: "ig-3x4", w: 1080, h: 1440, safe: [34, 45, 1012, 1350], exports: ["3x4", "4x5"] },
    locale: { dialect: "eg", register: "dialect", digits: "western", appLanguage: "ar", swipeCue: "arrow-rtl", uiDialect: "eg" },
    style: { presetId: look }, hook: { id: "h01", family: "P4", text: "افتح الإعدادات", cover: "افتح الإعدادات" }, brief: { topic: "إعدادات", input: "idea" },
    awareness: "problem", contentType: "value", architecture: "steps",
    slides: [{ id: "s01", n: 1, type: "cover", variant: "top", headline: "افتح الإعدادات", sub: "خطوتين بس" },
      { id: "s02", n: 2, type: "step", ord: 1, title: "افتح الإشعارات", body: "ادخل على القايمة.", bridge: "الخطوة الجاية" },
      { id: "s03", n: 3, type: "step", ord: 2, title: "اظبط الساعة", body: "اختار الوقت.", bridge: "كده خلصنا" }],
    captionPack: { firstLine: "إعدادات الإشعارات.", keywordLine: "إشعارات الليل في تطبيق تجريبي.", body: "خطوتين بس: افتح الإشعارات ثم اظبط الساعة اللي يسكت فيها الموبايل.", cta: "احفظ البوست.", hashtags: ["#نصايح"], perSlide: ["غلاف", "الخطوة 1", "الخطوة 2"], alt: ["غلاف", "قايمة الإعدادات", "شاشة الساعة"] },
    assets: [], cover: { motion: { recipe: "none" } }
  };
  write(path.join(dir, "spec.json"), spec);
  fs.mkdirSync(path.join(dir, "shots"), { recursive: true });
  write(path.join(dir, "shots", "shot-list.json"), { version: 1, shots: [
    { step: 1, page: "https://app.example/settings", screen: "الإعدادات", control: "صف Notifications", hide: ["الاسم"] },
    { step: 2, page: "https://app.example/quiet", screen: "الساعة", control: "From وTo" }] });
}

const shot = (dir, args, expected = 0) => JSON.parse(run("plates.mjs", ["shot", ...args, "--dir", dir, "--format", "json"], expected).stdout);
const qa = (dir, out) => {
  const r = spawnSync(process.execPath, [path.join(SK, "render.mjs"), "--spec", path.join(dir, "spec.json"), "--out", out, "--video", "none", "--formats", "png,qa", "--variants", "3x4", "--format", "text"], { cwd: root, env, encoding: "utf8", timeout: 400000, windowsHide: true, maxBuffer: 2e7 });
  return { exit: r.status, report: read(path.join(out, "qa-report.json")), out };
};
const rules = q => q.report.results.filter(f => f.sev && /^(SS1|A1)\./.test(f.rule)).map(f => `${f.sev} ${f.rule}`);

test("shot edits after registration and placement", { timeout: 480000 }, async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shot-edits-"));
  t.after(() => fs.rmSync(dir, { recursive: true, force: true }));
  makePost(dir);
  const file = path.join(dir, "spec.json"), image = path.join(dir, "control.png");
  const browser = await chromium.launch(CHROME ? { executablePath: CHROME } : {});
  try {
    const page = await browser.newPage({ viewport: { width: 800, height: 600 }, offline: true });
    // This dark control crosses row 54 and touches the top. Snapping used to undo the trim.
    await page.setContent('<body style="margin:0"><div style="width:180px;height:80px;background:#111"></div></body>');
    await page.screenshot({ path: image });
    await page.setContent('<body style="margin:0;border-left:96px solid #123;height:600px;padding-left:20px;font:24px/80px Arial,sans-serif">Manage notifications<br>Display preferences<br>Privacy settings<br>Change password</body>');
    await page.screenshot({ path: path.join(dir, "sidebar.png") });
  } finally { await browser.close(); }
  shot(dir, ["register", "--file", image, "--step", "1", "--source", "creator", "--text-px", "32"]);
  shot(dir, ["register", "--file", path.join(dir, "sidebar.png"), "--step", "2", "--source", "creator"]);
  const base = read(file), original = path.join(dir, base.assets[0].shot.original.file);

  await t.test("a solid sidebar does not hide the text rows from the measurement", () => {
    const s = base.assets[1].shot;
    assert.equal(s.textPxFrom, "measured");
    assert.ok(s.textPx >= 16 && s.textPx <= 26, `24px UI font measured at ${s.textPx}`);
  });

  await t.test("explicit pixel and relative edges stay put, even through ink", () => {
    for (const args of [["--rect", "0,54,800,546"], ["--region", "0,0.09,1,0.91"], ["--rect", "0,54,800,546", "--ratio", "4:3"]]) {
      const crop = shot(dir, ["crop", "--asset", "shot-1", ...args]);
      assert.deepEqual(crop.view, { x: 0, y: 54, w: 800, h: 546 });
      assert.equal(read(file).assets[0].height, 546);
      if (args.includes("--ratio")) assert.match(crop.messages.join(" "), /--ratio لوحدها/);
    }
  });

  await t.test("automatic edges report the exact movement from the suggested crop", () => {
    write(file, base);
    // The centred 8:5 proposal starts at y=50. Only the top crosses the control.
    const crop = shot(dir, ["crop", "--asset", "shot-1", "--ratio", "8:5"]);
    assert.equal(crop.view.y, 0);
    assert.deepEqual(crop.edgeMoves, { top: -50 });
    assert.match(crop.messages.join(" "), /العليا.*50 بكسل/);
  });

  await t.test("a stated or estimated text height can be corrected without touching pixels", () => {
    write(file, base);
    for (const a of base.assets) {
      shot(dir, ["crop", "--asset", a.id, "--text-px", "27"]);
      const saved = read(file).assets.find(x => x.id === a.id);
      assert.equal(saved.shot.textPx, 27);
      assert.equal(saved.shot.textPxFrom, "stated");
      assert.equal(saved.ref, a.ref);
      assert.deepEqual(saved.shot.steps, a.shot.steps);
    }
    for (const n of ["0", "401", "NaN", "Infinity"]) shot(dir, ["crop", "--asset", "shot-1", "--text-px", n], 64);
    const crop = shot(dir, ["crop", "--asset", "shot-1", "--text-px", "35", "--rect", "0,90,800,500"]);
    assert.equal(crop.view.h, 500);
    assert.equal(read(file).assets[0].shot.textPx, 35);
  });

  await t.test("only the picture now on a slide is laid out again after a crop, including older posts", () => {
    write(file, base);
    shot(dir, ["place", "--asset", "shot-1", "--slide", "s02"], [0, 1]);
    const first = read(file);
    const plain = shot(dir, ["crop", "--asset", "shot-1", "--rect", "0,90,800,500"]);
    assert.equal(plain.placed[0].slideId, "s02");
    assert.match(read(file).slides[1].free.css, /\.f-shot\{aspect-ratio:1\.6\}/);
    shot(dir, ["place", "--asset", "shot-2", "--slide", "s02"], [0, 1]);
    const swapped = read(file);
    shot(dir, ["remove", "shot-2"], 75);
    // 2.0 left the first picture's layout behind when a different one took its place.
    const legacy = structuredClone(swapped);
    legacy.assets[0].shot.layout = first.assets[0].shot.layout;
    write(file, legacy);
    const crop = shot(dir, ["crop", "--asset", "shot-2", "--rect", "0,90,800,400"]);
    assert.equal(crop.placed[0].measured.pictures, 1);
    const after = read(file);
    assert.match(after.slides[1].free.html, /data-picture="shot-2"/);
    assert.match(after.slides[1].free.css, /\.f-shot\{aspect-ratio:2\}/);
    assert.equal(after.assets[1].height, 400);
    assert.equal(after.assets[0].shot.layout, undefined);
    assert.equal(swapped.assets[0].shot.layout, undefined);
  });

  await t.test("remove refuses active bindings and keeps the unused original", () => {
    const id = "shot-1";
    for (const bind of [
      s => { s.slides[1].media = { slot: "screenshot", assetId: id }; },
      s => { s.slides[1].media = { slot: "photo", backdropAssetId: id }; },
      s => { s.slides[1].cta = { kind: "save", text: "احفظ", assetId: id }; },
      s => { s.slides[1].free = { html: '<div data-picture = "shot-1"></div>', css: "" }; },
      s => { s.cover.motion.plateAssetId = id; },
      s => { s.cover.presenter = { assetId: id }; },
      s => { s.cover.logo = { assetId: id }; },
      s => { s.style.footerAvatarAssetId = id; },
      s => { s.assets[1].shot.zoomOf = id; },
      s => { s.assets[1].shot.callouts = [{ id: "c1", kind: "zoom", zoom: { asset: id } }]; }
    ]) {
      const spec = structuredClone(base); bind(spec); write(file, spec);
      const refused = shot(dir, ["remove", id], 75);
      assert.match(refused.error.message, /shot-1/);
      assert.deepEqual(read(file), spec);
    }
    const unused = structuredClone(base);
    unused.slides[1].title = id; // a word in the copy is not an asset binding
    write(file, unused);
    shot(dir, ["remove", id]);
    assert.deepEqual(read(file).assets.map(a => a.id), ["shot-2"]);
    assert.ok(fs.readFileSync(original).equals(fs.readFileSync(image)));
    shot(dir, ["remove", id], 66);
  });
});

test("screenshots: register, prepare, callouts, place, the gates, and what a restyle keeps", { timeout: 1500000 }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shots-test-"));
  try {
    const { lineY } = await drawScreens(dir); makePost(dir);
    const A = path.join(dir, "screen-a.png"), B = path.join(dir, "screen-b.png");

    // 1. register: fingerprint, pixel size, source, step; the page named by the creator; the shot list row; the original is kept
    shot(dir, ["register", "--file", A, "--step", "1", "--source", "captured"], 64);
    const reg = shot(dir, ["register", "--file", A, "--step", "1", "--source", "captured", "--page", "https://app.example/settings", "--text-px", "34"]);
    const asset = () => read(path.join(dir, "spec.json")).assets.find(a => a.id === "shot-1");
    const rec = asset().shot;
    assert.equal(rec.kind, "screenshot"); assert.equal(rec.source.by, "captured"); assert.equal(rec.step, 1);
    assert.equal(rec.original.sha256, JSON.parse(JSON.stringify(rec.original)).sha256);
    assert.equal(rec.original.sha256.length, 64); assert.deepEqual([rec.original.width, rec.original.height], [1280, 960]);
    assert.equal(rec.listed.screen, "الإعدادات"); assert.equal(asset().aiGenerated, false); assert.equal(asset().mirror, "never");
    assert.ok(reg.messages.some(m => /بنفسك/.test(m)), "the creator is asked to look for private data");
    assert.ok(fs.existsSync(path.join(dir, rec.original.file)));
    shot(dir, ["register", "--file", A, "--step", "1", "--source", "creator", "--id", "shot-1"], 75);
    shot(dir, ["register", "--file", B, "--step", "2", "--source", "creator", "--text-px", "34"]);
    assert.equal(asset().shot.source.by, "captured");
    // without --text-px the smallest text is measured from the pixels (the drawn rows are 24 css px at 2x: about 48 px lines)
    const measured = shot(dir, ["register", "--file", B, "--step", "2", "--source", "creator", "--id", "shot-m"]);
    const mrec = read(path.join(dir, "spec.json")).assets.find(a => a.id === "shot-m").shot;
    assert.equal(mrec.textPxFrom, "measured"); assert.ok(mrec.textPx >= 20 && mrec.textPx <= 80, "measured " + mrec.textPx);
    assert.match(mrec.output.hash, /^[a-f0-9]{16}$/);
    // a different page than the shot list names is a NOTE, never a block
    const note = shot(dir, ["register", "--file", B, "--step", "2", "--source", "captured", "--page", "https://other.example/quiet", "--id", "shot-2b", "--text-px", "34"]);
    assert.deepEqual(note.noteCodes, ["page-differs"]);

    // 2. prepare: the original stays; every prepared file records its steps
    const originalBytes = fs.readFileSync(path.join(dir, rec.original.file));
    const crop = shot(dir, ["crop", "--asset", "shot-1", "--rect", "0,200,900,560", "--exact"]);
    assert.deepEqual(crop.view, { x: 0, y: 200, w: 900, h: 560 });
    const cover = shot(dir, ["cover", "--asset", "shot-1", "--rect", "40,300,300,60"]);
    assert.ok(cover.messages.some(m => /أكّد بنفسك/.test(m)), "the output says the creator must confirm nothing private remains");
    const scaled = shot(dir, ["scale", "--asset", "shot-1", "--width", "4000"]);
    assert.equal(scaled.held, true, "never upsampled past the stated limit");
    const steps = asset().shot.steps;
    assert.deepEqual(steps.map(s => s.op), ["cover", "crop", "scale"]);
    assert.equal(asset().width, 900);
    assert.ok(fs.readFileSync(path.join(dir, rec.original.file)).equals(originalBytes), "the original is never touched");

    // 3. callouts are real elements, kept in the original: a re-crop flags the one it leaves out
    shot(dir, ["callout", "add", "--asset", "shot-1", "--id", "c1", "--kind", "box", "--rect", "30,380,860,150", "--label", "اختار Notifications"]);
    const placed = shot(dir, ["place", "--slide", "s02", "--asset", "shot-1"]);
    assert.equal(placed.measured.pictures, 1);
    const free = read(path.join(dir, "spec.json")).slides[1].free;
    assert.match(free.html, /data-picture="shot-1"/); assert.match(free.html, />اختار Notifications</); assert.match(free.html, /class="f-bx f-c1"/);
    assert.doesNotMatch(free.html + free.css, /<img|url\(|style=/);
    const before = asset().shot.callouts[0].at;
    const flagged = shot(dir, ["crop", "--asset", "shot-1", "--rect", "0,0,900,300", "--exact"], 1);
    assert.deepEqual(flagged.flagged, ["c1"]);
    shot(dir, ["crop", "--asset", "shot-1", "--rect", "0,200,900,560", "--exact"]);
    assert.deepEqual(asset().shot.callouts[0].at, before, "coordinates survive a re-crop untouched");

    // 4. the whole slide passes: the screenshot is exempt from the no-text check, every other picture is not
    const good = qa(dir, path.join(dir, "out-good"));
    assert.deepEqual(rules(good).filter(r => r.startsWith("BLOCK")), [], good.report.results.filter(f => f.sev === "BLOCK").map(f => f.rule + " " + f.msg.en).join("\n"));
    const spec = read(path.join(dir, "spec.json"));
    spec.assets.push({ id: "plate-ai", kind: "image", ref: spec.assets[0].ref, mime: "image/png", width: 1, height: 1, aiGenerated: true });
    spec.slides[2].media = { slot: "photo", assetId: "plate-ai", calmZone: "bottom" };
    write(path.join(dir, "spec.json"), spec);
    const ai = qa(dir, path.join(dir, "out-ai"));
    assert.ok(rules(ai).includes("BLOCK A1.text-check"), "an AI picture is still held to the no-text check");
    assert.ok(!ai.report.results.some(f => f.rule === "A1.text-check" && /shot-1/.test(JSON.stringify(f))), "the screenshot is not");
    spec.slides[2].media = undefined; delete spec.slides[2].media; spec.assets.pop(); write(path.join(dir, "spec.json"), spec);

    // 5. each gate, with its planted defect
    const planted = async (name, change, expected, cli = () => {}) => {
      const copy = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shots-" + name + "-")); fs.cpSync(dir, copy, { recursive: true, filter: s => !/out-/.test(path.basename(s)) });
      cli(copy); const s = read(path.join(copy, "spec.json")); change(s); write(path.join(copy, "spec.json"), s);
      const r = qa(copy, path.join(copy, "out"));
      for (const e of expected) assert.ok(rules(r).includes(e), `${name}: expected ${e}, got ${rules(r).join(", ")}`);
      fs.rmSync(copy, { recursive: true, force: true });
      return r;
    };
    await planted("outside", s => { s.assets[0].shot.steps = s.assets[0].shot.steps.map(x => x.op === "crop" ? { ...x, rect: { x: 0, y: 0, w: 1100, h: 300 } } : x); }, ["BLOCK SS1.callout-outside"]);
    await planted("headline", s => { s.slides[1].free.css += ".f-stage{margin-block-start:-170px}"; }, ["BLOCK SS1.callout-headline"]);
    await planted("small", s => { s.assets[0].shot.textPx = 12; s.assets[0].shot.textPxFrom = "stated"; }, ["BLOCK SS1.unreadable"]);   // no text can be read
    await planted("small-fix", s => { s.assets[0].shot.textPx = 19; s.assets[0].shot.textPxFrom = "stated"; }, ["FIX SS1.unreadable"]);    // readable only zoomed: a FIX that names the remedy
    // three more callouts through the real commands: the slide is laid out again and draws four pins
    await planted("many", () => {}, ["FIX SS1.too-many"], copy => { for (const [i, rect] of ["30,230,400,50", "500,230,400,50", "30,700,400,50"].entries()) shot(copy, ["callout", "add", "--asset", "shot-1", "--id", "c" + (i + 2), "--kind", "box", "--rect", rect, "--label", "نقطة " + (i + 2)]); });
    await planted("wide", s => { s.slides[1].free.html = s.slides[1].free.html.replace(/data-fit="contain"/, 'data-fit="cover"'); s.assets[0].shot.steps = s.assets[0].shot.steps.filter(x => x.op !== "crop"); s.slides[1].free.css += ".f-fit{aspect-ratio:1}.f-shot{aspect-ratio:1}"; }, ["FIX SS1.wide-uncropped"]);
    const page = await planted("page", s => { s.assets[0].shot.listed.page = "https://app.example/elsewhere"; }, ["NOTE SS1.page-differs"]);
    assert.deepEqual(rules(page).filter(r => r.startsWith("BLOCK")), [], "a NOTE never blocks");

    // 6. a restyle keeps the picture bytes and the callouts, and needs no command: the frame is fluid, so in every look the picture is as large
    // as that look's room allows, whole (contain), and no SS1 finding is raised. place measured the finished layout in every installed look.
    const beforeRef = asset().ref;
    const fit = asset().shot.layout.fit, looks = ["creator", "notebook", "poster", "swiss", "interface", "heritage", "presence"];
    assert.deepEqual(Object.keys(fit).sort(), [...looks].sort(), "every look is measured, with no setting (the build's own installed looks)");
    const tightest = Math.min(...Object.values(fit));
    for (const [look, w] of Object.entries(fit)) assert.ok(w >= tightest && w > 100, `${look}: the frame is at least as large as the tightest one (${w} >= ${tightest})`);
    assert.ok(Math.max(...Object.values(fit)) > tightest, "a roomier look shows the picture larger than the tightest look does");
    for (const look of looks) {
      const s2 = read(path.join(dir, "spec.json")); s2.style.presetId = look + "@1.0"; write(path.join(dir, "spec.json"), s2);
      const r = qa(dir, path.join(dir, "out-" + look));
      assert.deepEqual(rules(r).filter(x => /SS1/.test(x)), [], `${look}: a restyle raises no SS1 finding (${rules(r).join(", ")})`);
      assert.equal(asset().ref, beforeRef); assert.deepEqual(asset().shot.callouts[0].at, before);
    }
    // a picture is never cut: in every look the frame has the picture's own ratio (contain, not cover), which place checks on the finished layout
    assert.deepEqual(shot(dir, ["place", "--slide", "s02", "--asset", "shot-1"]).cutLooks, [], "no look draws the picture cut");

    // 7. an explicit edge through text is respected, with or without the legacy --exact flag
    shot(dir, ["register", "--file", A, "--step", "1", "--source", "creator", "--text-px", "34", "--id", "shot-cut"]);
    const cut = shot(dir, ["crop", "--asset", "shot-cut", "--rect", `0,${lineY},1280,500`]);
    assert.equal(cut.view.y, lineY);
    const rectCut = read(path.join(dir, "spec.json")).assets.find(a => a.id === "shot-cut").shot.steps.find(x => x.op === "crop").rect;
    assert.equal(rectCut.y, lineY, "an explicit edge stays where the user set it");
    shot(dir, ["crop", "--asset", "shot-cut", "--rect", `0,${lineY},1280,500`, "--exact"]);
    assert.equal(read(path.join(dir, "spec.json")).assets.find(a => a.id === "shot-cut").shot.steps.find(x => x.op === "crop").rect.y, lineY, "--exact keeps the rectangle");
    shot(dir, ["crop", "--asset", "shot-cut", "--reset"]);

    // 8. place --fit re-cuts the picture to the shape that fills its room, and says what it did
    shot(dir, ["crop", "--asset", "shot-1", "--rect", "0,50,900,900", "--exact"]);
    const s3 = read(path.join(dir, "spec.json")); s3.style.presetId = "poster@1.0"; write(path.join(dir, "spec.json"), s3);
    const loose = shot(dir, ["place", "--slide", "s02", "--asset", "shot-1"], [0, 1]);
    const fitted = shot(dir, ["place", "--slide", "s02", "--asset", "shot-1", "--fit"], [0, 1]);
    assert.notEqual(fitted.advice[0].ratio, loose.advice[0].ratio, "the picture was re-cut to another shape");
    assert.ok(fitted.advice[0].waste < loose.advice[0].waste, `the picture leaves less of its room empty: ${loose.advice[0].waste} -> ${fitted.advice[0].waste}`);
    assert.ok(fitted.messages.some(m => /قصينا shot-1/.test(m)), "and the output says what was cut");
    assert.deepEqual(shot(dir, ["check"]).findings.filter(f => f.severity === "BLOCK"), []);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
