#!/usr/bin/env node
// V6c: offline 130 px contact strip; metadata comes from the supplied saved or preview plan, without a smell score.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { launchChromium, LaneError, EXIT } from "./cover_video.mjs";
import { loadSketch, readPlanJson as readSketchSpec } from "./plan.mjs";
import { seen } from "./usage.mjs";
const escape = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function contactHTML(renders, plan) {
  if (!Array.isArray(renders) || !renders.length || renders.length > 20) throw new LaneError("E_SCHEMA", "contact sheet needs 1-20 slide renders", EXIT.DATA);
  const byId = new Map((plan.slides || []).map((s) => [s.id, s.visual || {}]));
  const tiles = renders.map((r) => {
    const bytes = r.bytes ? Buffer.from(r.bytes) : fs.readFileSync(r.path);
    if (!bytes.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))) throw new LaneError("E_SCHEMA", "contact images must be PNG", EXIT.DATA);
    const v = byId.get(r.id) || {};
    return `<article><img alt="${escape(r.id)}" src="data:image/png;base64,${bytes.toString("base64")}"><div dir="ltr"><bdi dir="ltr">${escape(r.id)}</bdi></div>${[v.anchor?.kind || "none", v.recipe || "none", v.tone || "base"].map((s) => `<div dir="ltr"><bdi dir="ltr">${escape(s)}</bdi></div>`).join("")}</article>`;
  }).join("");
  return `<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'"><style>html,body{margin:0;background:#eee;color:#111}main{display:flex;gap:8px;padding:8px;width:max-content}article{width:130px;flex:none}img{display:block;width:130px;height:174px;object-fit:contain;background:#fff}article div{font:12px/18px monospace;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:center}</style></head><body><main>${tiles}</main></body></html>`;
}

export async function drawContact(renders, plan, out, { browser: supplied } = {}) {
  const html = contactHTML(renders, plan), browser = supplied || await launchChromium();
  let page, scratch;
  try {
    page = await browser.newPage({ viewport: { width: 16 + renders.length * 138 - 8, height: 262 }, deviceScaleFactor: 1 });
    await page.setContent(html);
    // Rasterise once at integer CSS pixels. Fractional object-fit scaling can differ between Chromium processes.
    await page.evaluate(async () => {
      for (const img of Array.from(document.images)) {
        await img.decode();
        const canvas = document.createElement("canvas"); canvas.width = 130; canvas.height = 174;
        const ctx = canvas.getContext("2d", { willReadFrequently: true });
        ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, 130, 174);
        ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
        const scale = Math.min(130 / img.naturalWidth, 174 / img.naturalHeight);
        const w = Math.max(1, Math.round(img.naturalWidth * scale)), h = Math.max(1, Math.round(img.naturalHeight * scale));
        ctx.drawImage(img, Math.round((130 - w) / 2), Math.round((174 - h) / 2), w, h);
        img.src = canvas.toDataURL("image/png");
        await img.decode();
      }
    });
    await page.evaluate(async () => {
      await document.fonts.ready;
      await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
    });
    const png = await page.locator("main").screenshot({ type: "png", animations: "disabled" });
    const target = path.resolve(out);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    scratch = fs.mkdtempSync(path.join(path.dirname(target), ".cs-contact-"));
    const tmp = path.join(scratch, "strip.png");
    fs.writeFileSync(tmp, png); fs.renameSync(tmp, target);
    return { path: target, bytes: png.length, slides: renders.length, tileWidth: 130, rows: ["kind", "recipe", "tone"] };
  } catch (e) {
    if (e instanceof LaneError) throw e;
    throw new LaneError("E_CONTACT", `contact sheet failed: ${e.message}`, EXIT.INTERNAL);
  } finally {
    if (page) await page.close();
    if (!supplied) await browser.close();
    if (scratch) fs.rmSync(scratch, { recursive: true, force: true });
  }
}

/* ---- the sketch before design: one image of the whole post, drawn from the spec alone (no slide render, no fonts loaded, no pictures) ------------------ */
const SKETCH_DIALECTS = ["eg", "gulf", "levant", "msa-white", "en"];
const DIGITS = { "arabic-indic": "٠١٢٣٤٥٦٧٨٩", persian: "۰۱۲۳۴۵۶۷۸۹" };

export function sketchHTML(spec, runtime, brand = null) {
  const { sketchModel, sketchSvg, strings } = runtime || loadSketch();
  const dialect = SKETCH_DIALECTS.includes(spec.locale?.dialect) ? spec.locale.dialect : "msa-white";
  const say = (key) => { const e = strings[key]; return e ? e[dialect] || e["msa-white"] || e.en || "" : ""; };
  const num = (n) => (DIGITS[spec.locale?.digits] ? String(n).replace(/\d/g, (d) => DIGITS[spec.locale.digits][d]) : String(n));
  const model = sketchModel(spec, brand);
  if (!model.slides.length || model.slides.length > 20) throw new LaneError("E_SCHEMA", "a sketch needs 1-20 slides", EXIT.DATA);
  const cols = model.slides.length <= 4 ? 2 : 3, rtl = dialect !== "en";
  const cells = model.slides.map((sl) => `<article><div class="art">${sketchSvg(sl, model)}</div><div class="cap"><div class="head"><b>${escape(num(sl.n))}</b><span>${escape(say("type." + sl.type) || say("sketch.type.unknown"))}</span></div>${sl.title ? `<p class="title" dir="auto">${escape(sl.title)}</p>` : ""}${sl.role && say(sl.role) ? `<p class="role">${escape(say(sl.role))}</p>` : ""}</div></article>`).join("");
  const width = 1080, gap = 28, pad = 44, cell = Math.floor((width - 2 * pad - (cols - 1) * gap) / cols), font = cols === 2 ? 34 : 27;
  const css = `html,body{margin:0;background:#EEF2EF}main{width:${width}px;box-sizing:border-box;padding:${pad}px;color:#11201A;font-family:"Readex Pro","Alexandria","Segoe UI",Tahoma,system-ui,sans-serif}
h1{margin:0 0 8px;font-size:${font + 12}px;line-height:1.35;font-weight:800}.sub{margin:0 0 ${pad - 8}px;font-size:${font}px;line-height:1.5;color:#384A42}
.grid{display:grid;grid-template-columns:repeat(${cols},${cell}px);gap:${gap}px}
article{background:#fff;border:2px solid #D3DCD7;border-radius:22px;padding:14px;box-sizing:border-box;--sk-bg:#F5F8F6;--sk-strong:#384A42;--sk-mid:#566860;--sk-faint:#BAC8C1;--sk-panel:#fff;--sk-accent:#0A6B50;--sk-pic:#E2E9E5;--sk-line:#BAC8C1}
.art svg{display:block;width:100%;height:auto}.cap{padding:14px 6px 6px}.head{display:flex;align-items:center;gap:12px}
.head b{display:grid;place-items:center;min-width:${font + 8}px;height:${font + 8}px;border-radius:99px;background:#0A6B50;color:#fff;font-size:${font - 6}px}
.head span{font-size:${font}px;font-weight:700}.cap .title{margin:10px 0 0;font-size:${font}px;line-height:1.5;font-weight:700;color:#11201A;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}.cap .role{margin:6px 0 0;font-size:${font - 5}px;line-height:1.5;color:#566860}`;
  return `<!doctype html><html lang="${rtl ? "ar" : "en"}" dir="${rtl ? "rtl" : "ltr"}"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><style>${css}</style></head><body><main><h1>${escape(say("sketch.chat.title"))}</h1><p class="sub">${escape(say("sketch.chat.sub"))}</p><section class="grid">${cells}</section></main></body></html>`;
}

export async function drawSketch(spec, out, { browser: supplied, runtime, brand = null } = {}) {
  const html = sketchHTML(spec, runtime, brand), browser = supplied || await launchChromium();
  let page;
  try {
    page = await browser.newPage({ viewport: { width: 1080, height: 800 }, deviceScaleFactor: 1 });
    await page.setContent(html);
    await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
    const png = await page.locator("main").screenshot({ type: "png", animations: "disabled" });
    const target = path.resolve(out);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    const tmp = `${target}.${process.pid}.tmp`;
    fs.writeFileSync(tmp, png); fs.renameSync(tmp, target);
    return { path: target, bytes: png.length, slides: (spec.slides || []).length, mode: "sketch", width: 1080 };
  } catch (e) {
    if (e instanceof LaneError) throw e;
    throw new LaneError("E_CONTACT", `sketch failed: ${e.message}`, EXIT.INTERNAL);
  } finally {
    if (page) await page.close();
    if (!supplied) await browser.close();
  }
}

async function main(args) {
  const o = { format: "json" };
  for (let i = 0; i < args.length; i++) {
    if (["--help", "-h"].includes(args[i])) { process.stdout.write("usage: node render_contact.mjs --renders FILE.json --plan FILE.json --out FILE.png [--format json|text]\n       node render_contact.mjs --sketch --spec FILE.json --out FILE.png [--brand FILE.json] [--format json|text]   (the whole post as wireframes, before any design)\n"); return; }
    if (args[i] === "--sketch") { o.sketch = true; continue; }
    const k = args[i];
    if (!["--renders", "--plan", "--out", "--format", "--spec", "--brand"].includes(k) || !args[i + 1] || args[i + 1].startsWith("--")) throw new LaneError("E_USAGE", "invalid contact arguments", EXIT.USAGE);
    o[k.slice(2)] = args[++i];
  }
  if (o.sketch) {
    if (!o.spec || !o.out || o.renders || o.plan || !["json", "text"].includes(o.format)) throw new LaneError("E_USAGE", "--sketch takes --spec and --out only", EXIT.USAGE);
    const result = await drawSketch(readSketchSpec(o.spec, "spec"), o.out, { brand: o.brand ? readSketchSpec(o.brand, "brand") : null });
    process.stdout.write(o.format === "json" ? JSON.stringify(result) + "\n" : `${result.path}: sketch of ${result.slides} slides\n`);
    return;
  }
  if (o.spec || !o.renders || !o.plan || !o.out || !["json", "text"].includes(o.format)) throw new LaneError("E_USAGE", "--renders, --plan and --out are required", EXIT.USAGE);
  const { readPlanJson } = await import("./plan.mjs");
  const renders = readPlanJson(o.renders).map((r) => ({ ...r, path: path.resolve(path.dirname(o.renders), r.path) }));
  const result = await drawContact(renders, readPlanJson(o.plan), o.out);
  process.stdout.write(o.format === "json" ? JSON.stringify(result) + "\n" : `${result.path}: ${result.slides} slides at 130 px\n`);
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2)).catch((e) => {
  process.stderr.write(`cs-error: ${seen(e).code || "E_INTERNAL"}: ${e.message}\n`); process.exitCode = e.exit || EXIT.INTERNAL;
});
