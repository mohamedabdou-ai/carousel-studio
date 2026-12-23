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

async function webp(images) {
  const browser = await launchChromium({ chromium: process.env.CS_CHROME });
  try {
    const page = await browser.newPage({ offline: true, serviceWorkers: "block" });
    const out = {};
    for (const [key, src] of Object.entries(images)) {
      out[key] = await page.evaluate(convert, src).catch(() => null);
    }
    return out;
  } finally {
    await browser.close();
  }
}

if (process.argv.includes("--help") || process.argv.includes("-h")) {
  console.log("usage: node studio_images.mjs poses|webp < request.json (internal Studio page helper)");
} else {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));
  process.stdout.write(JSON.stringify(process.argv[2] === "poses" ? poses(input) : await webp(input)));
}
