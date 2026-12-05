// The exporter's own copy of the poster bars (src/mp4/mp4.js POSTER_BAR) is the number the platform data holds, and the guard for its measure sits inside the bar's headroom.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const motion = JSON.parse(fs.readFileSync("plugins/carousel-studio/skills/carousel-design/data/platform-instagram.json", "utf8")).plugin.motion;
const source = fs.readFileSync("src/mp4/mp4.js", "utf8");
const num = (re) => { const m = re.exec(source); assert.ok(m, String(re)); return m.slice(1).map(Number); };

test("POSTER_BAR is plugin.motion.posterSsimMin / posterPsnrMinDb and the bars of check_video.mjs are untouched", () => {
  const [ssim, psnr] = num(/var POSTER_BAR = \{ ssim: ([\d.]+), psnr: ([\d.]+) \}/);
  assert.equal(ssim, motion.posterSsimMin); assert.equal(psnr, motion.posterPsnrMinDb);
  assert.equal(motion.posterSsimMin, 0.99); assert.equal(motion.posterPsnrMinDb, 32); assert.equal(motion.loopSsimMin, 0.995); assert.equal(motion.loopPsnrMinDb, 45);
  const check = fs.readFileSync("plugins/carousel-studio/skills/carousel-design/scripts/check_video.mjs", "utf8");
  assert.match(check, /posterSsimMin: 0\.99, posterJpegSsimMin: 0\.98, posterPsnrMin: 32/);
});

test("the guard and the plan target leave a plan that is taken inside the bar's headroom", () => {
  const [gs, gp] = num(/var ESTIMATE_GUARD = \{ ssim: ([\d.]+), psnr: ([\d.]+) \}/), [target, soft] = num(/var PLAN_TARGET = ([\d.]+), PLAN_TARGET_SOFTWARE = ([\d.]+);/);
  assert.ok(gs > 0 && gs < 0.003 && gp > 0 && gp <= 6);
  assert.ok(target > motion.posterSsimMin + gs && soft > motion.posterSsimMin + gs, "a plan that reaches its target also meets the bar plus the guard");
});
