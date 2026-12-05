// Gate V1 as the exporter can measure it before encoding: every recipe loops on the poster (frame 0 = last frame = the exported PNG),
// never shows an empty frame between 0.4 s and 5.6 s, never flashes. Runs the style driver over all 180 frames.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { checkVideo } from "../../plugins/carousel-studio/skills/carousel-design/scripts/check_video.mjs";
import { agree, coverSpec, exportAndCheck, ffmpegAvailable, cannotMeasure, reachesTheBar, tookQuantizerPath } from "./harness/real-engine.mjs";
const CASES = [["mistakes", "story"], ["counter", "counter"], ["urgent", "drop-clock"], ["spread", "map-dots"], ["myth", "stamp"], ["steps", "reorder"], ["opinion", "highlight-sweep"], ["opinion", "calm"], ["heritage", "story"], ["heritage", "counter"], ["opinion", "curtain"], ["opinion", "zoom"], ["counter", "notify"], ["english", "split"]];
CASES.push(...["curtain", "zoom", "notify", "split"].map((id) => ["bare", id]));
CASES.push(["counter", "tally"], ["opinion", "read-along"], ["mistakes", "read-along"]);

// Item 4 of the cover-motion work: a device whose only H.264 encoder is a hardware one (a phone). Its first keyframe came out coarse (frame 0 against
// the poster SSIM 0.987 to 0.989, bar 0.99). The exporter now repeats the poster before frame 0 as long as a measurement says it must.
const HARDWARE_ONLY = `(() => {
  const real = VideoEncoder.isConfigSupported.bind(VideoEncoder), configure = VideoEncoder.prototype.configure;
  VideoEncoder.isConfigSupported = async (c) => c.hardwareAcceleration === "prefer-software" ? { supported: false } : real({ ...c, hardwareAcceleration: "prefer-hardware" });
  VideoEncoder.prototype.configure = function (c) { return configure.call(this, { ...c, hardwareAcceleration: "prefer-hardware" }); };
})()`;
// The same device with a hardware encoder that has no quantizer mode: the opening is then the only way to settle rate control before frame 0.
const HARDWARE_NO_QUANTIZER = `(() => {
  const real = VideoEncoder.isConfigSupported.bind(VideoEncoder), configure = VideoEncoder.prototype.configure;
  VideoEncoder.isConfigSupported = async (c) => c.hardwareAcceleration === "prefer-software" || c.bitrateMode === "quantizer" ? { supported: false } : real({ ...c, hardwareAcceleration: "prefer-hardware" });
  VideoEncoder.prototype.configure = function (c) { return configure.call(this, { ...c, hardwareAcceleration: "prefer-hardware" }); };
})()`;
const needTools = (t) => { for (const tool of ["ffprobe", "ffmpeg"]) { const p = spawnSync(tool, ["-version"], { windowsHide: true }); if (p.error || p.status) cannotMeasure(t, tool + " is not available"); } };
/** One plain fixture exported on a patched encoder, then the file measured by check_video.mjs. */
async function encodeFixture(t, fixture, patch, recipe = "highlight-sweep") {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-hw-"));
  try {
    const encoded = await t.page.evaluate(async ([patch, fixture, recipe]) => {
      eval(patch);
      const spec = JSON.parse(JSON.stringify(CS_FIXTURES[fixture]));
      spec.cover.motion = { recipe, feel: "calm", seconds: 6, fps: 30, source: "internal" };
      const progress = []; CS.on("cs:export-progress", (p) => { if (p.label === "prepare") progress.push([p.done, p.total]); });
      const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] }), poster = await CS.paint.raster(deck.slides[0].el, { type: "png" }); deck.dispose();
      const t0 = performance.now(), file = await CS.export.cover(spec, { brand: null, assets: () => null }), ms = performance.now() - t0;
      const b64 = (u) => { let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); };
      return { video: b64(file.bytes), poster: b64(poster.bytes), run: CS.export.mp4.lastRun, progress, ms: Math.round(ms) };
    }, [patch, fixture, recipe]);
    const file = path.join(work, "hw.mp4"), poster = path.join(work, "hw.png");
    fs.writeFileSync(file, Buffer.from(encoded.video, "base64")); fs.writeFileSync(poster, Buffer.from(encoded.poster, "base64"));
    return { ...encoded, check: checkVideo(file, { poster, expect: "1080x1440", seconds: 6, fps: 30 }), bytes: fs.statSync(file).size };
  } finally { fs.rmSync(work, { recursive: true, force: true }); }
}

export const hardwareTests = [
  {
    name: "hardware-only encoder: the opening is calibrated by measurement and the first frame meets the loop bar",
    async run(t) {
      for (const tool of ["ffprobe", "ffmpeg"]) { const p = spawnSync(tool, ["-version"], { windowsHide: true }); if (p.error || p.status) cannotMeasure(t, tool + " is not available"); }
      if (!(await t.page.evaluate(async () => (await VideoEncoder.isConfigSupported({ codec: "avc1.640028", width: 1080, height: 1440, bitrate: 8e6, framerate: 30, hardwareAcceleration: "prefer-hardware" })).supported))) cannotMeasure(t, "no hardware H.264 encoder here");
      const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-hw-"));
      try {
        const encoded = await t.page.evaluate(async (patch) => {
          eval(patch);
          const spec = JSON.parse(JSON.stringify(CS_FIXTURES.mistakes));
          spec.cover.motion = { recipe: "highlight-sweep", feel: "calm", seconds: 6, fps: 30, source: "internal" };
          const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] }), poster = await CS.paint.raster(deck.slides[0].el, { type: "png" }); deck.dispose();
          const file = await CS.export.cover(spec, { brand: null, assets: () => null });
          const b64 = (u) => { let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); };
          return { video: b64(file.bytes), poster: b64(poster.bytes), run: CS.export.mp4.lastRun };
        }, HARDWARE_ONLY);
        const file = path.join(work, "hw.mp4"), poster = path.join(work, "hw.png");
        fs.writeFileSync(file, Buffer.from(encoded.video, "base64")); fs.writeFileSync(poster, Buffer.from(encoded.poster, "base64"));
        const r = checkVideo(file, { poster, expect: "1080x1440", seconds: 6, fps: 30 });
        console.log(`# hardware-only: ${JSON.stringify({ opening: encoded.run.opening, tries: encoded.run.tries, frame0: r.loop.frame0VsPoster, last: r.loop.lastVsFrame0 })}`);
        t.ok(encoded.run.tries.length > 0, "a hardware encoder is measured before the real encode");
        t.eq(r.counts.block, 0, "V1 BLOCKs: " + JSON.stringify(r.results)); t.gte(r.loop.frame0VsPoster.ssim, 0.99); t.gte(r.loop.frame0VsPoster.psnr, 32);
        t.gte(r.loop.lastVsFrame0.ssim, 0.995); t.eq(r.info.frames, 180, "the frame count of the final file, opening frames cut away");
      } finally { fs.rmSync(work, { recursive: true, force: true }); }
    }
  },
  {
    name: "hardware table: four plain fixtures keep frame 0 at 0.996 and above with a quantizer-mode encoder and with one that has none",
    async run(t) {
      needTools(t);
      if (!(await t.page.evaluate(async () => (await VideoEncoder.isConfigSupported({ codec: "avc1.640028", width: 1080, height: 1440, bitrate: 8e6, framerate: 30, hardwareAcceleration: "prefer-hardware" })).supported))) cannotMeasure(t, "no hardware H.264 encoder here");
      const rows = [];
      for (const [name, patch] of [["hardware", HARDWARE_ONLY], ["hardware, no quantizer", HARDWARE_NO_QUANTIZER]]) for (const fixture of ["opinion", "mistakes", "counter", "english"]) {
        const r = await encodeFixture(t, fixture, patch);
        rows.push(`${name} ${fixture} ${r.check.loop.frame0VsPoster.ssim}/${r.check.loop.frame0VsPoster.psnr} dB (last against frame 0 ${r.check.loop.lastVsFrame0.ssim}/${r.check.loop.lastVsFrame0.psnr}) ${r.bytes} B ${r.ms} ms ${JSON.stringify({ o: r.run.opening, qp: r.run.qp, tries: r.run.tries.length })}`);
        t.eq(r.check.counts.block, 0, `${name} ${fixture}: ${JSON.stringify(r.check.results)}`);
        t.gte(r.check.loop.frame0VsPoster.ssim, 0.996, `${name} ${fixture} frame 0 against the poster`); t.gte(r.check.loop.lastVsFrame0.ssim, 0.995); t.eq(r.check.info.frames, 180);
      }
      console.log("# " + rows.join("\n# "));
    }
  },
  {
    name: "the opening is tried fewest frames first, stops at the first that reaches the target, shows progress, and a software encoder is left alone",
    async run(t) {
      needTools(t);
      const software = await encodeFixture(t, "opinion", "");
      t.eq(software.run.preference, "prefer-software"); t.eq([software.run.opening, software.run.qp], [0, null], "a plain cover on a software encoder needs no opening and no quantizer");
      t.eq(software.run.tries.map((x) => [x.preference, x.opening]), [["prefer-software", 0]], "one trial, the first one reaches the target");
      t.eq(software.check.counts.block, 0); t.eq(software.check.info.frames, 180); t.gte(software.check.loop.frame0VsPoster.ssim, 0.996);
      const hw = await encodeFixture(t, "mistakes", HARDWARE_NO_QUANTIZER);
      const openings = hw.run.tries.map((x) => x.opening);
      t.eq(openings, [0, 12, 20, 30, 45].slice(0, openings.length), "ascending, so the one taken is the fewest that reaches the target: " + JSON.stringify(hw.run.tries));
      t.ok(hw.run.tries.slice(0, -1).every((x) => x.ssim < 0.996), "every trial before the last one fell short of the target");
      t.eq(hw.run.opening, openings[openings.length - 1], "the last trial is the one taken");
      t.ok(hw.progress.length >= 2 && hw.progress[hw.progress.length - 1][0] === hw.progress[hw.progress.length - 1][1], "the trials report progress, so the bar is not still while the first frame is prepared: " + JSON.stringify(hw.progress));
    }
  },
  // On the quantizer path the closing frame is frame 0's own picture coded again as a keyframe at the same QP (not frame 0's packet), so it is measured, not assumed.
  ...[["presence", "the Presence fixture"], ["heritage", "heritage"]].flatMap(([kind, label]) => [5, 6].map((seconds) => ({
    name: `quantizer export of ${label} (${seconds} s): the closing frame against frame 0 meets the loop bar (check_video.mjs) and the page agrees`,
    async run(t) {
      if (!ffmpegAvailable()) cannotMeasure(t, "ffprobe or ffmpeg is not available");
      if (!(await t.page.evaluate(() => CS.export.mp4.support(1080, 1440, 30))).supported) cannotMeasure(t, "no H.264 encoder here");
      const r = await exportAndCheck(coverSpec(kind, { recipe: "highlight-sweep", seconds }), { variants4x5: false }), c = r.checks["3x4"], page = r.video[0].loop;
      console.log(`# quantizer ${label} ${seconds}s: ${JSON.stringify({ qp: r.run.qp, bytes: c.size, last: c.loop.lastVsFrame0, pageLast: page.lastVsFrame0, f0: c.loop.frame0VsPoster })}`);
      agree(t, r, `${label} ${seconds} s`);
      tookQuantizerPath(t, r.run, `${label} ${seconds} s`);
      t.gte(c.loop.lastVsFrame0.ssim, 0.995, "last frame against frame 0, SSIM"); t.gte(c.loop.lastVsFrame0.psnr, 45, "last frame against frame 0, PSNR");
      t.ok(page.lastVsFrame0.ssim - c.loop.lastVsFrame0.ssim <= page.guard.ssim && page.lastVsFrame0.psnr - c.loop.lastVsFrame0.psnr <= page.guard.psnr, "the page reads the closing frame within its guard: " + JSON.stringify([page.lastVsFrame0, c.loop.lastVsFrame0]));
      t.eq(c.info.frames, seconds * 30);
    }
  }))),
  ...[5, 6].map((seconds) => ({
    name: `arrive on a Presence person cover (${seconds} s) is encoded and passes every V1 rule`,
    async run(t) {
      if (!ffmpegAvailable()) cannotMeasure(t, "ffprobe or ffmpeg is not available");
      if (!(await t.page.evaluate(() => CS.export.mp4.support(1080, 1440, 30))).supported) cannotMeasure(t, "no H.264 encoder here");
      const r = await exportAndCheck(coverSpec("presence", { recipe: "arrive", seconds }), { variants4x5: false }), c = r.checks["3x4"];
      console.log(`# arrive on Presence ${seconds}s: ${JSON.stringify({ counts: c.counts, frames: c.info.frames, stillShare: c.stillShare, thin: c.thinRunSeconds, loop: c.loop, run: { p: r.run.preference, qp: r.run.qp, o: r.run.opening } })}`);
      t.eq(r.run.tries.length > 0, true, "the first frame was measured before the real encode");
      agree(t, r, `arrive on Presence ${seconds} s`);
      reachesTheBar(t, r.run, `arrive on a Presence person cover (${seconds} s)`);
      t.eq(c.counts.block, 0, "V1 BLOCKs: " + JSON.stringify(c.results)); t.eq(c.counts.fix, 0, "V1 FIXes: " + JSON.stringify(c.results));
      t.eq(c.info.frames, seconds * 30); t.eq(c.blankFrames, 0); t.lte(c.flashesPerSecondMax, 3);
      t.gte(c.loop.lastVsFrame0.ssim, 0.995); t.gte(c.loop.lastVsFrame0.psnr, 45);
    }
  }))
];

export default {
  module: "video",
  tests: [...hardwareTests, ...CASES.map(([fx, recipe]) => ({
    name: `${recipe} on ${fx}: frame 0 and the last frame equal the poster, no blank frame, at most 3 flashes a second`,
    async run(t) {
      const r = await t.page.evaluate(async ([fx, recipe]) => {
        const spec = JSON.parse(JSON.stringify(CS_FIXTURES[fx === "bare" ? "opinion" : fx]));
        if (fx === "bare") { spec.slides[0] = { id: "s01", n: 1, type: "cover", headline: spec.slides[0].headline.split(" ")[0] }; spec.locale.swipeCue = "neutral"; }
        const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] });
        const el = deck.slides[0].el, poster = await CS.paint.toCanvas(el, { scale: 1 });
        const tl = CS.motion.build(el, { recipe }), ctrl = CS.motion.hf.install(el, tl, "cs-cover");
        await ctrl.ready;
        const small = document.createElement("canvas"); small.width = 108; small.height = 144;
        const sctx = small.getContext("2d", { willReadFrequently: true }); sctx.imageSmoothingQuality = "medium";
        const canvas = document.createElement("canvas"); canvas.width = 1080; canvas.height = 1440;
        const stats = [], frames = tl.frames;
        const holdAt = Math.min(frames - 1, Math.round(tl.times.settleBy * 30));   // the exporter repeats frame 0's packet from here on
        let first = null, last = null, hold = null, previous = null, still = 0;
        for (let i = 0; i < frames; i++) {
          ctrl.seek(i / 30);
          await CS.paint.toCanvas(el, { scale: 1, canvas, settle: i === 0 });
          sctx.drawImage(canvas, 0, 0, 108, 144);
          const d = sctx.getImageData(0, 0, 108, 144).data, hist = new Uint32Array(256), grey = new Uint8Array(15552); let sum = 0, change = 0;
          for (let p = 0, k = 0; p < d.length; p += 4, k++) { const v = Math.round(0.299 * d[p] + 0.587 * d[p + 1] + 0.114 * d[p + 2]); hist[v]++; sum += v; grey[k] = v; if (previous) change += Math.abs(v - previous[k]); }
          if (previous && change / 15552 < 0.03) still++; previous = grey;
          let acc = 0, median = 0; for (let v = 0; v < 256; v++) { acc += hist[v]; if (acc >= 7776) { median = v; break; } }
          let dev = 0; for (let v = 0; v < 256; v++) if (Math.abs(v - median) > 6) dev += hist[v];
          stats.push({ mean: sum / 15552, dev });
          if (i === holdAt) { const c = document.createElement("canvas"); c.width = 1080; c.height = 1440; c.getContext("2d").drawImage(canvas, 0, 0); hold = c; }
          if (i === 0 || i === frames - 1) { const c = document.createElement("canvas"); c.width = 1080; c.height = 1440; c.getContext("2d").drawImage(canvas, 0, 0); if (i === 0) first = c; else last = c; }
        }
        let blank = [], maxFlash = 0, run = 0, longest = 0; const jumps = [];
        for (let i = 12; i <= 168; i++) if (stats[i].dev < 3) blank.push(i);
        for (let i = 12; i <= 168; i++) { if (stats[i].dev < stats[0].dev * 0.25) { run++; longest = Math.max(longest, run); } else run = 0; }
        for (let i = 1; i < frames; i++) if (Math.abs(stats[i].mean - stats[i - 1].mean) > 24) jumps.push(i);
        for (let i = 0; i < frames; i++) maxFlash = Math.max(maxFlash, jumps.filter((j) => j > i - 30 && j <= i).length);
        const m = CS.paint.metrics, out = { frame0: [m.ssim(first, poster), m.psnr(first, poster)], hold: [m.ssim(hold, poster), m.psnr(hold, poster)], last: [m.ssim(last, poster), m.psnr(last, poster)], blank, maxFlash, frames,
          minDev: Math.min(...stats.slice(12, 169).map((s) => s.dev)), stillShare: still / (frames - 1), thinRunSeconds: longest / 30 };
        ctrl.destroy(); deck.dispose();
        return out;
      }, [fx, recipe]);
      t.eq(r.frames, 180); t.eq(r.frame0, [1, 100], "frame 0 equals the poster"); t.eq(r.last, [1, 100], "the last frame equals the poster: a seamless loop");
      t.eq(r.hold, [1, 100], "the frame at settleBy already equals the poster, so repeating frame 0 from there shows no jump");
      t.eq(r.blank, [], "blank frames between 0.4 s and 5.6 s"); t.lte(r.maxFlash, 3, "flashes per second");
      if (["curtain", "zoom", "notify", "split", "tally"].includes(recipe)) { t.lte(r.stillShare, 0.6, "at least 40% moves, including bare covers with a neutral cue"); t.lte(r.thinRunSeconds, 0.6); }
    }
  })), ...["curtain", "zoom", "notify", "split", "tally", "read-along"].flatMap((recipe) => [5, 6].map((seconds) => ({
    name: `${recipe} (${seconds} s): decoded H.264 passes V1 including motion share and thin-frame duration`,
    async run(t) {
      for (const tool of ["ffprobe", "ffmpeg"]) { const p = spawnSync(tool, ["-version"], { windowsHide: true }); if (p.error || p.status) cannotMeasure(t, tool + " is not available, so the encoded V1 is unverified"); }
      if (!(await t.page.evaluate(() => CS.export.mp4.support(1080, 1440, 30))).supported) cannotMeasure(t, "no H.264 encoder, so the encoded V1 is unverified");
      const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-motion-encode-"));
      try {
        const encoded = await t.page.evaluate(async ([recipe, seconds]) => {
          const spec = JSON.parse(JSON.stringify(CS_FIXTURES[recipe === "notify" || recipe === "tally" ? "counter" : "opinion"]));
          spec.cover.motion = { recipe, feel: "story", seconds, fps: 30, source: "internal" };
          const deck = await CS.core.render.deck(spec, null, { slideIds: ["s01"] }), poster = await CS.paint.raster(deck.slides[0].el, { type: "png" }); deck.dispose();
          const file = await CS.export.cover(spec, { brand: null, assets: () => null });
          const b64 = (u) => { let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); };
          return { video: b64(file.bytes), poster: b64(poster.bytes) };
        }, [recipe, seconds]);
        const file = path.join(work, recipe + ".mp4"), poster = path.join(work, recipe + ".png");
        fs.writeFileSync(file, Buffer.from(encoded.video, "base64")); fs.writeFileSync(poster, Buffer.from(encoded.poster, "base64"));
        const r = checkVideo(file, { poster, expect: "1080x1440", seconds, fps: 30 });
        console.log(`# encoded ${recipe} ${seconds}s: ${JSON.stringify({ counts: r.counts, stillShare: r.stillShare, thinRunSeconds: r.thinRunSeconds, loop: r.loop })}`);
        t.eq(r.counts.block, 0, recipe + " V1 BLOCKs: " + JSON.stringify(r.results)); t.eq(r.counts.fix, 0, recipe + " V1 FIXes");
        t.eq(r.blankFrames, 0); t.lte(r.flashesPerSecondMax, 3); t.lte(r.stillShare, 0.6, "at least 40% of the encoded loop moves"); t.lte(r.thinRunSeconds, 0.6, "no near-empty stretch");
        t.gte(r.loop.lastVsFrame0.ssim, 0.995); t.gte(r.loop.lastVsFrame0.psnr, 45); t.gte(r.loop.frame0VsPoster.ssim, 0.99); t.gte(r.loop.frame0VsPoster.psnr, 32);
      } finally { fs.rmSync(work, { recursive: true, force: true }); }
    }
  })))]
};
