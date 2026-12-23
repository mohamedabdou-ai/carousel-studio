/* Run by test_public_studio.py. The mock Artifact never publishes anything. */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const dir = process.argv[2];
const browser = await chromium.launch({ executablePath: process.env.CS_CHROME });
try {
  const page = await browser.newPage({ offline: true });
  page.on("pageerror", error => console.error(error.message));
  page.on("console", msg => { if (msg.type() === "error") console.error(msg.text().slice(0, 240)); });
  await page.addInitScript(() => {
    window.claude = { use: async key => ({
      artifact: { publish: async html => { window.saved = html; } },
      user: { canEdit: () => true, isOwner: () => true },
      sample: { json: async text => { window.promptText = text; return []; } }
    })[key] };
  });
  if (process.argv[3] === "markers") {
    await page.goto(pathToFileURL(path.join(dir, "marked.html")).href);
    await page.waitForFunction(() => window.CS?.ui?.current);
    fs.writeFileSync(path.join(dir, "resaved.html"), await page.evaluate(async () => {
      await CS.ui.current._ctx.save("manual");
      return window.saved;
    }));
  } else {
    await checkPost(page);
  }
} finally {
  await browser.close();
}

async function checkPost(page) {
  await page.goto(pathToFileURL(path.join(dir, "page.html")).href);
  await page.waitForFunction(() => window.CS?.ui?.current);
  const result = await page.evaluate(async () => {
    const ctx = CS.ui.current._ctx, a = CS.core.approval, { brand, spec } = ctx;
    const photo = new Image();
    photo.src = spec.assets[0].ref;
    await photo.decode();
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 320;
    const g = canvas.getContext("2d");
    g.drawImage(photo, 0, 0);
    if (g.getImageData(10, 20, 1, 1).data[3] !== 0 || g.getImageData(200, 20, 1, 1).data[3] !== 255) throw Error("alpha changed");
    if (a.imageHash(spec.assets[0]) !== ctx.config.assetSource.images.card[1]) throw Error("lost original check");
    const valid = a.matches(spec, "design", spec.approvals.design, brand);
    const changed = a.matches(spec, "design", spec.approvals.design, { ...brand, handle: "another" });
    const edited = structuredClone(spec);
    edited.style.metaLabel = "Part 2";
    const next = a.studioEdit(spec, edited, brand, "edit");
    ctx.commit(() => ({ ...next, approvals: { ...next.approvals, design: { at: "2026-02-01T00:00:00Z" } } }),
      { origin: "approve", layout: false, slides: [] });
    const test = structuredClone(spec);
    test.intent = "sell";
    test.slides.at(-1).cta = { kind: "keyword-dm", text: "apricot" };
    test.captionPack = { asset: { keyword: "apricot", description: "list", delivery: "instant" } };
    const checks = CS.qa.runText({ spec: test, brand }, { gates: ["C4", "C7"] });
    const repeat = checks.find(r => r.rule === "C4.keyword-repeat");
    await ctx.regenerate(spec.slides[0].id, "shorter");
    await ctx.save("manual");
    return { valid, changed, cleared: !next.approvals?.design, saved: window.saved, kit: CS.ui.serializeSource(),
      prompt: window.promptText, sample: spec.slides[0].headline, repeat, similar: checks.stats.gates["C7.hook-similar"] };
  });
  assert.equal(result.valid, true);
  assert.equal(result.changed, false);
  assert.equal(result.cleared, true);
  assert.match(result.repeat.msg.en, /an earlier post/);
  assert.match(result.repeat.msg.ar, /بوست سابق/);
  assert.ok(!result.similar);
  assert.ok(JSON.parse(result.prompt.match(/<voice_sample>(\[.*\])<\/voice_sample>/)[1]).includes(result.sample));
  assert.ok(!result.prompt.includes("probeSample"));
  for (const key of ["saved", "kit"]) {
    fs.writeFileSync(path.join(dir, key + ".html"), result[key]);
    await page.goto(pathToFileURL(path.join(dir, key + ".html")).href);
    await page.waitForFunction(() => window.CS?.ui?.current);
    assert.equal(await page.evaluate(() => {
      const { spec, brand } = CS.ui.current._ctx;
      return CS.core.approval.matches(spec, "design", spec.approvals.design, brand);
    }), true);
  }
}
