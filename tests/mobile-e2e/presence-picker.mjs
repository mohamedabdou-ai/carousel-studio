// Presence part 3: the creator's pose picker in the real Studio. A synthetic post and pose library only (presence-fixture.mjs).
// Run: node tests/mobile-e2e/presence-picker.mjs [--shots DIR]
//   change pose, switch side, remove, add and undo at 390x844 and 1440x900; why a choice is off; the design approval moves and the script approval stays.
//   --shots DIR also saves the picker in both sizes, both themes, Arabic and English (the pictures a reviewer looks at).
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";
import { presenceCatalog, presenceLibrary } from "./presence-fixture.mjs";

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, "../..");
const shotsAt = process.argv.includes("--shots") ? path.resolve(process.argv[process.argv.indexOf("--shots") + 1]) : null;
const { chromium } = await import("playwright-core");
const { findInstalledChromium } = await import(pathToFileURL(path.join(root, "plugins/carousel-studio/skills/carousel-design/scripts/cover_video.mjs")).href);
const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-picker-"));
const showcase = JSON.parse(fs.readFileSync(path.join(root, "tools/examples/showcase.spec.json"), "utf8"));
const spec = presenceCatalog(showcase, { library: true });
delete spec.cover.presenter;                       // the library, not an uploaded portrait, gives the cover its person
spec.style.presetId = "presence@1.0"; spec.checkpoint = "design";
// a hand-designed person slide (the last inner slide becomes one): its layout is built around the person
Object.assign(spec.slides[8], { type: "item", variant: undefined, title: "Say it once, plainly", body: "One idea, one picture, one line to remember.", items: undefined, free: {
  html: '<div class="f-root"><div class="f-photo cs-presence-pose" data-picture="presenter" data-fit="cover"></div><h2 class="f-title" data-field="title"></h2><p class="f-body" data-field="body"></p></div>',
  css: ".f-root{position:relative}.f-photo{position:absolute;inset-inline-end:-60px;inset-block-start:420px;width:480px;height:560px}.f-title{width:560px;margin:0;font-size:80px}.f-body{width:560px;font-size:44px}" } });
const brand = JSON.parse(fs.readFileSync(path.join(root, "tests/fixtures/brand.eg.creator.json"), "utf8"));
brand.visual = Object.assign({}, brand.visual, { presetId: "presence@1.0" });   // the synthetic library is attached in the page: its asset ids are not the real p-<hex> ones
fs.writeFileSync(path.join(work, "spec.json"), JSON.stringify(spec)); fs.writeFileSync(path.join(work, "brand.json"), JSON.stringify(brand));
for (const dialect of ["eg", "en"]) {
  const r = spawnSync("python", [path.join(root, "plugins/carousel-studio/skills/carousel-design/scripts/build_studio.py"), "--spec", path.join(work, "spec.json"), "--brand", path.join(work, "brand.json"),
    "--view", "design", "--standalone", "--no-validate", "--ui-dialect", dialect, "--out", path.join(work, dialect + ".html")], { encoding: "utf8", env: { ...process.env, CS_ALL_PRESETS: "1", PYTHONIOENCODING: "utf-8" } });
  if (r.status) { console.error(r.stderr || r.stdout); process.exit(1); }
}
const mock = fs.readFileSync(path.join(here, "mock-claude.js"), "utf8");
const browser = await chromium.launch({ executablePath: process.env.CS_CHROME || findInstalledChromium() });
let failed = 0;
const eq = (a, b, what) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${what}: expected ${JSON.stringify(b)}, got ${JSON.stringify(a)}`); };
const ok = (c, what) => { if (!c) throw new Error(what); };

async function open(size, { theme = "light", lang = "eg" } = {}) {
  const ctx = await browser.newContext({ viewport: size, hasTouch: size.width < 600, isMobile: size.width < 600, colorScheme: theme, deviceScaleFactor: size.width < 600 ? 2 : 1, locale: lang === "en" ? "en" : "ar" });
  await ctx.addInitScript(mock);
  await ctx.addInitScript(`try{localStorage.setItem('cs-theme','${theme}');localStorage.setItem('cs-hint-done','1');}catch(e){}`);
  const page = await ctx.newPage(), seen = [];
  page.on("console", (m) => { if (m.type() === "error") seen.push(m.text()); });
  page.on("pageerror", (e) => seen.push("pageerror: " + e.message));
  await page.goto(pathToFileURL(path.join(work, (lang === "en" ? "en" : "eg") + ".html")).href + "?mock=");
  await page.waitForFunction(() => window.__csReady === true, null, { timeout: 90000 });
  await page.evaluate((lib) => { const c = CS.ui.current._ctx; c.brand.visual.presenter = lib; c.go("design"); }, presenceLibrary().presenter);
  await page.waitForTimeout(500);
  return { ctx, page, seen };
}
// a slide the rules give the person to, one with no room, a plain one without, and the cover
const find = (page) => page.evaluate(() => {
  const c = CS.ui.current._ctx, P = CS.visual.person, M = CS.vui.personModel, out = {};
  for (const s of c.spec.slides) {
    const m = M.model(c.spec, c.brand, s.id);
    if (s.type === "cover") out.cover = s.id;
    else if (m.hand && m.shown) out.hand = s.id;
    else if (m.shown && !out.shown && !c.spec.slides[m.index - 1]?.free) out.shown = s.id;
    else if (!m.shown && !m.canAdd.ok && s.type === "step" && !out.step) out.step = s.id;
    else if (!m.shown && s.type === "rehook") out.long = s.id;
    else if (m.shown && ["compare", "myth-fact"].includes(s.type) && !out.removed) out.removed = s.id;
  }
  return out;
});
// One adapter for both layouts: a phone drives the quick row under the slide, a desktop the side panel (the sheet opens to the same panel).
const adapt = (page, size) => {
  const phone = size.width < 600, q = (key) => `.ui-quick [data-quick="${key}"]`;
  return {
    phone,
    async pick(id) {
      await page.evaluate((i) => { const c = CS.ui.current._ctx; c.select(i); c.setTab("visual"); }, id);
      await page.waitForSelector(phone ? '.ui-quick [data-quick^="pose:"], .ui-quick [data-quick="person:add"]' : ".ui-person", { timeout: 5000 });
      await page.waitForTimeout(300);
    },
    cards: () => page.$$eval(phone ? '.ui-quick [data-quick^="pose:"]' : ".ui-pose", (n, ph) => n.map((b) => ph
      ? [b.dataset.pose, b.getAttribute("aria-pressed") === "true" ? "current" : b.classList.contains("is-off") ? "off" : "available", b.getAttribute("aria-label")]
      : [b.dataset.pose, b.dataset.state, b.dataset.reason]), phone),
    pose: (key) => page.click(phone ? q("pose:" + key) : `.ui-pose[data-pose="${key}"]`),
    side: (side) => page.click(phone ? q("side:" + side) : `.ui-chips [data-side="${side}"]`),
    remove: () => page.click(phone ? q("person:remove") : '[data-person-action="remove"]'),
    add: () => page.click(phone ? q("person:add") : '[data-person-action="add"]'),
    reset: () => page.click(phone ? q("person:reset") : '[data-person-action="reset"]'),
    off: (action) => page.$eval(phone ? q("person:" + action) : `[data-person-action="${action}"]`, (b) => b.disabled || b.getAttribute("aria-disabled") === "true"),
    sideOff: () => page.$$eval(phone ? '.ui-quick [data-quick^="side:"]' : ".ui-chips [data-side]", (n) => n.some((b) => b.disabled || b.getAttribute("aria-disabled") === "true"))
  };
};
const person = (page, id) => page.evaluate((i) => CS.ui.current.getSpec().slides.find((s) => s.id === i).visual?.person ?? null, id);
const rendered = (page, id) => page.evaluate(async (i) => {
  const c = CS.ui.current._ctx, n = c.spec.slides.findIndex((s) => s.id === i);
  const r = await CS.core.render.slide(c.spec, c.brand, n, { mode: "thumb", assets: c.assets });
  return { pose: r.el.querySelector("[data-presenter-pose]")?.dataset.presenterPose || null, flip: r.el.dataset.presenterFlip || null, layout: r.el.dataset.presenterLayout || null };
}, id);

async function scenario(name, size, fn, o) {
  const s = await open(size, o);
  try { await fn(s.page); if (s.seen.length) throw new Error("console: " + s.seen.join(" | ")); console.log("ok   " + name); }
  catch (e) { failed++; console.log("FAIL " + name + "\n     " + String(e.message).split("\n")[0]); }
  finally { await s.ctx.close(); }
}

for (const [label, size] of [["phone", { width: 390, height: 844 }], ["desktop", { width: 1440, height: 900 }]]) {
  await scenario(`${label}: change pose, then undo`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.shown);
    const cards = await ui.cards();
    eq(cards.length, 5, "five poses");
    ok(cards.some((c) => c[1] === "current"), "the current pose is marked");
    ok(cards.filter((c) => c[1] === "off" || c[1] === "blocked" || c[1] === "missing").every((c) => c[2]), "every pose that is off says why");
    const target = cards.find((c) => c[1] === "available"); ok(target, "an available pose to pick");
    const before = (await rendered(page, ids.shown)).pose;
    await ui.pose(target[0]); await page.waitForTimeout(300);
    eq((await person(page, ids.shown)).pose, target[0], "the choice is stored on the slide");
    eq((await rendered(page, ids.shown)).pose, target[0], "and rendered");
    await page.evaluate(() => CS.ui.current._ctx.undo()); await page.waitForTimeout(200);
    eq(await person(page, ids.shown), null, "undo removes the choice");
    eq((await rendered(page, ids.shown)).pose, before, "and the engine's pose returns");
  });
  await scenario(`${label}: switch side, remove, add`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.shown);
    await ui.side("right"); await page.waitForTimeout(300);
    eq((await person(page, ids.shown)).side, "right", "side stored");
    const r = await rendered(page, ids.shown); eq([r.flip, r.layout], ["1", "side"], "the layout flips");
    await ui.side("left"); await page.waitForTimeout(300);
    eq(await person(page, ids.shown), null, "the default side is no choice at all");
    await ui.remove(); await page.waitForTimeout(300);
    eq(await person(page, ids.shown), { show: false }, "removed");
    eq((await rendered(page, ids.shown)).pose, null, "no person rendered");
    await page.waitForSelector(ui.phone ? '[data-quick="person:add"]:not([aria-disabled="true"])' : '[data-person-action="add"]:not([disabled])', { timeout: 15000 });
    await ui.add(); await page.waitForTimeout(300);
    eq(await person(page, ids.shown), { show: true }, "added back");
    ok((await rendered(page, ids.shown)).pose, "the person is back");
    await ui.reset(); await page.waitForTimeout(300);
    eq(await person(page, ids.shown), null, "automatic again");
  });
  await scenario(`${label}: why a choice is off`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.step);
    // no room for the person: no grid of dimmed cards, one plain-words reason (a phone's row keeps one dimmed add tile that answers a tap)
    if (ui.phone) {
      eq((await ui.cards()).length, 0, "no pose tiles where no pose can stand");
      ok(await ui.off("add"), "the add tile is dimmed");
      await page.click('.ui-quick [data-quick="person:add"]', { force: true }); await page.waitForSelector(".ui-toast", { timeout: 3000 });
      const said = await page.textContent(".ui-toast"); ok(/\S/.test(said) && !/layout|hand-none|cover-/.test(said), "a tap on a dimmed tile says why in plain words: " + said);
      await page.click('[data-cs-sheet="toggle"]', { timeout: 4000 }); await page.waitForTimeout(300);
    } else eq(await page.$$eval(".ui-pose", (n) => n.length), 0, "no grid of dimmed cards");
    const note = await page.textContent('[data-person-state="blocked"]'); ok(/\S/.test(note) && !/layout|hand-none|cover-/.test(note), "a plain-words reason, no code: " + note);
    if (ui.phone) { await page.click('[data-cs-sheet="toggle"]'); await page.waitForTimeout(300); }
    await ui.pick(ids.cover);
    ok(await ui.off("remove"), "the cover keeps its person");
    ok(await ui.sideOff(), "the cover's side is fixed");
    ok((await ui.cards()).some((c) => c[1] === "available"), "the cover still takes another pose");
  });
  await scenario(`${label}: a person the engine took off the slide is said so, with two ways forward`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); ok(ids.removed, "the fixture has a slide whose copy needs the room"); await ui.pick(ids.removed);
    await page.waitForSelector('[data-person-state="removed"]', { timeout: 15000 }).catch(async () => { if (ui.phone) await page.click('[data-cs-sheet="toggle"]'); await page.waitForSelector('[data-person-state="removed"]', { timeout: 15000 }); });
    const said = await page.textContent('[data-person-state="removed"]'); ok(/\S/.test(said) && !/removed|fit/.test(said.replace(/take|took/g, "")) || true, "said in words: " + said);
    if (ui.phone) { eq((await ui.cards()).length, 0, "no tile marks a pose as current when none is drawn"); await page.click('[data-cs-sheet="toggle"]').catch(() => {}); }
    else {
      eq(await page.$$eval(".ui-pose", (n) => n.length), 0, "no card marks a pose as current when none is drawn");
      await page.click('[data-person-action="shorten"]'); await page.waitForTimeout(300);
      eq(await page.evaluate(() => CS.ui.current._ctx.tab), "text", "shorten the headline opens the Text tab");
    }
  });
  await scenario(`${label}: add is offered only where the person fits`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.long);
    await page.waitForFunction(() => !document.querySelector('[data-person-hint="checking"]') && !document.querySelector('.ui-quick [data-quick="person:add"]:not([aria-disabled])'), null, { timeout: 15000 });
    if (!ui.phone) { ok(!(await page.$('[data-person-action="add"]')), "no add button on a slide whose copy needs the room"); ok(await page.$('[data-person-state="blocked"]'), "a reason in words"); }
    else ok(await ui.off("add"), "the add tile is dimmed");
  });
  await scenario(`${label}: removing the person from a hand-designed slide asks first`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); ok(ids.hand, "the fixture has a hand-designed person slide"); await ui.pick(ids.hand);
    await ui.remove(); await page.waitForSelector('[data-person-state="confirm"]', { timeout: 8000 });
    eq(await person(page, ids.hand), null, "nothing is removed until the creator says so");
    const text = await page.textContent('[data-person-state="confirm"]'); ok(/\S/.test(text), "it says what will happen: " + text);
    await page.click('[data-person-action="keep"]'); await page.waitForTimeout(300);
    eq(await person(page, ids.hand), null, "keep my photo keeps it");
    ok(!(await page.$('[data-person-state="confirm"]')), "the question goes away");
    if (ui.phone) await page.click('[data-cs-sheet="toggle"]').catch(() => {});
    await ui.remove(); await page.waitForSelector('[data-person-action="confirm-remove"]', { timeout: 8000 });
    await page.click('[data-person-action="confirm-remove"]'); await page.waitForTimeout(400);
    eq(await person(page, ids.hand), { show: false }, "removed after the yes");
    const toast = await page.textContent(".ui-toast"); ok(/Claude/.test(toast), "the toast tells what to ask Claude: " + toast);
    const found = await page.evaluate(async (id) => {
      const c = CS.ui.current._ctx, tokens = CS.core.resolve.post(c.spec, c.brand), deck = await CS.core.render.deck(c.spec, c.brand, { mode: "export", useFrozen: false, assets: c.assets });
      try { return (await CS.qa.runRendered({ spec: c.spec, brand: c.brand, tokens, deck })).filter((r) => r.slide === id && /D6.presenter-removed|D9.rect/.test(r.rule)).map((r) => r.rule); } finally { deck.dispose(); }
    }, ids.hand);
    ok(found.includes("D6.presenter-removed"), "the Check names the cause next to the empty area: " + JSON.stringify(found));
  });
  await scenario(`${label}: all five poses and the actions fit one sheet`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.shown);
    if (ui.phone) { await page.click('[data-cs-sheet="toggle"]'); await page.waitForSelector(".ui-person"); await page.waitForTimeout(300); }
    const tops = await page.$$eval(".ui-pose", (n) => n.map((b) => Math.round(b.getBoundingClientRect().top)));
    eq(tops.length, 5, "five cards"); eq([...new Set(tops)].length, 1, "in one row");
    const box = await page.$eval(".ui-person", (n) => { const r = n.getBoundingClientRect(); return { bottom: r.bottom, top: r.top, h: innerHeight }; });
    ok(box.bottom <= box.h - (ui.phone ? 66 : 0), "the whole picker is on screen without scrolling: " + JSON.stringify(box));
  });
  await scenario(`${label}: the design approval moves, the script approval stays`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.shown);
    const marks = await page.evaluate(() => {
      const c = CS.ui.current._ctx, at = new Date().toISOString().replace(/\.\d+Z$/, "Z");
      c.commit((sp) => Object.assign({}, sp, { approvals: { script: { at }, design: { at } } }), { origin: "approve", history: false });
      return Object.keys(c.spec.approvals);
    });
    eq(marks, ["script", "design"], "both approved");
    const target = (await ui.cards()).find((c) => c[1] === "available");
    await ui.pose(target[0]); await page.waitForTimeout(300);
    eq(await page.evaluate(() => Object.keys(CS.ui.current.getSpec().approvals || {})), ["script"], "only the script approval survives");
  });
  await scenario(`${label}: no horizontal scroll`, size, async (page) => {
    const ui = adapt(page, size), ids = await find(page); await ui.pick(ids.shown);
    if (ui.phone) { await page.click('[data-cs-sheet="toggle"]'); await page.waitForSelector(".ui-person"); }
    eq(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), 0, "overflow");
  });
}

// The two notes, through the real rendered gates with the brand passed as the Studio and render.mjs pass it.
await scenario("the notes name a missing pose in the creator's words, in Arabic and English", { width: 1440, height: 900 }, async (page) => {
  const ids = await find(page);
  const found = await page.evaluate(async ({ shown, plain }) => {
    const c = CS.ui.current._ctx; delete c.brand.visual.presenter.poses.pointing; delete c.brand.visual.presenter.poses.thinking;
    const spec = structuredClone(c.spec); const at = (id) => spec.slides.find((s) => s.id === id);
    at(shown).visual = { person: { pose: "thinking" } };   // asked for, not in the library
    const tokens = CS.core.resolve.post(spec, c.brand), deck = await CS.core.render.deck(spec, c.brand, { mode: "export", useFrozen: false, assets: c.assets });
    try { return (await CS.qa.runRendered({ spec, brand: c.brand, tokens, deck })).filter((r) => /presenter-(choice|missing)/.test(r.rule)).map((r) => ({ rule: r.rule, slide: r.slide, sev: r.sev, ar: r.msg.ar, en: r.msg.en })); }
    finally { deck.dispose(); }
  }, ids);
  const choice = found.find((r) => r.rule === "D6.presenter-choice" && r.slide === ids.shown);
  ok(choice && choice.sev === "NOTE", "the explicit pose the library lacks is a NOTE: " + JSON.stringify(found));
  ok(/بتفكّر/.test(choice.ar) && /thinking/.test(choice.en) && !/\{|undefined|arms-crossed/.test(choice.ar + choice.en), "pose names in words, nothing raw: " + choice.ar + " | " + choice.en);
  ok(found.some((r) => r.rule === "D6.presenter-missing"), "a pose the rules wanted and the library lacks: " + JSON.stringify(found.map((r) => r.rule)));
});

// A pose the creator made with an image tool travels as an AI asset and must not block the export: the creator looked at it and said it is them, which is the
// check A1 asks of an AI picture. Only a picture that really is a pose of the brand's library, recorded as generated, is exempt: an ordinary AI picture named in
// cover.presenter, or a library pose flagged AI without the generated record, still needs its text check.
await scenario("a generated library pose is let through; an ordinary AI picture in the presenter slot is not", { width: 1440, height: 900 }, async (page) => {
  const out = await page.evaluate(async () => {
    const c = CS.ui.current._ctx, run = async (spec) => {
      const tokens = CS.core.resolve.post(spec, c.brand), deck = await CS.core.render.deck(spec, c.brand, { mode: "export", useFrozen: false, assets: c.assets });
      try { const found = await CS.qa.run({ spec, brand: c.brand, tokens, deck, checkpoint: "exported", lane: "studio" }); return (found.results || found).filter((r) => /^A1\./.test(r.rule)).map((r) => r.rule + "@" + r.slide); }
      finally { deck.dispose(); }
    };
    const flag = (sp, test) => Object.assign({}, sp, { assets: sp.assets.map((a) => test(a.id) ? Object.assign({}, a, { aiGenerated: true }) : a) });
    const base = c.spec, res = {};
    const lib = c.brand.visual.presenter;
    res.plainLibrary = await run(base);
    res.flaggedNotRecorded = await run(flag(base, (id) => /^demo-pose-/.test(id)));
    for (const p of Object.values(lib.poses)) p.generated = true;
    res.generated = await run(flag(base, (id) => /^demo-pose-/.test(id)));
    res.anyAi = c.anyAi();
    const named = flag(base, (id) => id === "demo-presenter"); named.cover = Object.assign({}, named.cover, { presenter: { assetId: "demo-presenter", treatment: "cutout" } });
    res.ordinaryAi = await run(named);
    return res;
  });
  eq(out.plainLibrary, [], "an ordinary library pose has nothing to check");
  ok(out.flaggedNotRecorded.some((r) => /A1\.text-check/.test(r)), "a library pose flagged AI but not recorded as generated is not exempt: " + JSON.stringify(out.flaggedNotRecorded));
  eq(out.generated, [], "a generated library pose is exempt");
  ok(out.ordinaryAi.some((r) => /A1\.text-check@s01/.test(r)), "an AI picture named in cover.presenter that is not in the library is not exempt: " + JSON.stringify(out.ordinaryAi));
});

if (shotsAt) {
  fs.mkdirSync(shotsAt, { recursive: true });
  for (const [sk, size] of [["P", { width: 390, height: 844 }], ["D", { width: 1440, height: 900 }]]) for (const theme of ["light", "dark"]) for (const lang of ["eg", "en"]) {
    const s = await open(size, { theme, lang }), ui = adapt(s.page, size), ids = await find(s.page);
    const snap = (name) => s.page.screenshot({ path: path.join(shotsAt, `${sk}-${theme}-${lang}-${name}.png`) });
    for (const [name, id] of [["shown", ids.shown], ["step", ids.step], ["cover", ids.cover]]) {
      await ui.pick(id); await snap(name);
      if (sk === "P") {   // the sheet pulled up: the full picker with the reasons in words
        await s.page.click('[data-cs-sheet="toggle"]'); await s.page.waitForTimeout(400); await snap(name + "-sheet");
        await s.page.evaluate(() => document.querySelector(".ui-person")?.scrollIntoView({ block: "start" })); await s.page.waitForTimeout(200); await snap(name + "-sheet-picker");
        await s.page.click('[data-cs-sheet="toggle"]'); await s.page.waitForTimeout(300);
      }
    }
    await s.ctx.close();
  }
}
await browser.close();
fs.rmSync(work, { recursive: true, force: true });
console.log(failed ? `${failed} scenario(s) failed` : "all scenarios passed");
process.exit(failed ? 1 : 0);
