// A real-engine Studio page for the video suite: the covers whose look has texture (heritage grain) or a photo (Presence with the synthetic presenter) need the
// real design engine, which the stub of the browser harness does not have. Synthetic fixtures only: the showcase spec of tools/examples and the
// presenter drawing of tests/mobile-e2e/presence-fixture.mjs.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { openRoot, REPO } from "../../parity/lib/studio.mjs";
import { presenceCatalog } from "../../mobile-e2e/presence-fixture.mjs";
import { checkVideo } from "../../../plugins/carousel-studio/skills/carousel-design/scripts/check_video.mjs";

export const showcase = () => JSON.parse(fs.readFileSync(path.join(REPO, "tools/examples/showcase.spec.json"), "utf8"));

/** The showcase carousel in a look, with the cover's motion: kind "plain" (creator), "heritage" (grain texture) or "presence" (a person's photo). */
export function coverSpec(kind, { recipe = "highlight-sweep", seconds = 6 } = {}) {
  const spec = showcase();
  delete spec.frozen;
  if (kind === "heritage") spec.style = { presetId: "heritage@1.0", metaLabel: "دليل" };
  if (kind === "plain") spec.style = { presetId: "creator@1.0", metaLabel: "دليل" };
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
export async function exportAndCheck(spec, { variants4x5 = false, patch = "" } = {}) {
  const h = await openRoot({ spec, channelFirst: true });
  const work = fs.mkdtempSync(path.join(os.tmpdir(), "cs-real-"));
  try {
    const out = await h.page.evaluate(async ([variants4x5, patch]) => {
      if (patch) eval(patch);
      const c = CS.ui.current._ctx, ectx = { brand: c.brand, assets: c.assets };
      const kit = await CS.export.kit(c.spec, ectx, { zip: false, pdf: false, video: true, variants4x5, source: false });
      const b64 = (u) => { let s = ""; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(s); };
      const pick = (p) => { const f = kit.files.find((x) => x.path === p); return f ? b64(f.bytes) : null; };
      const summary = CS.ui._.kitSummary(c.spec, kit, { video: true });
      return { files: { "3x4/01-cover.mp4": pick("3x4/01-cover.mp4"), "3x4/01-cover.png": pick("3x4/01-cover.png"), "4x5/01-cover.mp4": pick("4x5/01-cover.mp4"), "4x5/01-cover.jpg": pick("4x5/01-cover.jpg") },
        video: kit.video, findings: kit.report.results.filter((r) => /^V1\./.test(r.rule)).map((r) => ({ rule: r.rule, sev: r.sev })), run: CS.export.mp4.lastRun,
        videoLine: summary.items.find((i) => i.id === "video") };
    }, [variants4x5, patch]);
    const checks = {};
    const seconds = spec.cover.motion.seconds;
    for (const [video, poster, expect] of [["3x4/01-cover.mp4", "3x4/01-cover.png", "1080x1440"], ["4x5/01-cover.mp4", "4x5/01-cover.jpg", "1080x1350"]]) {
      if (!out.files[video]) continue;
      const f = path.join(work, video.replace("/", "-")), p = path.join(work, poster.replace("/", "-"));
      fs.writeFileSync(f, Buffer.from(out.files[video], "base64")); fs.writeFileSync(p, Buffer.from(out.files[poster], "base64"));
      checks[video.slice(0, 3)] = { ...checkVideo(f, { poster: p, expect, seconds, fps: 30 }), size: fs.statSync(f).size };
    }
    return { checks, video: out.video, findings: out.findings, run: out.run, videoLine: out.videoLine };
  } finally { await h.close(); fs.rmSync(work, { recursive: true, force: true }); }
}

export function ffmpegAvailable() {
  return ["ffprobe", "ffmpeg"].every((tool) => { const p = spawnSync(tool, ["-version"], { windowsHide: true }); return !p.error && !p.status; });
}
