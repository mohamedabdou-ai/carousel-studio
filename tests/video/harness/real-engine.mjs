// A real-engine Studio page for the video suite: the covers whose look has texture (heritage grain) or a photo (Presence with the synthetic presenter) need the
// real design engine, which the stub of the browser harness does not have. Synthetic fixtures only: the showcase spec of tools/examples and the
// presenter drawing of tests/mobile-e2e/presence-fixture.mjs.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { openRoot, REPO } from "../../parity/lib/studio.mjs";
import { presenceCatalog } from "../../mobile-e2e/presence-fixture.mjs";
import { NO_ENCODER_MARK, REQUIRE_HW_VIDEO, cannotMeasure } from "./policy.mjs";
export { cannotMeasure };
import { checkVideo } from "../../../plugins/carousel-studio/skills/carousel-design/scripts/check_video.mjs";

export const showcase = () => JSON.parse(fs.readFileSync(path.join(REPO, "tools/examples/showcase.spec.json"), "utf8"));

/** The showcase carousel in a look, with the cover's motion: kind "plain" (creator), "drawing" (creator with a flat drawing in small saturated parts), "heritage" (grain texture) or "presence" (a person's photo). */
export function coverSpec(kind, { recipe = "highlight-sweep", seconds = 6 } = {}) {
  const spec = showcase();
  delete spec.frozen;
  if (kind === "heritage") spec.style = { presetId: "heritage@1.0", metaLabel: "دليل" };
  if (kind === "plain" || kind === "drawing") spec.style = { presetId: "creator@1.0", metaLabel: "دليل" };
  if (kind === "drawing") {
    const dots = Array.from({ length: 1120 }, (_, k) => `<circle cx="${20 + (k % 40) * 29}" cy="${20 + Math.floor(k / 40) * 38}" r="${7 + (k % 4)}" fill="${["#d1f54d", "#f4f3fc", "#141131"][k % 3]}"/>`).join("");
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1184 1092" width="1184" height="1092"><rect width="1184" height="1092" fill="#4329c7"/>${dots}</svg>`;
    spec.assets = [...(spec.assets || []), { id: "draw-dots", kind: "svg", ref: "data:image/svg+xml;base64," + Buffer.from(svg).toString("base64"), mime: "image/svg+xml", width: 1184, height: 1092, bytes: svg.length, aiGenerated: false, tool: "drawing", mirror: "never", alt: "نقط ملونة" }];
    spec.slides[0] = { ...spec.slides[0], media: { slot: "photo", assetId: "draw-dots", calmZone: "bottom" } };
  }
  if (kind === "presence") {
    const presenter = presenceCatalog(showcase()).assets.find((a) => a.id === "demo-presenter");
    spec.style = { presetId: "presence@1.0", metaLabel: "Claude" };
    spec.assets = [...(spec.assets || []).filter((a) => a.id !== presenter.id), presenter];
    spec.cover = { ...(spec.cover || {}), presenter: { assetId: presenter.id, treatment: "cutout" } };
    spec.slides[0] = { id: "s01", n: 1, type: "cover", headline: "٣ أفكار ==جديدة==" + String.fromCharCode(92) + "nبتغير شغلك", sub: "فكرة", variant: "presenter" };
  }
  spec.cover = { ...(spec.cover || {}), motion: { recipe, feel: "story", seconds, fps: 30, source: "internal" } };
  return spec;
}

/**
 * Exports the cover of `spec` as a kit on a real-engine page (`variants4x5` adds the 4:5 file and its JPEG) and runs check_video.mjs on what comes out.
 * Returns { checks: { "3x4": checkVideo result, "4x5"? }, studio: the page's own verdict per file, run: CS.export.mp4.lastRun, bytes, posterGap }.
 */
export const SOFTWARE_ONLY = `(() => {
  const real = VideoEncoder.isConfigSupported.bind(VideoEncoder);
  VideoEncoder.isConfigSupported = async (c) => c.hardwareAcceleration === "prefer-hardware" || c.bitrateMode === "quantizer" ? { supported: false } : real(c);
})()`;   // a browser whose only H.264 encoder is the software one (the bundled Chromium of the tests); CS_VIDEO_SOFTWARE_ONLY=1 puts every export of this harness on it, to see what that machine would do

export async function exportAndCheck(spec, { variants4x5 = false, brand = undefined, patch = process.env.CS_VIDEO_SOFTWARE_ONLY === "1" ? SOFTWARE_ONLY : "" } = {}) {
  const h = await openRoot({ spec, brand, channelFirst: true });
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-real-"));
  try {
    const out = await h.page.evaluate(async ([variants4x5, patch]) => {
      if (patch) eval(patch);
      const c = CS.ui.current._ctx, ectx = { brand: c.brand, assets: c.assets };
      const t0 = performance.now(), kit = await CS.export.kit(c.spec, ectx, { zip: false, pdf: false, video: true, variants4x5, source: false }), ms = Math.round(performance.now() - t0);
      const b64 = (u) => { let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); };
      const pick = (p) => { const f = kit.files.find((x) => x.path === p); return f ? b64(f.bytes) : null; };
      const summary = CS.ui._.kitSummary(c.spec, kit, { video: true });
      return { files: { "3x4/01-cover.mp4": pick("3x4/01-cover.mp4"), "3x4/01-cover.png": pick("3x4/01-cover.png"), "4x5/01-cover.mp4": pick("4x5/01-cover.mp4"), "4x5/01-cover.jpg": pick("4x5/01-cover.jpg") },
        video: kit.video, findings: kit.report.results.filter((r) => /^V1\./.test(r.rule)).map((r) => ({ rule: r.rule, sev: r.sev, el: r.el })), run: CS.export.mp4.lastRun && { ...CS.export.mp4.lastRun, guard: CS.export.mp4.ESTIMATE_GUARD }, guard: CS.export.mp4.ESTIMATE_GUARD,
        videoLine: summary.items.find((i) => i.id === "video"), ms };
    }, [variants4x5, patch]);
    const checks = {};
    const seconds = spec.cover.motion.seconds;
    for (const [video, poster, expect] of [["3x4/01-cover.mp4", "3x4/01-cover.png", "1080x1440"], ["4x5/01-cover.mp4", "4x5/01-cover.jpg", "1080x1350"]]) {
      if (!out.files[video]) continue;
      const f = path.join(work, video.replace("/", "-")), p = path.join(work, poster.replace("/", "-"));
      fs.writeFileSync(f, Buffer.from(out.files[video], "base64")); fs.writeFileSync(p, Buffer.from(out.files[poster], "base64"));
      checks[video.slice(0, 3)] = { ...checkVideo(f, { poster: p, expect, seconds, fps: 30 }), size: fs.statSync(f).size };
    }
    return { checks, guard: out.guard, video: out.video, findings: out.findings, run: out.run, videoLine: out.videoLine, ms: out.ms };
  } finally { await h.close(); fs.rmSync(work, { recursive: true, force: true }); }
}

export function ffmpegAvailable() {
  return ["ffprobe", "ffmpeg"].every((tool) => { const p = spawnSync(tool, ["-version"], { windowsHide: true }); return !p.error && !p.status; });
}

/**
 * What the page measured on the file against what check_video.mjs measured, as one policy for every look-bar test: the same decision, numbers within the
 * guard. `variant` is "3x4" or "4x5" (the 4:5 file is compared by check_video.mjs with the JPEG poster of the kit and its own floor).
 */
export function agree(t, r, label, variant = "3x4") {
  const at = variant === "4x5" ? 1 : 0, c = r.checks[variant], studio = r.video[at].loop, ff = c.loop.frame0VsPoster;
  t.eq(studio.source, "file", label + ": the loop numbers of the Studio come from the encoded file");
  t.ok(studio.frame0VsPoster.ssim - ff.ssim <= r.guard.ssim && ff.ssim - studio.frame0VsPoster.ssim <= 0.003, `${label} ${variant}: SSIM in the page ${studio.frame0VsPoster.ssim}, in check_video ${ff.ssim}`);
  t.ok(studio.frame0VsPoster.psnr - ff.psnr <= r.guard.psnr && ff.psnr - studio.frame0VsPoster.psnr <= 1, `${label} ${variant}: PSNR in the page ${studio.frame0VsPoster.psnr}, in check_video ${ff.psnr}`);
  const file = variant + "/01-cover.mp4", pageSaysBad = r.findings.some((f) => f.rule === "V1.loop" && f.sev === "BLOCK" && f.el === file), checkSaysBad = c.results.some((f) => f.rule === "V1.loop");
  t.eq(pageSaysBad, checkSaysBad, `${label} ${variant}: the Studio's verdict and check_video's differ (page ${JSON.stringify(studio.frame0VsPoster)}, check ${JSON.stringify(ff)})`);
}

/**
 * After the agreement: a look whose first frame no plan on this machine could write inside the bar (plus the page's guard) is a skip that says so, with the best
 * number measured; with CS_REQUIRE_HW_VIDEO=1 it is a failure, so a release run on a machine with a hardware encoder cannot pass by skipping.
 */
export function reachesTheBar(t, run, label) {
  const bar = JSON.parse(fs.readFileSync(path.join(REPO, "plugins/carousel-studio/skills/carousel-design/data/platform-instagram.json"), "utf8")).plugin.motion;
  const tries = (run && run.tries) || [], reached = tries.some((x) => x.ssim - run.guard.ssim >= bar.posterSsimMin && x.psnr - run.guard.psnr >= bar.posterPsnrMinDb);
  if (reached) return;
  const best = tries.reduce((m, x) => Math.max(m, x.ssim), -1), why = `${NO_ENCODER_MARK}: ${label}, best first-frame SSIM measured ${best} of ${tries.length} trials (bar ${bar.posterSsimMin} plus the page's guard)`;
  if (REQUIRE_HW_VIDEO) t.fail(why + "; CS_REQUIRE_HW_VIDEO=1 does not allow a skip");
  t.skip(why);
}

/** A test of the hardware quantizer path needs an export that took it: on a machine whose encoder has no quantizer mode that is the same skip, and the same failure under CS_REQUIRE_HW_VIDEO=1. */
export function tookQuantizerPath(t, run, label) {
  if (run && run.qp) return;
  const why = `${NO_ENCODER_MARK}: ${label}, no quantizer-mode encoder was chosen on this machine (plan ${JSON.stringify({ p: run && run.preference, o: run && run.opening })})`;
  if (REQUIRE_HW_VIDEO) t.fail(why + "; CS_REQUIRE_HW_VIDEO=1 does not allow a skip");
  t.skip(why);
}
