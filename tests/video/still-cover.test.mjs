// The way out of a cover video that cannot reach the bar: the Export card's button "export the still cover instead" must make the kit and hand it over.
// Real Studio page, real engine, the software encoder forced (a browser whose only H.264 encoder is the software one), a Presence cover (the look that does not
// reach the bar on it). Round 1 left the button refused at preflight because the failed video file's V1.* findings were still among the blockers.
import { coverSpec, SOFTWARE_ONLY } from "./harness/real-engine.mjs";
import { openRoot } from "../parity/lib/studio.mjs";

/** The spec of a post a creator could have: the showcase in the Presence look, with a caption and alt text the schema accepts. */
export function presenceSpec(dialect) {
  const spec = coverSpec("presence", { seconds: 6 }), n = spec.slides.length;
  spec.captionPack = { ...(spec.captionPack || {}), firstLine: "أفكار بتغير شغلك", keywordLine: "كاروسيل عن الأفكار", body: "ثلاث أفكار صغيرة تغير طريقة شغلك.", cta: "احفظه.", hashtags: ["#أفكار"],
    perSlide: Array.from({ length: n }, (_, i) => "شريحة " + (i + 1)), alt: Array.from({ length: n }, (_, i) => "وصف الشريحة رقم " + (i + 1)) };
  spec.slides[0].headline = dialect === "en" ? "New ideas" + String.fromCharCode(10) + "that ==change== your work" : "أفكار ==جديدة==" + String.fromCharCode(10) + "بتغير شغلك";   // the fixture's own headline carries two blocking text findings
  spec.locale = { ...(spec.locale || {}), uiDialect: dialect };
  return spec;
}

/** Approves the script and the design as a creator would, and opens the Export screen. */
export async function toExport(page) {
  await page.waitForFunction(() => !CS.ui.current._ctx.qa.running, null, { timeout: 60000 });
  await page.click('.ui-nav-btn[data-screen="script"]'); await page.click('[data-cs-action="approve-script"]');
  await page.waitForFunction(() => CS.ui.current._ctx.screen === "design" && !CS.ui.current._ctx.busy.save, null, { timeout: 60000 });
  await page.click('[data-cs-action="approve-design"]');
  await page.waitForFunction(() => (CS.ui.current.getSpec().approvals.design && !CS.ui.current._ctx.busy.save) || document.querySelector(".ui-dialog"), null, { timeout: 60000 });
  await page.click('.ui-nav-btn[data-screen="export"]');
  await page.waitForSelector('[data-cs-action="export-kit"]');
  await page.waitForFunction(() => !document.querySelector('[data-cs-action="export-kit"]').disabled, null, { timeout: 120000 });
}

export default {
  module: "still-cover",
  tests: [
    {
      name: "software encoder, Presence cover: the failed video offers the still cover, and pressing it requests the kit zip",
      async run(t) {
        const h = await openRoot({ spec: presenceSpec("eg"), channelFirst: true, runtime: process.env.CS_TEST_RUNTIME || null });   // CS_TEST_RUNTIME: chunks built elsewhere (to see the test fail on older code)
        try {
          const page = h.page, downloads = [];
          page.on("download", (d) => downloads.push(d.suggestedFilename()));
          await page.evaluate(SOFTWARE_ONLY);
          await toExport(page);
          await page.click('[data-cs-action="export-kit"]');
          await page.waitForSelector("[data-cs-made]", { timeout: 900000 });
          await page.waitForFunction(() => !CS.ui.current._ctx.exp.running, null, { timeout: 60000 });
          const first = await page.evaluate(() => ({ video: CS.ui.current._ctx.exp.made.items.find((x) => x.id === "video"), saved: CS.ui.current._ctx.exp.last.saved, reason: CS.ui.current._ctx.exp.last.reason, still: document.querySelectorAll('[data-cs-action="export-still"]').length }));
          t.eq([first.video.ok, first.video.action, first.saved.length, first.reason], [false, "still", 0, "pack"], "a video that cannot reach the bar is not shipped, and the card offers the still cover");
          t.eq(first.still, 1, "the button is on the screen");
          await page.click('[data-cs-action="export-still"]');
          await page.waitForFunction(() => !CS.ui.current._ctx.exp.running && CS.ui.current._ctx.exp.last, null, { timeout: 300000 });
          await page.waitForTimeout(1500);
          const after = await page.evaluate(() => { const c = CS.ui.current._ctx; return { last: { reason: c.exp.last.reason || null, saved: c.exp.last.saved, mode: c.exp.last.mode, failed: c.exp.last.failed }, video: c.exp.made && c.exp.made.items.find((x) => x.id === "video"),
            fileLoop: c.exp.fileLoop, blockers: c.blockers().map((b) => b.rule), still: document.querySelectorAll('[data-cs-action="export-still"]').length, bad: [...document.querySelectorAll("[data-made].is-bad")].map((n) => n.dataset.made) }; });
          t.eq(after.last.failed, [], "the kit was not refused: " + JSON.stringify(after.last));
          t.eq(after.last.saved.length, 1, "one file, the kit zip, was requested");
          t.ok(/\.zip$/.test(after.last.saved[0]), "the file is the kit zip: " + after.last.saved[0]);
          t.eq(after.last.mode, "anchor", "handed to the browser as a download");
          t.ok(downloads.some((n) => /\.zip$/.test(n)), "the browser received a zip download: " + JSON.stringify(downloads));
          t.eq([after.video.ok, after.video.off], [true, true], "the card says the cover leaves as a still image");
          t.eq(after.fileLoop, null, "nothing on the Motion screen speaks of a video this kit does not have");
          t.eq([after.blockers, after.still, after.bad], [[], 0, []], "no video finding, no button, no failed line is left");
        } finally { await h.close(); }
      }
    }
  ]
};
