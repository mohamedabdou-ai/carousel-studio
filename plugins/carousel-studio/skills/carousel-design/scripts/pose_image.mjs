// Local portrait/alpha preparation used by plates.mjs and the standalone brand skill.
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { EXIT, LaneError, launchChromium } from "./chromium.mjs";
import { broke } from "./usage.mjs";

// A plain resize keeps the supplied ground (or avatar transparency). A large cutout
// can opt into two alpha ramps so the same pixels work in Studio and static export.
// `crop` is the part to show ([left, top, width, height] of 1); `room` is [least, most, cut to] of
// width over height: a photo outside it is cut around its middle.
export async function preparePose(page, source, { edge, maxSide, cap, crop, room }) {
  return page.evaluate(async ({ source, edge, maxSide, cap, crop, room }) => {
    const im = new Image(); im.src = source; await im.decode();
    const { naturalWidth: iw, naturalHeight: ih } = im;
    if (Math.max(iw, ih) > 16384 || iw * ih > 64 * 1024 * 1024) throw new Error("original exceeds the canvas size limit");
    let [x, y, w, h] = (crop || [0, 0, 1, 1]).map((v, i) => v * (i % 2 ? ih : iw));
    const cut = Boolean(room) && !crop && (w / h < room[0] || w / h > room[1]);
    if (cut) {
      [w, h] = [Math.min(w, h * room[2]), Math.min(h, w / room[2])];
      [x, y] = [(iw - w) / 2, (ih - h) / 2];
    }
    const firstSide = Math.min(maxSide, Math.max(w, h));
    let fade = edge;
    for (let side = firstSide; side >= 1; side = Math.floor(side * .8)) {
      const scale = side / Math.max(w, h), canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(w * scale)); canvas.height = Math.max(1, Math.round(h * scale));
      const ctx = canvas.getContext("2d", { willReadFrequently: Boolean(edge) });
      ctx.imageSmoothingQuality = "high"; ctx.drawImage(im, x, y, w, h, 0, 0, canvas.width, canvas.height);
      if (edge && side === firstSide) {
        const rgba = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
        const transparent = rgba.some((v, i) => i % 4 === 3 && v < 255);
        if (edge === "auto") fade = transparent ? "left" : null;
        else if (!transparent) throw new Error("edge fading needs a source with transparency");
      }
      if (fade) {
        ctx.globalCompositeOperation = "destination-in";
        const from = fade === "right" ? 0 : canvas.width;
        const inward = ctx.createLinearGradient(from, 0, canvas.width - from, 0);
        const bottom = ctx.createLinearGradient(0, 0, 0, canvas.height);
        for (const [ramp, start] of [[inward, .76], [bottom, .81]]) {
          ramp.addColorStop(start, "#000"); ramp.addColorStop(.99, "transparent");
          ctx.fillStyle = ramp; ctx.fillRect(0, 0, canvas.width, canvas.height);
        }
      }
      for (const quality of [.90, .80, .70]) {
        const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/webp", quality));
        if (blob?.type !== "image/webp") throw new Error("WebP encoding is unavailable");
        if (blob.size > 350000 || "data:image/webp;base64,".length + 4 * Math.ceil(blob.size / 3) > cap) continue;
        const ref = await new Promise((resolve, reject) => {
          const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.onerror = () => reject(reader.error);
          reader.readAsDataURL(blob);
        });
        return { ref, mime: blob.type, width: canvas.width, height: canvas.height, bytes: blob.size, ...(edge === "auto" ? { cutout: Boolean(fade) } : {}), ...(cut ? { cut } : {}) };
      }
    }
    throw new Error("cannot encode a pose within the asset cap");
  }, { source, edge, maxSide, cap, crop, room });
}

// The brand CLI receives the prepared bytes on stdout and owns the atomic, versioned write.
async function main(args) {
  if (args.includes("--help")) { console.log("usage: node pose_image.mjs pose|framed|avatar|sample LOCAL_IMAGE\n       node pose_image.mjs photo LOCAL_IMAGE '{\"crop\":[0,0,1,1],\"room\":[1.25,2.2,1.6]}'"); return; }
  const [mode, file, how] = args;
  if (args.length !== (mode === "photo" ? 3 : 2) || !["pose", "framed", "avatar", "sample", "photo"].includes(mode))
    throw new LaneError("E_USAGE", "Expected pose, framed or avatar and one local image, or photo with an image and how to show it.", EXIT.USAGE);
  const mime = { ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp" }[path.extname(file).toLowerCase()];
  if (!mime) throw new LaneError("E_IMAGE", "Supply a local PNG, JPEG or WebP.", EXIT.DATA);
  const source = "data:" + mime + ";base64," + fs.readFileSync(file).toString("base64");
  const browser = await launchChromium({ chromium: process.env.CS_CHROME });
  try {
    const page = await browser.newPage({ offline: true, serviceWorkers: "block" });
    if (mode === "sample") {
      const info = await page.evaluate(async src => {
        const im = new Image();
        im.src = src;
        await im.decode();
        if (im.naturalWidth * im.naturalHeight > 64 * 1024 * 1024) throw new Error("Image too large");
        const canvas = document.createElement("canvas"), n = 64;
        canvas.width = canvas.height = n;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(im, 0, 0, n, n);
        const data = ctx.getImageData(0, 0, n, n).data, pixels = [];
        let edge = 0, clear = 0;
        for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
          const i = 4 * (n*y + x), alpha = data[i+3];
          if (alpha >= 128) pixels.push([data[i], data[i+1], data[i+2]]);
          if (Math.min(x,y,n-1-x,n-1-y) < 3) { edge++; if (alpha < 64) clear++; }
        }
        return { pixels, cutout: clear >= .12 * edge };
      }, source);
      process.stdout.write(JSON.stringify(info));
      return;
    }
    if (mode === "photo") {
      const { crop, room } = JSON.parse(how);
      process.stdout.write(JSON.stringify({ cut: false, ...await preparePose(page, source, { maxSide: 1600, cap: 2_000_000, crop, room }) }) + "\n");
      return;
    }
    const size = { maxSide: mode === "avatar" ? 192 : 960, cap: 2_000_000 };
    const first = await preparePose(page, source, { ...size, edge: mode === "pose" ? "auto" : null });
    const result = first.cutout ? { left: first.ref, right: (await preparePose(page, source, { ...size, edge: "right" })).ref }
      : { portrait: first.ref };
    process.stdout.write(JSON.stringify(result) + "\n");
  } catch (error) {
    throw new LaneError("E_IMAGE", error.message, EXIT.DATA);
  } finally { await browser.close(); }
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href)
  main(process.argv.slice(2)).catch(error => { broke(error); process.stderr.write(String(error.message) + "\n"); process.exitCode = error.exit || EXIT.INTERNAL; });
