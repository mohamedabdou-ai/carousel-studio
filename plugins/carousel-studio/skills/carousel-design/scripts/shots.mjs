#!/usr/bin/env node
/* Real screenshots on how-to slides. Reached as `node plates.mjs shot <command>` or directly as `node shots.mjs <command>`.
 *   list      --dir POST                                  the shot list the art director wrote (shots/shot-list.json) and what is registered
 *   register  --dir POST --file IMG --step N --source creator|captured [--page URL] [--text-px N] [--id ID] [--alt TEXT]
 *   crop      --dir POST --asset ID [--rect x,y,w,h | --region x,y,w,h | --ratio W:H | --reset] [--text-px N]
 *   remove ID --dir POST                                  unregister an unused shot, keeping its original
 *   cover     --dir POST --asset ID (--rect x,y,w,h | --clear)   the block takes the look's ink
 *   scale     --dir POST --asset ID --width PX [--max-upscale N]
 *   callout   --dir POST --asset ID add|move|remove --id c1 [--rect x,y,w,h] [--kind box|arrow|zoom] [--n N] [--label TEXT]
 *   place     --dir POST --slide s03 --asset ID [--with ID2] [--recipe step|zoom|pair] [--replace]
 *   replace   --dir POST                                  every screenshot slide laid out again (after a restyle or a text edit)
 *   check     --dir POST
 * Rectangles are pixels of the ORIGINAL file (--region is 0..1 of it). Nothing here opens a web page or fetches a URL: the browser used for
 * the image work has every non-local request refused. The original file is kept in shots/original/; prepared pictures are made from it.
 * Shared: --spec FILE --brand FILE --chromium PATH --headed --timeout MS --format text|json.
 */
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath, pathToFileURL } from "node:url";
import { EXIT, LaneError, launchChromium, buildStudioPage, serveDirectory, presenterInputs } from "./cover_video.mjs";
import { readPlanSource, savePlanSpec } from "./plan.mjs";
import { BASE } from "./merge-free.mjs";
import { refCap } from "./plates-lib.mjs";
import * as L from "./shots-lib.mjs";
import { seen } from "./usage.mjs";

const SK = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const COMMANDS = ["list", "register", "crop", "remove", "cover", "scale", "callout", "place", "replace", "check"];
const FLAGS = new Set(["reset", "clear", "headed", "replace", "fit", "exact"]);
const VALUE = ["dir", "spec", "brand", "file", "step", "source", "page", "text-px", "id", "alt", "asset", "rect", "region", "ratio", "width", "max-upscale", "kind", "n", "label", "slide", "with", "recipe", "format", "timeout", "chromium"];
export const USAGE = `usage: node plates.mjs shot ${COMMANDS.join("|")} --dir POST ...  (see plates.md, section Screenshots)\n       node plates.mjs shot register --dir POST --file IMG --step N --source creator|captured [--id ID]\n       node plates.mjs shot place --dir POST --slide s03 --asset ID\n       node plates.mjs shot crop --dir POST --asset ID [--rect x,y,w,h | --region x,y,w,h | --ratio W:H | --reset] [--text-px N]\n       node plates.mjs shot remove ID --dir POST`;
// every message is Arabic first and English after it (the repo's pattern); a message already written in both is left alone
const lead = code => code === EXIT.USAGE ? "استخدام غلط: " : code === 75 ? "تعارض: " : code === EXIT.NOINPUT ? "ملف أو سجل ناقص: " : "مشكلة في اللقطة: ";
const fail = (msg, code = EXIT.BLOCK) => { throw new LaneError(code === EXIT.USAGE ? "E_USAGE" : "E_SCHEMA", /[؀-ۿ]/.test(msg) ? msg : lead(code) + msg, code); };

export function parseShotArgs(argv) {
  const o = { command: argv[0], format: "json", timeout: 180000 };
  if (!COMMANDS.includes(o.command)) fail("اختار أمر من: " + COMMANDS.join(", ") + " (choose " + COMMANDS.join(", ") + ")", EXIT.USAGE);
  let i = 1;
  if (o.command === "callout") { o.action = argv[1]; i = 2; if (!["add", "move", "remove"].includes(o.action)) fail("callout needs add, move or remove", EXIT.USAGE); }
  for (; i < argv.length; i++) {
    const a = argv[i];
    if (o.command === "remove" && !a.startsWith("--") && !o.asset) { o.asset = a; continue; }
    if (!a.startsWith("--")) fail("خيار مش معروف: " + a + " (unknown argument)", EXIT.USAGE);
    const name = a.slice(2);
    if (o.command === "remove" && name === "asset" && o.asset) fail("حدّد لقطة واحدة للحذف (remove takes one id)", EXIT.USAGE);
    if (FLAGS.has(name)) { o[name] = true; continue; }
    if (!VALUE.includes(name)) fail("خيار مش معروف: " + a + " (unknown argument)", EXIT.USAGE);
    const v = argv[++i];
    if (v === undefined || (v.startsWith("--") && name !== "label")) fail("القيمة ناقصة بعد " + a + " (missing value)", EXIT.USAGE);
    o[name.replace(/-([a-z])/g, (_, c) => c.toUpperCase())] = v;
  }
  if (!["text", "json"].includes(o.format)) fail("--format يا text يا json (--format is text or json)", EXIT.USAGE);
  o.timeout = Number(o.timeout);
  return o;
}

/* ------------------------------------------------------------------ files and the spec */

const contained = (base, target) => { const rel = path.relative(base, target); return rel !== "" && !rel.startsWith(".." + path.sep) && rel !== ".." && !path.isAbsolute(rel); };
const MIME = { ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp" };

function atomicWrite(file, bytes) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const work = fs.mkdtempSync(path.join(path.dirname(file), ".cs-shot-"));
  try { const tmp = path.join(work, "out"); fs.writeFileSync(tmp, bytes); fs.renameSync(tmp, file); } finally { fs.rmSync(work, { recursive: true, force: true }); }
}

function schemaRuntime() {
  const box = { TextEncoder, TextDecoder, console: { log() {}, warn() {}, error() {} } }; box.window = box;
  vm.createContext(box, { codeGeneration: { strings: false, wasm: false } });
  for (const chunk of ["core", "approval"]) vm.runInContext(fs.readFileSync(path.join(SK, `runtime/cs-${chunk}.js`), "utf8"), box, { timeout: 10000 });
  const schema = readPlanSource(path.join(SK, "schemas/spec.schema.json")).value;
  box.CS.core.schema.register("spec", schema);
  return { schema, hashBytes: bytes => box.CS.core.canon.hashBytes(new Uint8Array(bytes)), validate: spec => { const c = box.CS.core.schema.validateAgainst(schema, spec); return c.ok ? box.CS.core.spec.validate(spec) : { ...c, structure: [] }; } };
}

function post(o) {
  const dir = path.resolve(o.dir || (o.spec ? path.dirname(path.resolve(o.spec)) : process.cwd()));
  const specFile = o.spec ? path.resolve(o.spec) : path.join(dir, "spec.json");
  if (path.dirname(specFile) !== dir) fail("--spec must be in the --dir post folder", EXIT.USAGE);
  const input = readPlanSource(specFile, "spec"), runtime = schemaRuntime();
  const brandFile = o.brand ? path.resolve(o.brand) : fs.existsSync(path.join(dir, "brand.json")) ? path.join(dir, "brand.json") : undefined;
  return { dir, specFile, input, spec: structuredClone(input.value), runtime, brandFile, brand: brandFile ? readPlanSource(brandFile, "brand").value : null, shots: path.join(dir, "shots") };
}

const assetOf = (spec, id) => { const a = (spec.assets || []).find(x => x.id === id); if (!a?.shot) fail(`${id}: no registered screenshot with this id (register it first)`, EXIT.NOINPUT); return a; };
const byId = spec => Object.fromEntries((spec.assets || []).map(a => [a.id, a]));

function originalFile(p, shot) {
  const file = path.resolve(p.dir, shot.original.file);
  if (!contained(path.join(p.dir, "shots"), file)) fail("الأصل لازم يفضل جوه shots/ (the original must stay inside shots/)");
  if (!fs.existsSync(file)) fail(`the original ${shot.original.file} is missing; put it back (its fingerprint is ${shot.original.sha256.slice(0, 12)})`, EXIT.NOINPUT);
  // a link inside shots/ must not lead out of the post folder
  if (!contained(fs.realpathSync(p.dir), fs.realpathSync(file))) fail("الأصل لازم يفضل جوه فولدر البوست (the original must stay inside the post folder)");
  const bytes = fs.readFileSync(file);
  if (L.sha256(bytes) !== shot.original.sha256) fail(`the original ${shot.original.file} changed since it was registered; register the new file instead of editing the original`, 75);
  return { file, bytes, ref: `data:${MIME[path.extname(file).toLowerCase()]};base64,` + bytes.toString("base64") };
}

/* ------------------------------------------------------------------ the browser */

async function withPage(o, fn) {
  const browser = await launchChromium({ chromium: o.chromium || process.env.CS_CHROME, headed: o.headed });
  try {
    const page = await browser.newPage({ offline: true, serviceWorkers: "block" });
    return await fn(page);
  } finally { await browser.close(); }
}

/** original + steps -> the prepared picture (PNG). Covers first, then the crop, then the scale; a picture over the asset cap is scaled down
 * and the scale step records the width that was reached. */
async function prepare(page, ref, steps, cap) {
  return page.evaluate(async ({ ref, steps, cap }) => {
    const im = new Image(); im.src = ref; await im.decode();
    let c = document.createElement("canvas"); c.width = im.naturalWidth; c.height = im.naturalHeight;
    let g = c.getContext("2d"); g.drawImage(im, 0, 0);
    for (const s of steps.filter(s => s.op === "cover")) { g.fillStyle = s.color; g.fillRect(Math.round(s.rect.x), Math.round(s.rect.y), Math.round(s.rect.w), Math.round(s.rect.h)); }
    const crop = steps.find(s => s.op === "crop");
    if (crop) {
      const r = crop.rect, n = document.createElement("canvas"); n.width = Math.round(r.w); n.height = Math.round(r.h);
      n.getContext("2d").drawImage(c, Math.round(r.x), Math.round(r.y), n.width, n.height, 0, 0, n.width, n.height); c = n;
    }
    // row projection on the prepared pixels (before any scaling): runs of rows that carry ink, as heights in original pixels
    const runs = (() => {
      const w = c.width, h = c.height, d = c.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, w, h).data, out = [];
      let run = 0;
      for (let y = 0; y < h; y++) {
        const lum = new Uint8Array(w);
        for (let x = 0; x < w; x++) lum[x] = (d[(y * w + x) * 4] * 0.2126 + d[(y * w + x) * 4 + 1] * 0.7152 + d[(y * w + x) * 4 + 2] * 0.0722) | 0;
        const sorted = Array.from(lum).sort((a, b) => a - b), med = sorted[w >> 1];
        // Solid sidebars would join every row into one run. Ignore foreground touching
        // the outer edges, but keep small dots and descenders inside the row.
        let left = 0, right = w - 1;
        while (left < w && Math.abs(lum[left] - med) > 70) left++;
        while (right > left && Math.abs(lum[right] - med) > 70) right--;
        let ink = 0; for (let x = left; x <= right; x++) if (Math.abs(lum[x] - med) > 70) ink++;
        if (ink >= 2 && ink < w * 0.45) run++; else { if (run) out.push(run); run = 0; }
      }
      if (run) out.push(run);
      return out;
    })();
    const down = (src, width) => {
      let cur = src;
      while (cur.width > width) {
        const w = Math.max(width, Math.ceil(cur.width / 2)), h = Math.max(1, Math.round(cur.height * w / cur.width)), n = document.createElement("canvas");
        n.width = w; n.height = h; const x = n.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(cur, 0, 0, w, h); cur = n;
      }
      return cur;
    };
    const scale = steps.find(s => s.op === "scale");
    if (scale && scale.width < c.width) c = down(c, scale.width);
    else if (scale && scale.width > c.width) {
      // an enlargement the creator allowed (scale step with a limit above 1): one smooth step, never past that limit
      const n = document.createElement("canvas"); n.width = scale.width; n.height = Math.max(1, Math.round(c.height * scale.width / c.width));
      const x = n.getContext("2d"); x.imageSmoothingQuality = "high"; x.drawImage(c, 0, 0, n.width, n.height); c = n;
    }
    let out = c.toDataURL("image/png"), width = c.width;
    while (out.length > cap && width > 64) { width = Math.floor(width * 0.85); c = down(c, width); out = c.toDataURL("image/png"); }
    if (out.length > cap) throw new Error("cannot encode the picture within the asset cap");
    const body = out.slice(out.indexOf(",") + 1), pad = (body.match(/=+$/) || [""])[0].length;
    return { ref: out, width: c.width, height: c.height, bytes: body.length * 3 / 4 - pad, runs };
  }, { ref, steps, cap });
}

/** A small brightness grid of a picture, for putting labels where it is quiet. */
async function lumaGrid(page, ref) {
  return page.evaluate(async ref => {
    const im = new Image(); im.src = ref; await im.decode();
    const w = 160, h = Math.max(1, Math.round(w * im.naturalHeight / im.naturalWidth)), c = document.createElement("canvas"); c.width = w; c.height = h;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(im, 0, 0, w, h);
    const d = g.getImageData(0, 0, w, h).data, data = new Array(w * h);
    for (let i = 0; i < w * h; i++) data[i] = Math.round(0.2126 * d[i * 4] + 0.7152 * d[i * 4 + 1] + 0.0722 * d[i * 4 + 2]);
    return { w, h, data };
  }, ref);
}

/** Crop proposals protect controls too, including ones touching a picture edge. */
async function inkRows(page, ref) {
  return page.evaluate(async ref => {
    const im = new Image(); im.src = ref; await im.decode();
    const w = im.naturalWidth, h = im.naturalHeight, c = document.createElement("canvas"); c.width = w; c.height = h;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(im, 0, 0);
    const d = g.getImageData(0, 0, w, h).data, out = new Array(h), lum = new Uint8Array(w);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) lum[x] = (d[(y * w + x) * 4] * 0.2126 + d[(y * w + x) * 4 + 1] * 0.7152 + d[(y * w + x) * 4 + 2] * 0.0722) | 0;
      const med = Array.from(lum).sort((a, b) => a - b)[w >> 1];
      let ink = 0; for (let x = 0; x < w; x++) if (Math.abs(lum[x] - med) > 70) ink++;
      out[y] = ink >= 3 && ink < w * 0.45 ? 1 : 0;
    }
    return out;
  }, ref);
}

/** One 0/1 per column of the rows y..y+h of a picture: 1 when the column carries ink in those rows without being a rule down the picture. */
async function inkCols(page, ref, y, h) {
  return page.evaluate(async ({ ref, y, h }) => {
    const im = new Image(); im.src = ref; await im.decode();
    const w = im.naturalWidth, c = document.createElement("canvas"); c.width = w; c.height = im.naturalHeight;
    const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(im, 0, 0);
    const d = g.getImageData(0, y, w, h).data, count = new Array(w).fill(0), lum = new Uint8Array(w);
    for (let r = 0; r < h; r++) {
      for (let x = 0; x < w; x++) lum[x] = (d[(r * w + x) * 4] * 0.2126 + d[(r * w + x) * 4 + 1] * 0.7152 + d[(r * w + x) * 4 + 2] * 0.0722) | 0;
      const med = Array.from(lum).sort((a, b) => a - b)[w >> 1];
      for (let x = 0; x < w; x++) if (Math.abs(lum[x] - med) > 70) count[x]++;
    }
    return count.map(n => (n >= 2 && n < h * 0.6 ? 1 : 0));
  }, { ref, y: Math.round(y), h: Math.round(h) });
}

/** A crop rectangle with every edge moved off any line of text or control: the top and bottom to the nearest gap between lines, then the
 * left and right to the nearest clear column of the rows that remain (the ratio kept when one is wanted). Returns {rect, clean}. */
async function snapCrop(page, p, a, rect, ratio) {
  const ref = originalFile(p, a.shot).ref, rows = L.snapRect(rect, await inkRows(page, ref), { ratio, original: a.shot.original });
  if (!L.validRect(rows.rect, a.shot.original)) return { rect, clean: false };
  const cols = L.snapColumns(rows.rect, await inkCols(page, ref, rows.rect.y, rows.rect.h), { ratio, original: a.shot.original });
  return { rect: cols.rect, clean: rows.clean && cols.clean };
}

/** Signed edge displacements in original pixels, positive toward the bottom/right. */
function reportEdges(id, from, to, messages) {
  const dx = to.x - from.x, dy = to.y - from.y, moves = {};
  for (const [edge, label, delta, negative, positive] of [
    ["top", "العليا", dy, "لفوق", "لتحت"], ["bottom", "السفلى", dy + to.h - from.h, "لفوق", "لتحت"],
    ["left", "الشمال", dx, "للشمال", "لليمين"], ["right", "اليمين", dx + to.w - from.w, "للشمال", "لليمين"]
  ]) {
    if (!delta) continue;
    moves[edge] = delta;
    messages.push(`حرّكنا حافة القص ${label} في ${id} ${Math.abs(delta)} بكسل ${delta < 0 ? negative : positive}.`);
  }
  return moves;
}

async function imageSize(page, ref) {
  return page.evaluate(async ref => { const im = new Image(); im.src = ref; await im.decode(); return { width: im.naturalWidth, height: im.naturalHeight }; }, ref);
}

async function openStudio(o, p, spec, work, log) {
  log("جاري تجهيز قياس الشريحة…");
  const previewFile = path.join(work, "spec.json"); fs.writeFileSync(previewFile, JSON.stringify(spec) + "\n", "utf8");
  const studioFile = buildStudioPage({ specFile: previewFile, brandFile: p.brandFile, outFile: path.join(work, "studio.html") });
  const browser = await launchChromium({ chromium: o.chromium || process.env.CS_CHROME, headed: o.headed, channelFirst: true });
  let server, context;
  try {
    server = await serveDirectory(work);
    context = await browser.newContext({ viewport: { width: 1280, height: 1600 }, deviceScaleFactor: 1, serviceWorkers: "block" });
    // Nothing from this command reaches a remote host, whatever a spec or a picture contains.
    await context.route("**/*", route => { const u = new URL(route.request().url()); return u.origin === server.url || ["data:", "blob:"].includes(u.protocol) ? route.continue() : route.abort(); });
    const page = await context.newPage(); page.setDefaultTimeout(o.timeout);
    await page.goto(server.url + "/" + path.basename(studioFile) + "?automation=1", { waitUntil: "load", timeout: o.timeout });
    await page.waitForFunction(() => window.__csReady === true, null, { timeout: o.timeout });
    return { page, close: async () => { try { await context.close(); } finally { try { await browser.close(); } finally { await server.close(); } } } };
  } catch (e) { if (context) await context.close(); await browser.close(); if (server) await server.close(); throw e; }
}

/** The look's ink as #RRGGBB, read from a rendered slide of the post (the resolved --cs-ink token). */
async function lookInk(o, p, log) {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shots-"));
  let session;
  try {
    session = await openStudio(o, p, p.spec, work, log);
    return await session.page.evaluate(async ({ spec, brand }) => {
      const id = (spec.slides.find(s => s.type !== "cover") || spec.slides[0]).id;
      const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: [id] });
      try {
        const c = getComputedStyle(deck.slides[0].el).getPropertyValue("--cs-ink").trim(), t = document.createElement("canvas").getContext("2d");
        t.fillStyle = c || "#2B2B2B"; const v = t.fillStyle;
        return /^#[0-9a-f]{6}$/i.test(v) ? v : "#2B2B2B";
      } finally { deck.dispose(); }
    }, { spec: p.spec, brand: p.brand });
  } finally { if (session) await session.close(); fs.rmSync(work, { recursive: true, force: true }); }
}

/** Renders one slide of `spec` and measures what the callers ask for, in slide pixels. */
async function measure(page, spec, brand, slideId, selectors) {
  return page.evaluate(async ({ spec, brand, slideId, selectors }) => {
    const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: [slideId] });
    try {
      const r = deck.slides[0], root = r.el.getBoundingClientRect(), scale = root.width / spec.canvas.w, out = {};
      for (const [name, sel] of Object.entries(selectors)) {
        out[name] = Array.from(r.el.querySelectorAll(sel)).map(n => { const b = n.getBoundingClientRect(); return { x: (b.x - root.x) / scale, y: (b.y - root.y) / scale, w: b.width / scale, h: b.height / scale, edit: n.getAttribute("data-edit") || null }; });
      }
      return out;
    } finally { deck.dispose(); }
  }, { spec, brand, slideId, selectors });
}

/* ------------------------------------------------------------------ the shot list */

function readList(p) {
  const file = path.join(p.shots, "shot-list.json");
  if (!fs.existsSync(file)) return null;
  const list = readPlanSource(file, "shot list").value, problems = L.validateShotList(list);
  if (problems.length) fail(problems.join("; "), EXIT.DATA);
  return list;
}

/* ------------------------------------------------------------------ commands that change a picture */

const rtlOf = spec => (spec.locale?.dialect || "") !== "en";

function note(...lines) { return lines.filter(Boolean); }

function requireAsset(p, o) { if (!o.asset) fail("--asset ناقص (--asset is required)", EXIT.USAGE); return assetOf(p.spec, o.asset); }

function setTextPx(shot, value) {
  const n = Number(value);
  if (!(n >= 1 && n <= 400)) fail("--text-px هو ارتفاع أصغر نص في الأصل، من 1 لـ400 بكسل (expected 1 to 400 pixels)", EXIT.USAGE);
  shot.textPx = n;
  shot.textPxFrom = "stated";
}

function doRemove(o, p) {
  const a = requireAsset(p, o), id = a.id, spec = p.spec;
  const slide = spec.slides.find(s => [s.media?.assetId, s.media?.backdropAssetId, s.cta?.assetId].includes(id) || L.picturesOf(s.free?.html).includes(id));
  const linked = spec.assets.find(x => x.shot?.zoomOf === id || x.shot?.callouts?.some(c => c.zoom?.asset === id));
  const where = slide ? `الشريحة ${slide.n}` :
    [spec.cover?.motion?.plateAssetId, spec.cover?.presenter?.assetId, spec.cover?.logo?.assetId].includes(id) ? "الغلاف" :
    spec.style?.footerAvatarAssetId === id ? "صورة التذييل في الستايل" : linked ? `تكبير اللقطة ${linked.id}` : null;
  if (where) fail(`اللقطة ${id} لسه مستخدمة في ${where}. شيلها من هناك الأول. (Screenshot is still in use.)`, 75);
  spec.assets = spec.assets.filter(x => x !== a);
  return { changed: true, assetId: id, messages: [`شِلنا اللقطة ${id} من البوست. الأصل محفوظ في ${a.shot.original.file}.`] };
}

async function rebuildPicture(page, p, a, cap) {
  const orig = originalFile(p, a.shot), steps = a.shot.steps;
  const out = await prepare(page, orig.ref, steps, cap);
  Object.assign(a, { ref: out.ref, mime: "image/png", width: out.width, height: out.height, bytes: Math.round(out.bytes) });
  if (a.shot.textPxFrom !== "stated") { const m = L.estimateTextPx(out.runs, out.height); if (m) { a.shot.textPx = m; a.shot.textPxFrom = "measured"; } }
  a.shot.output = { hash: p.runtime.hashBytes(Buffer.from(out.ref.slice(out.ref.indexOf(",") + 1), "base64")) };
  // a picture scaled down to fit the asset cap says so in its steps
  const sc = steps.find(s => s.op === "scale"), reach = sc ? sc.width : L.view(a.shot).w;
  if (out.width < reach) a.shot.steps = L.setStep(steps, { op: "scale", width: out.width, limit: sc?.limit ?? 1 });
  return out;
}

async function doRegister(o, p, log) {
  if (!o.file || !o.step || !o.source) fail("التسجيل محتاج --file و--step و--source creator|captured (register needs --file, --step and --source)", EXIT.USAGE);
  if (!["creator", "captured"].includes(o.source)) fail("--source is creator or captured", EXIT.USAGE);
  if (o.source === "captured" && !o.page) fail("اللقطة المأخوذة محتاجة --page: العنوان اللي المبدع حدده (a captured shot needs --page: the address the creator named)", EXIT.USAGE);
  const step = Number(o.step);
  if (!Number.isInteger(step) || step < 1 || step > 20) fail("--step is a number from 1 to 20", EXIT.USAGE);
  const file = path.resolve(o.file), ext = path.extname(file).toLowerCase();
  if (!MIME[ext]) fail("الصورة لازم تكون PNG أو JPEG أو WebP (the picture must be PNG, JPEG or WebP)");
  if (!fs.statSync(file, { throwIfNoEntry: false })?.isFile()) fail("picture not found: " + o.file, EXIT.NOINPUT);
  const bytes = fs.readFileSync(file), id = o.id || "shot-" + step;
  if (!/^[a-z0-9][a-z0-9_-]{0,31}$/.test(id)) fail("--id is lowercase letters, digits, - or _", EXIT.USAGE);
  if ((p.spec.assets || []).some(a => a.id === id)) fail(`${id} is already registered; use crop, cover and scale to prepare it, or choose another --id`, 75);
  const rel = `shots/original/${id}${ext}`, dest = path.join(p.dir, rel);
  if (fs.existsSync(dest) && L.sha256(fs.readFileSync(dest)) !== L.sha256(bytes)) fail(`${rel} exists with other bytes; originals are never overwritten`, 75);
  const list = readList(p), row = list?.shots.find(r => r.step === step);
  const cap = refCap(p.runtime.schema), ref = `data:${MIME[ext]};base64,` + bytes.toString("base64");
  const result = await withPage(o, async page => {
    const size = await imageSize(page, ref);
    if (size.width > 16384 || size.height > 16384) fail("the picture is larger than 16384 px a side");
    const shot = { v: 1, kind: "screenshot", step, source: { by: o.source, ...(o.page ? { page: o.page } : {}) }, original: { file: rel, sha256: L.sha256(bytes), width: size.width, height: size.height }, steps: [], callouts: [] };
    if (o.textPx !== undefined) setTextPx(shot, o.textPx);
    else { shot.textPx = Math.max(1, Math.round(size.height * L.TEXT_RATIO)); shot.textPxFrom = "assumed"; }
    if (row) shot.listed = { ...(row.page ? { page: row.page } : {}), screen: row.screen, control: row.control, ...(row.hide?.length ? { hide: row.hide } : {}) };
    const a = { id, kind: "image", ref, mime: MIME[ext], width: size.width, height: size.height, bytes: bytes.length, aiGenerated: false, mirror: "never", tool: "screenshot", ...(o.alt ? { alt: o.alt } : {}), shot };
    const out = await prepare(page, ref, [], cap);
    if (!o.textPx) { const m = L.estimateTextPx(out.runs, out.height); if (m) { shot.textPx = m; shot.textPxFrom = "measured"; } }
    // a picture over the cap is scaled down once, and the record says so
    if (out.width < size.width) shot.steps.push({ op: "scale", width: out.width, limit: 1 });
    Object.assign(a, { ref: out.ref, mime: "image/png", width: out.width, height: out.height, bytes: Math.round(out.bytes) });
    shot.output = { hash: p.runtime.hashBytes(Buffer.from(out.ref.slice(out.ref.indexOf(",") + 1), "base64")) };
    return a;
  });
  atomicWrite(dest, bytes);
  (p.spec.assets ||= []).push(result);
  const msgs = note(`سجّلنا اللقطة ${id} للخطوة ${step} (${result.shot.original.width} × ${result.shot.original.height}). الملف الأصلي اتحفظ في ${rel}.`,
    result.shot.textPxFrom !== "stated" ? `ارتفاع أصغر نص في اللقطة ${result.shot.textPx} بكسل ${result.shot.textPxFrom === "assumed" ? "بالتقدير" : "حسب القياس"}. لو تعرف الرقم الحقيقي، عدّله بالأمر shot crop --asset ${id} --text-px N.` : null,
    row?.page && o.page && !L.samePage(row.page, o.page) ? `ملحوظة: الصفحة (${o.page}) غير الصفحة المكتوبة في قايمة اللقطات (${row.page}).` : null,
    "بص على اللقطة بنفسك: لو فيها إيميل أو اسم أو مفتاح، غطّيه بالأمر cover قبل ما تكمل.");
  return { changed: true, assetId: id, ratio: result.width / result.height, messages: msgs, noteCodes: row?.page && o.page && !L.samePage(row.page, o.page) ? ["page-differs"] : [] };
}

async function doCrop(o, p) {
  const a = requireAsset(p, o), shot = a.shot, before = L.view(shot), cap = refCap(p.runtime.schema), said = [];
  let edgeMoves = {};
  if (o.textPx !== undefined) {
    setTextPx(shot, o.textPx);
    said.push(`سجّلنا ارتفاع أصغر نص في ${a.id} على إنه ${shot.textPx} بكسل في الأصل.`);
  }
  const explicit = o.rect || o.region;
  if (!explicit && !o.ratio && !o.reset) {
    if (o.textPx === undefined) fail("حدّد القص أو ارتفاع أصغر نص (crop needs --rect, --region, --ratio, --reset or --text-px)", EXIT.USAGE);
    return { changed: true, assetId: a.id, textPx: shot.textPx, view: before, messages: said };
  }
  if (o.reset) shot.steps = L.dropSteps(shot.steps, "crop");
  else {
    let rect = explicit ? L.parseRect(explicit) : before;
    if (o.region && !o.rect) rect = { x: rect.x * shot.original.width, y: rect.y * shot.original.height, w: rect.w * shot.original.width, h: rect.h * shot.original.height };
    let ratio = null;
    if (o.ratio) {
      const parts = o.ratio.split(":").map(Number);
      if (parts.length !== 2 || !parts.every(n => Number.isFinite(n) && n > 0)) fail("--ratio is W:H", EXIT.USAGE);
      ratio = parts[0] / parts[1];
      if (explicit) said.push("ثبّتنا الحواف اللي حدّدتها. لو عايز اقتراح قصّ بنسبة معيّنة، استخدم --ratio لوحدها.");
      else rect = L.withRatio(rect, ratio, shot.original);
    }
    const x = Math.round(rect.x), y = Math.round(rect.y);
    rect = { x, y, w: Math.round(rect.x + rect.w) - x, h: Math.round(rect.y + rect.h) - y };
    if (!L.validRect(rect, shot.original)) fail("the crop leaves the original (" + shot.original.width + " × " + shot.original.height + ")", EXIT.USAGE);
    if (!explicit && !o.exact) {
      const snapped = await withPage(o, page => snapCrop(page, p, a, rect, ratio));
      edgeMoves = reportEdges(a.id, rect, snapped.rect, said);
      rect = snapped.rect;
      if (!snapped.clean) said.push("حافة القص لسه بتقطع سطر كلام ومفيش فاصل قريب: وسّع القص أو قرّبه من الصف التاني (crop edge still cuts a line of text).");
    }
    shot.steps = L.setStep(shot.steps, { op: "crop", rect });
  }
  await withPage(o, page => rebuildPicture(page, p, a, cap));
  const lost = L.flagged(shot), now = L.view(shot);
  return { changed: true, assetId: a.id, ratio: a.width / a.height, view: now, flagged: lost, previous: before, edgeMoves,
    messages: note(`القص بقى ${now.w} × ${now.h} من الأصل.`, ...said, lost.length ? `التعليقات ${lost.join("، ")} بقت خارج الصورة بعد القص: حرّكها أو وسّع القص.` : null) };
}

async function doCover(o, p, log) {
  const a = requireAsset(p, o), shot = a.shot;
  if (o.clear) shot.steps = L.dropSteps(shot.steps, "cover");
  else {
    if (!o.rect) fail("cover needs --rect or --clear", EXIT.USAGE);
    // the block takes the look's own ink (a resolved token), never a free colour
    const color = await lookInk(o, p, log);
    const rect = Object.fromEntries(Object.entries(L.parseRect(o.rect)).map(([k, v]) => [k, Math.round(v)]));
    if (!L.validRect(rect, shot.original)) fail("the block leaves the original", EXIT.USAGE);
    shot.steps = L.setStep(shot.steps, { op: "cover", rect, color });
  }
  // zoom pictures cut from this original carry the same blocks
  for (const z of (p.spec.assets || []).filter(x => x.shot?.zoomOf === a.id)) z.shot.steps = [...shot.steps.filter(s => s.op === "cover"), ...z.shot.steps.filter(s => s.op !== "cover")];
  const cap = refCap(p.runtime.schema);
  await withPage(o, async page => { await rebuildPicture(page, p, a, cap); for (const z of (p.spec.assets || []).filter(x => x.shot?.zoomOf === a.id)) await rebuildPicture(page, p, z, cap); });
  return { changed: true, assetId: a.id, ratio: a.width / a.height, covers: shot.steps.filter(s => s.op === "cover").length,
    messages: note(o.clear ? "شلنا كل المربعات الساتِرة." : "غطّينا المنطقة بمربع ساده. أكّد بنفسك إن مفيش حاجة خاصة باقية في اللقطة (إيميل، اسم، مفتاح، رقم) قبل النشر.") };
}

async function doScale(o, p) {
  const a = requireAsset(p, o), shot = a.shot;
  const width = Number(o.width), limit = Number(o.maxUpscale ?? 1);
  if (!Number.isInteger(width) || width < 1) fail("--width is a whole number of pixels", EXIT.USAGE);
  if (!(limit >= 1 && limit <= 4)) fail("--max-upscale is a number from 1 to 4 (1 never upsamples)", EXIT.USAGE);
  const s = L.scaleStep(shot, width, limit);
  shot.steps = L.setStep(shot.steps, s.step);
  const cap = refCap(p.runtime.schema);
  await withPage(o, page => rebuildPicture(page, p, a, cap));
  const upsampled = a.width > L.view(shot).w;
  return { changed: true, assetId: a.id, ratio: a.width / a.height, width: a.width, held: s.held,
    messages: note(s.held ? `طلبت ${width} بكسل لكن الحد ${limit}× من الأصل (${s.source} بكسل)، فوقفنا عند ${s.reached}.` : `الصورة بقت ${a.width} بكسل عرض.`, upsampled ? `الصورة أكبر من الجزء المعروض من الأصل (${limit}×): النص ممكن يبان مزغلل.` : null) };
}

async function doCallout(o, p) {
  const a = requireAsset(p, o), shot = a.shot, cap = refCap(p.runtime.schema);
  const id = o.id || fail("--id is required (c1, c2, …)", EXIT.USAGE);
  if (!/^c[0-9]{1,2}$/.test(id)) fail("--id is c1, c2, …", EXIT.USAGE);
  const find = () => shot.callouts.find(c => c.id === id);
  if (o.action === "remove") {
    const c = find() || fail(`no callout ${id}`, EXIT.NOINPUT);
    shot.callouts = shot.callouts.filter(x => x !== c);
    if (c.zoom) p.spec.assets = p.spec.assets.filter(x => x.id !== c.zoom.asset);
    return { changed: true, assetId: a.id, messages: [`شلنا التعليق ${id}.`] };
  }
  if (o.action === "add" && find()) fail(`callout ${id} exists; use move`, 75);
  if (o.action === "move" && !find()) fail(`no callout ${id}`, EXIT.NOINPUT);
  const c = find() || { id, kind: o.kind || "box" };
  if (o.kind) { if (!["box", "arrow", "zoom"].includes(o.kind)) fail("--kind is box, arrow or zoom", EXIT.USAGE); c.kind = o.kind; }
  if (o.rect) {
    const px = L.parseRect(o.rect);
    if (!L.validRect(px, shot.original)) fail("the callout leaves the original (" + shot.original.width + " × " + shot.original.height + ")", EXIT.USAGE);
    c.at = L.toNormal(px, shot.original);
  } else if (o.action === "add") fail("--rect ناقص (--rect is required)", EXIT.USAGE);
  if (o.n !== undefined) c.n = Number(o.n); else if (c.n === undefined) c.n = shot.callouts.filter(x => x.n).length + 1;
  if (o.label !== undefined) { c.label = o.label; (p.relabel ||= {})[a.id] = { ...(p.relabel?.[a.id] || {}), [c.id]: o.label }; }
  if (o.action === "add") shot.callouts.push(c);
  const msgs = [];
  if (c.kind === "zoom" && (o.rect || !c.zoom)) {
    // the close-up is cut from the same original at the same quality, with the same private blocks
    const zid = c.zoom?.asset || `${a.id}-z${shot.callouts.filter(x => x.kind === "zoom").length}`;
    const px = { x: c.at.x * shot.original.width, y: c.at.y * shot.original.height, w: c.at.w * shot.original.width, h: c.at.h * shot.original.height };
    const m = Math.max(px.w, px.h) * 0.12, ratio = Math.min(3.2, Math.max(1.2, (px.w + 2 * m) / (px.h + 2 * m)));
    let grown = L.withRatio({ x: px.x - m, y: px.y - m, w: px.w + 2 * m, h: px.h + 2 * m }, ratio, shot.original);
    // the close-up's edges move off any line of text, as long as the target stays inside
    const cut = (await withPage(o, page => snapCrop(page, p, a, grown, ratio))).rect;
    if (cut.x <= px.x && cut.y <= px.y && cut.x + cut.w >= px.x + px.w && cut.y + cut.h >= px.y + px.h) {
      reportEdges(zid, grown, cut, msgs);
      grown = cut;
    }
    let z = p.spec.assets.find(x => x.id === zid);
    if (!z) { z = { id: zid, kind: "image", ref: a.ref, mime: a.mime, width: 1, height: 1, aiGenerated: false, mirror: "never", tool: "screenshot", shot: { ...structuredClone({ v: 1, kind: "screenshot", source: shot.source, original: shot.original, textPx: shot.textPx, textPxFrom: shot.textPxFrom }), step: shot.step, zoomOf: a.id, steps: [], callouts: [] } }; p.spec.assets.push(z); }
    z.shot.steps = [...shot.steps.filter(s => s.op === "cover"), { op: "crop", rect: grown }];
    c.zoom = { asset: zid };
    await withPage(o, page => rebuildPicture(page, p, z, cap));
    // an inset is about 0.46 of the frame wide, the picture behind it fills the frame: the magnification is the ratio of their scales
    const mag = Math.round(0.46 * L.view(shot).w / grown.w * 10) / 10;
    msgs.push(`قصينا صورة التكبير ${zid} من الأصل بدقته الكاملة (تكبير حوالي ×${mag}).`);
    if (mag < 1.4) msgs.push("لو هتعرضه كإطار تكبير صغير فوق الصورة: التكبير ضعيف (×" + mag + ") لأن المنطقة واسعة. ضيّقها على حاجة صغيرة (زرار، أيقونة، كلمة)، أو اعرضه كشريحة تكبير كاملة بالأمر place.");
  }
  return { changed: true, assetId: a.id, callout: c.id, messages: [...msgs, `التعليق ${c.id} (${c.kind}) رقم ${c.n} جاهز${c.label ? ` بعنوان «${c.label}»` : ""}.`] };
}

/* ------------------------------------------------------------------ placing a shot on a slide */

/** The looks this build has installed (a hidden look is not installed until it ships), as {id, version}. */
async function installedLooks(page) {
  return page.evaluate(() => CS.core.registry.listPresets().map(x => ({ id: x.id, version: x.version || "1.0" })));
}

/** How much of the room a frame leaves empty: 0 when it fills the room, 1 when it takes none of it. */
const waste = (frame, room) => Math.round((1 - (frame.w * frame.h) / Math.max(1, room.w * frame.availH)) * 100) / 100;

async function placeSlide(o, p, session, slideId, recipe, assetIds, log) {
  const slide = p.spec.slides.find(s => s.id === slideId) || fail(`no slide ${slideId}`, EXIT.NOINPUT);
  if (slide.type === "cover" || slide.type === "poster") fail("الغلاف مايشيلش لقطة، استخدم شريحة داخلية (a cover cannot hold a screenshot layout; use an inner slide)");
  if (slide.free && !/class="f-shot/.test(slide.free.html || "") && !o.replace) fail(`slide ${slideId} already has a layout that is not a screenshot layout; add --replace to lay it out again from its fields`, 75);
  const assets = assetIds.map(id => assetOf(p.spec, id)), map = byId(p.spec), rtl = rtlOf(p.spec);
  if (!["step", "zoom", "pair"].includes(recipe) || (recipe !== "pair" && assets.length !== 1)) fail("استخدم صورة واحدة أو اختار pair لصورتين (step and zoom take one picture, pair takes two)", EXIT.USAGE);
  if (recipe === "zoom" && !map[assets[0].shot.zoomOf]) fail("the zoom recipe needs a picture cut with callout --kind zoom (its parent is shown as the locator)");
  if (recipe === "pair" && assets.length !== 2) fail("the pair recipe needs two pictures: --asset before --with after");
  // words a person edited in the Studio stay: the layout's own labels win over the record's
  const labels = L.labelsFromHtml(slide.free?.html || "");
  // a label the creator just gave through callout --label wins over the words the layout holds
  assets.forEach((a, i) => { for (const [cid, text] of Object.entries(p.relabel?.[a.id] || {})) labels[(recipe === "pair" ? (i ? "b" : "a") : "") + cid] = text; });
  const tabs = [labels["tab-a"] ?? (rtl ? "قبل" : "Before"), labels["tab-b"] ?? (rtl ? "بعد" : "After")];
  const css = html => BASE + html;
  const sel = recipe === "pair" ? ".f-stack" : ".f-stage";
  const inLook = (spec, look) => { const sp = structuredClone(spec); sp.style = { ...sp.style, presetId: look.id + "@" + look.version }; return sp; };
  const withFree = (free, look = null) => { const s = structuredClone(p.spec); s.slides.find(x => x.id === slideId).free = free; return look ? inLook(s, look) : s; };
  // 1. the room: the slide with its own text and an empty stage, in EVERY look installed in this build (no setting: a look that is not shipped
  // is not installed). A personal look is its base look with overrides, so its room is the base look's.
  const looks = await installedLooks(session.page), skeleton = { html: L.skeletonHtml(recipe, slide), css: css(L.SKELETON_CSS) }, rooms = {};
  for (const look of looks) {
    try { const m = await measure(session.page, withFree(skeleton, look), p.brand, slideId, { stage: sel }); if (m.stage[0] && m.stage[0].w > 0) rooms[look.id] = { w: Math.floor(m.stage[0].w), h: Math.floor(m.stage[0].h) }; } catch (e) { /* a look this build cannot draw */ }
  }
  if (!Object.keys(rooms).length) fail("could not measure the room for the picture");
  const grids = {};
  for (const a of [...assets, ...assets.flatMap(x => (x.shot.zoomOf ? [map[x.shot.zoomOf]] : []))]) grids[a.id] = await lumaGrid(session.page, a.ref);
  const args = extra => ({ recipe, slide, assets, byId: map, rooms, rtl, labels, tabs, grids, digits: p.spec.locale?.digits, ...extra });
  // 2. a first layout with estimated labels, rendered to read the real width of every label and tab
  let built = L.buildSlide(args({}));
  const m2 = await measure(session.page, withFree({ html: built.html, css: css(built.css) }), p.brand, slideId, { chips: ".f-chip,.f-tab" });
  const chips = {};
  for (const c of m2.chips) if (c.edit) chips[c.edit.replace(/^label-/, "")] = c.w;
  // 3. the layout again with the measured widths, then drawn in every look to read the frame each one really gives the picture
  built = L.buildSlide(args({ chips }));
  let free = { html: built.html, css: css(built.css) };
  const cutLooks = new Set();
  const drawn = async fr => {
    const out = {};
    for (const look of looks) {
      if (!rooms[look.id]) continue;
      const m = await measure(session.page, withFree(fr, look), p.brand, slideId, { shots: ".f-shot", pics: ".f-area > .f-pic" });
      out[look.id] = m.shots.map(x => ({ w: Math.round(x.w), h: Math.round(x.h) }));
      // the picture is whole when its box has its own shape; a box of another shape would cut it (or letterbox it)
      m.pics.forEach((x, i) => { if (assets[i] && Math.abs(x.w / x.h / L.ratioOf(assets[i]) - 1) > 0.012) cutLooks.add(look.id); });
    }
    return out;
  };
  let seen = await drawn(free);
  // the callouts were laid out at the smallest frame the plan expected: when a look really gives a smaller one, lay them out at that
  const smallest = assets.map((a, i) => Math.min(...Object.values(seen).map(v => v[i]?.w ?? Infinity)));
  if (smallest.some((w, i) => w < built.frames[i].ref.w * 0.98)) {
    built = L.buildSlide(args({ chips, refs: Object.fromEntries(assets.map((a, i) => [a.id, { w: smallest[i] }])) }));
    free = { html: built.html, css: css(built.css) };
    cutLooks.clear();
    seen = await drawn(free);
  }
  if (Buffer.byteLength(free.html) > 12000 || Buffer.byteLength(free.css) > 6000) fail(`the layout is too big for a free slide (html ${Buffer.byteLength(free.html)} of 12000, css ${Buffer.byteLength(free.css)} of 6000): fewer callouts`);
  p.spec.slides.find(s => s.id === slideId).free = free;
  // A new placement displaces the previous pictures. Keeping their layout would claim extra frames on the next edit.
  for (const a of p.spec.assets) if (a.shot?.layout?.slide === slideId && !assetIds.includes(a.id)) delete a.shot.layout;
  const lookIds = Object.keys(seen);
  assets.forEach((a, i) => {
    a.shot.layout = { recipe, slide: slideId, ...(recipe === "pair" ? { role: i ? "after" : "before" } : {}), fit: Object.fromEntries(lookIds.map(l => [l, seen[l][i]?.w ?? 0])) };
    // the record keeps the words the layout holds, so a layout built again from the record loses none
    a.shot.callouts.forEach(c => { const w = labels[(recipe === "pair" ? (i ? "b" : "a") : "") + c.id]; if (w) c.label = w; });
  });
  const m3 = await measure(session.page, withFree(free), p.brand, slideId, { pics: ".f-pic", rows: ".f-row" });
  // the smallest text of each picture, as drawn in each look
  const small = [];
  assets.forEach((a, i) => { const worst = lookIds.map(l => ({ look: l, ...L.textOnSlide(a.shot, seen[l][i].w) })).sort((x, y) => x.slidePx - y.slidePx)[0]; if (worst.slidePx < L.MIN_TEXT_SLIDE_PX) small.push({ id: a.id, slide: slideId, ...worst }); });
  const canvas = p.spec.canvas || { w: 1080, h: 1440 }, area = canvas.w * canvas.h;
  const share = Object.fromEntries(lookIds.map(l => [l, Math.round(assets.reduce((t, a, i) => t + seen[l][i].w * seen[l][i].h, 0) / area * 1000) / 10]));
  // the crop each picture would need to fill its room in the look the post is in (a tighter look then shows it smaller, never cut)
  const own = (p.spec.style?.presetId || "").split("@")[0], current = rooms[own] ? own : built.plan.tight, tight = built.plan.tight;
  const roomOf = (look, i) => recipe === "pair" ? (built.plan.side ? { w: Math.floor((rooms[look].w - L.PAIR_GAP.side) / 2), h: rooms[look].h } : { w: rooms[look].w, h: Math.floor((rooms[look].h - L.PAIR_GAP.stack) / 2) }) : rooms[look];
  const advice = assets.map((a, i) => {
    const byLook = Object.fromEntries(Object.keys(rooms).map(l => [l, { w: roomOf(l, i).w, h: built.plan.perLook[l][i].availH }]));
    const f = built.plan.perLook[current][i], best = L.bestRatio(a, byLook, current);
    return { id: a.id, ratio: Math.round(f.ratio * 1000) / 1000, ideal: best.ratio, readable: best.readable, waste: waste(f, roomOf(current, i)), look: current };
  });
  return { slideId, recipe, rooms, cutLooks: [...cutLooks], unreadable: small, tightest: tight, current, looksMeasured: lookIds, side: !!built.plan.side, share, advice, fit: Object.fromEntries(assets.map((a, i) => [a.id, a.shot.layout.fit])),
    frames: built.frames.map((f, i) => ({ id: f.id, w: f.w, h: f.h, band: f.band, ratio: Math.round(f.w / f.h * 1000) / 1000, insetClear: f.layout.every(e => !e.inset || e.inset.clear) })), measured: { pictures: m3.pics.length, rows: m3.rows.length }, free: { htmlBytes: Buffer.byteLength(free.html), cssBytes: Buffer.byteLength(free.css) } };
}

/** The messages `place` prints about the shape of a crop: when it leaves more than 8 % of the room empty, the ratio that would fill it. */
function fitMessages(r, recipe) {
  return r.advice.filter(x => x.waste > 0.08).map(x => `الصورة ${x.id} بتسيب ${Math.round(x.waste * 100)}٪ من المساحة فاضية في ستايل ${x.look}: نسبتها ${x.ratio}:1 والمساحة بتتملي بنسبة ${x.ideal}:1. قُص بالنسبة دي: crop --asset ${x.id} --ratio ${x.ideal}:1 (أو place --fit بيعملها لوحده). The picture leaves ${Math.round(x.waste * 100)}% of the room empty: crop to ${x.ideal}:1.`);
}

async function doPlace(o, p, log) {
  if (!o.slide || !o.asset) fail("الأمر place محتاج --slide و--asset (place needs --slide and --asset)", EXIT.USAGE);
  const recipe = o.recipe || (assetOf(p.spec, o.asset).shot.zoomOf ? "zoom" : o.with ? "pair" : "step");
  const ids = o.with ? [o.asset, o.with] : [o.asset], work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shots-"));
  let session;
  const notes = [];
  try {
    session = await openStudio(o, p, p.spec, work, log);
    const pre = await presenterInputs(session.page, p.spec, p.brand);
    p.brand = pre.brand ?? p.brand;
    let r = await placeSlide(o, p, session, o.slide, recipe, ids, log);
    if (o.fit) {
      // the crops that fill the room: each picture re-cut around its own centre to the ratio the tightest look gives it
      const cap = refCap(p.runtime.schema), cut = [];
      await withPage(o, async page => {
        for (const x of r.advice.filter(y => y.waste > 0.08)) {
          const a = assetOf(p.spec, x.id), v = L.view(a.shot), want = L.withRatio(v, x.ideal, a.shot.original);
          if (Math.abs(want.w * want.h - v.w * v.h) < 4) continue;
          const snapped = await snapCrop(page, p, a, want, x.ideal);
          reportEdges(a.id, want, snapped.rect, notes);
          a.shot.steps = L.setStep(a.shot.steps, { op: "crop", rect: snapped.rect });
          if (!snapped.clean) notes.push(`حافة القص في ${a.id} لسه بتقطع سطر كلام ومفيش فاصل قريب: قُص بنفسك قبل الصف اللي بيتقطع (crop edge still cuts a line of text).`);
          await rebuildPicture(page, p, a, cap); cut.push(a);
        }
      });
      if (cut.length) {
        r = await placeSlide(o, p, session, o.slide, recipe, ids, log);
        for (const a of cut) { const lost = L.flagged(a.shot); notes.push(`قصينا ${a.id} بنسبة تملا المساحة.${lost.length ? ` التعليقات ${lost.join("، ")} بقت برّه الصورة: حرّكها أو وسّع القص.` : ""}`); if (lost.length) r.flagged = [...(r.flagged || []), ...lost]; }
      }
    }
    return { changed: true, ...r, unreadable: r.unreadable.map(t => t.id), messages: [...notes, ...r.unreadable.map(t => `النص في ${t.id} صغير على الموبايل في ستايل ${t.look}: ${t.slidePx} بكسل على الشريحة (${t.phonePx} على الموبايل) والحد ${L.MIN_TEXT_SLIDE_PX}${t.assumed ? " (مقدّر)" : ""}. قُص اللقطة أقرب أو قصّر العنوان.`),
      `رتّبنا الشريحة ${o.slide.slice(1)}${r.side ? " (قبل وبعد جنب بعض)" : ""}: الصورة بتاخد ${Object.entries(r.share).map(([k, v]) => `${v}٪ في ${k}`).join("، ")} من الشريحة، والتعليقات حقيقية فوقها.`, ...fitMessages(r, recipe)] };
  } finally { if (session) await session.close(); fs.rmSync(work, { recursive: true, force: true }); }
}

/** After a change to a picture, every slide that shows it is laid out again, so a re-crop moves the callouts with the picture. */
async function replaceAfter(o, p, ids, log) {
  // A 2.0 post can have stale shot.layout records from replaced pictures. The drawn frames give the actual ids and pair order.
  const slides = p.spec.slides.filter(s => /class="f-shot/.test(s.free?.html) && L.picturesOf(s.free.html).some(id => ids.includes(id)));
  if (!slides.length) return [];
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shots-"));
  let session; const done = [];
  try {
    session = await openStudio(o, p, p.spec, work, log);
    const pre = await presenterInputs(session.page, p.spec, p.brand);
    p.brand = pre.brand ?? p.brand;
    for (const slide of slides) {
      const held = L.picturesOf(slide.free.html, true);
      const recipe = held.length === 2 ? "pair" : /class="f-loc /.test(slide.free.html) ? "zoom" : "step";
      done.push(await placeSlide(o, p, session, slide.id, recipe, held, log));
    }
  } finally { if (session) await session.close(); fs.rmSync(work, { recursive: true, force: true }); }
  return done;
}

/** Every screenshot slide laid out again for the look and the words it has now (after a restyle or a text edit). */
async function doReplace(o, p, log) {
  const ids = [...new Set((p.spec.assets || []).filter(a => a.shot?.layout).map(a => a.id))];
  const done = await replaceAfter(o, p, ids, log);
  const small = done.flatMap(d => d.unreadable);
  return { changed: done.length > 0, assetId: ids[0], placed: done, unreadable: small.map(t => t.id),
    messages: [...(done.length ? [`اتعاد ترتيب ${done.length} شريحة بلقطات.`] : ["مفيش شرايح بلقطات محتاجة ترتيب."]),
      ...small.map(t => `النص في ${t.id} (الشريحة ${t.slide.slice(1)}) صغير على الموبايل في الستايل ده: ${t.slidePx} بكسل على الشريحة والحد ${L.MIN_TEXT_SLIDE_PX}. قُص اللقطة أقرب (crop) أو قصّر العنوان.`)] };
}

/* ------------------------------------------------------------------ list and check */

function doList(o, p) {
  const list = readList(p), assets = (p.spec.assets || []).filter(a => a.shot && !a.shot.zoomOf);
  const rows = (list?.shots || []).map(r => { const a = assets.find(x => x.shot.step === r.step); return { ...r, registered: a ? a.id : null, sourcePage: a?.shot.source.page || null, pageDiffers: !!(a && r.page && a.shot.source.page && !L.samePage(r.page, a.shot.source.page)) }; });
  return { changed: false, hasList: !!list, rows, unlisted: assets.filter(a => !list?.shots.some(r => r.step === a.shot.step)).map(a => a.id) };
}

function doCheck(o, p) {
  const findings = [], assets = (p.spec.assets || []).filter(a => a.shot);
  for (const a of assets) {
    validateOne(a, p.spec).forEach(m => findings.push({ asset: a.id, severity: "BLOCK", message: m }));
    try { originalFile(p, a.shot); } catch (e) { findings.push({ asset: a.id, severity: "BLOCK", message: e.message }); }
    L.flagged(a.shot).forEach(id => findings.push({ asset: a.id, severity: "BLOCK", message: `callout ${id} leaves the picture` }));
    if (a.shot.callouts.length > L.MAX_CALLOUTS) findings.push({ asset: a.id, severity: "FIX", message: `${a.shot.callouts.length} callouts on one picture (at most ${L.MAX_CALLOUTS})` });
    if (a.shot.listed?.page && a.shot.source.page && !L.samePage(a.shot.listed.page, a.shot.source.page)) findings.push({ asset: a.id, severity: "NOTE", message: `taken from ${a.shot.source.page}, the shot list names ${a.shot.listed.page}` });
  }
  return { changed: false, findings, assets: assets.map(a => a.id) };
}
const validateOne = (a, spec) => L.validateShot(a, spec);

/* ------------------------------------------------------------------ entry */

export async function runShot(argv, { log = m => process.stderr.write(m + "\n") } = {}) {
  const o = parseShotArgs(argv);
  if (Number(process.versions.node.split(".")[0]) < 22) throw new LaneError("E_NO_CAPABILITY", "Node.js 22 or newer is required", EXIT.INTERNAL);
  process.env.PYTHONIOENCODING ||= "utf-8";
  const p = post(o);
  const run = { list: doList, register: doRegister, crop: doCrop, remove: doRemove, cover: doCover, scale: doScale, callout: doCallout, place: doPlace, replace: doReplace, check: doCheck }[o.command];
  let result = await run(o, p, log);
  if (result.changed && !["place", "replace", "remove", "register"].includes(o.command)) {
    // every slide that shows a changed picture is laid out again with it
    const touched = [result.assetId, ...(p.spec.assets || []).filter(a => a.shot?.zoomOf === result.assetId).map(a => a.id)];
    const again = await replaceAfter(o, p, touched, log);
    if (again.length) result.placed = again;
  }
  if (result.changed) {
    const problems = p.runtime.validate(p.spec);
    if (!problems.ok) fail("the spec would stop matching its schema: " + JSON.stringify([...problems.errors, ...(problems.structure || [])].slice(0, 3)));
    for (const a of p.spec.assets || []) if (a.shot) { const bad = validateOne(a, p.spec); if (bad.length) fail(bad.join("; ")); originalFile(p, a.shot); }
    const saved = savePlanSpec(p.specFile, p.spec, p.input.raw);
    result.saved = saved;
  }
  const code = result.findings?.some(f => f.severity === "BLOCK") ? EXIT.BLOCK : result.flagged?.length || result.unreadable?.length || result.findings?.some(f => f.severity === "FIX") ? EXIT.FIX : EXIT.OK;
  return { code, result: { ok: code === 0, shot: true, command: o.command, ...result } };
}

export function shotText(r) {
  if (r.command === "list") return !r.hasList ? "مفيش قايمة لقطات لسه (shots/shot-list.json)." : r.rows.map(x => `الخطوة ${x.step}: ${x.screen} — ${x.control}${x.hide?.length ? ` · يتخبّى: ${x.hide.join("، ")}` : ""} ${x.registered ? `(اتسجّلت ${x.registered})` : "(لسه)"}${x.pageDiffers ? " ⚠ صفحة مختلفة" : ""}`).join("\n");
  if (r.command === "check") return r.findings.length ? r.findings.map(f => `${f.severity} ${f.asset}: ${f.message}`).join("\n") : "سجلات اللقطات سليمة.";
  return [...(r.messages || []), ...(r.placed || []).map(x => `الشريحة ${x.slideId.slice(1)} اتعاد ترتيبها مع الصورة.`)].join("\n");
}

if (process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url) {
  const argv = process.argv.slice(2), text = argv.includes("--format") && argv[argv.indexOf("--format") + 1] === "text";
  if (argv.includes("--help") || argv.includes("-h")) process.stdout.write(USAGE + String.fromCharCode(10));
  else runShot(argv).then(({ code, result }) => { process.stdout.write((text ? shotText(result) : JSON.stringify(result)) + "\n"); process.exitCode = code; }).catch(e => {
    const code = e.exit || (e.code === "ENOENT" ? EXIT.NOINPUT : EXIT.INTERNAL);
    process.stderr.write(`cs-error: ${seen(e).code || "E_INTERNAL"}: ${e.message}\n`);
    if (!text) process.stdout.write(JSON.stringify({ ok: false, error: { code: e.code || "E_INTERNAL", message: e.message } }) + "\n");
    process.exitCode = code;
  });
}
