// The Studio's verdict about a moving cover comes from the encoded file, and the file's first frame meets the poster bar on the looks that are hard for H.264:
// a grain texture (heritage) and a photographic look (Presence, with the synthetic presenter), in the 3:4 file and in the 4:5 file. Real engine, real encoder,
// check_video.mjs on the result. Bars are never changed here: they are read from the platform data and compared with the numbers the exporter holds itself to.
//
// One policy for every test of a look on a machine whose browser may have no encoder good enough for it (the bundled Chromium has only a software encoder):
//   1. the page's verdict and check_video.mjs's verdict are compared first, always (`agree`);
//   2. then, when no plan on this machine reached the bar, the test is skipped with a reason that names the look and the best number measured;
//   3. with the environment variable CS_REQUIRE_HW_VIDEO=1 that skip is a failure instead. The release run on a machine with a hardware encoder sets it, so
//      the look bars can never pass by skipping. tests/video/run.mjs lists the skipped ones in its last lines.
import fs from "node:fs";
import path from "node:path";
import { agree, cannotMeasure, coverSpec, exportAndCheck, ffmpegAvailable, reachesTheBar } from "./harness/real-engine.mjs";
import { REPO } from "../parity/lib/studio.mjs";

const platform = JSON.parse(fs.readFileSync(path.join(REPO, "plugins/carousel-studio/skills/carousel-design/data/platform-instagram.json"), "utf8")).plugin.motion;

async function guard(t) {
  if (!ffmpegAvailable()) cannotMeasure(t, "ffprobe or ffmpeg is not available, so the encoded file cannot be checked");
  if (!(await t.page.evaluate(() => CS.export.mp4.support(1080, 1440, 30))).supported) cannotMeasure(t, "no H.264 encoder here");
}

export function textured(label, kind, recipe) {
  return {
    name: `${label}: the encoded first frame meets the poster bar (3:4 and 4:5) and the Studio's verdict is the file's`,
    async run(t) {
      await guard(t);
      const r = await exportAndCheck(coverSpec(kind, { recipe, seconds: 5 }), { variants4x5: true });
      const c = r.checks["3x4"], d = r.checks["4x5"], f0 = c.loop.frame0VsPoster;
      console.log(`# ${label}: ${JSON.stringify({ bytes: c.size, run: { preference: r.run.preference, opening: r.run.opening, qp: r.run.qp, tries: r.run.tries.length }, frame0: f0, last: c.loop.lastVsFrame0, studio: r.video[0].loop.frame0VsPoster, f4x5: d.loop.frame0VsPoster, studio4x5: r.video[1].loop.frame0VsPoster })}`);
      agree(t, r, label); agree(t, r, label, "4x5");
      reachesTheBar(t, r.run, label);
      t.eq(c.counts.block, 0, label + " V1 BLOCKs: " + JSON.stringify(c.results));
      t.gte(f0.ssim, platform.posterSsimMin, label + " frame 0 against the poster"); t.gte(f0.psnr, platform.posterPsnrMinDb);
      t.gte(c.loop.lastVsFrame0.ssim, platform.loopSsimMin); t.gte(c.loop.lastVsFrame0.psnr, platform.loopPsnrMinDb);
      t.eq(c.info.frames, 150, label + " frames of the final file");
      t.eq(d.counts.block, 0, label + " 4:5 V1 BLOCKs: " + JSON.stringify(d.results));
      t.gte(d.loop.frame0VsPoster.ssim, platform.posterJpegSsimMin, label + " the 4:5 file against its JPEG poster"); t.gte(d.loop.frame0VsPoster.psnr, platform.posterPsnrMinDb);
      t.gte(d.loop.lastVsFrame0.ssim, platform.loopSsimMin); t.gte(d.loop.lastVsFrame0.psnr, platform.loopPsnrMinDb); t.eq(d.info.frames, 150);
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
    textured("a flat drawing in small saturated parts", "drawing", "stamp"),
    {
      name: "the 4:5 file is measured as well as the 3:4 one, and a plain cover passes with the software encoder it always had",
      async run(t) {
        await guard(t);
        const r = await exportAndCheck(coverSpec("plain", { seconds: 5 }), { variants4x5: true });
        const a = r.checks["3x4"], b = r.checks["4x5"];
        console.log(`# plain 3x4 ${JSON.stringify({ bytes: a.size, f0: a.loop.frame0VsPoster, last: a.loop.lastVsFrame0 })} 4x5 ${JSON.stringify({ bytes: b.size, f0: b.loop.frame0VsPoster, last: b.loop.lastVsFrame0 })} run ${JSON.stringify({ p: r.run.preference, o: r.run.opening, qp: r.run.qp })}`);
        agree(t, r, "plain"); agree(t, r, "plain", "4x5");
        t.eq(a.counts.block, 0, "3x4: " + JSON.stringify(a.results)); t.eq(b.counts.block, 0, "4x5: " + JSON.stringify(b.results));
        t.gte(a.loop.frame0VsPoster.ssim, platform.posterSsimMin, "a plain cover keeps its first frame inside the poster bar"); t.eq([r.run.preference, r.run.opening, r.run.qp].join(), "prefer-software,0,", "a plain cover that clears the bar on the software encoder keeps its plain encode (no opening, no quantizer)"); t.eq(a.info.frames, 150); t.eq(b.info.frames, 150);
        t.eq(r.video.map((v) => v.loop.source), ["file", "file"], "both files carry a measurement of the encoded file");
        t.gte(a.loop.lastVsFrame0.ssim, 0.995);
      }
    }
  ]
};
