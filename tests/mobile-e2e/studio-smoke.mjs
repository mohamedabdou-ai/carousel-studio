// Browser smoke test of the Studio and Brand Home (stub engine). Needs Playwright (`npm i -D playwright && npx playwright install chromium`).
// Run: node tests/mobile-e2e/studio-smoke.mjs [--headed] [--real-engine]   (--real-engine runs the same flows on the shipped engine chunks)
//
// It builds the fixture pages (tests/mobile-e2e/build_fixture.py), serves them on 127.0.0.1 and walks the flows a user takes: edit a word in place,
// undo, restyle, switch digits, regenerate a slide, save (publish and patch fallback), restore after a reload, run the checks, export the kit,
// open Brand Home. Every step must finish without a console error. Exit code 0 = pass, 1 = fail, 0 with a SKIP line when Playwright is missing.
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const headed = process.argv.includes("--headed");

let chromium;
try { ({ chromium } = await import("playwright-core")); }
catch {
  try { ({ chromium } = await import("playwright")); }
  catch { console.log("SKIP: playwright is not installed (npm i -D playwright-core; a Chromium from an earlier Playwright install is reused)"); process.exit(0); }
}
const realEngine = process.argv.includes("--real-engine");
const only = process.argv.includes("--only") ? process.argv[process.argv.indexOf("--only") + 1] : "";   // run the scenarios whose name holds this text

const out = fs.mkdtempSync(path.join(os.tmpdir(), "cs-e2e-"));
const built = spawnSync(process.platform === "win32" ? "python" : "python3", [path.join(here, "build_fixture.py"), "--out", out, "--week", ...(realEngine ? ["--real-engine"] : [])], { encoding: "utf8" });
if (built.status !== 0) { console.error(built.stderr || built.stdout); process.exit(1); }
fs.writeFileSync(path.join(out, "blank.html"), "<!doctype html><title>blank</title>");

const server = http.createServer((req, res) => {
  if (new URL(req.url, "http://x").pathname === "/favicon.ico") { res.writeHead(204); res.end(); return; }
  const file = path.join(out, decodeURIComponent(new URL(req.url, "http://x").pathname).replace(/^\/+/, ""));
  if (!file.startsWith(out) || !fs.existsSync(file)) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
  fs.createReadStream(file).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const { findInstalledChromium } = await import(pathToFileURL(path.resolve(here, "../../plugins/carousel-studio/skills/carousel-design/scripts/cover_video.mjs")).href);
const installed = process.env.CS_CHROME || findInstalledChromium();
const browser = await chromium.launch({ headless: !headed, ...(installed ? { executablePath: installed } : {}) });
let failed = 0;
const errors = [];

async function scenario(name, viewport, fn) {
  if (only && !name.includes(only)) return;
  const context = await browser.newContext({ viewport, hasTouch: viewport.width < 600, isMobile: viewport.width < 600, locale: "ar" });
  if (realEngine) await context.addInitScript({ path: path.join(here, "mock-claude.js") });   // the stub engine carries this block itself
  const page = await context.newPage();
  const seen = [];
  page.on("console", (m) => { if (m.type() === "error" || m.type() === "warning") seen.push(m.text()); });
  page.on("pageerror", (e) => seen.push("pageerror: " + e.message));
  try {
    await fn(page, context);
    if (seen.length) throw new Error("console output: " + seen.join(" | "));
    console.log("ok   " + name);
  } catch (e) {
    failed++;
    errors.push(name + ": " + e.message);
    console.log("FAIL " + name + "\n     " + String(e.message).split("\n")[0]);
  } finally { await context.close(); }
}

const ready = (page, url) => page.goto(base + url).then(() => page.evaluate(() => { sessionStorage.clear(); localStorage.clear(); })).then(() => page.goto(base + url)).then(() => page.waitForFunction(() => window.__csReady === true));
/** Forgets what a page kept in the browser. It is left first: one that is still open writes again what it knows. */
const forget = (page) => page.goto(base + "/blank.html").then(() => page.evaluate(() => { sessionStorage.clear(); localStorage.clear(); }));
const spec = (page) => page.evaluate(() => CS.ui.current.getSpec());
const eq = (a, b, what) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${what}: expected ${JSON.stringify(b)}, got ${JSON.stringify(a)}`); };

for (const [label, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", { width: 1280, height: 860 }]]) {
  await scenario(`${label}: every screen opens without errors`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    for (const id of ["script", "design", "preview", "motion", "copy", "check", "export", "about"]) {
      await page.evaluate((s) => CS.ui.current._ctx.go(s), id);
      await page.waitForSelector(`section[data-cs-screen="${id}"]:not([hidden])`);
      await page.waitForTimeout(250);
    }
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (overflow > 1) throw new Error("horizontal page scroll of " + overflow + "px");
  });
}

await scenario("edit in place, undo, restyle, digits, regenerate", { width: 1280, height: 860 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.waitForSelector('.ui-big [data-edit="text"]');
  const kicker = page.locator('.ui-big [data-field="kicker"]').first();
  await kicker.click(); await page.keyboard.press("Control+A"); await page.keyboard.type("جديد"); await page.keyboard.press("Enter");
  await page.waitForTimeout(500);
  eq((await spec(page)).slides[0].kicker, "جديد", "kicker");
  await page.click(".ui-top-actions .ui-btn--icon >> nth=0");
  await page.waitForTimeout(300);
  eq((await spec(page)).slides[0].kicker, "للمبتدئين", "after undo");
  await page.click('.ui-preset[data-preset="poster"]');
  await page.waitForTimeout(700);
  eq((await spec(page)).style.presetId, "poster@1.0", "preset");
  await page.click('[data-cs-tab="text"]');
  await page.click('.ui-radio[data-value="arabic-indic"]');
  await page.waitForTimeout(600);
  eq((await page.locator(".ui-big .cs-counter:not(.ui-cover-animation *)").innerText()).replace(/ /g, " "), "١ من ٨", "counter digits");
  await page.click('[data-cs-tab="slide"]');
  await page.click('[data-cs-action="regenerate"][data-mode="shorter"]');
  await page.waitForSelector(".ui-variant");
  eq(await page.locator(".ui-variant").count(), 3, "variants");
});

if (realEngine) await scenario("Style tab: three font pairings on the cover line; a pick overrides all four type families, reset restores the preset's own", { width: 1280, height: 860 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.click(".ui-style-options > summary");   // the pairings live in the closed «colors, fonts and options» section: open it as a creator would
  await page.waitForSelector(".ui-fontpair");
  const n = await page.locator(".ui-fontpair").count();
  if (n < 2 || n > 3) throw new Error("expected two or three pairings, found " + n);
  eq(await page.locator('.ui-fontpair[aria-pressed="true"]').count(), 1, "one pairing is current");
  await page.click(".ui-fontpair >> nth=1");
  await page.waitForTimeout(700);
  const ov = (await spec(page)).style.overrides || {};
  eq(["type.display.family", "type.heading.family", "type.body.family", "type.latin.family"].every((k) => typeof ov[k] === "string"), true, "all four families are set");
  eq(ov["type.display.family"], ov["type.heading.family"], "heading follows display");
  eq(await page.locator('.ui-fontpair[aria-pressed="true"]').getAttribute("data-display"), ov["type.display.family"], "the picked pairing is marked");
  await page.click(".ui-fontpair >> nth=0");
  await page.waitForTimeout(700);
  eq(Object.keys((await spec(page)).style.overrides || {}).filter((k) => k.indexOf("type.") === 0).length, 0, "the preset's own pairing clears the overrides");
});

await scenario("save publishes a document that boots again; patch fallback copies an envelope", { width: 1280, height: 860 }, async (page, context) => {
  await ready(page, "/studio.html?mock=");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.waitForSelector('.ui-big [data-edit="text"]');
  const kicker = page.locator('.ui-big [data-field="kicker"]').first();
  await kicker.click(); await page.keyboard.press("Control+A"); await page.keyboard.type("محفوظ"); await page.keyboard.press("Enter");
  await page.waitForTimeout(400);
  await page.click('[data-cs-action="save"]');
  await page.waitForTimeout(800);
  const html = await page.evaluate(() => window.__lastPublished);
  if (!html || !html.startsWith("<!doctype html><html><head><meta charset=utf8>")) throw new Error("published document does not use the Artifact skeleton");
  const second = await context.newPage();
  await second.setContent(html);
  await second.waitForFunction(() => window.__csReady === true, null, { timeout: 15000 });
  eq(await second.evaluate(() => [CS.ui.current.getSpec().rev, CS.ui.current.getSpec().slides[0].kicker]), [2, "محفوظ"], "republished page");
  await second.close();
  await ready(page, "/studio.html?mock=noPublish");
  const text = await page.evaluate(() => CS.ui.current.copyPatch());
  const envelope = JSON.parse(text);
  eq([envelope.carouselStudioPatch, envelope.baseRev], [1, 1], "envelope header");
});

await scenario("a closed phone tab recovers drafts and keeps a file-mode save local", { width: 390, height: 844 }, async (page, context) => {
  const url = "/studio.html?mock=noClaude";
  await ready(page, url);
  eq(await page.evaluate(() => innerWidth), 390, "device viewport");
  for (const id of ["script", "design", "motion", "copy", "export"]) {
    eq(await page.locator('.ui-nav-btn[data-screen="' + id + '"]').isVisible(), true, id + " in phone rail");
  }
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.click('.ui-quick-look[data-quick-look="poster"]');
  await page.evaluate(() => CS.ui.current._ctx.setMotion({ recipe: "stamp", seconds: 5 }));
  await page.click('.ui-nav-btn[data-screen="copy"]');
  await page.fill('textarea[data-field="firstLine"]', "آخر تعديل على الموبايل");
  await page.close();
  const again = await context.newPage();
  await again.goto(base + url);
  await again.waitForFunction(() => window.__csReady === true);
  const restored = await spec(again);
  eq([restored.style.presetId, restored.cover.motion.recipe, restored.captionPack.firstLine],
    ["poster@1.0", "stamp", "آخر تعديل على الموبايل"], "draft persisted after close");
  await context.grantPermissions(["clipboard-read", "clipboard-write"], { origin: base });
  await again.click('[data-cs-action="save"]');
  await again.waitForFunction(() => CS.ui.current._ctx.deviceSavedAt() && !CS.ui.current._ctx.busy.save);
  const patch = await again.evaluate(async () => JSON.parse(await navigator.clipboard.readText()));
  eq([patch.carouselStudioPatch, patch.baseRev], [1, restored.rev], "clipboard is a patch against the file");
  await again.reload();
  await again.waitForFunction(() => window.__csReady === true);
  eq(await again.locator(".ui-doc-state").textContent().then((s) => s.includes("✓")), true, "device save time survives reload");
});

// The public demo post was approved and frozen in the released v1.2.0 Studio.
// Serve its spec in the boot document so the first render sees the saved approvals.
if (realEngine) for (const from of ["cs-1.2.0", "cs-2.0.0", "cs-2.1.0", "current"]) await scenario(
  "saved post: design approval " + (from === "cs-1.2.0" ? "1.2 exports after one approval" : from + " exports without approving again"),
  { width: 390, height: 844 }, async (page) => {
    const current = from !== "cs-1.2.0";
    let saved = JSON.parse(fs.readFileSync(path.join(here, "approved-1.2.json"), "utf8"));
    const html = fs.readFileSync(path.join(out, "studio.html"), "utf8");
    await page.route("**/approved.html*", (route) => route.fulfill({
      contentType: "text/html; charset=utf-8",
      body: html.replace(/(<script[^>]*\bid="cs-spec"[^>]*>)[\s\S]*?(<\/script>)/, (_, start, end) =>
        start + JSON.stringify(saved).replace(/</g, "\\u003c") + end)
    }));
    await page.goto(base + "/approved.html?mock=");
    await page.waitForFunction(() => window.__csReady === true);
    if (current) {
      // Prepare a genuinely current saved approval, then reopen it from disk.
      await page.evaluate(() => CS.ui.current._ctx.approve("design", { save: false }));
      saved = await spec(page);
      eq(saved.frozen.engine, await page.evaluate(() => CS.version), "current fixture");
      if (from !== "current") {   // 2.0 and 2.1 froze the same lines and sizes, and signed them with their own name: the same code as here (approval.test.mjs)
        saved.frozen.engine = from;
        saved.approvals.design = await page.evaluate((s) => CS.core.approval.stamp(s, "design", s.approvals.design.at, "studio", CS.ui.current._ctx.brand), saved);
      }
      await page.evaluate(() => { sessionStorage.clear(); localStorage.clear(); });
      await page.reload();
      await page.waitForFunction(() => window.__csReady === true);
    }
    eq((await spec(page)).frozen.engine, saved.frozen.engine, "opened saved layout");
    await page.locator('.ui-nav-btn[data-screen="design"]').click();
    const button = page.locator('[data-cs-action="approve-design"]');
    const badge = page.locator('.ui-nav-btn[data-screen="design"] .ui-nav-badge');
    eq(await button.count(), current ? 0 : 1, "design approval button");
    eq(await badge.isVisible(), current, "design approval badge");
    if (!current) {
      const why = page.locator("[data-cs-design-reason]");
      eq(await why.innerText(), await page.evaluate(() => CS.ui.t("design.approve.older")), "older approval explained");
      await page.waitForSelector(".ui-big .cs-slide");
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({ path: path.join(process.env.CS_SHOT_DIR || os.tmpdir(), "phone-design-1.2-approval.png") });
      await button.click();
      await page.waitForFunction(() => CS.ui.current.getSpec().frozen.engine === CS.version && !CS.ui.current._ctx.busy.save);
    }
    await page.locator('.ui-nav-btn[data-screen="export"]').click();
    await page.locator('[data-cs-action="export-kit"]').click();
    await page.waitForSelector("[data-cs-export-result]", { timeout: 120000 });
    eq((await spec(page)).checkpoint, "exported", "kit delivered");
    eq(await page.evaluate(() => window.__mockLog.filter((x) => x.cap === "downloads.save").length), 1, "one kit saved");
  });

await scenario("saved post: kit video follows motion until the creator chooses", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.setMotion({ recipe: "none" }));
  await page.locator('.ui-nav-btn[data-screen="export"]').click();
  const video = page.locator("[data-cs-export-options] input").first();
  eq(await video.isChecked(), false, "still cover defaults to no video");
  await page.locator('.ui-nav-btn[data-screen="motion"]').click();
  await page.evaluate(() => CS.ui.current._ctx.setMotion({ recipe: "stamp" }));
  await page.locator('.ui-nav-btn[data-screen="export"]').click();
  await page.waitForFunction(() => {
    const ctx = CS.ui.current._ctx;
    return ctx.exp.capsChecked && !ctx.qa.running && !ctx.qa.stale;
  }, null, { timeout: 120000 });
  eq(await video.isChecked(), true, "moving cover defaults to video");
  await page.locator("[data-cs-export-options] .ui-switch").first().click();
  eq(await video.isChecked(), false, "creator turned video off");
  await page.evaluate(() => {
    CS.ui.current._ctx.setMotion({ recipe: "none" });
    CS.ui.current._ctx.setMotion({ recipe: "stamp" });
  });
  eq(await page.evaluate(() => CS.ui.current._ctx.exp.options.video), false, "explicit choice survives motion changes");
});

await scenario("saved post: motion clock uses the screen's seconds unit", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.locator('.ui-nav-btn[data-screen="motion"]').click();
  const clock = page.locator(".ui-transport .ui-time");
  await clock.waitFor();
  eq(/ث/.test(await clock.innerText()), true, "Arabic seconds");
});

await scenario("checks, override and kit export", { width: 1280, height: 860 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.setField("s01", "headline", "سبع كلمات قصيرة في عنوان الغلاف هنا", undefined, {}));
  await page.click('.ui-nav-btn[data-screen="export"]');
  const pack = page.locator('[data-cs-action="export-kit"]');
  eq(await pack.isDisabled(), true, "unapproved pack is disabled");
  await page.click(".ui-qachip");
  const finding = page.locator('.ui-finding[data-rule="C1.hero-words"]').first();
  await finding.waitFor();
  eq((await finding.innerText()).includes("C1.hero-words"), false, "rule is hidden initially");
  await finding.locator("summary").click();
  eq((await finding.innerText()).includes("C1.hero-words"), true, "details disclose rule");
  await page.click('.ui-nav-btn[data-screen="export"]');
  await page.click('[data-cs-action="review-overrides"]');
  await page.fill(".ui-dialog input", "مقصود");
  await page.click(".ui-dialog-actions .ui-btn--primary");
  await page.waitForFunction(() => !CS.ui.current._ctx.qa.running && CS.ui.current._ctx.blockers().length === 0);
  await page.click('.ui-nav-btn[data-screen="script"]');
  await page.click('[data-cs-action="approve-script"]');
  await page.waitForFunction(() => CS.ui.current._ctx.screen === "design" && !CS.ui.current._ctx.busy.save);
  await page.click('[data-cs-action="approve-design"]');
  await page.waitForFunction(() => CS.ui.current.getSpec().approvals.design && !CS.ui.current._ctx.busy.save);
  await page.click('.ui-nav-btn[data-screen="export"]');
  await pack.click();
  await page.waitForSelector("[data-cs-export-result]", { timeout: realEngine ? 600000 : 20000 });   // the real exporter encodes two MP4 covers
  const saved = await page.evaluate(() => window.__mockLog.filter((x) => x.cap === "downloads.save").map((x) => x.filename));
  eq(saved, ["post-20261022-0001-kit.zip"], "saved files");
  eq(await page.evaluate(() => CS.ui.current.getSpec().checkpoint), "exported", "checkpoint");
  const made = await page.evaluate(() => { const c = document.querySelector("[data-cs-made]"); return c ? { items: [...c.querySelectorAll("[data-made]")].map((n) => n.dataset.made), text: c.textContent.length } : null; });
  eq(made && made.items, ["slides", "video", "caption", "alt"], "the Export screen says what the kit holds, item by item");
  // What is drawn, not the data string: a size such as 1080×1440 reads left to right in the Arabic paragraph (the first number is to the left of the second).
  const drawn = await page.evaluate(() => [...document.querySelectorAll('[data-made="slides"] bdi')].filter((b) => /\d+×\d+/.test(b.textContent)).map((b) => {
    const t = b.firstChild, m = /(\d+)×(\d+)/.exec(b.textContent), at = (i) => { const r = document.createRange(); r.setStart(t, i); r.setEnd(t, i + 1); return r.getBoundingClientRect().left; };
    return { dir: getComputedStyle(b).direction, w: at(0) < at(m[0].length - 1), text: m[0] };
  }));
  if ((realEngine && !drawn.length) || drawn.some((d) => d.dir !== "ltr" || !d.w)) throw new Error("slide sizes are drawn reversed or missing: " + JSON.stringify(drawn));       // the stub engine measures no sizes, so only the real one has them to draw
});

await scenario("an AI image blocks the kit until the person confirms it has no letters; a replaced image must be confirmed again", { width: 1280, height: 860 }, async (page) => {
  await ready(page, "/studio.html?mock=noAssets");   // small images are embedded as data URIs
  const PNG = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==", "base64");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.click('[data-cs-tab="visual"]');
  await page.selectOption(".ui-panel select", "plate");
  await page.locator(".ui-panel .ui-switch").first().click();   // «this image is AI-generated» before the upload: the file arrives flagged
  await page.setInputFiles(".ui-file", { name: "plate.png", mimeType: "image/png", buffer: PNG });
  await page.waitForSelector("[data-cs-text-check]");
  let s = await spec(page);
  eq([s.assets.length, s.assets[0].aiGenerated, s.slides[0].media.ai], [1, true, true], "the upload arrives flagged as AI");
  eq(s.ext && s.ext.assetChecks, undefined, "not confirmed yet");
  if (realEngine) {
    const blocked = await page.evaluate(async () => (await CS.ui.current._ctx.runQa()).results.some((r) => r.rule === "A1.text-check"));
    eq(blocked, true, "A1.text-check blocks");
  }
  await page.locator("[data-cs-text-check] .ui-switch").click();
  await page.waitForTimeout(300);
  s = await spec(page);
  const id = s.assets[0].id;
  eq(s.ext.assetChecks[id].textChecked, true, "the confirmation is recorded for that asset");
  if (realEngine) {
    const still = await page.evaluate(async () => (await CS.ui.current._ctx.runQa()).results.some((r) => r.rule === "A1.text-check"));
    eq(still, false, "A1.text-check is answered by the person's own confirmation");
  }
  await page.setInputFiles(".ui-file", { name: "plate2.png", mimeType: "image/png", buffer: PNG });   // replace the image
  await page.waitForTimeout(500);
  s = await spec(page);
  eq([s.assets.length >= 2, s.ext && s.ext.assetChecks && s.ext.assetChecks[id]], [true, undefined], "the old record is gone with the old image");
  eq(await page.locator("[data-cs-text-check] .ui-switch-in").isChecked(), false, "the new image has to be confirmed again");
});

await scenario("viewer without publish, sample or downloads degrades cleanly", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=viewer,noPublish,noDownloads,noSample");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.click('[data-cs-tab="slide"]');
  await page.waitForTimeout(400);
  eq(await page.locator('[data-cs-action="regenerate"]').count(), 0, "regenerate chips");
  eq(await page.locator(".ui-copyline").count(), 1, "chat line");
});

await scenario("English interface mirrors the layout", { width: 1280, height: 860 }, async (page) => {
  await ready(page, "/studio-en.html?mock=");
  eq(await page.evaluate(() => [document.documentElement.dir, document.documentElement.lang]), ["ltr", "en"], "root direction");
});

await scenario("Brand Home: book, font pick, approve", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/brand-home.html?mock=");
  await page.waitForSelector(".bb-sec");
  await page.click(".bb-fontbtn >> nth=1");
  await page.click('[data-cs-action="approve-brand"]');
  await page.click(".ui-dialog-actions .ui-btn--primary");
  await page.waitForTimeout(600);
  eq(await page.evaluate(() => CS.ui.currentHome.getBrand().version), 2, "brand version");
  for (const tab of ["plan", "ideas", "posts"]) { await page.click(`[data-cs-tab="${tab}"]`); await page.waitForTimeout(150); }
  // the creative team's memory: empty first, then two posts that share a hook family and a move (the team rests both)
  await page.click('[data-cs-tab="team"]');
  eq(await page.evaluate(() => document.querySelectorAll("[data-cs-memory]").length), 0, "no memory yet");
  await page.evaluate(() => {
    const brand = CS.ui.currentHome.getBrand();
    CS.ui.currentHome.setBrand(Object.assign({}, brand, { creativeMemory: [
      { postId: "post-0001a", date: "2026-10-20", idea: "الغلط مش في البرومبت", hook: "بطّل تكتب برومبتات", family: "P4", move: "enemy", pitch: "bold", preset: "swiss", motion: "stamp", intent: "reach", cta: "save", panel: { stops: 2, depth: 10, slides: 10 }, verdict: "ship", series: "البرومبت", loved: "الرقم الكبير" },
      { postId: "post-0002b", date: "2026-10-21", idea: "5 أدوات ببلاش", family: "P4", move: "enemy", preset: "creator", motion: "counter", intent: "save", cta: "question", verdict: "ship", rejected: "الفيديو الطويل" }
    ] }));
    CS.ui.currentHome.setTab("team");
  });
  eq(await page.evaluate(() => document.querySelectorAll("[data-cs-memory]").length), 2, "two memory cards");
  eq(await page.evaluate(() => document.querySelector("[data-cs-memory]").getAttribute("data-cs-memory")), "post-0002b", "newest first");
  eq(await page.evaluate(() => /العدو/.test(document.querySelector("[data-cs-team-rest]").textContent)), true, "the shared move is to rest");
  eq(await page.evaluate(() => /P4/.test(document.querySelector("[data-cs-team-rest]").textContent)), false, "no internal family code is shown");
  eq(await page.evaluate(() => document.querySelector("[data-cs-panel]").textContent.includes("2")), true, "the panel's result is shown");
  eq(await page.evaluate(() => document.querySelectorAll("[data-cs-team-cta]").length), 1, "the call-to-action kinds to avoid are named");
});

await scenario("the team log: a card under the script summary and under the design stage, six lines at most, text escaped", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  eq(await page.locator("[data-cs-team-log]").count(), 0, "a post with no log shows no card");
  await page.evaluate(() => {
    const keys = ["director", "pitch", "duel", "swipe", "editor", "design"];
    const log = keys.map((k) => ({ k, t: k === "pitch" ? "جريء <b>كسب</b>: اتنين من تلاتة وقفوا" : "قرار " + k + " وسببه" })).concat([{ k: "extra", t: "سطر زيادة" }]);
    CS.ui.current._ctx.commit((s) => ({ ...s, ext: { ...(s.ext || {}), teamLog: log } }), { layout: false, history: false, quiet: true, path: "/ext/teamLog", slides: [] });
  });
  await page.waitForSelector('section[data-cs-screen="script"] [data-cs-team-log]');
  eq(await page.locator('section[data-cs-screen="script"] .ui-team-list li').count(), 6, "six lines, the unknown key is dropped");
  eq(await page.locator('.ui-team-list b').count(), 0, "markup in a log line is text, not markup");
  eq(await page.evaluate(() => /جريء/.test(document.querySelector('[data-cs-team-log] li:nth-child(2)').textContent)), true, "the pitch line is shown");
  await page.evaluate(() => CS.ui.current._ctx.go("design"));
  await page.waitForSelector('section[data-cs-screen="design"]:not([hidden]) .ui-design > [data-cs-team-log]', { state: "attached" });
  eq(await page.locator('section[data-cs-screen="design"] .ui-design > [data-cs-team-log] .ui-team-list li').count(), 6, "the design screen carries the same log");
  await page.evaluate(() => { const c = CS.ui.current._ctx; c.setTab("slide"); });
  await page.click('[data-cs-sheet="toggle"]');
  await page.click(".ui-team--sheet summary");
  await page.waitForSelector(".ui-team--sheet .ui-team-list li");
  eq(await page.locator('.ui-team--sheet .ui-team-list li').count(), 6, "on a phone the log sits in the Slide tool");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (overflow > 1) throw new Error("horizontal page scroll of " + overflow + "px");
});

/* ---- Studio 2b-1: the phone editor, the one-row top bar, three covers -------------------------------------------------------------------------- */
const box = (page, sel) => page.locator(sel).first().boundingBox();
const inView = (b, vw, vh) => b && b.x >= -1 && b.y >= -1 && b.x + b.width <= vw + 1 && b.y + b.height <= vh + 1;

for (const [width, height, least] of [[390, 844, 250], [390, 664, 200], [360, 640, 200]]) await scenario(`first open on a ${width} by ${height} phone: the steps sit above the cover and the cover stays large`, { width, height }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.waitForSelector(".ui-big");
  await page.waitForTimeout(400);
  const [hint, slide, sheet, nav] = [await box(page, ".ui-firstrun"), await box(page, ".ui-big"), await box(page, ".ui-panel"), await box(page, ".ui-nav")];
  if (hint.y + hint.height > slide.y || slide.height < least || slide.y + slide.height > sheet.y + 1 || sheet.y + sheet.height > nav.y + 2) throw new Error("the first screen does not fit: " + JSON.stringify([hint, slide, sheet, nav]));
  await page.click('[data-cs-action="dismiss-hint"]');
  await page.waitForTimeout(400);
  eq(await page.locator(".ui-firstrun").count(), 0, "the steps are closed");
  eq(await page.locator(".ui-quick").isVisible(), true, "the looks are back");
});

await scenario("phone Design: a look is chosen while the whole slide stays in view; the sheet pulls up, keeps the slide, works with the keyboard and reduced motion", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.click('.ui-nav-btn[data-screen="design"]');
  await page.waitForSelector(".ui-quick-look");
  await page.waitForTimeout(400);
  let slide = await box(page, ".ui-big"), sheet = await box(page, ".ui-panel");
  if (!inView(slide, 390, 844) || slide.height < 250) throw new Error("the slide is not in view: " + JSON.stringify(slide));
  if (slide.y + slide.height > sheet.y + 1) throw new Error("the collapsed sheet covers the slide");
  const head = await page.locator('.ui-big [data-field="headline"]').first().boundingBox();
  if (head && head.y + head.height > sheet.y) throw new Error("the sheet covers the headline");
  eq(await page.locator(".ui-panel-body").first().isVisible(), false, "collapsed: the full tool is not on screen (nor in the tab order)");
  eq(await page.locator('.ui-panel [role="tab"]').count(), 4, "four tool tabs");
  await page.locator(".ui-quick").evaluate((el) => { el.scrollLeft = -120; });
  const before = await page.locator(".ui-quick").evaluate((el) => el.scrollLeft);
  const cut = await page.locator(".ui-quick-name").evaluateAll((n) => n.filter((x) => x.scrollHeight > x.clientHeight + 1 || x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent));
  eq(cut, [], "every name in the quick row is readable in full");
  await page.evaluate(() => { const c = CS.ui.current._ctx, r = c.renderVariant; window.__variantRenders = 0; c.renderVariant = function () { window.__variantRenders++; return r.apply(this, arguments); }; });
  await page.evaluate(() => { const c = CS.ui.current._ctx; c.setField(c.slides()[1].id, c.slides()[1].title !== undefined ? "title" : "body", "تعديل داخلي"); });
  await page.waitForTimeout(700);
  eq(await page.evaluate(() => window.__variantRenders), 0, "an edit to an inner slide re-renders no look thumbnail");
  await page.click('.ui-quick-look[data-quick-look="poster"]');
  await page.waitForTimeout(600);
  eq((await spec(page)).style.presetId, "poster@1.0", "the look applied");
  slide = await box(page, ".ui-big");
  if (!inView(slide, 390, 844)) throw new Error("the slide left the screen after choosing a look");
  eq(await page.locator(".ui-quick").evaluate((el) => el.scrollLeft), before, "the quick row keeps its scroll position after a choice");
  eq(await page.locator('.ui-quick-look[data-quick-look="poster"]').getAttribute("aria-pressed"), "true", "the chosen look is marked");
  await page.click('[data-cs-sheet="toggle"]');
  eq(await page.locator('[data-cs-sheet="toggle"]').getAttribute("aria-expanded"), "true", "expanded");
  eq(await page.locator(".ui-panel-body").first().isVisible(), true, "the full tool is shown");
  slide = await box(page, ".ui-big");
  sheet = await box(page, ".ui-panel");
  if (!inView(slide, 390, 844) || slide.height < 150 || slide.y + slide.height > sheet.y + 1) throw new Error("the slide is not in view while the tool is pulled up: " + JSON.stringify([slide, sheet]));
  await page.click('.ui-look[data-preset="swiss"]');
  await page.waitForTimeout(500);
  eq((await spec(page)).style.presetId, "swiss@1.0", "a look chosen in the full tool");
  await page.keyboard.press("Escape");
  eq(await page.locator('[data-cs-sheet="toggle"]').getAttribute("aria-expanded"), "false", "Escape puts the tool away");
  eq(await page.evaluate(() => document.activeElement && document.activeElement.dataset.csSheet), "toggle", "focus returns to the handle");
  /* the on-screen keyboard: the visual viewport shrinks, the editor lifts above it and the slide stays on screen */
  await page.evaluate(() => { const vv = window.visualViewport; Object.defineProperty(vv, "height", { configurable: true, get: () => 520 }); Object.defineProperty(vv, "scale", { configurable: true, get: () => 2 }); vv.dispatchEvent(new Event("resize")); });
  await page.waitForTimeout(200);
  eq(await page.evaluate(() => document.querySelector(".ui-app").classList.contains("is-keyboard")), false, "a pinch-zoom is not a keyboard");
  await page.evaluate(() => { const vv = window.visualViewport; Object.defineProperty(vv, "scale", { configurable: true, get: () => 1 }); vv.dispatchEvent(new Event("resize")); });
  await page.waitForTimeout(200);
  eq(await page.evaluate(() => document.querySelector(".ui-app").classList.contains("is-keyboard")), false, "a smaller viewport with nothing to type in is not a keyboard");
  await page.locator('.ui-big [data-edit="text"]').first().focus();
  await page.evaluate(() => window.visualViewport.dispatchEvent(new Event("resize")));
  await page.waitForTimeout(300);
  eq(await page.evaluate(() => document.querySelector(".ui-app").classList.contains("is-keyboard")), true, "keyboard detected while a text is being edited");
  slide = await box(page, ".ui-big"); sheet = await box(page, ".ui-panel");
  if (sheet.y + sheet.height > 521 || !slide || slide.height < 120 || slide.y + slide.height > sheet.y + 1) throw new Error("slide or sheet hidden by the keyboard: " + JSON.stringify([slide, sheet]));
  await page.evaluate(() => { const vv = window.visualViewport; Object.defineProperty(vv, "height", { configurable: true, get: () => 844 }); vv.dispatchEvent(new Event("resize")); });
  /* reduced motion: the state changes at once */
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.click('[data-cs-sheet="toggle"]');
  eq(await page.locator(".ui-panel").getAttribute("data-sheet"), "expanded", "reduced motion still opens the tool");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  if (overflow > 1) throw new Error("horizontal page scroll of " + overflow + "px");
});

/* the cover-motion gallery (real engine: the tiles run the real recipes on the creator's own cover) */
for (const [label, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", { width: 1440, height: 900 }]]) {
  if (realEngine) await scenario(`${label}: the Motion gallery plays the creator's own cover in every usable motion, one tap picks and undo restores, the rest say why`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    await page.evaluate(() => CS.ui.current._ctx.go("motion"));
    await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
    const first = await page.evaluate(() => {
      const spec = CS.ui.current.getSpec(), headline = spec.slides[0].headline.replace(/==/g, "");
      const tiles = [...document.querySelectorAll(".ui-mtile-wrap:not(.is-off)")], off = [...document.querySelectorAll(".ui-mtile-wrap.is-off")];
      return { usable: tiles.map((w) => w.querySelector("[data-recipe]").dataset.recipe), off: off.map((w) => [w.querySelector("[data-recipe]").dataset.recipe, w.querySelector(".ui-mtile-reason").textContent.trim(), w.querySelector("button").getAttribute("aria-disabled") === "true" && !w.querySelector("button").disabled]),
        own: tiles.every((w) => w.querySelector(".cs-slide")?.textContent.replace(/\s+/g, "").includes(headline.replace(/\s+/g, "").slice(0, 8))), fits: tiles.every((w) => w.querySelector(".ui-mtile-fit")?.textContent.trim().length > 8),
        suggested: tiles.filter((w) => w.querySelector("[data-state=suggested]")).length, suggestedFirst: tiles[0].querySelector("[data-state]").dataset.state, whyText: (document.querySelector("[data-cs-suggest]")?.textContent.length || 0) > 20 && !document.querySelector("[data-cs-suggest]").hidden, chosen: tiles.filter((w) => w.querySelector("[aria-pressed=true]")).length };
    });
    if (!first.own) throw new Error("a tile does not show the creator's own cover");
    if (!first.fits) throw new Error("a tile lacks its one line saying when it fits");
    eq([first.suggested, first.suggestedFirst, first.whyText, first.chosen], [1, "suggested", true, 1], "the suggestion is first, marked, with its reason; one tile is chosen");
    if (!first.usable.includes("highlight-sweep") || first.usable[first.usable.length - 1] !== "none") throw new Error("usable tiles: " + first.usable);
    // what this look or cover cannot use comes last, quiet, with its reason, and cannot be picked (a person motion on a look without a person)
    if (!first.off.length || !first.off.every((x) => x[1].length > 5 && x[2] === true)) throw new Error("unavailable tiles: " + JSON.stringify(first.off));
    if (!first.off.some((x) => x[0] === "arrive")) throw new Error("arrive should be unavailable on a look without a person: " + JSON.stringify(first.off));
    // every tile is a real loop of its own recipe: after a moment the visible ones have moved off their resting frame
    await page.waitForTimeout(1500);
    const moving = await page.evaluate(async () => {
      const wraps = [...document.querySelectorAll(".ui-mtile-wrap:not(.is-off)")].filter((w) => { const r = w.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; });
      const read = () => wraps.map((w) => [...w.querySelectorAll(".w")].slice(0, 8).map((n) => getComputedStyle(n).opacity + n.style.transform).join("|"));
      const a = read(); await new Promise((r) => setTimeout(r, 700)); const b = read();
      return { visible: wraps.length, changed: a.filter((x, i) => x !== b[i]).length };
    });
    if (moving.changed < 1) throw new Error("no visible tile is playing: " + JSON.stringify(moving));
    // a pick changes the large player and the choice, and undo brings the old one back
    const before = (await spec(page)).cover.motion.recipe;
    const target = first.usable.find((id) => id !== before && id !== "none");
    await page.locator(`[data-recipe="${target}"]`).first().scrollIntoViewIfNeeded();
    await page.locator(`[data-recipe="${target}"]`).first().click();
    await page.waitForFunction((id) => CS.ui.current.getSpec().cover.motion.recipe === id, target);
    eq(await page.locator(`[data-recipe="${target}"][aria-pressed="true"]`).count(), 1, "the picked tile is marked");
    await page.waitForSelector(".ui-motion-controls .ui-transport");
    eq(await page.evaluate(() => CS.ui.current.getSpec().cover.motion.recipe + "|" + CS.ui.current.getSpec().cover.motion.source), target + "|internal", "the choice went through the commit path");
    await page.locator(".ui-toast-act").click();
    await page.waitForFunction((id) => CS.ui.current.getSpec().cover.motion.recipe === id, before);
    eq(await page.locator(`[data-recipe="${before}"][aria-pressed="true"]`).count(), 1, "undo brings back the old choice and its mark");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (overflow > 1) throw new Error("horizontal page scroll of " + overflow + "px");
  });
}
if (realEngine) await scenario("Motion: the designer's proposal is the marked tile with its own reason, and it stays marked after the creator picks another", { width: 1440, height: 900 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.setMotion({ proposal: { recipe: "reorder", why: "الكلام ده خطوات: بيترتب قدامك" } }));
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  const marked = () => page.evaluate(() => ({ tile: document.querySelector("[data-state=suggested]")?.dataset.recipe, banner: document.querySelector("[data-cs-suggest]")?.textContent, first: document.querySelector(".ui-mtile-wrap [data-recipe]").dataset.recipe }));
  let m = await marked();
  eq([m.tile, m.first], ["reorder", "reorder"], "the proposed recipe is marked and first");
  if (!m.banner.includes("بيترتب قدامك")) throw new Error("the designer's reason is not shown: " + m.banner);
  await page.locator('[data-recipe="calm"]').click();
  await page.waitForFunction(() => CS.ui.current.getSpec().cover.motion.recipe === "calm");
  m = await marked();
  eq([m.tile, await page.evaluate(() => CS.ui.current.getSpec().cover.motion.proposal.recipe)], ["reorder", "reorder"], "a pick moves the choice, not the proposal");
});
if (realEngine) await scenario("phone Motion: the player stays in view while the gallery is a sheet (a row, pulled up into a grid, put away with Escape)", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  await page.waitForFunction(() => document.querySelector(".ui-motion-frame")?.getBoundingClientRect().width > 150 && document.querySelector(".ui-motion-right").getBoundingClientRect().height > 100);
  const geometry = () => page.evaluate(() => { const f = document.querySelector(".ui-motion-frame").getBoundingClientRect(), p = document.querySelector(".ui-motion-right").getBoundingClientRect(), t = document.querySelector(".ui-mtile").getBoundingClientRect(); return { frameTop: f.top, frameBottom: f.bottom, frameW: f.width, sheetTop: p.top, sheetBottom: p.bottom, h: innerHeight, tileH: t.height, loops: document.querySelectorAll(".ui-mtile-wrap:not(.is-off) .cs-slide").length }; });
  const a = await geometry();
  if (!(a.frameTop >= 0 && a.frameBottom <= a.sheetTop + 1 && a.frameW > 180)) throw new Error("the player is not fully above the sheet: " + JSON.stringify(a));
  eq(await page.locator(".ui-motion-right").getAttribute("data-sheet"), "collapsed");
  await page.locator('[data-cs-sheet="toggle"]').click();
  eq(await page.locator(".ui-motion-right").getAttribute("data-sheet"), "expanded");
  await page.waitForTimeout(500);
  const b = await geometry();
  if (!(b.frameBottom <= b.sheetTop + 1 && b.frameTop >= 0)) throw new Error("the player lost its place when the sheet opened: " + JSON.stringify(b));
  const columns = await page.evaluate(() => getComputedStyle(document.querySelector(".ui-motion-right .ui-mtiles")).gridTemplateColumns.split(" ").length);
  eq(columns, 2, "the pulled-up sheet is a grid of two columns");
  await page.keyboard.press("Escape");
  eq(await page.locator(".ui-motion-right").getAttribute("data-sheet"), "collapsed", "Escape puts the sheet away");
  const small = await page.evaluate(() => [...document.querySelectorAll(".ui-mtile, .ui-sheet-toggle, .ui-motion-controls .ui-btn")].map((n) => [n.className.slice(0, 30), n.getBoundingClientRect()]).filter(([, r]) => r.width > 0 && (r.width < 44 || r.height < 44)).map(([c, r]) => c + " " + Math.round(r.width) + "x" + Math.round(r.height)));
  if (small.length) throw new Error("a visible target is under 44 px: " + small.join(", "));
});
if (realEngine) await scenario("Motion with reduced motion: every tile shows the poster with a play control, nothing plays by itself", { width: 1440, height: 900 }, async (page, context) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-play", { timeout: 20000 });
  const r = await page.evaluate(async () => {
    const plays = [...document.querySelectorAll(".ui-mtile-play")], tiles = [...document.querySelectorAll(".ui-mtile-wrap:not(.is-off)")].filter((w) => w.querySelector("[data-recipe]").dataset.recipe !== "none");
    const read = () => tiles.map((w) => [...w.querySelectorAll(".w")].slice(0, 8).map((n) => getComputedStyle(n).opacity + n.style.transform).join("|"));
    const a = read(); await new Promise((res) => setTimeout(res, 1200)); const b = read();
    return { plays: plays.length, tiles: tiles.length, named: plays.every((n) => n.getAttribute("aria-label").length > 3), still: a.every((x, i) => x === b[i]) };
  });
  eq([r.plays, r.named, r.still], [r.tiles, true, true], "a play control on every motion tile, named, and nothing moves on its own");
});
if (realEngine) await scenario("Motion: a tile at rest shows the poster, no id repeats in the page, a tile that cannot be used is on the keyboard's path and says why", { width: 1440, height: 900 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  await page.waitForTimeout(1200);
  const r = await page.evaluate(async () => {
    const ids = [...document.querySelectorAll("[id]")].map((n) => n.id), dup = ids.filter((id, i) => ids.indexOf(id) !== i);
    // a tile that is not playing: every word at full strength and in place (the finished cover), whenever we look
    const rows = []; let resting = 0;
    for (let k = 0; k < 6; k++) {
      document.querySelectorAll(".ui-mtile-wrap:not(.is-off)").forEach((w) => {
        const words = [...w.querySelectorAll(".w")]; if (!words.length) return;
        const moving = words.some((n) => { const st = getComputedStyle(n); return parseFloat(st.opacity) < 0.999 || (st.transform !== "none" && st.transform !== "matrix(1, 0, 0, 1, 0, 0)"); });
        if (!moving) resting++; else rows.push([w.querySelector("[data-recipe]").dataset.recipe, k]);
      });
      await new Promise((res) => setTimeout(res, 330));
    }
    return { dup, resting, moving: rows.length };
  });
  eq(r.dup, [], "ids repeated in the page");
  const synthetic = await page.evaluate(() => {      // a slide that carries ids and references to them (a clip path, a gradient, a label): two copies beside the original share none
    const host = document.createElement("div");
    host.innerHTML = '<svg width="4" height="4"><defs><clipPath id="cp"><rect width="4" height="4"/></clipPath><linearGradient id="lg"/></defs><rect clip-path="url(#cp)" fill="url(#lg)" width="4" height="4"/><use href="#cp"/></svg><label for="in1">x</label><input id="in1" aria-describedby="in1"><style>#cp{opacity:1}</style>';
    document.body.appendChild(host);
    const a = CS.ui._.cloneUnique(host), b = CS.ui._.cloneUnique(host); document.body.append(a, b);
    const ids = [...document.querySelectorAll("[id]")].map((n) => n.id), dup = ids.filter((id, i) => ids.indexOf(id) !== i);
    const refs = [...a.querySelectorAll("rect")].map((n) => n.getAttribute("clip-path") + n.getAttribute("fill")).join("|"), inputId = a.querySelector("input").id;
    const own = a.querySelector("input").getAttribute("aria-describedby") === inputId && a.querySelector("label").getAttribute("for") === inputId && a.querySelector("use").getAttribute("href") === "#" + a.querySelector("clipPath").id;
    const out = { dup, refsFollow: /url\(#cp-m\d+\)url\(#lg-m\d+\)/.test(refs), own, original: host.querySelector("clipPath").id, style: /#cp-m\d+/.test(a.querySelector("style").textContent) };
    host.remove(); a.remove(); b.remove(); return out;
  });
  eq([synthetic.dup, synthetic.refsFollow, synthetic.own, synthetic.original, synthetic.style], [[], true, true, "cp", true], "a clone's ids and the references to them are its own");
  const prefixed = await page.evaluate(() => {      // kit.uid gives vS-1 and vS-10: one id is the start of the other, and every reference must still land on its own element
    const host = document.createElement("div");
    host.innerHTML = '<svg width="4" height="4"><defs><clipPath id="vS-1"><rect width="4" height="4"/></clipPath><clipPath id="vS-10"><rect width="2" height="2"/></clipPath></defs><rect id="r1" clip-path="url(#vS-1)" width="4" height="4"/><rect id="r2" clip-path="url(#vS-10)" width="4" height="4"/><use id="u1" href="#vS-1"/><use id="u10" href="#vS-10"/></svg><p id="t1">a</p><p id="t10">b</p><div id="box" aria-labelledby="t1 t10 vS-1 vS-10"></div><style>#vS-1{opacity:1}#vS-10{opacity:.5}</style>';
    document.body.appendChild(host);
    const a = CS.ui._.cloneUnique(host); document.body.append(a);
    const out = {
      r1: a.querySelector("[id^=r1]").getAttribute("clip-path") === "url(#" + a.querySelectorAll("clipPath")[0].id + ")",
      r2: a.querySelector("[id^=r2]").getAttribute("clip-path") === "url(#" + a.querySelectorAll("clipPath")[1].id + ")",
      u1: a.querySelector("[id^=u1-]").getAttribute("href") === "#" + a.querySelectorAll("clipPath")[0].id,
      u10: a.querySelector("[id^=u10-]").getAttribute("href") === "#" + a.querySelectorAll("clipPath")[1].id,
      label: a.querySelector("[aria-labelledby]").getAttribute("aria-labelledby").split(" ").every((v) => !!a.querySelector("[id='" + v + "']")),
      style: [...a.querySelector("style").textContent.matchAll(/#(vS-1\d*-m\d+)\{/g)].map((m) => m[1]),
      ids: [...a.querySelectorAll("clipPath")].map((n) => n.id),
    };
    host.remove(); a.remove(); return out;
  });
  eq([prefixed.r1, prefixed.r2, prefixed.u1, prefixed.u10, prefixed.label, prefixed.style], [true, true, true, true, true, prefixed.ids], "ids that start with one another (vS-1, vS-10) keep their own references");
  if (!r.resting) throw new Error("no tile ever showed the poster");
  const off = await page.evaluate(() => { const b = [...document.querySelectorAll(".ui-mtile-wrap.is-off button")]; b[0].focus(); return { n: b.length, focus: document.activeElement === b[0], tab: b.every((x) => x.tabIndex >= 0 && !x.disabled), named: b.every((x) => x.getAttribute("aria-label").includes(" · ") && x.getAttribute("aria-label").includes(x.parentElement.querySelector(".ui-mtile-reason").textContent.trim())) }; });
  eq([off.focus, off.tab, off.named], [true, true, true], "unavailable tiles are focusable, aria-disabled and read out with their reason");
  await page.evaluate(() => document.querySelector(".ui-mtile-wrap.is-off button").click());
  eq(await page.evaluate(() => CS.ui.current.getSpec().cover.motion.recipe), (await spec(page)).cover.motion.recipe, "pressing an unavailable tile changes nothing");
});
if (realEngine) await scenario("Motion: a proposal for a motion this cover cannot use marks the engine's own suggestion; a proposal that arrives while the screen is open repaints the line", { width: 1440, height: 900 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  const mark = () => page.evaluate(() => ({ tile: document.querySelector("[data-state=suggested]")?.dataset.recipe || null, line: document.querySelector("[data-cs-suggest]")?.hidden ? "" : document.querySelector("[data-cs-suggest]")?.textContent }));
  const engine = await mark();
  if (!engine.tile) throw new Error("without a proposal the engine's suggestion is marked");
  await page.evaluate(() => CS.ui.current._ctx.setMotion({ proposal: { recipe: "reorder", why: "سبب جديد وصل والشاشة مفتوحة، جرّب Claude الأول." } }));
  await page.waitForFunction(() => document.querySelector("[data-cs-suggest]")?.textContent.includes("سبب جديد وصل"));
  eq((await mark()).tile, "reorder", "the proposal that arrived is now marked");
  eq(await page.evaluate(() => { const l = document.querySelector("[data-cs-suggest]"); return [...l.querySelectorAll("bdi[dir=ltr]")].map((n) => n.textContent); }), ["Claude"], "a Latin name inside the reason is its own left-to-right run, so the Arabic line around it keeps its order and its full stop");
  await page.evaluate(() => CS.ui.current._ctx.setMotion({ proposal: { recipe: "arrive", why: "مقترح مش متاح هنا" } }));       // arrive needs a person: this look has none
  await page.waitForFunction(() => !document.querySelector("[data-cs-suggest]")?.textContent.includes("سبب جديد وصل"));
  const after = await mark();
  eq(after.tile, engine.tile, "an unusable proposal leaves the engine's suggestion marked, not nothing");
  if (!after.line || after.line.includes("مقترح مش متاح")) throw new Error("the engine's own reason is shown: " + after.line);
});
if (realEngine) for (const [label, dialect, dark] of [["Arabic light", "ar", false], ["English dark", "en", true]]) await scenario(`phone Motion, sheet closed (${label}): the suggested motion and why, and every tile's fit line, are in words on the default state`, { width: 390, height: 844 }, async (page, context) => {
  await page.emulateMedia({ colorScheme: dark ? "dark" : "light" });
  await ready(page, "/studio.html?mock=");
  if (dialect === "en") { await page.evaluate(() => localStorage.setItem("cs-ui-dialect", "en")); await page.reload(); await page.waitForFunction(() => window.__csReady === true); }
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  await page.waitForTimeout(600);
  eq(await page.locator(".ui-motion-right").getAttribute("data-sheet"), "collapsed", "the sheet starts closed");
  const r = await page.evaluate(() => {
    const vis = (n) => { if (!n) return false; const b = n.getBoundingClientRect(), st = getComputedStyle(n); return st.display !== "none" && st.visibility !== "hidden" && b.width > 0 && b.height > 0; };
    const line = document.querySelector("[data-cs-suggest]"), sheet = document.querySelector(".ui-motion-right").getBoundingClientRect();
    const tiles = [...document.querySelectorAll(".ui-mtiles:not(.ui-mtiles--off) .ui-mtile-wrap")];
    const fits = tiles.map((w) => { const n = w.querySelector(".ui-mtile-fit"), b = n.getBoundingClientRect(); return { show: vis(n), cut: n.scrollHeight > n.clientHeight + 1, inside: b.bottom <= sheet.bottom + 1 }; });
    const star = document.querySelector("[data-state=suggested] .ui-mtile-star");
    return { line: vis(line) && line.textContent.trim().length > 12 && /^(مقترح|Suggested) · /.test(line.textContent.trim()), lineText: line && line.textContent.trim(), fits: fits.every((f) => f.show && !f.cut && f.inside), n: fits.length, star: vis(star) };
  });
  eq([r.line, r.fits, r.star], [true, true, true], "the suggestion line (the word, the motion's name, why), every tile's fit line and the star on the suggested tile (" + JSON.stringify(r) + ")");
  await page.screenshot({ path: path.join(process.env.CS_SHOT_DIR || os.tmpdir(), `phone-motion-closed-${dialect}-${dark ? "dark" : "light"}.png`) });
});
// Every thing a thumb can press on the short-phone Motion screen, as it can be touched: its box cut by every clipping ancestor and the screen, and whether a touch at its centre lands on it (not on something above it).
const targets = (page) => page.evaluate(() => {
  const clipped = (n) => {
    const b = n.getBoundingClientRect(); let l = b.left, t = b.top, r = b.right, bt = b.bottom, edge = false;
    for (let a = n.parentElement; a && a !== document.documentElement; a = a.parentElement) {
      const st = getComputedStyle(a); if (st.overflowX === "visible" && st.overflowY === "visible") continue;
      const q = a.getBoundingClientRect(), before = [l, t, r, bt].join();
      if (st.overflowX !== "visible") { l = Math.max(l, q.left); r = Math.min(r, q.right); } if (st.overflowY !== "visible") { t = Math.max(t, q.top); bt = Math.min(bt, q.bottom); }
      if ([l, t, r, bt].join() !== before && /auto|scroll/.test(st.overflowX + st.overflowY)) edge = true;      // cut by a scrolling box: a tile half scrolled out of view
    }
    l = Math.max(l, 0); t = Math.max(t, 0); r = Math.min(r, window.innerWidth); bt = Math.min(bt, window.innerHeight);
    return { l, t, r, b: bt, w: Math.max(0, r - l), h: Math.max(0, bt - t), edge, ownW: b.width, ownH: b.height };
  };
  const rows = [], add = (name, n, box) => { const c = box || clipped(n); if (c.w <= 0 || c.h <= 0) return; const hit = document.elementFromPoint((c.l + c.r) / 2, (c.t + c.b) / 2), ok = !!hit && (hit === n || n.contains(hit) || (box && hit.closest && !!hit.closest(".ui-sheet-grip, .ui-sheet-bar"))); rows.push({ name, own: Math.round(Math.min(c.ownW === undefined ? c.w : c.ownW, c.ownH === undefined ? c.h : c.ownH) * 10) / 10, scrollEdge: !!c.edge, l: Math.round(c.l * 10) / 10, t: Math.round(c.t * 10) / 10, r: Math.round(c.r * 10) / 10, b: Math.round(c.b * 10) / 10, w: Math.round(c.w * 10) / 10, h: Math.round(c.h * 10) / 10, hit: ok, cover: ok ? "" : (hit ? (hit.className && hit.className.baseVal === undefined ? hit.className : hit.tagName) + "" : "nothing") }); };
  const toggle = document.querySelector('[data-cs-sheet="toggle"]'); add("sheet toggle", toggle);
  const grip = document.querySelector(".ui-motion-right .ui-sheet-grip"), bar = document.querySelector(".ui-motion-right .ui-sheet-bar");
  if (grip && bar) { const g = grip.getBoundingClientRect(), b = bar.getBoundingClientRect(); add("sheet pull (grip and bar)", bar, { l: Math.min(g.left, b.left), t: Math.min(g.top, b.top), r: Math.max(g.right, b.right), b: Math.max(g.bottom, b.bottom), w: Math.max(g.right, b.right) - Math.min(g.left, b.left), h: Math.max(g.bottom, b.bottom) - Math.min(g.top, b.top) }); }
  document.querySelectorAll(".ui-mtiles:not(.ui-mtiles--off) .ui-mtile-wrap:not(.is-off) .ui-mtile").forEach((n, i) => add("tile " + (i + 1), n));
  document.querySelectorAll(".ui-motion-left button, .ui-motion-left input[type=range]").forEach((n, i) => add("player control " + (i + 1) + " (" + (n.getAttribute("aria-label") || n.type || n.tagName).slice(0, 18) + ")", n));
  document.querySelectorAll(".ui-mtile-play").forEach((n, i) => add("tile play " + (i + 1), n));
  return rows;
});
for (const [vw, vh, minPlayer] of [[360, 640, 150], [360, 700, 170]]) if (realEngine) for (const [label, dialect, dark] of [["Arabic light", "ar", false], ["English dark", "en", true]]) await scenario(`short phone Motion ${vw} by ${vh} (${label}): the large player is at least ${minPlayer} px wide, the controls, the loop line, the sheet title and the suggested motion's name are in view and the tile row peeks; pulled up, a whole tile with its fit line and the full reason show`, { width: vw, height: vh }, async (page) => {
  await page.emulateMedia({ colorScheme: dark ? "dark" : "light" });
  await ready(page, "/studio.html?mock=");
  if (dialect === "en") { await page.evaluate(() => localStorage.setItem("cs-ui-dialect", "en")); await page.reload(); await page.waitForFunction(() => window.__csReady === true); }
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  await page.waitForTimeout(600);
  const probe = () => page.evaluate(() => {
    const H = window.innerHeight, box = (n) => { if (!n) return null; const b = n.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom), left: Math.round(b.left), right: Math.round(b.right), w: Math.round(b.width * 10) / 10, h: Math.round(b.height) }; };
    const inView = (n) => { const b = box(n); return !!b && b.h > 0 && b.top >= 0 && b.bottom <= H + 1; };
    const frame = document.querySelector(".ui-motion-stage .ui-motion-frame"), sug = document.querySelector("[data-cs-suggest]"), body = document.querySelector(".ui-motion-body"), bb = body.getBoundingClientRect();
    const tiles = [...document.querySelectorAll(".ui-mtiles:not(.ui-mtiles--off) .ui-mtile-wrap")];
    const inBody = (n) => { const b = n.getBoundingClientRect(); return b.height > 0 && b.top >= bb.top - 1 && b.bottom <= bb.bottom + 1 && b.bottom <= H + 1; };
    const whole = tiles.filter((w) => inBody(w) && inBody(w.querySelector(".ui-mtile-fit")));
    const peek = tiles.filter((w) => { const b = w.getBoundingClientRect(); return b.top < bb.bottom - 4 && b.top >= bb.top - 1 && b.top < H; });
    const lineR = sug && document.createRange(); if (lineR) lineR.selectNodeContents(sug);
    const ctl = [...document.querySelectorAll(".ui-motion-left button, .ui-motion-left input[type=range]")].filter((n) => n.getBoundingClientRect().height > 0);
    return { H, doc: document.documentElement.scrollHeight, scrollY: window.scrollY, sheet: document.querySelector(".ui-motion-right").dataset.sheet, player: box(frame), playerRatio: frame ? Math.round(frame.getBoundingClientRect().width / frame.getBoundingClientRect().height * 100) / 100 : 0,
      line: (() => {            // the element that carries the ellipsis is the span inside the paragraph (the paragraph itself clips nothing): what it clips, what it paints, whether every line of its text is inside it and inside the screen
        const sp = sug && sug.querySelector(":scope > span"); if (!sp) return null;
        const st = getComputedStyle(sp), b = sp.getBoundingClientRect(), rg = document.createRange(); rg.selectNodeContents(sp);
        const rects = [...rg.getClientRects()].filter((q) => q.width > 0);
        return { clipsX: sp.scrollWidth > sp.clientWidth + 1, clipsY: sp.scrollHeight > sp.clientHeight + 1, textOverflow: st.textOverflow, whiteSpace: st.whiteSpace, overflow: st.overflowX + "/" + st.overflowY,
          textInside: rects.length > 0 && rects.every((q) => q.left >= b.left - 1 && q.right <= b.right + 1 && q.top >= b.top - 1 && q.bottom <= b.bottom + 1), inScreen: b.height > 0 && b.left >= 0 && b.right <= window.innerWidth + 1 && b.top >= 0 && b.bottom <= H + 1, lines: rects.length ? new Set(rects.map((q) => Math.round(q.top))).size : 0 };
      })(),
      controls: ctl.length > 0 && ctl.every(inView), loop: inView(document.querySelector(".ui-loopbadge")), title: inView(document.querySelector(".ui-motion-right .ui-sheet-bar .ui-h2")), grip: inView(document.querySelector(".ui-motion-right .ui-sheet-grip, .ui-motion-right .ui-sheet-bar")),
      suggestText: sug && sug.textContent.trim(), suggest: inView(sug) && /^(مقترح|Suggested) · [^ ]/.test(sug.textContent.trim()), suggestLines: sug ? Math.round(sug.getBoundingClientRect().height / parseFloat(getComputedStyle(sug).lineHeight)) : 0, suggestH: sug ? Math.round(sug.getBoundingClientRect().height) : 0, suggestRight: sug ? Math.round(sug.getBoundingClientRect().right) : 0, suggestLeft: sug ? Math.round(sug.getBoundingClientRect().left) : 0, W: window.innerWidth,
      whole: whole.length, peek: peek.length, tileTop: tiles[0] ? Math.round(tiles[0].getBoundingClientRect().top) : null, bodyBottom: Math.round(bb.bottom), tileH: tiles[0] ? Math.round(tiles[0].getBoundingClientRect().height) : null, fitLines: whole.length ? Math.round(whole[0].querySelector(".ui-mtile-fit").getBoundingClientRect().height) : 0 };
  });
  const shot = (n) => page.screenshot({ path: path.join(process.env.CS_SHOT_DIR || os.tmpdir(), `phone-short-motion-${vw}x${vh}-${n}-${dialect}-${dark ? "dark" : "light"}.png`) });
  const r = await probe();
  await shot("closed");
  const wide = r.player && r.player.w >= minPlayer, ratioOk = Math.abs(r.playerRatio - 0.75) < 0.02;
  eq([r.sheet, wide, ratioOk, r.controls, r.loop, r.title, r.grip, r.suggest, r.doc <= r.H, r.scrollY], ["collapsed", true, true, true, true, true, true, true, true, 0], `closed: player at least ${minPlayer} px wide at 3:4, controls, loop line, sheet title and suggestion words in view, the page does not scroll (` + JSON.stringify(r) + ")");
  if (!(r.suggestH < 46 && r.suggestLeft >= 0 && r.suggestRight <= r.W)) throw new Error("closed, the suggestion is one line inside the screen that ends in an ellipsis, not a wider line pushed off it (" + JSON.stringify(r) + ")");
  if (!(r.peek >= 1 && r.tileTop !== null && r.tileTop < r.bodyBottom - 8)) throw new Error("the top of the tile row peeks above the bottom bar so there is something to pull up (" + JSON.stringify(r) + ")");
  const closedTargets = await targets(page);
  await page.locator('[data-cs-sheet="toggle"]').click(); await page.waitForTimeout(600);
  const u = await probe();
  await shot("open");
  eq([u.sheet, u.whole >= 1, u.fitLines > 0], ["expanded", true, true], "pulled up: a whole tile with its fit line is in view (" + JSON.stringify(u) + ")");
  // the full reason: the line that carried the ellipsis no longer clips (it neither holds the text on one line nor hides what overflows), every line of its text is inside it, and it is on the screen
  const l = u.line;
  if (!l) throw new Error("pulled up: the suggestion line has no text span (" + JSON.stringify(u) + ")");
  eq([l.clipsX, l.clipsY, l.textOverflow, l.whiteSpace, l.textInside, l.inScreen], [false, false, "clip", "normal", true, true], "pulled up: the suggestion line shows its full reason, wrapped, nothing clipped, inside the viewport (" + JSON.stringify(l) + ")");
  eq([u.suggestText, l.lines >= 1], [r.suggestText, true], "pulled up: the same reason, now shown whole");
  // touch targets on a short phone: each is at least 44 by 44 css px where it can be touched, none covered by another, none overlapping another (closed and pulled up)
  for (const [state, probeState] of [["closed", closedTargets], ["pulled up", await targets(page)]]) {
    // a tile half scrolled out of the pulled-up sheet shows only a sliver at the scroll edge: it still takes the touch and its own box is whole, so only the closed row, where nothing scrolls into a sliver, is held to 44 px of visible box
    const bad = probeState.filter((x) => !x.hit || x.own < 43.99 || ((x.w < 43.99 || x.h < 43.99) && !(state === "pulled up" && x.scrollEdge)));
    if (bad.length) throw new Error(`${state}: a touch target is under 44 by 44 css px or covered (${bad.map((x) => `${x.name} ${x.w}x${x.h}${x.hit ? "" : " covered by " + x.cover}`).join(", ")}) of ${JSON.stringify(probeState)}`);
    const over = []; for (let i = 0; i < probeState.length; i++) for (let j = i + 1; j < probeState.length; j++) { const a = probeState[i], b = probeState[j]; if (/^sheet (toggle|pull)/.test(a.name) && /^sheet (toggle|pull)/.test(b.name)) continue; /* the toggle sits inside the bar that is dragged: one control inside the other, by design */ if (a.l < b.r - 0.5 && b.l < a.r - 0.5 && a.t < b.b - 0.5 && b.t < a.b - 0.5) over.push(a.name + " over " + b.name); }
    if (over.length) throw new Error(`${state}: touch targets overlap (${over.join(", ")})`);
    if (!probeState.some((x) => x.name === "sheet toggle") || !probeState.some((x) => x.name === "sheet pull (grip and bar)") || !probeState.some((x) => /^tile /.test(x.name))) throw new Error(`${state}: the toggle, the pull and a tile were not all measured: ` + JSON.stringify(probeState.map((x) => x.name)));
  }
});
// With reduced motion every tile carries a play control. Where a tile is the picture at one side and the words at the other (the closed row on every phone, the pulled-up sheet on a short one), that control must sit on the picture, never over the words.
for (const [vw, vh] of [[360, 640], [390, 844]]) if (realEngine) for (const [label, dialect, dark] of [["Arabic light", "ar", false], ["English dark", "en", true]]) await scenario(`phone Motion ${vw} by ${vh} with reduced motion (${label}): a tile's play control sits on its picture and covers none of its words, closed and pulled up, and wherever it can be touched it is 44 by 44 css px`, { width: vw, height: vh }, async (page) => {
  await page.emulateMedia({ colorScheme: dark ? "dark" : "light", reducedMotion: "reduce" });
  await ready(page, "/studio.html?mock=");
  if (dialect === "en") { await page.evaluate(() => localStorage.setItem("cs-ui-dialect", "en")); await page.reload(); await page.waitForFunction(() => window.__csReady === true); }
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-mtile-play", { state: "attached", timeout: 20000 });
  await page.waitForTimeout(600);
  const look = () => page.evaluate(() => {
    const rows = [], overlap = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
    document.querySelectorAll(".ui-mtiles:not(.ui-mtiles--off) .ui-mtile-wrap:not(.is-off)").forEach((wr, i) => {
      const play = wr.querySelector(".ui-mtile-play"); if (!play) return;
      let l = play.getBoundingClientRect().left, t = play.getBoundingClientRect().top, r = play.getBoundingClientRect().right, b = play.getBoundingClientRect().bottom;
      if (getComputedStyle(play).display === "none") return;
      for (let a = play.parentElement; a && a !== document.documentElement; a = a.parentElement) { const st = getComputedStyle(a); if (st.overflowX !== "visible") { const q = a.getBoundingClientRect(); l = Math.max(l, q.left); r = Math.min(r, q.right); } if (st.overflowY !== "visible") { const q = a.getBoundingClientRect(); t = Math.max(t, q.top); b = Math.min(b, q.bottom); } }
      l = Math.max(l, 0); t = Math.max(t, 0); r = Math.min(r, innerWidth); b = Math.min(b, innerHeight);
      if (r - l <= 0 || b - t <= 0) return;                                           // not on the screen: nothing to touch
      const p = play.getBoundingClientRect(), pic = wr.querySelector(".ui-mtile-frame").getBoundingClientRect();
      const words = [...wr.querySelectorAll(".ui-mtile-name, .ui-mtile-fit, .ui-mtile-why, .ui-mtile-meta small, .ui-mtile-meta strong")].filter((n) => n.getBoundingClientRect().width > 0);
      let over = 0; for (const n of words) { const rg = document.createRange(); rg.selectNodeContents(n); for (const q of rg.getClientRects()) if (q.width > 0 && q.height > 0) over += overlap(p, q); }
      rows.push({ tile: i + 1, w: Math.round((r - l) * 10) / 10, h: Math.round((b - t) * 10) / 10, onPicture: Math.round(overlap(p, pic) / (p.width * p.height) * 100), overWordsPx2: Math.round(over) });
    });
    return rows;
  });
  for (const state of ["closed", "pulled up"]) {
    if (state === "pulled up") { await page.locator('[data-cs-sheet="toggle"]').click(); await page.waitForTimeout(700); }
    const rows = await look();
    if (state === "pulled up" && !rows.length) throw new Error("pulled up: no tile shows its play control");
    const bad = rows.filter((x) => x.onPicture < 95 || x.overWordsPx2 > 0 || x.w < 43.99 || x.h < 43.99);
    if (bad.length) throw new Error(`${state}: a play control is not whole on its picture, or covers words, or is under 44 by 44 where it shows (${JSON.stringify(bad)})`);
    await page.screenshot({ path: path.join(process.env.CS_SHOT_DIR || os.tmpdir(), `phone-reduced-motion-${vw}x${vh}-${state === "closed" ? "closed" : "open"}-${dialect}-${dark ? "dark" : "light"}.png`) });
  }
});
// A short phone with reduced motion: the "play the full motion" notice is one line (its title and the switch), its explanation is the switch's accessible description, and the large player keeps its size. At 390 by 844 nothing changes: the explanation is still drawn.
for (const [vw, vh, minPlayer] of [[360, 640, 150], [360, 700, 170], [390, 844, 0]]) if (realEngine) for (const [label, dialect, dark] of [["Arabic light", "ar", false], ["English dark", "en", true]]) await scenario(`${vh < 760 ? "short " : ""}phone Motion ${vw} by ${vh} with reduced motion (${label}): ${vh < 760 ? `the notice is one line with its explanation as the switch's description, the large player is at least ${minPlayer} px wide, targets stay 44 px` : "the notice keeps its explanation"}`, { width: vw, height: vh }, async (page) => {
  await page.emulateMedia({ colorScheme: dark ? "dark" : "light", reducedMotion: "reduce" });
  await ready(page, "/studio.html?mock=");
  if (dialect === "en") { await page.evaluate(() => localStorage.setItem("cs-ui-dialect", "en")); await page.reload(); await page.waitForFunction(() => window.__csReady === true); }
  await page.evaluate(() => CS.ui.current._ctx.go("motion"));
  await page.waitForSelector(".ui-motion-left .ui-switch", { timeout: 20000 });
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  await page.waitForSelector(".ui-loopbadge strong", { timeout: 30000 });   // the loop line is part of the notice's neighbourhood: measure with it in place
  await page.waitForFunction(() => { const f = document.querySelector(".ui-motion-stage .ui-motion-frame"), w = f && f.getBoundingClientRect().width, last = window.__lastPlayerW; window.__lastPlayerW = w; return !!w && last === w; }, null, { polling: 300, timeout: 20000 });   // the sheet and the loop line settle after the tiles paint: read the player when its width has stopped changing
  const probe = () => page.evaluate(() => {
    const sw = document.querySelector(".ui-motion-left .ui-switch"), input = sw.querySelector("input"), hint = sw.querySelector(".ui-hint"), title = sw.querySelector(".ui-switch-text > span"), frame = document.querySelector(".ui-motion-stage .ui-motion-frame");
    const box = (n) => { const b = n.getBoundingClientRect(); return { w: Math.round(b.width * 10) / 10, h: Math.round(b.height * 10) / 10 }; };
    const rg = document.createRange(); rg.selectNodeContents(title);
    const described = input.getAttribute("aria-describedby"), target = described && document.getElementById(described);
    const ctl = [...document.querySelectorAll(".ui-motion-left button, .ui-motion-left input[type=range]")].filter((n) => n.getBoundingClientRect().height > 0).map((n) => ({ name: n.getAttribute("aria-label") || n.type, ...box(n) }));
    return { switch: box(sw), hint: box(hint), titleLines: new Set([...rg.getClientRects()].filter((q) => q.width > 0).map((q) => Math.round(q.top))).size, hintText: hint.textContent.trim().length, describedBy: !!target && target === hint, player: box(frame), ctl, doc: document.documentElement.scrollHeight, H: innerHeight };
  });
  const shot = (n) => page.screenshot({ path: path.join(process.env.CS_SHOT_DIR || os.tmpdir(), `phone-reduced-notice-${vw}x${vh}-${n}-${dialect}-${dark ? "dark" : "light"}.png`) });
  for (const state of ["closed", "pulled up"]) {
    if (state === "pulled up") { await page.locator('[data-cs-sheet="toggle"]').click(); await page.waitForTimeout(700); }
    const r = await probe();
    await shot(state === "closed" ? "closed" : "open");
    if (!r.describedBy || !r.hintText) throw new Error(`${state}: the explanation is not the switch's accessible description (${JSON.stringify(r)})`);
    if (vh < 760) {
      if (!(r.titleLines === 1 && r.switch.h < 56 && r.hint.w <= 2 && r.hint.h <= 2)) throw new Error(`${state}: the notice is not one line, or its explanation is still drawn (${JSON.stringify(r)})`);
      if (r.switch.h < 43.99 || r.switch.w < 43.99 || r.ctl.some((x) => x.w < 43.99 || x.h < 43.99)) throw new Error(`${state}: a control is under 44 by 44 css px (${JSON.stringify(r)})`);
      if (state === "closed" && !(r.player.w >= minPlayer)) throw new Error(`closed: the large player is ${r.player.w} px wide, under ${minPlayer} (${JSON.stringify(r)})`);
    } else if (!(r.hint.h > 12 && r.hint.w > 100)) throw new Error(`${state}: at 390 by 844 the explanation is drawn as before (${JSON.stringify(r)})`);
    console.log(`#   ${vw}x${vh} ${label} ${state}: player ${r.player.w} px wide, switch ${r.switch.w}x${r.switch.h}, hint ${r.hint.w}x${r.hint.h}`);
  }
});
if (realEngine) await scenario("phone Motion: at most two tile loops at once, and a tile scrolled out of view gives its loop back", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(() => {
    const orig = CS.motion.mount; window.__loops = new Set();
    CS.motion.mount = (node, tl, o) => { const p = orig(node, tl, o), d = p.destroy; p.__tile = !!(node.closest && node.closest(".ui-mtile-frame")); window.__loops.add(p); p.destroy = () => { window.__loops.delete(p); return d.call(p); }; return p; };
    CS.ui.current._ctx.go("motion");
  });
  await page.waitForSelector(".ui-mtile-wrap:not(.is-off) .cs-slide", { timeout: 20000 });
  const alive = () => page.evaluate(() => ({ tiles: [...window.__loops].filter((p) => p.__tile).length, playing: [...window.__loops].filter((p) => p.__tile && p.playing).length }));
  await page.waitForTimeout(1500);
  const a = await alive();
  if (!(a.playing >= 1 && a.tiles <= 2)) throw new Error("on a phone at most two tile loops are alive: " + JSON.stringify(a));
  await page.locator('[data-cs-sheet="toggle"]').click(); await page.waitForTimeout(500);
  await page.evaluate(() => { document.querySelector(".ui-motion-body").scrollTop = 220; }); await page.waitForTimeout(1500);
  const b = await alive();
  if (b.tiles > 2) throw new Error("scrolling must not leave more than two tile loops alive: " + JSON.stringify(b));
  await page.evaluate(() => { document.querySelector(".ui-motion-body").scrollTop = 99999; }); await page.waitForTimeout(1500);
  const c = await alive(), hidden = await page.evaluate(() => [...document.querySelectorAll(".ui-mtiles:not(.ui-mtiles--off) .ui-mtile-wrap")].slice(0, 2).map((w) => [...w.querySelectorAll(".w")].every((n) => n.style.opacity === "" && !n.style.transform)));
  if (c.tiles > 2) throw new Error("at the end of the list: " + JSON.stringify(c));
  eq(hidden, [true, true], "the tiles scrolled away from show the poster again, loop given back");
});
await scenario("phone top bar: one row, every control reachable and named", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  for (const screen of ["script", "design", "check"]) {
    await page.evaluate((s) => CS.ui.current._ctx.go(s), screen);
    await page.waitForTimeout(300);
    const bar = await box(page, ".ui-top");
    if (bar.height > 66) throw new Error(screen + ": the top bar is " + bar.height + " px tall (two rows)");
    const parts = { title: ".ui-doc-title", state: ".ui-doc-state .ui-state-mark", check: ".ui-qachip", save: '[data-cs-action="save"]', menu: '.ui-top [aria-haspopup="menu"]' };
    for (const [name, sel] of Object.entries(parts)) {
      const b = await box(page, sel);
      if (!inView(b, 390, 844) || b.y + b.height > bar.y + bar.height + 1) throw new Error(screen + ": " + name + " is not in the bar " + JSON.stringify(b));
      if (name !== "title" && name !== "state" && (b.width < 43.5 || b.height < 43.5)) throw new Error(screen + ": " + name + " is under 44 px " + JSON.stringify(b));
    }
    const names = await page.evaluate(() => ["#cs-app .ui-qachip", '[data-cs-action="save"]', '.ui-top [aria-haspopup="menu"]'].map((q) => { const el = document.querySelector(q); return (el.getAttribute("aria-label") || el.textContent || "").trim(); }));
    if (names.some((n) => !n)) throw new Error("a top bar control has no name: " + JSON.stringify(names));
    if (!(await page.locator(".ui-state-text").textContent()).trim()) throw new Error("the save state has no words for a screen reader");
  }
});

await scenario("three covers: shown side by side on the Text and Design screens, one choice swaps everywhere, keeps where each came from, and undoes", { width: 1280, height: 860 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  await page.evaluate(async () => {
    const c = CS.ui.current._ctx, s = JSON.parse(JSON.stringify(c.spec));
    s.hook = { id: "h-main", family: "P4", cover: s.slides[0].headline, source: "library", candidateId: "c1", fitted: { headline: s.slides[0].headline }, alternates: [
      { id: "h-alt1", family: "P7", cover: "غلاف بديل أول", source: "pack", pack: "my-hooks", candidateId: "c2", fitted: { headline: "غلاف ==بديل== أول", sub: "سطر فرعي" } },
      { id: "h-alt2", family: "P2", cover: "غلاف بديل تاني", source: "free", freeReason: "سؤال", candidateId: "c3", fitted: { headline: "غلاف بديل تاني" } }] };
    await CS.ui.current.setSpec(s, { source: "studio" });
  });
  await page.waitForTimeout(600);
  eq(await page.locator('section[data-cs-screen="script"] .ui-cover').count(), 3, "three covers on the Text screen");
  eq(await page.locator('section[data-cs-screen="script"] .ui-cover.is-chosen').count(), 1, "one is marked chosen");
  await page.waitForFunction(() => document.querySelectorAll('section[data-cs-screen="script"] .ui-cover-frame .cs-slide').length === 3);
  const text = await page.locator('section[data-cs-screen="script"] .ui-hook').innerText();
  if (/\b(P\d+|library|pack|free)\b/.test(text)) throw new Error("a code reached the creator: " + text);
  const before = await spec(page);
  await page.click('section[data-cs-screen="script"] .ui-cover[data-cover-id="h-alt1"]');
  await page.waitForTimeout(500);
  const after = await spec(page);
  eq([after.hook.id, after.hook.source, after.hook.pack, after.hook.candidateId], ["h-alt1", "pack", "my-hooks", "c2"], "the choice carries where it came from");
  eq([after.slides[0].headline, after.slides[0].sub], ["غلاف ==بديل== أول", "سطر فرعي"], "cover text swapped (the fitted fields)");
  eq(after.hook.alternates.map((a) => [a.id, a.source, a.candidateId]), [["h-main", "library", "c1"], ["h-alt2", "free", "c3"]], "the other two stay as alternates, with their origin");
  eq(await page.evaluate(() => document.activeElement && document.activeElement.dataset.coverId), "h-alt1", "focus stays on the chosen cover");
  eq(await page.locator('section[data-cs-screen="script"] .ui-cover').evaluateAll((n) => n.map((x) => x.dataset.coverId)), ["h-main", "h-alt1", "h-alt2"], "the cards did not move");
  await page.evaluate(() => CS.ui.current._ctx.go("design"));
  await page.evaluate(() => CS.ui.current._ctx.setTab("slide"));
  await page.waitForSelector('section[data-cs-screen="design"] .ui-cover');
  eq(await page.locator('section[data-cs-screen="design"] .ui-cover').count(), 3, "three covers on the Design screen's cover");
  await page.click('section[data-cs-screen="design"] .ui-cover[data-cover-id="h-alt2"]');
  await page.waitForTimeout(500);
  eq((await spec(page)).hook.id, "h-alt2", "swapped from the Design screen too");
  await page.evaluate(() => { CS.ui.current._ctx.undo(); CS.ui.current._ctx.undo(); });
  eq(JSON.stringify((await spec(page)).hook), JSON.stringify(before.hook), "undone to the exact first state");
  eq((await spec(page)).slides[0].headline, before.slides[0].headline, "cover text restored");
});

await scenario("first-run hint: three steps, dismissed once, never again, and no screen is covered", { width: 390, height: 844 }, async (page) => {
  await ready(page, "/studio.html?mock=");
  eq(await page.locator("[data-cs-hint=first-run] li").count(), 3, "a first visit shows three steps");
  const box = await page.locator("[data-cs-hint=first-run]").boundingBox();
  if (!box || box.height > 420) throw new Error("the hint is inline and short, not a wall: " + JSON.stringify(box));
  await page.evaluate(() => CS.ui.current._ctx.go("export"));
  eq(await page.locator("[data-cs-hint=first-run]").isVisible(), false, "the hint belongs to the text and design screens only");
  await page.evaluate(() => CS.ui.current._ctx.go("script"));
  await page.locator('[data-cs-action="dismiss-hint"]').click();
  await page.waitForTimeout(300);
  eq(await page.locator("[data-cs-hint=first-run]").count(), 0, "dismissed");
  eq(await page.evaluate(() => document.activeElement && document.activeElement.tagName), "H1", "focus moves to the page heading, not to the body");
  eq(await page.evaluate(() => /(^|\s)P\d{1,2}(\s|$)|R \d.*J \d/.test(document.querySelector('section[data-cs-screen="script"] .ui-hook').textContent)), false, "the hook row shows no internal code");
  await page.goto(base + "/studio.html?mock=");
  await page.waitForFunction(() => window.__csReady === true);
  eq(await page.locator("[data-cs-hint=first-run]").count(), 0, "remembered on the device after a reload");
});

for (const [label, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", { width: 1280, height: 860 }]]) {
  await scenario(`${label}: Tab walks the page in reading order and every stop shows a focus ring`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    await page.locator('[data-cs-action="dismiss-hint"]').click();
    await page.waitForTimeout(300);
    const positive = await page.evaluate(() => [...document.querySelectorAll("[tabindex]")].filter((e) => +e.getAttribute("tabindex") > 0).length);
    eq(positive, 0, "no positive tabindex");
    await page.evaluate(() => { document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0); });
    const stops = [];
    for (let i = 0; i < 16; i++) {
      await page.keyboard.press("Tab");
      stops.push(await page.evaluate(() => {
        const el = document.activeElement, all = [...document.querySelectorAll("a[href], button:not([disabled]), input:not([disabled]), select, textarea, summary, [tabindex='0']")].filter((e) => !e.closest("[hidden]"));
        const s = getComputedStyle(el), r = el.getBoundingClientRect();
        return { index: all.indexOf(el), ring: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2, name: (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 20), top: r.top };
      }));
    }
    for (let i = 1; i < stops.length; i++) if (stops[i].index <= stops[i - 1].index) throw new Error("Tab went backwards at stop " + i + ": " + JSON.stringify(stops.slice(i - 1, i + 1)));
    const noRing = stops.filter((x) => !x.ring);
    if (noRing.length) throw new Error("no visible focus ring on: " + JSON.stringify(noRing));
    if (!stops[0].name) throw new Error("the first stop has no name");
  });
}

/* ---- Studio 2b-2: the facts panel, what the team added, the sketch -------------------------------------------------------------------- */
const withClaims = (sp) => {
  const next = JSON.parse(JSON.stringify(sp));
  next.slides[1].body = "زادت المشاهدات 40% في شهر. وكلمة تانية بسيطة.";
  next.ext = Object.assign({}, next.ext, { source: "creator-script", scriptImport: { at: "2026-12-04T09:00:00Z", words: [] } });
  next.claims = [
    { id: "clm-00000001", where: "s02.body", text: "زادت المشاهدات 40% في شهر.", kind: "number", introducedBy: "creator-script", review: "proposed", status: "not-checked" },
    { id: "clm-00000002", where: "s02.body", text: "وكلمة تانية بسيطة.", kind: "other", introducedBy: "team", review: "dismissed", status: "not-checked", reason: "name", decidedBy: "team", decidedAt: "2026-12-05T08:00:00Z" }
  ];
  return next;
};
for (const [label, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", { width: 1280, height: 860 }]]) {
  await scenario(`${label}: the facts panel lists claims in plain words, «ده كلامي» is the creator's own decision, undo takes it back`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    await page.evaluate((sp) => CS.ui.current.setSpec(sp), withClaims(await spec(page)));
    await page.evaluate(() => CS.ui.current._ctx.go("check"));
    await page.waitForSelector("[data-cs-facts] .ui-fact");
    const text = await page.locator("[data-cs-facts]").innerText();
    if (/clm-|SRC1|not-checked|creator-word|introducedBy|dismissed|"name"/.test(text) || /(?:facts|team|sketch)\.[a-z]/.test(text)) throw new Error("a code or a missing string reached the screen: " + text);
    eq(await page.locator("[data-cs-facts] .ui-fact--open").count(), 1, "one open claim");
    eq(await page.locator("[data-fact-quiet] li").count(), 1, "the team's set-aside is one quiet line");
    const box = await page.locator('[data-cs-action="attest-claim"]').first().boundingBox();
    if (box.height < 43.5) throw new Error("the tap target is " + box.height + " px");
    await page.locator('[data-cs-action="attest-claim"]').first().click();
    await page.waitForTimeout(400);
    const row = (await spec(page)).claims.find((c) => c.id === "clm-00000001");
    eq([row.status, row.review, row.decidedBy, /^\d{4}-\d\d-\d\dT/.test(row.decidedAt), String(row.creatorWords).startsWith("[Studio] ")], ["creator-word", "confirmed", "creator", true, true], "his own decision");
    eq(await page.locator("[data-cs-facts] .ui-fact--open").count(), 0, "nothing open any more");
    await page.keyboard.press("Control+z");
    await page.waitForTimeout(400);
    eq((await spec(page)).claims.find((c) => c.id === "clm-00000001").status, "not-checked", "undone");
  });
  await scenario(`${label}: the script approval shows what the team added instead of refusing; both answers work`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    const base = withClaims(await spec(page));
    base.claims[0].introducedBy = "team"; base.claims[0].caveat = "في بعض الدول فقط";
    await page.evaluate((sp) => CS.ui.current.setSpec(sp), base);
    await page.evaluate(() => CS.ui.current._ctx.go("script"));
    await page.waitForSelector('[data-cs-action="approve-script"]');
    await page.locator('[data-cs-action="approve-script"]').first().click();
    await page.waitForSelector(".ui-dialog--sheet");
    const dialog = page.locator(".ui-dialog--sheet");
    const text = await dialog.innerText();
    if (!/40%/.test(text) || /clm-|SRC1/.test(text)) throw new Error("the sheet shows the wrong things: " + text);
    await page.waitForTimeout(500);   // the sheet slides in
    if (viewport.width < 600) {
      const r = await dialog.boundingBox();
      if (Math.abs(r.y + r.height - viewport.height) > 1) throw new Error("on a phone the sheet sits on the bottom edge");
    }
    const actions = dialog.locator(".ui-dialog-actions .ui-btn");
    eq(await actions.count(), 2, "two actions");
    const primary = await dialog.locator(".ui-dialog-actions .ui-btn--primary").boundingBox();
    if (primary.y + primary.height > viewport.height) throw new Error("the actions stay in view");
    await dialog.locator(".ui-dialog-actions .ui-btn--ghost").click();   // أراجع الأول
    await page.waitForTimeout(500);
    eq(Boolean((await spec(page)).approvals && (await spec(page)).approvals.script), false, "reviewing does not approve");
    await page.locator('[data-cs-action="approve-script"]').first().click();
    await page.waitForSelector(".ui-dialog--sheet");
    await page.evaluate(() => { const l = document.querySelectorAll(".ui-add"); l[l.length - 1].focus(); });   // the end of the list, by focus
    await page.locator(".ui-dialog--sheet .ui-btn--primary").click();
    await page.waitForTimeout(900);
    if (await page.locator(".ui-dialog .ui-btn--primary").count()) { await page.locator(".ui-dialog .ui-btn--primary").click(); await page.waitForTimeout(900); }   // the figure gate may ask "approve anyway": a different question
    const after = await spec(page);
    eq(Boolean(after.approvals && after.approvals.script), true, "approved");
    eq(await page.evaluate(() => { const u = CS.core.approval.unpresented(CS.ui.current.getSpec()); return u.added.length + u.caveats.length + u.decided.length; }), 0, "marked as presented in the same step");
    eq(await page.evaluate(() => CS.ui.current._ctx.screen), "design", "goes on to design");
  });
  await scenario(`${label}: a long list of additions cannot be confirmed before its end is reached; the title says how many`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    const sp = withClaims(await spec(page));
    sp.slides.slice(2, 7).forEach((x, k) => { x.body = [1, 2, 3].map((j) => "جملة " + (k * 3 + j) + " من الفريق.").join(" "); });
    await page.evaluate((x) => CS.ui.current.setSpec(x), sp);
    await page.evaluate(() => CS.ui.current._ctx.go("script"));
    await page.locator('[data-cs-action="approve-script"]').first().click();
    await page.waitForSelector(".ui-dialog--sheet");
    await page.waitForTimeout(600);
    const title = await page.locator(".ui-dialog-title").innerText();
    if (!/\d{2}/.test(title)) throw new Error("the title does not say how many: " + title);
    const go = page.locator(".ui-dialog--sheet .ui-btn--primary");
    eq(await go.isDisabled(), true, "disabled before the end");
    if (!(await page.locator(".ui-adds-cue").isVisible())) throw new Error("no cue while disabled");
    await page.evaluate(() => { const s = document.querySelector("[data-adds-scroll]"); s.scrollTop = s.scrollHeight; });
    await page.waitForTimeout(300);
    eq(await go.isDisabled(), false, "enabled at the end");
    // by focus: a second open, walked with the keyboard to the last item
    await page.locator(".ui-dialog--sheet .ui-btn--ghost").click();
    await page.waitForTimeout(400);
    await page.locator('[data-cs-action="approve-script"]').first().click();
    await page.waitForSelector(".ui-dialog--sheet");
    await page.waitForTimeout(500);
    await page.evaluate(() => { const l = document.querySelectorAll(".ui-add"); l[l.length - 1].focus(); });
    await page.waitForTimeout(200);
    eq(await page.locator(".ui-dialog--sheet .ui-btn--primary").isDisabled(), false, "focus on the last item opens it");
  });
  if (realEngine) await scenario(`${label}: the sketch leads Preview while the script is approved and no design is built, from the spec, with no slide render`, viewport, async (page) => {
    await ready(page, "/studio.html?mock=");
    const sp = await spec(page);
    sp.approvals = { script: { at: "2026-12-05T10:00:00Z", rev: sp.rev } };
    sp.slides.forEach((x) => { delete x.visual; delete x.free; });
    delete sp.style.planV; delete sp.frozen;
    await page.evaluate((x) => CS.ui.current.setSpec(x), sp);
    await page.evaluate(() => CS.ui.current._ctx.go("preview"));
    await page.waitForSelector(".ui-sk-cell");
    eq(await page.locator(".ui-sk-cell").count(), sp.slides.length, "one wireframe per slide");
    eq(await page.locator(".ui-preview-body .cs-slide").count(), 0, "no slide was rendered for it");
    eq(await page.locator('.ui-seg-btn[data-value="sketch"]').getAttribute("aria-pressed"), "true", "the default mode");
    const over = await page.evaluate(() => { const s = document.querySelector(".ui-seg--five"); return [s.scrollWidth - s.clientWidth, document.documentElement.scrollWidth - document.documentElement.clientWidth]; });
    if (over[0] > 1 || over[1] > 1) throw new Error("five modes do not fit: " + over);
    await page.locator('.ui-seg-btn[data-value="feed"]').click();
    await page.waitForSelector(".ui-phone");
    await page.evaluate(() => CS.ui.current._ctx.go("script")); await page.evaluate(() => CS.ui.current._ctx.go("preview"));
    await page.waitForSelector(".ui-phone");   // his choice stays
  });
}

/* ---- the page a week of posts is reviewed on ---- */
const sideways = (page) => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const unstamped = (answer) => answer.replace(/(=(?:ok|edit))\+[a-z0-9]{8}(?= |$)/g, "$1");         // when each post was answered
/** A finger that moves sideways over the slides. */
const swipe = async (page, dx) => {
  const at = await page.locator(".wk-strip").boundingBox(), y = at.y + at.height / 2, x = at.x + (at.width - dx) / 2, cdp = await page.context().newCDPSession(page);
  const touch = (type, by) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x: x + by, y }] });
  await touch("touchStart", 0);
  for (let i = 1; i <= 8; i++) { await touch("touchMove", dx * i / 8); await page.waitForTimeout(16); }
  await touch("touchEnd");
};
/** The phone's keyboard goes away: the slide is big again and the rest of the page is back. */
const putAway = async (page) => { await page.evaluate(() => document.activeElement.blur()); await page.waitForFunction(() => !document.querySelector(".is-typing")); };
for (const [label, viewport] of [["phone", { width: 390, height: 844 }], ["desktop", { width: 1280, height: 860 }]]) {
  await scenario(`${label}: the week: approve one post, write on a slide and on the caption of the other, copy the answer`, viewport, async (page) => {
    await page.addInitScript(() => Object.defineProperty(navigator, "clipboard", { value: { writeText: async (text) => { window.__copied = text; } } }));
    await page.goto(base + "/week.html");
    await page.waitForSelector(".wk-card");
    eq(await page.locator(".wk-card").count(), 2, "one cover per post");
    eq(await page.locator(".wk-bar button").isDisabled(), true, "nothing to copy before an answer");
    if (await sideways(page) > 1) throw new Error("the covers are wider than the screen");
    await page.locator('.wk-card[data-slot="w5-1"] [data-v="ok"]').click();
    await page.locator('.wk-card[data-slot="w5-2"] [data-v="edit"]').click();
    await page.waitForSelector(".wk-post");
    if (await sideways(page) > 1) throw new Error("the post is wider than the screen");
    const on = (n) => page.waitForFunction((want) => new RegExp("(^|\\D)" + want + " ").test(document.querySelector(".wk-count").innerText), n);
    await on(1);
    if (label === "phone") { await page.waitForSelector(".is-typing"); await swipe(page, 170); }     // out of the box that was opened, straight to the slide they mean
    else { await page.locator(".wk-strip").focus(); await page.keyboard.press("ArrowLeft"); }      // the next slide is on the left of an Arabic page
    await on(2);
    if (label === "phone") { await page.waitForFunction(() => !document.querySelector(".is-typing")); await page.waitForTimeout(400); await on(2); }
    await page.locator(".wk-ask textarea").fill("كبّر الرقم\nوخليه أحمر");
    await page.locator(".wk-words textarea").fill("شيل آخر سطر");
    eq(await page.locator(".wk-notes li").count(), 2, "both notes are listed");
    await page.reload();                                                                         // a closed tab keeps what was written
    await page.waitForSelector(".wk-post");
    eq(await page.locator(".wk-notes li").count(), 2, "the notes are still there");
    await page.locator(".wk-back").click();
    await page.waitForSelector(".wk-card");
    await page.locator(".wk-bar button").click();
    await page.waitForSelector(".wk-said");
    eq(unstamped(await page.evaluate(() => window.__copied)), ["ردّي على محتوى الأسبوع (27 إلى 29 ديسمبر):", "", "الأحد 27: تمام", "الثلاثاء 29: تعديل", "- سلايد 2: كبّر الرقم", "  وخليه أحمر",
      "- الكابشن: شيل آخر سطر", "", "[2026-12-26 #1] w5-1=ok w5-2=edit"].join("\n"), "the answer");
  });
  await scenario(`${label}: the week after a change: it opens on what was and what is, one word approves it`, viewport, async (page) => {
    await page.addInitScript(() => Object.defineProperty(navigator, "clipboard", { value: { writeText: async (text) => { window.__copied = text; } } }));
    await page.goto(base + "/week-2.html");
    await page.waitForSelector(".wk-new");
    eq(await page.locator(".wk-pair img").evaluateAll((all) => all.map((i) => i.src).filter((s, n, list) => list.indexOf(s) === n).length), 2, "the old picture and the new one");
    eq(await page.locator(".wk-asked").allInnerTexts(), ["كبّر الرقم", "شيل آخر سطر"], "what was asked stands beside what was done");
    if (await sideways(page) > 1) throw new Error("the change is wider than the screen");
    await page.locator(".wk-bar button").first().click();
    await page.waitForSelector(".wk-card");
    await page.locator(".wk-bar button").click();
    eq(unstamped(await page.evaluate(() => window.__copied)).split("\n").pop(), "[2026-12-26 #2] w5-1=ok w5-2=ok", "the answer names this round");
  });
  await scenario(`${label}: the week: the page knows how far they got, and goes on from there`, viewport, async (page) => {
    const plain = (text) => text.replace(/[\u2066-\u2069]/g, "").trim(), far = async () => [await page.locator(".wk-seen").allInnerTexts(), await page.locator(".wk-on").allInnerTexts()].map((all) => all.map(plain).join("|"));
    const at = (n) => page.waitForFunction((want) => new RegExp("(^|\\D)" + want + " ").test((document.querySelector(".wk-count") || {}).innerText), n);
    const covers = async () => { await page.locator(".wk-back").click(); await page.waitForSelector(".wk-card"); };
    const reads = async (n) => { await at(n); await page.waitForTimeout(1200); };
    const onward = async (n) => { await page.locator(".wk-step").last().click(); await reads(n); };
    await page.goto(base + "/week.html");
    await page.waitForSelector(".wk-card");
    eq(await far(), ["|", ""], "nothing was opened yet");
    await page.locator('.wk-card[data-slot="w5-2"] .wk-cover').click();
    await reads(1); await onward(2);
    await covers();
    eq(await far(), ["|شفت 2 من 3", "كمّل من بوست الثلاثاء 29، سلايد 2"], "back on the covers");
    if (await sideways(page) > 1) throw new Error("the covers are wider than the screen");
    await page.goto(base + "/blank.html");
    await page.goto(base + "/week.html");                                                        // later
    await page.waitForSelector(".wk-card");
    eq((await far())[0], "|شفت 2 من 3", "the page was closed");
    await page.locator(".wk-on button").click();
    await reads(2);
    eq(await page.evaluate(() => { const strip = document.querySelector(".wk-strip"), a = strip.getBoundingClientRect(), b = strip.children[1].getBoundingClientRect(); return Math.abs(a.left + a.width / 2 - b.left - b.width / 2) < 3; }), true, "the slide itself stands there");
    await page.reload();
    await reads(2);
    await onward(3);
    await covers();
    if (label === "phone") {
      eq(await far(), ["|فاضل الكابشن", "كمّل من بوست الثلاثاء 29، الكابشن"], "the caption stands below the slides, and nobody was there");
      await page.locator(".wk-on button").click();
      await reads(3);
      eq(await page.evaluate(() => { const at = document.querySelector(".wk-caption").getBoundingClientRect(); return scrollY > 0 && at.top >= 0 && at.bottom <= document.querySelector(".wk-bar").getBoundingClientRect().top; }), true, "it opens at the caption");
      await covers();
    }
    eq(await far(), ["|شفته كله", ""], "all of it was in front of them");
    await page.locator('.wk-card[data-slot="w5-2"] .wk-cover').click();
    await at(1);                                                                                   // seen to the end: from the top again
    await covers();
    await page.locator('.wk-card[data-slot="w5-2"] [data-v="ok"]').click();
    eq(await far(), ["|", ""], "an answer says more");
  });
  if (realEngine) await scenario(`${label}: the week: their other device knows how far they got`, viewport, async (page) => {
    await page.goto(base + "/week.html?mock=week");
    await page.locator('.wk-card[data-slot="w5-2"] .wk-cover').click();
    await page.locator(".wk-step").last().click();
    await page.waitForFunction(() => (window.__db["seen-20261226/w5-2"] || {}).on === "s02");
    eq(await page.evaluate(() => Object.keys(window.__db)), ["seen-20261226/w5-2"], "nothing was answered");
    await page.evaluate(() => { localStorage.clear(); location.hash = "all"; });                    // what only this browser knows is gone
    await page.reload();
    await page.waitForFunction(() => document.querySelector(".wk-on button"));
    eq(await page.locator(".wk-bar button").isDisabled(), true, "and nothing is to be sent");
  });
  await scenario(`${label}: the week when the chat has every answer: nothing to send, and how a post goes out`, viewport, async (page) => {
    const bar = page.locator(".wk-bar"), button = page.locator(".wk-bar button"), tick = (slot) => page.locator(`.wk-card[data-slot="${slot}"] [data-v="ok"]`);
    await page.goto(base + "/week-2.html#all");
    await page.waitForSelector(".wk-card");
    eq([await button.isDisabled(), await bar.innerText()], [true, "لسه من غير رد: الثلاثاء 29\n\nاختار «تمام» أو «عدّل» على كل بوست"], "the chat has the first answer, and waits for the second");
    await page.goto(base + "/week-3.html");
    await page.waitForSelector(".wk-card");
    eq([await button.count(), await bar.innerText()], [0, "اتسجلت موافقتك على الأسبوع كله. وقت ما تحب تنشر بوست، قول في الشات «انشر» ويومه."], "the week is done");
    if (await sideways(page) > 1) throw new Error("the last word is wider than the screen");
    await tick("w5-1").click();                                                                  // they take it back
    eq([await button.isDisabled(), await button.innerText()], [false, "انسخ ردّك: واحد تمام"], "that has to be said");
    await tick("w5-1").click();
    eq(await button.count(), 0, "as it was");
  });
  if (realEngine) await scenario(`${label}: the week without an export: the page draws the slides, and none of its own rules reach them`, viewport, async (page) => {
    const drawn = () => page.waitForFunction(() => document.querySelector(".wk-pic .ui-frame-in > *") && !document.querySelector(".is-loading"));
    /** Every element of the slides on this page has the style it would have outside of it. A slide in a button has the button's cursor, and that is right. */
    const touched = () => page.evaluate(() => {
      const found = new Set(), own = /^(cursor|pointer-events|(-webkit-)?user-select|list-style-type|--wk-.*)$/;
      for (const inner of document.querySelectorAll(".wk-pic .ui-frame-in")) {
        const alone = document.createElement("div");
        alone.style.cssText = `position:absolute;top:0;left:0;width:${inner.offsetWidth}px;height:${inner.offsetHeight}px`;
        alone.append(...[...inner.children].map((c) => c.cloneNode(true)));
        document.body.append(alone);
        const there = alone.querySelectorAll("*");
        inner.querySelectorAll("*").forEach((el, i) => {
          const here = getComputedStyle(el), free = getComputedStyle(there[i]);
          for (const k of here) if (!own.test(k) && here.getPropertyValue(k) !== free.getPropertyValue(k)) found.add(`${el.tagName} ${k}: ${free.getPropertyValue(k)} became ${here.getPropertyValue(k)}`);
        });
        alone.remove();
      }
      return [...found].slice(0, 6);
    });
    await page.goto(base + "/week-live.html");
    await page.waitForSelector(".wk-new");
    await drawn();
    const [was, now] = await page.locator(".wk-pair .wk-pic").allInnerTexts();
    eq([was.includes("ملاحظاتك لكابشن"), now.replace(/\s+/g, " ").includes("كابشن بلهجتك")], [true, true], "the slide as it was, and as it is");
    eq(await page.locator(".wk-pair .wk-pic .f-title").evaluateAll((all) => all.map((n) => getComputedStyle(n).fontSize)), ["96px", "72px"], "each keeps the rules of its own css");
    eq(await touched(), [], "the page restyles a slide after a change");
    if (await sideways(page) > 1) throw new Error("the change is wider than the screen");
    await page.goto(base + "/week-live.html#all");
    await page.waitForSelector(".wk-card");
    await drawn();
    eq(await touched(), [], "the page restyles a cover");
    eq(await page.locator('.wk-card[data-slot="w5-2"] .wk-pic').getAttribute("aria-hidden"), "true", "the button around a cover already says what it opens");
    await page.locator('.wk-card[data-slot="w5-2"] .wk-cover').click();
    await page.waitForSelector(".wk-post");
    await drawn();
    eq([await page.locator(".wk-strip .wk-pic").count(), await page.locator(".is-failed").count()], [8, 0], "every slide is drawn");
    eq(await page.locator(".wk-strip .wk-pic").nth(3).getAttribute("aria-label"), "سلايد 4", "a drawn slide is a picture with its description");
    eq(await touched(), [], "the page restyles a slide of the post");
  });
  if (realEngine) await scenario(`${label}: the week: what is pressed right after a note counts, and a note that is left is carried out`, viewport, async (page) => {
    await page.addInitScript(() => { window.__onNote = () => new Promise((done) => setTimeout(() => done({ change: { headline: "أدوات ==مجانية==؟" } }), 700)); });
    const press = (at) => (label === "phone" ? at.tap() : at.click()), bar = page.locator(".wk-bar button"), box = page.locator(".wk-ask textarea"), drops = page.locator(".wk-notes .wk-drop");
    const row = () => page.evaluate(() => { const r = window.__db["w-20261226/w5-2"]; return r && [r.ok, r.made.map((m) => m.note), Object.keys(r.notes)]; });
    await page.goto(base + "/week-live.html?mock=week#w5-2");
    await box.click();
    await page.keyboard.type("نزّل العنوان شوية");
    await page.waitForSelector(".wk-strip > .is-new");
    await press(bar);                                                                             // no Enter: they saw it on the slide
    await page.waitForSelector(".wk-card", { timeout: 3000 });
    eq(await page.locator('.wk-card[data-slot="w5-2"] [data-v="ok"]').getAttribute("aria-pressed"), "true", "the press approved the post with what stood on the slide");
    await page.waitForFunction(() => (window.__db["w-20261226/w5-2"] || {}).ok);
    eq(await row(), [true, ["نزّل العنوان شوية"], []], "and so does its data");
    await page.locator('.wk-card[data-slot="w5-2"] .wk-cover').click();
    await box.click();
    await page.keyboard.type("نزّل العنوان شوية");
    await page.waitForFunction(() => document.querySelector(".wk-ask .wk-state").innerText.includes("اهي على السلايد"));
    eq([await page.locator(".wk-notes li").count(), await drops.count()], [2, 1], "one step back at a time");
    await press(drops);
    eq([await page.locator(".wk-notes li").count(), await box.inputValue()], [1, ""], "one press takes the note away");
    await box.click();
    await page.keyboard.type("خليه سؤال");
    await press(bar);
    await page.waitForSelector(".wk-card", { timeout: 3000 });
    const fine = page.locator('.wk-card[data-slot="w5-2"] [data-v="ok"]');
    eq([await bar.innerText(), await bar.isDisabled(), await fine.isDisabled()], ["ثانية، بعدّلها…", true, true], "Claude is at it, though nobody pressed Enter: there is nothing to say yes to yet");
    await page.waitForFunction(() => !document.querySelector(".wk-bar").innerText.includes("بعدّلها"));
    await page.waitForFunction(() => window.__db["w-20261226/w5-2"].made.length === 2);
    eq([await page.locator(".wk-bar .wk-side").innerText(), await bar.isDisabled()], ["لسه من غير رد: الثلاثاء 29", true], "the chat has the other yes already: nothing to send before they look at this one");
    eq([await row(), await fine.isDisabled(), await fine.getAttribute("aria-pressed")], [[false, ["نزّل العنوان شوية", "خليه سؤال"], []], false, "false"], "it is done, and waits for their eyes");
  });
  if (realEngine) await scenario(`${label}: the week: an arrow turns to a slide at once, and what is written right after it stays whole`, viewport, async (page) => {
    await page.addInitScript(() => { window.__heard = []; window.__onNote = (note) => { window.__heard.push(note); return { chat: true }; }; });
    const box = page.locator(".wk-ask textarea"), note = "خليه أقصر من كده بكتير";
    const inHand = () => page.evaluate(() => [".wk-count", ".wk-ask label"].map((s) => /\d+/.exec(document.querySelector(s).innerText)[0]).join());
    /** The strip stands still, and this slide is in its middle. */
    const lands = (n) => page.evaluate(() => { window.__off = null; }).then(() => page.waitForFunction((n) => {
      const strip = document.querySelector(".wk-strip"), a = strip.getBoundingClientRect(), b = strip.children[n - 1].getBoundingClientRect(), off = Math.round(b.left + b.width / 2 - a.left - a.width / 2), same = window.__off === off;
      window.__off = off;
      return same && Math.abs(off) < 3;
    }, n, { polling: 120, timeout: 5000 }));
    if (label === "phone") await page.setViewportSize({ width: 393, height: 852 });                // a slide is no whole number of pixels wide here, as on most phones
    await page.goto(base + "/week-live.html?mock=week#w5-2");
    await page.waitForSelector(".wk-post");
    await page.evaluate(() => { for (let i = 0; i < 2; i++) document.querySelectorAll(".wk-step")[1].click(); });
    eq(await inHand(), "3,3", "two quick presses are two slides, before the strip has moved");
    await box.click();
    await page.keyboard.type(note, { delay: 12 });
    await lands(3);
    eq([await box.inputValue(), await inHand()], [note, "3,3"], "the box does not change while they write in it");
    await page.keyboard.press("Enter");
    await page.waitForFunction(() => Object.keys((window.__db["w-20261226/w5-2"] || { notes: {} }).notes).length);
    eq([await page.evaluate(() => window.__heard), await page.evaluate(() => window.__db["w-20261226/w5-2"].notes)], [[note], { s03: note }], "all of it, about the slide they turned to");
    await page.evaluate(() => { document.activeElement.blur(); });
    await page.waitForFunction(() => !document.querySelector(".is-typing"));
    await lands(3);
    eq(await inHand(), "3,3", "the box is left, and the page stays on that slide");
    await page.evaluate(() => { for (let i = 0; i < 5; i++) document.querySelectorAll(".wk-step")[1].click(); });
    eq(await inHand(), "8,8", "to the last one");
    await page.evaluate(() => { for (let i = 0; i < 2; i++) document.querySelector(".wk-notes .wk-jump").click(); });
    await page.waitForTimeout(120);
    eq([await inHand(), await box.inputValue()], ["3,3", note], "a note in the list opens its slide the same way, and a second press changes nothing");
    await lands(3);
    await page.evaluate(() => {
      const strip = document.querySelector(".wk-strip"), six = strip.children[5];
      document.querySelectorAll(".wk-step")[1].click();
      strip.dispatchEvent(new WheelEvent("wheel", { deltaX: 40 }));
      strip.scrollBy({ left: six.getBoundingClientRect().left + six.offsetWidth / 2 - strip.getBoundingClientRect().left - strip.offsetWidth / 2, behavior: "auto" });
    });
    await lands(6);
    eq(await inHand(), "6,6", "whoever moves the strip by hand is followed");
    if (label === "phone") {                                                                       // the slides get small under the tap, and the strip is still on its way
      const late = await page.evaluate(async () => {
        const wait = (ms) => new Promise((r) => setTimeout(r, ms)), box = () => document.querySelector(".wk-ask textarea"), seen = [];
        for (const gap of [70, 100, 130]) {
          for (let i = 0; i < 2; i++) document.querySelectorAll(".wk-step")[gap === 100 ? 1 : 0].click();
          const n = /\d+/.exec(document.querySelector(".wk-count").innerText)[0] - 1;
          await wait(gap);
          box().focus();
          let off = 0, frames = 0;
          for (let i = 0; i < 40; i++) {
            await new Promise(requestAnimationFrame);
            const a = document.querySelector(".wk-strip").getBoundingClientRect(), b = document.querySelector(".wk-strip").children[n].getBoundingClientRect();
            if (Math.abs(b.left + b.width / 2 - a.left - a.width / 2) > b.width * 0.05) { off++; frames = i + 1; }
          }
          seen.push(frames);
          box().blur();
          await wait(900);
        }
        return seen;
      });
      eq(late.map((n) => n > 4 ? n + " frames" : "at once"), ["at once", "at once", "at once"], "the box is tapped on the way: the strip stands at that slide");
    }
  });
  if (realEngine) await scenario(`${label}: the week: a note changes the slide while it is typed, Claude does what takes thought, one tap sends the answer`, viewport, async (page) => {
    await page.addInitScript(() => { window.__onNote = (note, asked) => (window.__asked = asked) && (/الهامش/.test(note) ? { change: { place: { "headline-2": { x: 60 } } } } : /أطول|كلها/.test(note) ? { change: { headline: /أطول/.test(note) && /<because>.*limit is 6/.test(asked) ? "أدوات ==مجانية== لكل مصمم مبتدئ" : "أدوات ==مجانية== لكل مصمم لسه بيبدأ من البيت" } } : /سؤال/.test(note) ? { change: { title: "أداة ==الكتابة==؟" } } : /أقصر/.test(note) ? { change: { cta: "احفظ اول بوست!!" } } : { chat: true }); });
    const open = async (mock) => { await page.goto(base + "/week-live.html?mock=" + mock + "#w5-2"); await page.waitForSelector(".wk-post"); await page.waitForFunction(() => !document.querySelector(".is-loading")); };
    const slide = (n) => page.locator(".wk-strip > figure").nth(n - 1), state = (where = ".wk-ask") => page.locator(where + " .wk-state");
    const high = () => slide(1).evaluate((f) => { const a = f.querySelector(".ui-frame").getBoundingClientRect(), b = f.querySelector('[data-slot="headline"]').getBoundingClientRect(); return Math.round((b.top - a.top) / a.width * 1080); });
    const stands = async (want, what) => { for (let i = 0; i < 40 && await high() !== want; i++) await page.waitForTimeout(50); eq(await high(), want, what); };
    const done = (where) => state(where).getByText("اتعدّلت.").waitFor({ timeout: 8000 });
    const go = async (n) => { for (let i = 1; i < n; i++) { await page.locator(".wk-step").nth(1).click(); await page.waitForFunction((want) => document.querySelector(".wk-count").innerText.includes(want + " من"), i + 1); } };
    await open("week");
    const was = await high();
    await page.locator(".wk-ask textarea").click();
    if (label === "phone") {
      const low = await page.evaluate(() => [document.querySelector(".wk-ask textarea").getBoundingClientRect().bottom, document.querySelector(".wk-strip .wk-pic").getBoundingClientRect().height]);
      if (low[0] > 400 || low[1] < 200) throw new Error("the keyboard covers the box, or the slide above it is too small: " + low);
    }
    await page.keyboard.type("نزّل العنوان شوية");
    await page.waitForSelector(".wk-strip > .is-new");                                           // nothing was pressed yet
    await page.waitForTimeout(200);
    const now = await high();
    if (now - was < 14 || now - was > 60) throw new Error(`the title went from ${was} to ${now}`);
    eq(await page.evaluate(() => Object.keys(window.__db).length ? window.__db["w-20261226/w5-2"].made || [] : []), [], "a note in the making is not an answer yet");
    await page.keyboard.press("Enter");
    await done();
    eq(await page.locator(".wk-notes li").allInnerTexts().then((all) => all.map((x) => x.replace(/\s+/g, " "))), ["سلايد 1 نزّل العنوان شوية"], "what was done is listed");
    if (label === "phone") await page.waitForFunction(() => !document.querySelector(".is-typing"));
    await state().getByText("كانت إزاي؟").click();
    await page.waitForFunction(() => !document.querySelector(".wk-strip > .is-new"));
    await stands(was, "the slide as it was");
    await state().getByText("بقت إزاي؟").click();
    await page.waitForSelector(".wk-strip > .is-new");
    await stands(now, "and as it is");
    // Words that the export would refuse never stand on the slide: Claude hears the rule once, and after that they do.
    const headline = () => slide(1).locator('[data-slot="headline"]').innerText().then((x) => x.replace(/\s+/g, " ").trim()), before = await headline();
    await page.locator(".wk-ask textarea").fill("خلي العنوان أطول");
    await page.keyboard.press("Enter");
    await state().getByText("اتعدّلت على قد المكان الفاضي.").waitFor({ timeout: 8000 });
    eq(await headline(), "أدوات مجانية لكل مصمم مبتدئ", "the answer that keeps to the rule");
    eq(await page.evaluate(() => /<limits>(.*)<\/limits>/.exec(window.__asked)[1].match(/than [^.]*?\d+/g).map((x) => +x.match(/\d+$/)[0])), [6, 12], "how much a cover holds");
    if (label === "phone") await page.waitForFunction(() => !document.querySelector(".is-typing"));
    await state().getByText("رجّعها").click();
    await page.locator(".wk-ask textarea").fill("اكتب الجملة دي كلها");
    await page.keyboard.press("Enter");
    await state().getByText(/عدد كلمات عنوان الغلاف.*8.*والحد الأقصى.*6.*غيّر ملاحظتك/).waitFor({ timeout: 8000 });
    eq(await headline(), before, "nothing changed");
    // Neither does a place that it would refuse: a line that stands at the margin already.
    await page.locator(".wk-ask textarea").fill("خلي السطر التاني يدخل في الهامش");
    await page.keyboard.press("Enter");
    await state().getByText(/^مفيش مكان ليها هنا/).waitFor({ timeout: 8000 });
    await page.locator(".wk-ask textarea").fill("");
    if (label === "phone") await putAway(page);
    await go(4);
    await page.locator(".wk-ask textarea").fill("خلي العنوان سؤال");
    await page.keyboard.press("Enter");
    await done();
    eq(await slide(4).locator(".f-title").innerText().then((x) => x.replace(/\s+/g, " ").trim()), "أداة الكتابة؟", "Claude's words stand on the slide");
    await page.locator(".wk-words textarea").fill("خلي السطر الأخير أقصر");
    await page.keyboard.press("Enter");
    await done(".wk-words");
    eq(await page.locator(".wk-caption mark").allInnerTexts(), ["أول بوست!"], "the new words of the caption, spelled as the last check wants them");
    const [says, is] = await page.evaluate(() => [document.querySelector(".wk-words .wk-small").textContent.match(/\((\d+) /)[1], Array.from(document.querySelector(".wk-words .wk-caption").textContent.replace(/[\u2066-\u2069\u200e\u200f]/g, "")).length]);
    eq(+says, is, "and its length");
    await page.locator(".wk-ask textarea").fill("عايز صورة غير دي");
    await page.keyboard.press("Enter");
    await state().getByText("ابعتها دلوقتي").click();
    await state().getByText("وصلت لـClaude.").waitFor();
    const first = await page.evaluate(() => window.__sent);
    eq([first.length, /^- سلايد 4: عايز صورة غير دي$/m.test(first[0].text), /\] w5-2=edit\+[a-z0-9]+$/.test(first[0].text)], [1, true, true], "that note is in the chat: " + first[0].text);
    await page.locator(".wk-notes li").nth(2).locator(".wk-drop").click();                        // they changed their mind about it
    if (label === "phone") await putAway(page);
    await page.locator(".wk-bar button").click();
    await page.waitForSelector(".wk-card");
    eq(await page.locator('.wk-card[data-slot="w5-2"] .wk-tag').innerText(), "اتعدّل", "the cover says it was changed");
    await page.locator(".wk-bar button").click();
    await page.waitForSelector(".wk-said");
    const [all, row] = await page.evaluate(() => [window.__sent[1], window.__db["w-20261226/w5-2"]]), last = all.text.split("\n").pop();
    eq([all.threadId, /^\[2026-12-26 #2\] w5-1=ok w5-2=ok\+[a-z0-9]+$/.test(last), parseInt(last.split("+")[1], 36) === row.at], ["t1", true, true], "the answer names the change in the page's data: " + all.text);
    eq([row.ok, row.made.map((m) => m.key), row.made[1].change], [true, ["s01", "s04", "caption"], { slides: { s04: { title: "أداة ==الكتابة==؟" } } }], "the data the chat reads");
    if (await sideways(page) > 1) throw new Error("the covers are wider than the screen");
    // The same page for somebody who may only look at it: nothing is written to its data, so the copied answer carries the change itself.
    await forget(page);
    await page.addInitScript(() => Object.defineProperty(navigator, "clipboard", { value: { writeText: async (text) => { window.__copied = text; } } }));
    await open("week,viewer");
    await page.locator(".wk-ask textarea").fill("نزّل العنوان شوية");
    await page.keyboard.press("Enter");
    await done();
    if (label === "phone") await page.waitForFunction(() => !document.querySelector(".is-typing"));
    await page.locator(".wk-bar button").click();
    await page.waitForSelector(".wk-card");
    await page.locator(".wk-bar button").click();
    await page.waitForFunction(() => window.__copied);
    const lines = (await page.evaluate(() => window.__copied)).split("\n"), said = JSON.parse(lines.pop());
    eq([Object.keys(said), said["w5-2"].made.map((m) => [m.key, m.note, m.change]), parseInt(lines.pop().split("+")[1], 36)],
      [["w5-2"], [["s01", "نزّل العنوان شوية", { slides: { s01: { visual: { place: { headline: { y: row.made[0].change.slides.s01.visual.place.headline.y } } } } } }]], said["w5-2"].at], "the copied answer");
    // Two devices at once: what is done on the computer comes in while a note is written here, and neither takes anything from the other.
    await forget(page);
    await open("week");
    await page.locator(".wk-ask textarea").fill("نزّل العنوان شوية");
    await page.keyboard.press("Enter");
    await done();
    await page.waitForFunction(() => window.__db["w-20261226/w5-2"]);
    await page.locator(".wk-ask textarea").fill("عايز صورة غير دي");
    await page.evaluate(() => {
      const { v } = window.__db["w-20261226/w5-2"], at = Date.now(), change = { slides: { s04: { title: "من الكمبيوتر" } } };
      window.__write("w-20261226/w5-2", { v, ok: false, notes: {}, at, by: "computer", read: {}, made: [{ key: "s04", note: "غيّر العنوان", change, at, by: "computer" }] });
    });
    await page.waitForFunction(() => document.querySelectorAll(".wk-notes li.is-done").length === 2);
    eq([await page.locator(".wk-ask textarea").inputValue(), await slide(4).locator(".f-title").innerText()], ["عايز صورة غير دي", "من الكمبيوتر"], "both are on the page");
    await page.waitForFunction(() => { const r = window.__db["w-20261226/w5-2"]; return r.made.length === 2 && r.notes.s01; });
    eq(await page.evaluate(() => window.__db["w-20261226/w5-2"].made.map((m) => m.key)), ["s01", "s04"], "and in its data");
    // Opened again and sent at once: the page hears first what was done on the computer since, and they see it before anything goes.
    if (label === "phone") await putAway(page);
    await page.locator(".wk-bar button").click();
    await page.waitForSelector(".wk-card");
    const one = page.locator('.wk-card[data-slot="w5-1"]'), tick = one.locator('[data-v="ok"]');
    await page.evaluate(() => {
      const rows = JSON.parse(sessionStorage.getItem("mock-db")), week = JSON.parse(document.getElementById("cs-week").textContent), { v } = week.posts.find((p) => p.slot === "w5-1");
      const at = Date.now(), change = { slides: { s01: { headline: "من الكمبيوتر" } } };
      rows["w-20261226/w5-1"] = { v, ok: false, told: "ok", round: week.round, notes: {}, at, by: "computer", read: {}, made: [{ key: "s01", note: "غيّر العنوان", change, at, by: "computer" }] };
      sessionStorage.setItem("mock-db", JSON.stringify(rows));
    });
    await page.addInitScript(() => { window.__late = 1500; });
    await page.reload();
    await page.waitForSelector(".wk-card");
    eq([await one.locator(".wk-tag").count(), await tick.getAttribute("aria-pressed")], [0, "true"], "not here yet");
    await page.locator(".wk-bar button").click();
    await page.locator(".ui-toast").getByText("في حاجة اتغيّرت دلوقتي.").waitFor();
    eq([await page.evaluate(() => window.__sent.length), await one.locator(".wk-tag").innerText(), await tick.getAttribute("aria-pressed")], [0, "اتعدّل", "false"], "it is shown, and nothing was sent");
    await page.locator(".wk-bar button").click();
    await page.waitForSelector(".wk-said");
    eq(await page.evaluate(() => /\] w5-1=back w5-2=edit\+/.test(window.__sent[0].text)), true, "the tick from before is not for this");
  });
}

await browser.close();
server.close();
fs.rmSync(out, { recursive: true, force: true });
if (failed) { console.error(`\n${failed} scenario(s) failed:\n` + errors.join("\n")); process.exit(1); }
console.log("\nall scenarios passed");
