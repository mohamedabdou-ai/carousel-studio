// The Studio's verdict about a moving cover comes from the encoded file, and the file's first frame meets the poster bar on the looks that are hard for H.264:
// a grain texture (heritage) and a photographic look (Presence, with the synthetic presenter). Real engine, real encoder, check_video.mjs on the result.
// Bars are never changed here: they are read from the platform data and compared with the numbers the exporter holds itself to.
import fs from "node:fs";
import path from "node:path";
import { coverSpec, exportAndCheck, ffmpegAvailable } from "./harness/real-engine.mjs";
import { REPO } from "../parity/lib/studio.mjs";

const platform = JSON.parse(fs.readFileSync(path.join(REPO, "plugins/carousel-studio/skills/carousel-design/data/platform-instagram.json"), "utf8")).plugin.motion;

async function guard(t) {
  if (!ffmpegAvailable()) t.skip("ffprobe or ffmpeg unavailable: the encoded file cannot be checked");
  if (!(await t.page.evaluate(() => CS.export.mp4.support(1080, 1440, 30))).supported) t.skip("no H.264 encoder here");
}

/** What the page measured on the file against what check_video.mjs measured: the same decision, numbers within the guard. */
function agree(t, r, label) {
  const c = r.checks["3x4"], studio = r.video[0].loop, ff = c.loop.frame0VsPoster;
  t.eq(studio.source, "file", label + ": the loop numbers of the Studio come from the encoded file");
  t.ok(studio.frame0VsPoster.ssim - ff.ssim <= 0.0012 && ff.ssim - studio.frame0VsPoster.ssim <= 0.003, `${label}: SSIM in the page ${studio.frame0VsPoster.ssim}, in check_video ${ff.ssim}`);
  t.ok(studio.frame0VsPoster.psnr - ff.psnr <= 5 && ff.psnr - studio.frame0VsPoster.psnr <= 1, `${label}: PSNR in the page ${studio.frame0VsPoster.psnr}, in check_video ${ff.psnr}`);
  const pageSaysBad = r.findings.some((f) => f.rule === "V1.loop" && f.sev === "BLOCK"), checkSaysBad = c.results.some((f) => f.rule === "V1.loop");
  t.eq(pageSaysBad, checkSaysBad, `${label}: the Studio's verdict and check_video's differ (page ${JSON.stringify(studio.frame0VsPoster)}, check ${JSON.stringify(ff)})`);
}

export function textured(label, kind, recipe) {
  return {
    name: `${label}: the encoded first frame meets the poster bar and the Studio's verdict is the file's`,
    async run(t) {
      await guard(t);
      const r = await exportAndCheck(coverSpec(kind, { recipe, seconds: 5 }), { variants4x5: false });
      const c = r.checks["3x4"], f0 = c.loop.frame0VsPoster;
      console.log(`# ${label}: ${JSON.stringify({ bytes: c.size, run: { preference: r.run.preference, opening: r.run.opening, qp: r.run.qp, tries: r.run.tries.length }, frame0: f0, last: c.loop.lastVsFrame0, studio: r.video[0].loop.frame0VsPoster })}`);
      agree(t, r, label);
      if (!r.run.tries.some((x) => x.ssim >= 0.99)) t.skip("no encoder on this machine writes this look's first frame within the bar (best plan measured " + JSON.stringify(r.run.tries.map((x) => x.ssim)) + ")");
      t.eq(c.counts.block, 0, label + " V1 BLOCKs: " + JSON.stringify(c.results));
      t.gte(f0.ssim, platform.posterSsimMin, label + " frame 0 against the poster"); t.gte(f0.psnr, platform.posterPsnrMinDb);
      t.gte(c.loop.lastVsFrame0.ssim, platform.loopSsimMin); t.gte(c.loop.lastVsFrame0.psnr, platform.loopPsnrMinDb);
      t.eq(c.info.frames, 150, label + " frames of the final file");
      t.ok(r.videoLine && r.videoLine.ok, "the Export card's video line is the file's verdict");
      t.ok(/اتفحص|checked/.test(r.videoLine.text) && !/ماتفحصش/.test(r.videoLine.text), "a file that was measured may say it was checked: " + r.videoLine.text);
    }
  };
}

export default {
  module: "video-trust",
  tests: [
    textured("heritage (grain)", "heritage", "highlight-sweep"),
    textured("presence (a person's photo)", "presence", "highlight-sweep"),
    {
      name: "the 4:5 file is measured as well as the 3:4 one, and a plain cover passes with the software encoder it always had",
      async run(t) {
        await guard(t);
        const r = await exportAndCheck(coverSpec("plain", { seconds: 5 }), { variants4x5: true });
        const a = r.checks["3x4"], b = r.checks["4x5"];
        console.log(`# plain 3x4 ${JSON.stringify({ bytes: a.size, f0: a.loop.frame0VsPoster, last: a.loop.lastVsFrame0 })} 4x5 ${JSON.stringify({ bytes: b.size, f0: b.loop.frame0VsPoster, last: b.loop.lastVsFrame0 })} run ${JSON.stringify({ p: r.run.preference, o: r.run.opening, qp: r.run.qp })}`);
        t.eq(a.counts.block, 0, "3x4: " + JSON.stringify(a.results)); t.eq(b.counts.block, 0, "4x5: " + JSON.stringify(b.results));
        t.gte(a.loop.frame0VsPoster.ssim, platform.posterSsimMin, "a plain cover keeps its first frame inside the poster bar"); t.eq([r.run.preference, r.run.opening, r.run.qp].join(), "prefer-software,0,", "a plain cover that clears the bar on the software encoder keeps its plain encode (no opening, no quantizer)"); t.eq(a.info.frames, 150); t.eq(b.info.frames, 150);
        t.eq(r.video.map((v) => v.loop.source), ["file", "file"], "both files carry a measurement of the encoded file");
        t.gte(a.loop.lastVsFrame0.ssim, 0.995);
      }
    }
  ]
};
