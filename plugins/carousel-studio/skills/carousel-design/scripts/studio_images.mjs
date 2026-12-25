#!/usr/bin/env node
// Offline preparation for build_studio.py. The post and the brand are never written by this process.
import fs from "node:fs";
import { launchChromium } from "./chromium.mjs";
import { loadPlanner, readPlanJson } from "./plan.mjs";
import { fileURLToPath } from "node:url";

function poses({ spec, library, available }) {
  const { CS } = loadPlanner();
  const core = CS.core, read = file => readPlanJson(fileURLToPath(new URL("../" + file, import.meta.url)));
  core.registry.registerFonts({ registry: read("fonts/registry.json"), coverage: read("fonts/coverage.json") });
  core.registry.registerPreset(read("styles/presence/preset.json"), "");
  for (const pack of read("occasions/index.json").packs) core.registry.registerOccasion(read("occasions/" + pack.dir + "/pack.json"));
  const brand = { visual: { presenter: library } }, tokens = core.resolve.post(spec, brand);
  const lookup = (_, id) => available.includes(id) ? { url: "cs-person:" + id, mime: "image/webp" } : null;
  const selected = {};
  for (const [index, slide] of spec.slides.entries()) {
    // Selection only needs these context fields. The full composer also requires a mounted DOM archetype.
    const cx = { spec, slide, brand, tokens: core.resolve.slide(tokens, slide), index, total: spec.slides.length,
      type: slide.type, dir: spec.locale.dialect === "en" ? "ltr" : "rtl" };
    const p = core.presenter.select(cx, lookup);
    if (p && Object.hasOwn(library.poses || {}, p.key)) (selected[p.key] ||= []).push(p.assetId);
  }
  return selected;
}

// Runs in a blank, offline tab. Compare decoded RGBA, including edges around small Arabic glyphs and transparent artwork.
async function convert(src) {
  async function pixels(url) {
    const img = new Image();
    img.src = url;
    await img.decode();
    if (img.naturalWidth * img.naturalHeight > 32000000) throw Error("picture too large");
    const canvas = document.createElement("canvas");
    canvas.width = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const g = canvas.getContext("2d", { willReadFrequently: true });
    g.drawImage(img, 0, 0);
    return { canvas, data: g.getImageData(0, 0, canvas.width, canvas.height).data };
  }
  const { canvas, data } = await pixels(src);
  async function encode(quality) {
    const url = canvas.toDataURL("image/webp", quality);
    if (!url.startsWith("data:image/webp;base64,")) return null;
    const next = await pixels(url);
    if (canvas.width !== next.canvas.width || canvas.height !== next.canvas.height) return null;
    let sum = 0;
    for (let i = 0; i < data.length; i++) {
      const d = Math.abs(data[i] - next.data[i]);
      if (d > (quality === 1 || i % 4 === 3 ? 0 : 8)) return null;
      sum += d;
    }
    if (sum > data.length * .75 * .75) return null; // mean absolute RGB error <= 0.75, alpha exact
    return url.split(",")[1];
  }
  const exact = await encode(1);
  if (!exact || atob(exact).length <= 300000) return exact;
  const smaller = await encode(.92);
  return smaller && smaller.length < exact.length ? smaller : exact;
}

// Small product marks travel with Brand Home. Keep transparent edges, and reduce dimensions before sacrificing detail.
async function logo(src) {
  if (src.startsWith("data:image/svg+xml;base64,")) {
    // Local SVGs may omit the namespace in HTML. A standalone image decoder needs it.
    const svg = atob(src.split(",")[1]);
    if (!/<svg\b[^>]*\sxmlns\s*=/.test(svg)) {
      src = "data:image/svg+xml;base64," + btoa(svg.replace(/<svg\b/, '<svg xmlns="http://www.w3.org/2000/svg"'));
    }
  }
  const image = new Image();
  image.src = src;
  await image.decode();
  const w = image.naturalWidth, h = image.naturalHeight;
  if (!w || !h || w*h>32000000) throw Error("size");
  const canvas = document.createElement("canvas");
  for (let side = Math.min(768,Math.max(w,h)); side>=1; side=Math.floor(side*.75)) {
    const ratio = side/Math.max(w,h);
    canvas.width = Math.max(1,Math.round(w*ratio));
    canvas.height = Math.max(1,Math.round(h*ratio));
    const g=canvas.getContext("2d");
    g.imageSmoothingQuality="high";
    g.drawImage(image,0,0,canvas.width,canvas.height);
    for (const quality of [1,.92,.82]) {
      const url=canvas.toDataURL("image/webp",quality);
      if (url.startsWith("data:image/webp;") && atob(url.split(",")[1]).length<=40000) return url.split(",")[1];
    }
  }
  return null;
}

// The pictures of the week page: read on a phone, never exported again, so small counts more than exact.
async function page(src) {
  const image = new Image();
  image.src = src;
  await image.decode();
  const canvas = document.createElement("canvas"), scale = Math.min(1, 1080 / image.naturalWidth);
  canvas.width = Math.round(image.naturalWidth * scale);
  canvas.height = Math.round(image.naturalHeight * scale);
  const g = canvas.getContext("2d");
  g.imageSmoothingQuality = "high";
  g.drawImage(image, 0, 0, canvas.width, canvas.height);
  const url = canvas.toDataURL("image/webp", .8);
  return url.startsWith("data:image/webp;") ? url.split(",")[1] : null;
}
const png = file => "data:image/png;base64," + fs.readFileSync(file).toString("base64");

async function webp(images) {
  const browser = await launchChromium({ chromium: process.env.CS_CHROME });
  try {
    const tab = await browser.newPage({ offline: true, serviceWorkers: "block" }), shrink = { logos: logo, pages: page }[process.argv[2]] || convert;
    const out = {};
    for (const [key, src] of Object.entries(images)) {
      out[key] = await tab.evaluate(shrink, process.argv[2] === "pages" ? png(src) : src).catch(() => null);
    }
    return out;
  } finally {
    await browser.close();
  }
}

if (process.argv.includes("--help") || process.argv.includes("-h")) {
  console.log("usage: node studio_images.mjs poses|webp|logos|pages < request.json (internal Studio page helper)");
} else {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));
  process.stdout.write(JSON.stringify(process.argv[2] === "poses" ? poses(input) : await webp(input)));
}
