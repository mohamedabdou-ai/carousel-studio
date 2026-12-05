// The chat image of the sketch: render_contact.mjs --sketch loads the same pure code as the Studio's Preview, from the built chunk, with no page.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { pathToFileURL } from "node:url";

const skill = path.resolve("plugins/carousel-studio/skills/carousel-design");
const scripts = pathToFileURL(path.join(skill, "scripts")).href;
const spec = JSON.parse(fs.readFileSync("tests/fixtures/spec.eg.8slides.json", "utf8"));

test("the sketch page comes from the built chunk: one wireframe and one line per slide, in the post's dialect, with no picture, font or script", async () => {
  const { sketchHTML } = await import(scripts + "/render_contact.mjs");
  for (const dialect of ["eg", "gulf", "levant", "msa-white", "en"]) {
    const html = sketchHTML({ ...spec, locale: { ...spec.locale, dialect } });
    assert.equal((html.match(/<article>/g) || []).length, spec.slides.length);
    assert.equal((html.match(/<svg /g) || []).length, spec.slides.length);
    assert.ok(!/<img|@font-face|<script|url\((?!#)/i.test(html), "nothing is loaded for a sketch");
    assert.ok(!/sketch\.does\.|type\.[a-z]/.test(html.replace(/class="[^"]*"/g, "")), "no missing string key (" + dialect + ")");
    assert.match(html, dialect === "en" ? /dir="ltr"/ : /dir="rtl"/);
  }
});

test("the command writes one PNG of the whole sketch", { skip: !process.env.CS_CHROME && !fs.existsSync("C:/Program Files/Google/Chrome/Application/chrome.exe") }, () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-sketch-"));
  const out = path.join(dir, "sketch.png");
  const r = spawnSync(process.execPath, [path.join(skill, "scripts/render_contact.mjs"), "--sketch", "--spec", "tests/fixtures/spec.eg.8slides.json", "--out", out],
    { encoding: "utf8", env: { ...process.env, CS_CHROME: process.env.CS_CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe" } });
  assert.equal(r.status, 0, r.stderr);
  const result = JSON.parse(r.stdout);
  assert.equal(result.mode, "sketch");
  assert.equal(result.slides, 8);
  const png = fs.readFileSync(out);
  assert.deepEqual([...png.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  assert.equal(png.readUInt32BE(16), 1080, "1080 px wide");
  fs.rmSync(dir, { recursive: true, force: true });
  const bad = spawnSync(process.execPath, [path.join(skill, "scripts/render_contact.mjs"), "--sketch", "--out", out], { encoding: "utf8" });
  assert.notEqual(bad.status, 0, "--spec is required");
});
