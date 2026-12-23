#!/usr/bin/env node
// V6c: DOM-free planner CLI. CS_RUNTIME_DIR allows a private integration build.
// --preset with --save-plan also updates style.presetId when a plan is produced.
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { isDeepStrictEqual } from "node:util";
import { fileURLToPath, pathToFileURL } from "node:url";
import { EXIT, LaneError } from "./cover_video.mjs";
import { seen } from "./usage.mjs";

const SK = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const USAGE = "usage: node plan.mjs --spec FILE [--brand FILE] [--preset ID] [--replan] [--save-plan] [--format json|text]";
export function readPlanSource(file, what = "input") {
  let raw;
  try { raw = fs.readFileSync(file, "utf8"); }
  catch (e) { throw new LaneError(e.code === "ENOENT" ? "E_USAGE" : "E_INPUT", `${what} ${file}: ${e.message}`, e.code === "ENOENT" ? EXIT.NOINPUT : EXIT.DATA); }
  try { return { value: JSON.parse(raw.replace(/^\uFEFF/, "")), raw }; }
  catch (e) { throw new LaneError("E_SCHEMA", `${what} ${file}: invalid JSON (${e.message})`, EXIT.DATA); }
}
export function readPlanJson(file, what = "input") { return readPlanSource(file, what).value; }

export function loadPlanner({ runtimeDir = process.env.CS_RUNTIME_DIR || path.join(SK, "runtime") } = {}) {
  const sandbox = { TextEncoder, TextDecoder, console: { log() {}, warn() {}, error() {} } };
  sandbox.window = sandbox;
  vm.createContext(sandbox, { codeGeneration: { strings: false, wasm: false } });
  for (const chunk of ["core", "approval", "art", "visual"]) {
    const file = path.join(runtimeDir, `cs-${chunk}.js`);
    if (!fs.existsSync(file)) throw new LaneError("E_NO_CAPABILITY", `missing runtime chunk cs-${chunk}.js`, EXIT.INTERNAL);
    vm.runInContext(fs.readFileSync(file, "utf8"), sandbox, { filename: file, timeout: 10000 });
  }
  const C = sandbox.CS, V = C.visual;
  if (!V?.plan || !V.caps) throw new LaneError("E_NO_CAPABILITY", "planner/caps unavailable; rebuild core, art and visual together", EXIT.INTERNAL);
  const data = (file) => readPlanJson(path.join(SK, "data", file));
  // Match build_studio.py load_rules: geometry and padEnd depend on the registered platform.
  C.core.registry.registerRules({
    qaRules: data("qa-rules.json"), copy: data("rules/copy.json"), ortho: data("rules/ortho.json"),
    dialects: Object.fromEntries(["eg", "gulf", "levant", "msa-white", "en"].map((id) => [id, data(`dialects/${id}.json`)])),
    platform: data("platform-instagram.json"), locale: data("locale-defaults.json"),
    postingGuide: fs.existsSync(path.join(SK, "data/posting-guide.json")) ? data("posting-guide.json") : null
  });
  const blocks = {};
  for (const [id, file] of Object.entries({
    "cs-icon-pack": "icons/pack.json", "cs-icon-index": "icons/index.json", "cs-icon-concepts": "icons/concepts.json",
    "cs-icon-stem": "icons/stem.json", "cs-icon-objects": "icons/objects.json", "cs-emoji-map": "icons/emoji-map.json",
    "cs-free-design": "free-design.json", "cs-art-marks": "art/marks.json", "cs-art-direction": "art-direction.json"
  })) blocks[id] = readPlanJson(path.join(SK, "data", file), id);
  const scenes = path.join(SK, "data/art/scenes.json");
  if (fs.existsSync(scenes)) blocks["cs-art-scenes"] = readPlanJson(scenes);
  V._.blocks = blocks;
  return { CS: C, caps: JSON.parse(JSON.stringify(V.caps())) };
}

/* The sketch before design: the same pure code the Studio's Preview draws with (CS.ui._pure.sketchModel in cs-visual-ui.js), read here without a page.
 * The chunk only registers into CS.ui._ while it loads, so a bare registry stands in for the Studio's helpers. The words come from the Studio's own string files. */
export function loadSketch({ runtimeDir = process.env.CS_RUNTIME_DIR || path.join(SK, "runtime") } = {}) {
  const sandbox = { console: { log() {}, warn() {}, error() {} }, CS: { ui: { _: { panels: {}, checkExtras: {}, slideExtras: {}, editors: {} } }, qa: { _: {} }, core: {} } };
  sandbox.window = sandbox;
  vm.createContext(sandbox, { codeGeneration: { strings: false, wasm: false } });
  const file = path.join(runtimeDir, "cs-visual-ui.js");
  if (!fs.existsSync(file)) throw new LaneError("E_NO_CAPABILITY", "missing runtime chunk cs-visual-ui.js", EXIT.INTERNAL);
  vm.runInContext(fs.readFileSync(file, "utf8"), sandbox, { filename: file, timeout: 10000 });
  const pure = sandbox.CS.ui._pure || {};
  if (typeof pure.sketchModel !== "function" || typeof pure.sketchSvg !== "function") throw new LaneError("E_NO_CAPABILITY", "sketch unavailable; rebuild the runtime", EXIT.INTERNAL);
  const strings = {};
  for (const name of ["ui-strings.json", "ui-strings-studio.json"]) Object.assign(strings, readPlanJson(path.join(runtimeDir, name), name).strings);
  return { sketchModel: pure.sketchModel, sketchSvg: pure.sketchSvg, needsSketch: pure.needsSketch, strings };
}

export function planSpec(spec, brand = null, { preset: presetId, runtime, replan = false } = {}) {
  const { CS, caps } = runtime || loadPlanner();
  const schema = readPlanJson(path.join(SK, "schemas/spec.schema.json"));
  const validate = (s) => {
    const result = CS.core.schema.validateAgainst(schema, s);
    if (!result.ok) throw new LaneError("E_SCHEMA", `spec: ${JSON.stringify(result.errors.slice(0, 3))}`, EXIT.DATA);
  };
  validate(spec);
  if (brand) {
    const result = CS.core.schema.validateAgainst(readPlanJson(path.join(SK, "schemas/brand.schema.json")), brand);
    if (!result.ok) throw new LaneError("E_SCHEMA", "brand does not match brand.schema.json", EXIT.DATA);
  }
  const out = JSON.parse(JSON.stringify(spec));
  // Explicitly discard saved plans for a fresh design; covers and locked slides remain authoritative.
  if (replan) {
    for (const s of out.slides) if (s.type !== "cover" && !s.free && !s.visual?.lock) delete s.visual;
    delete out.style.planV;
  }
  const id = String(presetId || out.style.presetId).split("@")[0];
  if (!/^[a-z][a-z0-9-]*$/.test(id)) throw new LaneError("E_USAGE", "invalid preset ID", EXIT.USAGE);
  const preset = readPlanJson(path.join(SK, "styles", id, "preset.json"), "preset");
  const planned = CS.visual.plan(out, brand, preset, null, { caps });
  if (planned.slides.length && presetId) out.style.presetId = `${preset.id}@${preset.version}`;
  const byId = new Map(planned.slides.map((s) => [s.id, s]));
  let added = false;
  for (const slide of out.slides) {
    const p = byId.get(slide.id);
    if (p && !slide.free && !slide.visual) {
      added = true;
      slide.visual = p.visual;
      if (p.variant && !slide.variant) slide.variant = p.variant;
      if (slide.items && p.visual.rowIcons) slide.items = slide.items.map((item, i) => ({ ...item, icon: item.icon || p.visual.rowIcons[i] }));
    }
  }
  if (planned.slides.length) for (const [key, value] of Object.entries(planned.style)) if (out.style[key] == null || (key === "planV" && added)) out.style[key] = value;
  validate(out);
  return { spec: out, plan: { slides: out.slides.filter((s) => s.visual).map((s) => ({ id: s.id, visual: s.visual, ...(s.variant ? { variant: s.variant } : {}) })),
    style: { planV: out.style.planV || "", ...(out.style.motif ? { motif: out.style.motif } : {}) }, notes: planned.notes, capsHash: caps.hash } };
}

const STALE_LOCK_MS = 30 * 60 * 1000;   // a lock older than half an hour is taken over (the Python twin: STALE_LOCK_SECONDS)
function lockIsStale(lock) {
  let text, age;
  try { text = fs.readFileSync(lock, "utf8").trim(); age = Date.now() - fs.statSync(lock).mtimeMs; } catch { return false; }
  if (age > STALE_LOCK_MS) return true;
  if (!/^[0-9]+$/.test(text)) return false;
  try { process.kill(Number(text), 0); return false; }
  catch (e) { return e.code === "ESRCH"; }
}

/** The one lock of a post: exclusive creation of `<spec>.lock`, the file the Python writers (spec_edit.py, script_to_spec.py,
 *  extract_spec.py, publish_kit.py) create too, holding the writer's process id. A busy lock is a conflict (75); a lock whose process is
 *  gone, or that is older than half an hour, is stale and is taken over. */
export function withPostLock(file, work) {
  const lock = `${path.resolve(file)}.lock`;
  let fd;
  for (let attempt = 0; ; attempt++) {
    try { fd = fs.openSync(lock, "wx"); break; }
    catch (e) {
      if (e.code === "EEXIST" && attempt < 2 && lockIsStale(lock)) { fs.rmSync(lock, { force: true }); continue; }
      if (e.code === "EEXIST") throw new LaneError("E_CONFLICT", `another writer holds ${lock}; wait for it to finish and run the command again. If that session was closed, the lock goes by itself | الملف ده بيتعدّل دلوقتي من جلسة تانية: استنى لحظات وجرّب تاني`, 75);
      throw new LaneError("E_WRITE", `cannot take the pen: ${e.message}`, e.code === "ENOENT" ? EXIT.NOINPUT : EXIT.NOWRITE);
    }
  }
  try { fs.writeSync(fd, `${process.pid}\n`); return work(); }
  finally { fs.closeSync(fd); fs.rmSync(lock, { force: true }); }
}

// Same-directory rename is atomic. Refuse to overwrite an edit made since the caller read the spec. The post lock is held for the write.
export function savePlanSpec(file, spec, original, runtime) {
  return withPostLock(file, () => saveLocked(file, spec, original, runtime));
}

function saveLocked(file, spec, original, runtime) {
  const dir = path.dirname(path.resolve(file));
  let scratch;
  try {
    if (fs.readFileSync(file, "utf8") !== original) throw new LaneError("E_CONFLICT", "spec changed while planning", 75);
    // Every tool that rewrites a spec moves the approvals with the words or the look it changed.
    spec = (runtime || loadPlanner()).CS.core.approval.afterTool(JSON.parse(original.replace(/^﻿/, "")), spec);
    // Formatting and JSON escapes are not content changes; preserve the original bytes on replay.
    if (isDeepStrictEqual(JSON.parse(original.replace(/^\uFEFF/, "")), spec)) return false;
    const bytes = JSON.stringify(spec, null, 2) + "\n";
    scratch = fs.mkdtempSync(path.join(dir, ".cs-plan-"));
    const tmp = path.join(scratch, "spec.json");
    fs.writeFileSync(tmp, bytes, { encoding: "utf8", mode: fs.statSync(file).mode });
    if (fs.readFileSync(file, "utf8") !== original) throw new LaneError("E_CONFLICT", "spec changed while planning", 75);
    fs.renameSync(tmp, file);
    return true;
  } catch (e) {
    if (e instanceof LaneError) throw e;
    throw new LaneError("E_WRITE", `cannot save spec: ${e.code}`, EXIT.NOWRITE);
  } finally { if (scratch) fs.rmSync(scratch, { recursive: true, force: true }); }
}

async function main(argv) {
  const o = { format: "json" };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (["--help", "-h"].includes(a)) { process.stdout.write(USAGE + "\n"); return; }
    if (a === "--save-plan") { o.save = true; continue; }
    if (a === "--replan") { o.replan = true; continue; }
    if (!["--spec", "--brand", "--preset", "--format"].includes(a) || !argv[i + 1] || argv[i + 1].startsWith("--")) throw new LaneError("E_USAGE", USAGE, EXIT.USAGE);
    o[a.slice(2)] = argv[++i];
  }
  if (!o.spec || !["json", "text"].includes(o.format)) throw new LaneError("E_USAGE", USAGE, EXIT.USAGE);
  if (Number(process.versions.node.split(".")[0]) < 22) throw new LaneError("E_NO_CAPABILITY", "Node.js 22 or newer is required", EXIT.INTERNAL);
  const input = readPlanSource(o.spec, "spec");
  const result = planSpec(input.value, o.brand ? readPlanJson(o.brand, "brand") : null, { preset: o.preset, replan: o.replan });
  const saved = o.save ? savePlanSpec(o.spec, result.spec, input.raw) : false;
  process.stdout.write(o.format === "json" ? JSON.stringify({ ...result.plan, saved }) + "\n" : [
    `caps ${result.plan.capsHash}`, `saved ${saved}`,
    ...result.plan.notes.map((n) => `note ${n.code}${n.slide ? ` (${n.slide})` : ""}`),
    ...result.plan.slides.map((s) => `${s.id}: ${s.visual.anchor?.kind || "none"} / ${s.visual.recipe} / ${s.visual.tone}`)
  ].join("\n") + "\n");
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2)).catch((e) => {
  process.stderr.write(`cs-error: ${seen(e).code || "E_INTERNAL"}: ${e.message}\n`); process.exitCode = e.exit || EXIT.INTERNAL;
});
