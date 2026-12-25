#!/usr/bin/env node
// One review sheet of every rendered slide, so a reviewer opens a single image instead of each PNG at full size.
// usage: node review_sheet.mjs --dir OUT/3x4 --out sheet.png [--brand FILE] [--cols 4] [--width 270] [--format json|text]
//        node review_sheet.mjs --page week.html --out covers.png [--only w5-2,w5-3]   the covers of a week page (build_studio.py --week), each with its day
// Tiles keep the slide's ratio, carry its number, and sit on a neutral grey so a white or black slide edge stays visible.
// 8 slides at 4 columns of 270 px make a 1080 x 776 image: layout, balance, empty bands and overlaps read at a glance;
// open a single slide at full size only when the sheet shows a problem on it.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { launchChromium, LaneError, EXIT } from "./cover_video.mjs";
import { seen } from "./usage.mjs";

const PNG = Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]);

export function slideFiles(dir) {
  let names;
  try { names = fs.readdirSync(dir); } catch { throw new LaneError("E_NOINPUT", `no slide folder at ${dir}`, EXIT.NOINPUT); }
  const files = names.filter((n) => /^\d{2}(-[a-z0-9-]+)?\.png$/i.test(n)).sort();
  if (!files.length) throw new LaneError("E_NOINPUT", `no slide PNGs (01-cover.png, 02.png, …) in ${dir}`, EXIT.NOINPUT);
  if (files.length > 20) throw new LaneError("E_SCHEMA", "a review sheet holds 1-20 slides", EXIT.DATA);
  return files.map((n) => path.join(dir, n));
}

export function sheetHTML(files, { cols = 4, width = 270, locale = {} } = {}) {
  const dir = locale.dialect && locale.dialect !== "en" ? "rtl" : "ltr";
  const tiles = files.map((f) => {
    const bytes = fs.readFileSync(f);
    if (!bytes.subarray(0, 8).equals(PNG)) throw new LaneError("E_SCHEMA", `${path.basename(f)} is not a PNG`, EXIT.DATA);
    const id = path.basename(f).slice(0, 2);
    const n = locale.digits === "arabic-indic" ? id.replace(/[0-9]/g, d => "٠١٢٣٤٥٦٧٨٩"[d]) : id;
    return `<figure><img src="data:image/png;base64,${bytes.toString("base64")}"><figcaption>${n}</figcaption></figure>`;
  }).join("");
  return `<!doctype html><html dir="${dir}"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<style>html,body{margin:0;background:#8a8a8a}main{display:grid;grid-template-columns:repeat(${cols},${width}px);gap:8px;padding:8px;width:max-content}
figure{margin:0;position:relative}img{display:block;width:${width}px;height:auto}
figcaption{position:absolute;top:4px;inset-inline-start:4px;font:bold 13px/18px monospace;color:#fff;background:#000c;padding:0 5px;border-radius:3px}</style>
</head><body><main>${tiles}</main></body></html>`;
}

export async function drawSheet(dir, out, opts = {}) {
  const files = slideFiles(dir);
  const cols = Math.min(opts.cols || 4, files.length), width = opts.width || 270;
  // Both kit/3x4 and out-design/3x4 belong to the post two directories up.
  const profile = opts.brand || path.join(path.dirname(path.dirname(path.resolve(dir))), "spec.json");
  const locale = opts.brand || fs.existsSync(profile) ? JSON.parse(fs.readFileSync(profile,"utf8").replace(/^\uFEFF/,"")).locale : {};
  const html = sheetHTML(files, { cols, width, locale });
  const browser = opts.browser || await launchChromium();
  let page;
  try {
    page = await browser.newPage({ viewport: { width: 16 + cols * (width + 8), height: 800 }, deviceScaleFactor: 1 });
    await page.setContent(html);
    await page.evaluate(async () => { for (const img of Array.from(document.images)) await img.decode(); });
    const png = await page.locator("main").screenshot({ type: "png", animations: "disabled" });
    const target = path.resolve(out);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, png);
    return { path: target, slides: files.length, cols, tileWidth: width, bytes: png.length };
  } catch (e) {
    if (e instanceof LaneError) throw e;
    throw new LaneError("E_SHEET", `review sheet failed: ${e.message}`, EXIT.INTERNAL);
  } finally {
    if (page) await page.close();
    if (!opts.browser) await browser.close();
  }
}

/** The covers of a week, taken from its own page: same fonts, same names. `only` keeps the posts that are still waiting. */
export async function drawWeek(file, out, { only = [] } = {}) {
  if (!fs.existsSync(file)) throw new LaneError("E_NOINPUT", `no week page at ${file}`, EXIT.NOINPUT);
  const html = fs.readFileSync(file, "utf8"), work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-week-"));
  const whole = path.join(work, "week.html");
  fs.writeFileSync(whole, /^<!doctype/i.test(html) ? html : `<!doctype html><meta charset="utf-8"><style>body{margin:0}</style>${html}`);
  const browser = await launchChromium();
  try {
    const page = await browser.newPage({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 1.5, colorScheme: "light", reducedMotion: "reduce" });
    await page.goto(pathToFileURL(whole).href + "#all");
    const n = await page.evaluate(async (wanted) => {
      const app = document.querySelector(".wk"), cards = Array.from(document.querySelectorAll(".wk-card"));
      if (!app || !cards.length) return 0;
      const shown = cards.filter((c) => !wanted.length || wanted.includes(c.dataset.slot));
      cards.forEach((c) => { if (!shown.includes(c)) c.dataset.off = ""; });
      app.dataset.shot = wanted.length ? "waiting" : "";
      document.querySelector(".wk-grid").dataset.n = shown.length;
      await document.fonts.ready;
      await Promise.all(Array.from(document.images, (img) => img.decode().catch(() => {})));
      return shown.length;
    }, only);
    if (!n) throw new LaneError("E_SCHEMA", `${path.basename(file)} shows none of these posts`, EXIT.DATA);
    if (n < 3) await page.setViewportSize({ width: 760, height: 900 });
    const png = await page.locator(".wk").screenshot({ type: "png", animations: "disabled" });
    const target = path.resolve(out);
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.writeFileSync(target, png);
    return { path: target, covers: n, bytes: png.length };
  } catch (e) {
    if (e instanceof LaneError) throw e;
    throw new LaneError("E_SHEET", `the picture of the week failed: ${e.message}`, EXIT.INTERNAL);
  } finally {
    await browser.close();
    fs.rmSync(work, { recursive: true, force: true });
  }
}

async function main(args) {
  const o = { format: "text" };
  for (let i = 0; i < args.length; i++) {
    if (["--help", "-h"].includes(args[i])) {
      process.stdout.write("usage: node review_sheet.mjs --dir OUT/3x4 --out sheet.png [--brand FILE] [--cols 4] [--width 270] [--format json|text]\n" +
        "       node review_sheet.mjs --page week.html --out covers.png [--only SLOT,SLOT] [--format json|text]\n");
      return;
    }
    const k = args[i];
    if (!["--dir", "--out", "--cols", "--width", "--format", "--brand", "--page", "--only"].includes(k) || !args[i + 1] || args[i + 1].startsWith("--")) throw new LaneError("E_USAGE", `invalid argument ${k}`, EXIT.USAGE);
    o[k.slice(2)] = args[++i];
  }
  if (!o.dir === !o.page || !o.out || !["json", "text"].includes(o.format)) throw new LaneError("E_USAGE", "--dir (or --page) and --out are required", EXIT.USAGE);
  if (o.page) {
    const r = await drawWeek(o.page, o.out, { only: (o.only || "").split(",").filter(Boolean) });
    process.stdout.write(o.format === "json" ? JSON.stringify(r) + "\n" : `${r.path}: ${r.covers} covers\n`);
    return;
  }
  const cols = Number(o.cols || 4), width = Number(o.width || 270);
  if (!(cols >= 1 && cols <= 6) || !(width >= 120 && width <= 540)) throw new LaneError("E_USAGE", "--cols 1-6, --width 120-540", EXIT.USAGE);
  const r = await drawSheet(o.dir, o.out, { cols, width, brand:o.brand });
  process.stdout.write(o.format === "json" ? JSON.stringify(r) + "\n" : `${r.path}: ${r.slides} slides, ${r.cols} columns of ${r.tileWidth} px\n`);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2)).catch((e) => {
  process.stderr.write(`cs-error: ${seen(e).code || "E_INTERNAL"}: ${e.message}\n`); process.exitCode = e.exit || EXIT.INTERNAL;
});
