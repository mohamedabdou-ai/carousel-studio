// Run explicitly: node --test tests/plates/run.mjs (uses the real engine and Chrome).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { deflateSync } from "node:zlib";
import { chromium } from "playwright-core";
import { fitImage, preparePose } from "../../plugins/carousel-studio/skills/carousel-design/scripts/plates-browser.mjs";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const script = path.join(root, "plugins/carousel-studio/skills/carousel-design/scripts/plates.mjs");
const write = (p, v) => fs.writeFileSync(p, JSON.stringify(v, null, 2) + "\n", "utf8");
const read = p => JSON.parse(fs.readFileSync(p, "utf8"));
function png(w = 1000, h = 800) {
  const data = Buffer.alloc(h * (1 + w * 3));
  let seed = 7;
  for (let y = 0; y < h; y++) for (let x = 0; x < w * 3; x++) {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    data[y * (1 + w * 3) + x + 1] = seed >>> 24;
  }
  function chunk(type, bytes) {
    const body = Buffer.concat([Buffer.from(type), bytes]), head = Buffer.alloc(4), tail = Buffer.alloc(4);
    head.writeUInt32BE(bytes.length); let crc = 0xffffffff;
    for (const b of body) { crc ^= b; for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0); }
    tail.writeUInt32BE((crc ^ 0xffffffff) >>> 0); return Buffer.concat([head, body, tail]);
  }
  const header = Buffer.alloc(13); header.writeUInt32BE(w); header.writeUInt32BE(h, 4); header[8] = 8; header[9] = 2;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", header), chunk("IDAT", deflateSync(data)), chunk("IEND", Buffer.alloc(0))]);
}

test("slots and apply use real text, preserve originals, replay after rebuild and recrop after restyle", { timeout: 600000 }, () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-plates-test-")), specFile = path.join(dir, "spec.json");
  const args = ["--dir", dir, "--format", "json", "--timeout", "60000"];
  function cli(command, extra = [], expected = 0) {
    const r = spawnSync(process.execPath, [script, command, ...args, ...extra], { cwd: root, env: { ...process.env, PYTHONIOENCODING: "utf-8" }, encoding: "utf8", timeout: 120000, windowsHide: true, maxBuffer: 5e6 });
    assert.equal(r.status, expected, `${command}: ${r.error || ""}\n${r.stderr}\n${r.stdout}`);
    return JSON.parse(r.stdout);
  }
  try {
    const originalSpec = read(path.join(root, "tests/plates/post.spec.json"));
    originalSpec.approvals = { script: { at: "2026-11-11T08:00:00Z", rev: 1 }, design: { at: "2026-11-11T08:00:00Z", rev: 1 } };
    originalSpec.style.resolvedHash = "0123456789abcdef";
    write(specFile, originalSpec); fs.mkdirSync(path.join(dir, "plates"));
    const image = png(), source = path.join(dir, "plates", "original.png"); fs.writeFileSync(source, image);
    const slots = cli("slots");
    const frame = id => slots.slides.find(r => r.slideId === id);
    assert.equal(frame("s07").supported, false);
    assert.match(frame("s07").reason, /free/i);
    assert.match(frame("s07").reason, /data-picture/);
    assert.ok(frame("s02").ratio > 1);
    assert.notEqual(frame("s02").ratio, frame("s03").ratio, "real text changes the mat ratio");
    for (const id of ["s04", "s05", "s06"]) assert.equal(frame(id).supported, true, id);
    for (const id of ["s04", "s05", "s06"]) {
      assert.equal(frame(id).pictureVariants[0].variant, "media");
      assert.ok(frame(id).pictureVariants[0].supported);
      assert.ok(frame(id).pictureVariants[0].frame.height >= 360);
    }
    const withSlots = structuredClone(originalSpec), small = png(12, 12);
    withSlots.assets = [{ id: "supplied-mark", kind: "image", mime: "image/png", width: 12, height: 12, aiGenerated: false, ref: "data:image/png;base64," + small.toString("base64") }];
    withSlots.cover ||= {}; withSlots.cover.logo = { assetId: "supplied-mark", ground: "dark" };
    Object.assign(withSlots.slides.find(s => s.id === "s07"), { body: "اختبر الصورة داخل التصميم", free: { html: '<div class="f-photo" data-picture="supplied-mark" data-fit="contain"></div><p data-field="body"></p>', css: '.f-photo{width:100%;height:500px;flex-shrink:0}' } });
    write(specFile, withSlots); const beforeSlots = fs.readFileSync(specFile), extraSlots = cli("slots");
    const free = extraSlots.slides.find(s => s.slideId === "s07");
    assert.equal(free.supported, true); assert.equal(free.variant, "free"); assert.equal(free.slots[0].fit, "contain");
    assert.ok(free.slots[0].frame.height >= 500);
    assert.equal(extraSlots.slides[0].slots.find(s => s.name === "logo").assetId, "supplied-mark");
    assert.deepEqual(fs.readFileSync(specFile), beforeSlots);
    write(specFile, originalSpec);
    const beforeFit = fs.readFileSync(specFile);
    const fit = cli("fit", ["--slide", "s02", "--source", "original.png", "--gravity", "top", "--crop"]);
    assert.equal(fs.readFileSync(fit.pictures[0].out).subarray(0, 8).toString("hex"), "89504e470d0a1a0a");
    assert.deepEqual(fs.readFileSync(specFile), beforeFit);
    cli("embed", ["--slide", "s02", "--source", "original.png", "--prompt-id", "p-s02", "--tool", "fixture-image", "--text-checked-at", "2026-11-11T08:00:00Z"]);
    assert.equal(read(specFile).assets[0].id, "plate-s02");
    assert.equal(read(path.join(dir, "plates/plates.json")).plates[0].textCheck.sha256.length, 64);
    write(specFile, originalSpec);
    const records = ["s01", "s02", "s03", "s04", "s05", "s06"].map(slideId => ({ slideId, source: "original.png", promptId: "p-" + slideId, tool: "fixture-image", mode: "pad", flip: slideId === "s03", textCheck: { textChecked: true, at: "2026-11-11T08:00:00Z" } }));
    records[0].layout = { type: "cover", variant: "split", slot: "photo" };
    write(path.join(dir, "plates/plates.json"), { version: 1, plates: records });
    const firstApply = cli("apply");
    assert.equal(firstApply.pictures[0].variant, frame("s01").variant);
    assert.equal(firstApply.pictures[0].requestedVariant, "split");
    const applied = read(specFile), bytes = fs.readFileSync(specFile);
    assert.equal(applied.rev, 2); assert.deepEqual(fs.readFileSync(source), image);
    assert.equal(applied.approvals.design, undefined);
    assert.deepEqual(applied.approvals.script, originalSpec.approvals.script);   // Trust part 1: an approval belongs to the words it was given on, not to a revision number; pictures leave it as it was
    assert.equal(applied.style.resolvedHash, undefined);
    assert.equal(applied.ext.fixtureNote, originalSpec.ext.fixtureNote);
    for (const a of applied.assets) { assert.ok(a.ref.length <= read(path.join(root, "plugins/carousel-studio/skills/carousel-design/schemas/spec.schema.json")).$defs.asset.properties.ref.maxLength); assert.ok(a.width > 0 && a.height > 0); assert.equal(applied.ext.assetChecks[a.id].textChecked, true); }
    cli("apply"); assert.deepEqual(fs.readFileSync(specFile), bytes, "replay is byte-idempotent");
    fs.appendFileSync(source, Buffer.from([0]));
    cli("apply", [], 2); assert.deepEqual(fs.readFileSync(specFile), bytes, "a changed original cannot reuse its check");
    fs.writeFileSync(source, image);
    assert.deepEqual(cli("check").findings, []);
    const restyled = structuredClone(applied); restyled.style.presetId = "creator@1.0"; write(specFile, restyled);
    const stale = cli("check", [], 1); assert.ok(stale.findings.some(f => f.code === "ratio"));
    cli("restyle"); assert.deepEqual(cli("check").findings, []);
    write(specFile, originalSpec); cli("apply"); assert.deepEqual(read(specFile).assets, applied.assets, "durable manifest survives a rebuilt spec");
    const before = fs.readFileSync(specFile); records[1].textCheck.textChecked = false;
    write(path.join(dir, "plates/plates.json"), { version: 1, plates: records });
    cli("apply", [], 2); assert.deepEqual(fs.readFileSync(specFile), before, "failure leaves the spec intact");
    records[1].textCheck.textChecked = true; records[1].source = "broken.png";
    fs.writeFileSync(path.join(dir, "plates/broken.png"), "invalid pixels");
    write(path.join(dir, "plates/plates.json"), { version: 1, plates: records });
    cli("apply", [], 65); assert.deepEqual(fs.readFileSync(specFile), before, "a late decoding failure leaves the entire spec intact");
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

test("transparent cutouts keep alpha through preview, padding, flipping and capped embedding", { timeout: 30000 }, async () => {
  const browser = await chromium.launch({ executablePath: process.env.CS_CHROMIUM || process.env.CS_CHROME, headless: true });
  try {
    const page = await browser.newPage();
    await page.route("**/*", route => route.abort());
    const source = await page.evaluate(() => {
      const c = document.createElement("canvas"); c.width = c.height = 40;
      const ctx = c.getContext("2d"); ctx.fillStyle = "#2468ac"; ctx.fillRect(10, 10, 20, 20);
      return c.toDataURL("image/png");
    });
    for (const png of [false, true]) {
      const out = await fitImage(page, source, { ratio: 2 }, { layout: { slot: "cutout" }, mode: "pad", flip: true }, { cap: 10000, png });
      assert.match(out.ref, /^data:image\/png;base64,/);
      assert.ok(out.ref.length <= 10000);
      const alpha = await page.evaluate(async ref => {
        const im = new Image(); im.src = ref; await im.decode();
        const c = document.createElement("canvas"); c.width = im.width; c.height = im.height;
        const ctx = c.getContext("2d"); ctx.drawImage(im, 0, 0);
        return [ctx.getImageData(0, 0, 1, 1).data[3], ctx.getImageData(c.width / 2, c.height / 2, 1, 1).data[3]];
      }, out.ref);
      assert.deepEqual(alpha, [0, 255]);
    }
  } finally { await browser.close(); }
});

test("pose preparation bakes the inward and bottom fades only onto supplied cutouts", { timeout: 120000 }, async () => {
  let original, expected;
  const browser = await chromium.launch({ executablePath: process.env.CS_CHROME || process.env.CS_CHROMIUM, headless: true });
  try {
    const page = await browser.newPage({ offline: true });
    const { opaque, cutout, noise, smallNoise } = await page.evaluate(async () => {
      const canvas = document.createElement("canvas"); canvas.width = 240; canvas.height = 200;
      const ctx = canvas.getContext("2d"); ctx.fillStyle = "#f0e3c9"; ctx.fillRect(0, 0, 240, 200);
      const opaque = canvas.toDataURL();
      ctx.clearRect(48, 48, 16, 16);
      ctx.clearRect(108, 48, 16, 16);
      ctx.fillStyle = "rgba(170,90,55,.5)"; ctx.fillRect(108, 48, 16, 16);
      const cutout = canvas.toDataURL();
      async function noiseUrl(side) {
        canvas.width = canvas.height = side;
        const pixels = ctx.createImageData(side, side), words = new Uint32Array(pixels.data.buffer);
        let seed = 7;
        for (let i = 0; i < words.length; i++) {
          seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
          words[i] = seed;
        }
        ctx.putImageData(pixels, 0, 0);
        return URL.createObjectURL(await new Promise(resolve => canvas.toBlob(resolve)));
      }
      // The 640-square's noisy alpha alone exceeds 350,000 bytes. Both fixtures stay in this page.
      return { opaque, cutout, noise: await noiseUrl(640), smallNoise: await noiseUrl(120) };
    });
    const sample = image => page.evaluate(async ref => {
      const im = new Image(); im.src = ref; await im.decode();
      const canvas = document.createElement("canvas"); canvas.width = im.width; canvas.height = im.height;
      const ctx = canvas.getContext("2d"); ctx.drawImage(im, 0, 0);
      const pixel = (x, y) => Array.from(ctx.getImageData(x, y, 1, 1).data);
      return { size: [im.width, im.height], center: pixel(60, 50), alpha:
        [[0, 45], [14, 45], [105, 45], [119, 45], [60, 90], [60, 99], [27, 27], [57, 27]].map(([x, y]) => pixel(x, y)[3]) };
    }, image.ref);
    const options = { maxSide: 120, cap: 2000000 };
    const rightImage = await preparePose(page, cutout, { ...options, edge: "right" });
    original = Buffer.from(cutout.split(",")[1], "base64");
    expected = Buffer.from(rightImage.ref.split(",")[1], "base64");
    const right = await sample(rightImage);
    const left = await sample(await preparePose(page, cutout, { ...options, edge: "left" }));
    const plain = await sample(await preparePose(page, opaque, options));
    assert.deepEqual(right.size, [120, 100]); assert.equal(right.center[3], 255);
    const [outer, solid, inward, end, lower, bottom, hole, partial] = right.alpha;
    assert.deepEqual([outer, solid, end, bottom, hole], [255, 255, 0, 0, 0]);
    assert.ok(inward > 90 && inward < 160); assert.ok(lower > 80 && lower < 155);
    assert.ok(Math.abs(partial - 128) <= 2);
    assert.deepEqual(left.alpha.slice(0, 4), [0, inward, 255, 255]); assert.equal(left.alpha[5], 0);
    assert.ok(plain.alpha.every(a => a === 255));
    assert.ok([240, 227, 201].every((v, i) => Math.abs(plain.center[i] - v) <= 4));
    await assert.rejects(preparePose(page, opaque, { ...options, edge: "right" }), /transparen/i);
    const limited = await preparePose(page, noise, { ...options, maxSide: 640 });
    assert.ok(limited.bytes <= 350000); assert.ok(limited.width < 640);
    const small = await preparePose(page, smallNoise, { maxSide: 120, cap: 1200 });
    assert.ok(small.ref.length <= 1200); assert.ok(small.width < 120);
  } finally { await browser.close(); }

  // Exercise the public command once, after releasing the pixel-test browser.
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-pose-test-"));
  try {
    const input = path.join(dir, "original.png"), out = path.join(dir, "pose.webp");
    fs.writeFileSync(input, original);
    const run = spawnSync(process.execPath, [script, "pose", "--source", input, "--out", out, "--max-side", "120", "--edge", "right"],
      { cwd: root, encoding: "utf8", windowsHide: true, timeout: 60000 });
    assert.equal(run.status, 0, String(run.error || run.stderr || run.stdout));
    const result = JSON.parse(run.stdout), bytes = fs.readFileSync(out);
    assert.equal(result.mime, "image/webp"); assert.deepEqual([result.width, result.height], [120, 100]);
    assert.equal(bytes.length, result.bytes); assert.ok(bytes.length <= 350000);
    assert.equal(bytes.toString("ascii", 8, 12), "WEBP");
    assert.deepEqual(bytes, expected); assert.deepEqual(fs.readFileSync(input), original);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});

test("a photo for a slide stands upright, shows the part asked for and keeps nothing about its owner", { timeout: 120000 }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-photo-test-")), file = path.join(dir, "IMG_1.jpg");
  const browser = await chromium.launch({ executablePath: process.env.CS_CHROME || process.env.CS_CHROMIUM, headless: true });
  try {
    const page = await browser.newPage({ offline: true });
    // Stored lying down: red and green above, blue and white below.
    const stored = Buffer.from(await page.evaluate(() => {
      const canvas = document.createElement("canvas"); canvas.width = 400; canvas.height = 240;
      const ctx = canvas.getContext("2d");
      ["#f00", "#0f0", "#00f", "#fff"].forEach((c, i) => { ctx.fillStyle = c; ctx.fillRect(i % 2 * 200, i > 1 ? 120 : 0, 200, 120); });
      return canvas.toDataURL("image/jpeg", .95).split(",")[1];
    }), "base64");
    // As a phone saves it: "turn me a quarter to the right", and a place.
    const tiff = Buffer.from("4d4d002a000000080001011200030000000100060000" + "00000000", "hex"), place = Buffer.from("GPS 30.04N 31.23E");
    const body = Buffer.concat([Buffer.from("Exif\0\0"), tiff, place]), head = Buffer.from([0xff, 0xe1, 0, 0]);
    head.writeUInt16BE(body.length + 2, 2);
    fs.writeFileSync(file, Buffer.concat([stored.subarray(0, 2), head, body, stored.subarray(2)]));
    const run = (how, source = file) => spawnSync(process.execPath, [path.join(path.dirname(script), "pose_image.mjs"), "photo", source, JSON.stringify(how)],
      { cwd: dir, encoding: "utf8", windowsHide: true, timeout: 60000 });
    const made = async how => {
      const done = run(how); assert.equal(done.status, 0, String(done.error || done.stderr));
      const got = JSON.parse(done.stdout), bytes = Buffer.from(got.ref.split(",")[1], "base64");
      assert.equal(got.mime, "image/webp"); assert.equal(got.bytes, bytes.length);
      assert.ok(!bytes.includes("GPS") && !bytes.includes("EXIF"));
      const corners = await page.evaluate(async ref => {
        const im = new Image(); im.src = ref; await im.decode();
        const canvas = document.createElement("canvas"); canvas.width = im.width; canvas.height = im.height;
        const ctx = canvas.getContext("2d"); ctx.drawImage(im, 0, 0);
        return [[.25, .1], [.75, .1], [.25, .9], [.75, .9]].map(([x, y]) => [...ctx.getImageData(Math.floor(x * im.width), Math.floor(y * im.height), 1, 1).data].slice(0, 3)
          .map(v => v > 127 ? 1 : 0).join(""));
      }, got.ref);
      return [got.width, got.height, got.cut, corners.join(" ")];
    };
    assert.deepEqual(await made({ crop: null, room: null }), [240, 400, false, "001 100 111 010"]);
    assert.deepEqual(await made({ crop: null, room: [1.25, 2.2, 1.6] }), [240, 150, true, "001 100 111 010"]);
    assert.deepEqual(await made({ crop: [0, 0, 1, .5], room: null }), [240, 200, false, "001 100 001 100"]);
    assert.deepEqual(await made({ crop: [.5, 0, .5, .5], room: [1.25, 2.2, 1.6] }), [120, 200, false, "100 100 100 100"]);
    const broken = path.join(dir, "IMG_2.jpg"); fs.writeFileSync(broken, "no picture");
    assert.equal(run({ crop: null, room: null }, broken).status, 65);
  } finally { await browser.close(); fs.rmSync(dir, { recursive: true, force: true }); }
});
