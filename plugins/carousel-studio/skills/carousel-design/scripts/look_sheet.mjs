#!/usr/bin/env node
/*
 * look_sheet.mjs · the trait sheet a creator approves before a personal look is saved (CONTRACT 6.4a).
 *
 *   node look_sheet.mjs --brief FILE --brand FILE --out DIR [--spec FILE] [--dialect eg|gulf|levant|msa-white|en]
 *                       [--chromium PATH] [--format json|text]
 *
 * Before any picture is drawn, the whole brief is linted (preset_lint.py --look, the same validator the save uses) against the brand it will be saved into, and the
 * look is rendered on every slide type and variant the base preset styles (the matrix the CI runs for a preset): a BLOCK or FIX on any cell refuses, naming the slide
 * and the reason. The run is recorded in look-render.json, bound to this brief, this look and this brand's palette, fonts and locks; brand_io.py look-save needs it.
 *
 * One picture and one page: every trait with what was seen and what was chosen (and whether a setting carries it or only the base look can), what was
 * deliberately not taken (words, logos, photographs, illustrations, a signature device, any pixel), what could not be expressed, the weakest colour pair, and
 * a contact sheet of six slides in the base look and in the new one, the same slides in both, and a computed line on how much of the look is the base's own.
 * Nothing is saved: `brand_io.py look-save` does that, only after the creator says yes, with the `briefHash` this script prints (the whole brief as shown).
 *
 * The brief holds words about traits and opaque source letters. No image is read or written here, and none is copied: the six slides are the creator's own post
 * (--spec) or the shipped sample (data/look-sample.spec.json), rendered by the Studio engine in headless Chromium on loopback. Nothing leaves the machine.
 * Files in --out: trait-sheet.png (what the creator is shown), trait-sheet.html (the same page, images inline), trait-sheet.json (hashes), look-render.json (the run record).
 * Exit: 0 written, 2 the brief fails the lint or a cell of the matrix is blocked or the engine moved a value of the look, 64 usage, 65 bad data, 66 missing input, 70 internal.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { EXIT, LaneError, buildStudioPage, launchChromium, openStudio } from "./cover_video.mjs";
import { seen } from "./usage.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SKILL = path.resolve(HERE, "..");
const DIALECTS = ["eg", "gulf", "levant", "msa-white", "en"];
const USAGE = "usage: node look_sheet.mjs --brief FILE --brand FILE --out DIR [--spec FILE] [--dialect eg|gulf|levant|msa-white|en] [--chromium PATH] [--format json|text]";
const readJson = (file, what) => {
  if (!fs.existsSync(file)) throw new LaneError("E_USAGE", `${what} not found: ${file}`, EXIT.NOINPUT);
  try { return JSON.parse(fs.readFileSync(file, "utf8").replace(/^﻿/, "")); }
  catch (e) { throw new LaneError("E_SCHEMA", `${what} is not valid JSON (${e.message})`, EXIT.DATA); }
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fill = (tpl, params) => String(tpl).replace(/\{(\w+)\}/g, (m, k) => (k in params ? params[k] : m));

export function parseArgs(argv) {
  const known = { brief: "briefFile", out: "outDir", spec: "specFile", brand: "brandFile", dialect: "dialect", chromium: "chromium", format: "format" };
  const o = { dialect: "eg", format: "json" };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--help" || a === "-h") { o.help = true; continue; }
    if (!a.startsWith("--") || !(a.slice(2) in known)) throw new LaneError("E_USAGE", `unknown argument ${a}`, EXIT.USAGE);
    const v = argv[++i];
    if (v === undefined || v.startsWith("--")) throw new LaneError("E_USAGE", `missing value for ${a}`, EXIT.USAGE);
    o[known[a.slice(2)]] = v;
  }
  if (o.help) return o;
  if (!o.briefFile || !o.brandFile || !o.outDir) throw new LaneError("E_USAGE", "--brief, --brand and --out are required: the look is linted and rendered against the brand it will be saved into", EXIT.USAGE);
  if (!DIALECTS.includes(o.dialect)) throw new LaneError("E_USAGE", `--dialect takes one of ${DIALECTS.join(", ")}`, EXIT.USAGE);
  return o;
}

/** Six slides that show the look best: the cover, the closing slide, and the other types in the order the post has them. */
export function pickSlides(spec, count = 6) {
  const slides = spec.slides || [];
  if (slides.length <= count) return slides.map((s) => s.id);
  const picked = [slides[0].id], used = new Set([slides[0].type]);
  const last = slides[slides.length - 1];
  for (const s of slides.slice(1, -1)) { if (picked.length >= count - 1) break; if (!used.has(s.type)) { picked.push(s.id); used.add(s.type); } }
  for (const s of slides.slice(1, -1)) { if (picked.length >= count - 1) break; if (!picked.includes(s.id)) picked.push(s.id); }
  picked.push(last.id);
  return picked;
}

/** What a setting looked like in the base look, so the sheet can show "was, now". */
function baseValue(preset, p) {
  const v = p.split(".").reduce((n, k) => (n == null ? n : n[k]), preset);
  return Array.isArray(v) ? v.join(",") : v;
}

function chip(path, value, strings, lang, fonts) {
  const label = strings.labels.paths[path]?.[lang === "en" ? "en" : "ar"] || path;
  const text = (v) => {
    if (path.startsWith("roles.")) return `<i class="sw" style="background:${esc(v)}"></i><bdi dir="ltr">${esc(v)}</bdi>`;
    if (path.endsWith(".family")) return `<bdi dir="ltr">${esc(fonts[v] || v)}</bdi>`;
    const named = strings.labels.values[path]?.[v];
    if (named) return esc(named[lang === "en" ? "en" : "ar"]);
    return `<bdi dir="ltr">${esc(String(v).replace(",", "–"))}</bdi>`;
  };
  return { label, text };
}

export function sheetHtml({ brief, strings, lang, rows, preset, fonts, baseName, slides, contrast, gates, fontFamily }) {
  const S = (k, p) => fill(strings.sentences[k][lang], p || {});
  const sources = new Set(brief.references.map((r) => r.source));
  const p = { name: esc(brief.name), base: esc(baseName), n: brief.references.length, m: sources.size };
  const claimed = new Map(brief.traits.map((t) => [t.id, t]));
  const traitOrder = ["palette", "type", "density", "rhythm", "corners", "stroke", "texture"];
  const rtl = lang !== "en";
  const L = (id) => strings.labels.traits[id][lang === "en" ? "en" : "ar"];
  const setIds = traitOrder.filter((id) => (claimed.get(id).paths || []).length), keepIds = traitOrder.filter((id) => !setIds.includes(id));
  const tier = setIds.length === 1 && setIds[0] === "palette" ? "honestRecolour" : setIds.length <= 2 ? "honestLow" : setIds.length <= 4 ? "honestMid" : "honestHigh";
  const honest = S(tier, { set: setIds.length, total: traitOrder.length, names: esc(setIds.map(L).join(rtl ? "، " : ", ")), keep: esc(keepIds.map(L).join(rtl ? "، " : ", ")), base: esc(baseName) });
  const trows = traitOrder.map((id) => {
    const t = claimed.get(id);
    const paths = (t.paths || []);
    const seenIn = (t.sources || []).length ? `<div class="si">${esc(S("seenIn", { list: "" })).replace("", `<bdi dir="ltr">${(t.sources || []).join(", ")}</bdi>`)}${t.byRequest ? ` · <b>${esc(S("byRequest"))}</b>` : ""}</div>` : "";
    const chips = paths.map((path) => {
      const c = chip(path, brief.overrides[path], strings, lang, fonts), was = baseValue(preset, path);
      const wasText = was === undefined ? "" : `<span class="was">${c.text(Array.isArray(was) ? was.join(",") : was)}</span><span class="arrow">${rtl ? "←" : "→"}</span>`;
      return `<span class="chip"><b>${esc(c.label)}</b>${wasText}<span class="now">${c.text(brief.overrides[path])}</span></span>`;
    }).join("");
    const via = paths.length ? S("viaOverride") : S("viaBase", { base: esc(baseName) });
    return `<div class="tr"><div class="tn">${esc(strings.labels.traits[id][lang === "en" ? "en" : "ar"])}</div><div class="ts">${esc(t.seen)}${seenIn}</div>`
      + `<div class="tc"><div>${esc(t.chosen)}</div>${chips ? `<div class="chips">${chips}</div>` : ""}</div><div class="tv ${paths.length ? "set" : "base"}">${via}</div></div>`;
  }).join("");
  const notList = ["words", "logos", "photos", "illustrations", "devices", "pixels"].map((k) => `<li>${esc(strings.sentences.notTaken[k][lang])}</li>`).join("");
  const devices = brief.notTaken.devices.length
    ? `<p class="dv">${esc(S("devicesSome"))}</p><ul class="dl">${brief.notTaken.devices.map((d) => `<li>${esc(d.what)}</li>`).join("")}</ul>` : `<p class="dv">${esc(S("devicesNone"))}</p>`;
  const limits = [];
  if (!(claimed.get("corners").paths || []).length) limits.push(S("cornersLimit"));
  (brief.limits || []).forEach((l) => limits.push(`${strings.labels.traits[l.trait][lang === "en" ? "en" : "ar"]}: ${l.why}`));
  const limitsHtml = limits.length ? `<section class="box"><h2>${esc(S("limitsH"))}</h2><ul class="dl">${limits.map((l) => `<li>${esc(l)}</li>`).join("")}</ul></section>` : "";
  const row = (title, imgs) => `<div class="cr"><div class="cl">${esc(title)}</div><div class="cs">${imgs.map((src) => `<img alt="" src="${src}">`).join("")}</div></div>`;
  const worst = contrast.slice().sort((a, b) => a.ratio - b.ratio)[0];
  return `<!doctype html><html lang="${lang === "en" ? "en" : "ar"}" dir="${rtl ? "rtl" : "ltr"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(S("title", { name: brief.name }))}</title>
<style>
:root{--bg:#F1EEE8;--card:#FFFFFF;--ink:#1B1A17;--mute:#5E5A52;--line:#D9D4C9;--acc:${esc(brief.overrides["roles.accent"] || preset.roles.accent)}}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--ink)}
body{font:400 17px/1.6 ${fontFamily},"Segoe UI",Tahoma,sans-serif}
.sheet{width:1240px;padding:44px 44px 40px}
h1{font-size:42px;line-height:1.35;margin:0;font-weight:700}.sub{color:var(--mute);margin:6px 0 28px;font-size:19px}
h2{font-size:23px;line-height:1.4;margin:0 0 12px;font-weight:700}
.box{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:22px 26px;margin:0 0 18px}
.th,.tr{display:grid;grid-template-columns:150px 1fr 1.35fr 200px;gap:20px;align-items:start}
.th{color:var(--mute);font-size:15px;padding:0 0 8px;border-bottom:2px solid var(--ink)}
.tr{padding:14px 0;border-bottom:1px solid var(--line)}.tr:last-child{border-bottom:0}
.tn{font-weight:700}.ts{color:var(--mute)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}
.chip{display:inline-flex;align-items:center;gap:8px;background:var(--bg);border:1px solid var(--line);border-radius:999px;padding:3px 12px;font-size:15px}
.chip b{font-weight:600;color:var(--mute)}.chip .now{font-weight:700;display:inline-flex;align-items:center;gap:6px}.chip .was{display:inline-flex;align-items:center;gap:6px;color:var(--mute);text-decoration:line-through;text-decoration-thickness:1px}
.arrow{color:var(--mute)}.sw{display:inline-block;width:18px;height:18px;border-radius:50%;border:1px solid #0003}
.tv{font-size:15px;border-radius:999px;padding:3px 12px;justify-self:start;border:1px solid var(--line)}.tv.set{background:var(--ink);color:#fff;border-color:transparent}
.tv.base{background:transparent;color:var(--mute)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:18px}.two .box{margin:0 0 18px}
ul{margin:0;padding-inline-start:22px}li{margin:3px 0}.dv{margin:12px 0 4px;font-weight:600}.dl li{color:var(--ink)}
.cr{margin:0 0 16px}.cl{font-weight:700;margin:0 0 8px}.cs{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;direction:${rtl ? "rtl" : "ltr"}}
.cs img{width:100%;height:auto;display:block;border-radius:10px;border:1px solid var(--line)}
.honest{background:var(--card);border:1px solid var(--line);border-inline-start:6px solid var(--ink);border-radius:14px;padding:14px 20px;margin:0 0 18px;font-size:19px;font-weight:600}.si{font-size:14px;margin-top:4px;color:var(--mute)}.note{color:var(--mute);font-size:15px;margin:2px 0 0}.foot{margin:20px 0 0;font-size:19px;font-weight:600}
</style></head><body><div class="sheet">
<h1>${esc(S("title", { name: brief.name }))}</h1><div class="sub">${S("sub", p)}</div>
<div class="honest">${honest}</div>
<section class="box"><h2>${esc(S("traits"))}</h2><div class="th"><div>${esc(S("colTrait"))}</div><div>${esc(S("colSeen"))}</div><div>${esc(S("colChosen"))}</div><div></div></div>${trows}</section>
<div class="two"><section class="box"><h2>${esc(S("notTakenH"))}</h2><ul>${notList}</ul>${devices}</section>
<div>${limitsHtml}<section class="box"><h2>${esc(S("contrastH"))}</h2><div>${esc(S("contrastLine", { ratio: worst.ratio, floor: worst.floor }))}</div><div class="note">${esc(S("gatesLine", { cells: gates.cells }))}</div></section></div></div>
<section class="box"><h2>${esc(S("contactH"))}</h2>${row(S("rowBase", { base: baseName }), rows.base)}${row(S("rowLook", { name: brief.name }), rows.look)}</section>
<div class="foot">${esc(S("footer"))}</div></div></body></html>`;
}

/** The whole brief goes through the same validator and lint the save uses (preset_lint.py --look): a clean message in the brand's dialect and in English, never a stack trace. */
function lintBrief(o) {
  const py = process.platform === "win32" ? "python" : "python3";
  const r = spawnSync(py, [path.join(HERE, "preset_lint.py"), "--look", path.resolve(o.briefFile), "--brand", path.resolve(o.brandFile), "--dialect", o.dialect, "--format", "json"], { encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  let verdict;
  try { verdict = JSON.parse(r.stdout); } catch { throw new LaneError("E_SCHEMA", `the lint did not answer (${(r.stderr || "").trim().split("\n").slice(-1)[0]})`, EXIT.INTERNAL); }
  if (!verdict.ok) {
    const say = (verdict.say || []).join(" | "), en = (verdict.findings || []).slice(0, 4).map((f) => `${f.where}: ${f.message}`).join(" | ");
    throw new LaneError("E_BRIEF", `${say}${say && en ? " | " : ""}${en}`, EXIT.BLOCK);
  }
  return verdict;
}

export async function main(argv) {
  const o = parseArgs(argv);
  if (o.help) { process.stdout.write(USAGE + "\n"); return EXIT.OK; }
  const brief = readJson(o.briefFile, "the look brief"), brand = readJson(o.brandFile, "the brand");
  const verdict = lintBrief(o);
  const strings = readJson(path.join(SKILL, "data/look-sheet-strings.json"), "the sheet strings");
  const specFile = path.resolve(o.specFile || path.join(SKILL, "data/look-sample.spec.json"));
  const spec0 = readJson(specFile, "the spec");
  const matrixSpec = readJson(path.join(SKILL, "data/look-matrix.spec.json"), "the matrix spec");
  const ids = pickSlides(spec0);
  const presetDir = path.join(SKILL, "styles", brief.presetId);
  const preset = readJson(path.join(presetDir, "preset.json"), "the base preset");
  const registry = readJson(path.join(SKILL, "fonts/registry.json"), "the font registry");
  const fonts = Object.fromEntries(registry.families.map((f) => [f.id, f.family]));
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-look-sheet-"));
  const out = path.resolve(o.outDir);
  fs.mkdirSync(out, { recursive: true });
  let browser = null, studio = null;
  try {
    const studioFile = buildStudioPage({ specFile, brandFile: path.resolve(o.brandFile), outFile: path.join(work, "studio.html") });
    browser = await launchChromium({ chromium: o.chromium || process.env.CS_CHROME });
    studio = await openStudio({ browser, studioFile });
    const { page } = studio;
    await page.evaluate(([s, b]) => window.CS.automation.setSpec(s, b), [spec0, brand]);
    const shot = await page.evaluate(async ({ spec, matrix, brand, ids, preset, overrides }) => {
      const reg = CS.core.registry, version = reg.getPreset(preset).version, variants = reg.getPreset(preset).variants || {};
      async function pass(source, style, pick, round) {
        const s = JSON.parse(JSON.stringify(source));
        s.style = Object.assign({}, s.style, style, { presetId: preset + "@" + version }); if (!style.overrides) delete s.style.overrides;
        delete s.frozen;
        const cells = [];
        if (round !== undefined) s.slides.forEach((sl) => { const list = variants[sl.type] || []; if (list[round]) { sl.variant = list[round]; cells.push({ id: sl.id, type: sl.type, variant: list[round] }); } });
        const tokens = CS.core.resolve.post(s, brand);
        const deck = await CS.core.render.deck(s, brand, { mode: "export", useFrozen: false, slideIds: pick });
        const found = await CS.qa.runRendered({ spec: s, tokens, deck });
        const images = [];
        if (pick) for (const slide of deck.slides) { const c = await CS.paint.toCanvas(slide.el, { scale: 0.34, painter: "svg" }); images.push(c.toDataURL("image/png")); }
        deck.dispose();
        return { images, cells, findings: found.filter((f) => f.sev !== "NOTE").map((f) => ({ sev: f.sev, rule: f.rule, slide: f.slide || "", ar: f.msg.ar, en: f.msg.en })), adjustments: tokens.adjustments.map((a) => ({ path: a.path, reason: a.reason })),
          family: reg.fontCss("ibm-plex-sans-arabic") || "" };
      }
      const base = await pass(spec, {}, ids), look = await pass(spec, { overrides }, ids);
      const rounds = Math.max(1, ...Object.values(variants).map((v) => v.length)), matrixRuns = [];
      for (let r = 0; r < rounds; r++) matrixRuns.push(await pass(matrix, { overrides }, undefined, r));
      return { base, look, matrixRuns };
    }, { spec: spec0, matrix: matrixSpec, brand, ids, preset: brief.presetId, overrides: brief.overrides });
    const cells = [], failures = [];
    for (const run of shot.matrixRuns) {
      for (const c of run.cells) {
        const mine = run.findings.filter((f) => f.slide === c.id && (f.sev === "BLOCK" || f.sev === "FIX"));
        cells.push({ type: c.type, variant: c.variant, block: mine.filter((f) => f.sev === "BLOCK").length, fix: mine.filter((f) => f.sev === "FIX").length });
        mine.forEach((f) => failures.push({ cell: `${c.type}:${c.variant}`, sev: f.sev, rule: f.rule, reason: o.dialect === "en" ? f.en : f.ar }));
      }
      run.findings.filter((f) => !f.slide && (f.sev === "BLOCK" || f.sev === "FIX")).forEach((f) => failures.push({ cell: "deck", sev: f.sev, rule: f.rule, reason: o.dialect === "en" ? f.en : f.ar }));
    }
    const nudged = shot.matrixRuns.flatMap((r) => r.adjustments).concat(shot.look.adjustments).filter((a) => Object.prototype.hasOwnProperty.call(brief.overrides, a.path) && ["clamp", "contrast", "floor"].includes(a.reason));
    const blocks = shot.look.findings.filter((f) => f.sev === "BLOCK" || f.sev === "FIX");
    const summary = { ok: !failures.length && !nudged.length && !blocks.length, presetId: brief.presetId, slides: ids, cells: cells.length, failures: failures.slice(0, 12), nudged: nudged.slice(0, 5), dialect: o.dialect, out };
    if (!summary.ok) { process.stdout.write(JSON.stringify(summary) + "\n"); process.stderr.write("cs-error: E_GATE: the look is refused on the slides above (a blocking fault, or the engine had to move a value of the look); the sheet and the record are not made\n"); return EXIT.BLOCK; }
    const lang = o.dialect;
    const html = sheetHtml({ brief, strings, lang, rows: { base: shot.base.images, look: shot.look.images }, preset, fonts, baseName: (readJson(path.join(SKILL, "styles/index.json"), "styles index").presets.find((x) => x.id === brief.presetId)?.name[lang === "en" ? "en" : "ar"]) || brief.presetId,
      slides: ids, contrast: verdict.contrast, gates: { slides: ids.length, cells: cells.length }, fontFamily: `"${shot.look.family}"` });
    fs.writeFileSync(path.join(out, "trait-sheet.html"), html, "utf8");
    // Draw the page in the Studio's own page: its embedded fonts are the only place the Arabic faces are guaranteed to be.
    await page.setViewportSize({ width: 1240, height: 900 });
    await page.evaluate(async (markup) => {
      const doc = new DOMParser().parseFromString(markup, "text/html");
      document.querySelectorAll("style[data-sheet]").forEach((n) => n.remove());
      const style = doc.querySelector("style"); style.setAttribute("data-sheet", "1"); document.head.appendChild(document.importNode(style, true));
      document.documentElement.lang = doc.documentElement.lang; document.documentElement.dir = doc.documentElement.dir;
      document.body.replaceChildren(...Array.from(doc.body.childNodes).map((n) => document.importNode(n, true)));
      document.body.removeAttribute("class"); document.body.style.cssText = "margin:0;background:#F1EEE8";
      await document.fonts.ready;
    }, html);
    fs.writeFileSync(path.join(out, "trait-sheet.png"), await page.screenshot({ fullPage: true, type: "png" }));
    const record = { schemaVersion: 1, kind: "look-render", briefHash: verdict.briefHash, lookHash: verdict.lookHash, brandHash: verdict.brandHash, presetId: brief.presetId, presetVersion: preset.version,
      dialect: lang, cells, dialectFlags: 0, sheetSlides: ids };
    fs.writeFileSync(path.join(out, "look-render.json"), JSON.stringify(record, null, 2) + "\n", "utf8");
    const meta = { briefHash: verdict.briefHash, lookHash: verdict.lookHash, presetId: brief.presetId, name: brief.name, slides: ids, cells: cells.length, contrast: verdict.contrast, dialect: lang };
    fs.writeFileSync(path.join(out, "trait-sheet.json"), JSON.stringify(meta, null, 2) + "\n", "utf8");
    summary.files = ["trait-sheet.png", "trait-sheet.html", "trait-sheet.json", "look-render.json"];
    summary.briefHash = verdict.briefHash;
    if (studio.errors.length) summary.pageErrors = studio.errors.slice(0, 3);
    process.stdout.write(o.format === "text" ? `trait sheet: ${path.join(out, "trait-sheet.png")}\nbrief hash: ${summary.briefHash}\n` : JSON.stringify(summary) + "\n");
    return EXIT.OK;
  } finally {
    if (studio) await studio.close();
    if (browser) await browser.close();
    fs.rmSync(work, { recursive: true, force: true });
  }
}

if (import.meta.url === `file://${process.argv[1].replace(/\\/g, "/")}` || process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then((code) => { process.exitCode = code; }, (e) => {
    process.stderr.write(`cs-error: ${seen(e).code || "E_INTERNAL"}: ${e.message}\n`);
    process.exitCode = e.exit ?? EXIT.INTERNAL;
  });
}
