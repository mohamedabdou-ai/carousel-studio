import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import test from "node:test";
import { launchChromium, presenterInputs } from "../../../../plugins/carousel-studio/skills/carousel-design/scripts/cover_video.mjs";

test("a prebuilt Studio recovers its brand's pixels without lending them to another brand", { skip: !process.env.CS_CHROME }, async () => {
  const browser = await launchChromium({ chromium: process.env.CS_CHROME });
  try {
    const page = await browser.newPage({ offline: true, serviceWorkers: "block" });
    const b64 = "UklGRhoAAABXRUJQVlA4TA0AAAAvAAAAEAcQERGIiP4HAA==";
    const id = "p-" + createHash("sha256").update(Buffer.from(b64, "base64")).digest("hex").slice(0, 24);
    const brand = { id: "brand-camera", slug: "camera", visual: { presenter: { version: 1, avatarAssetId: id } } };
    const spec = { id: "post-007", style: { presetId: "presence@1.0" }, brand: { slug: "camera", snapshotHash: "a".repeat(16) } };
    const image = { id, kind: "image", ref: "data:image/webp;base64," + b64, aiGenerated: false };
    const script = (key, value) => '<script type="application/json" id="cs-' + key + '">' + JSON.stringify(value) + '</script>';
    await page.setContent(script("brand", brand) + script("spec", { ...spec, assets: [image] }));
    const recovered = await presenterInputs(page, spec, null, { prebuilt: true });
    assert.equal(recovered.brand.id, brand.id);
    assert.equal(recovered.spec.assets[0].ref, image.ref);
    const other = { ...brand, id: "brand-different", slug: "different" };
    const isolated = await presenterInputs(page, spec, other, { prebuilt: true });
    assert.equal(isolated.brand.id, other.id);
    assert.deepEqual(isolated.spec.assets, []);
    const unrelated = await presenterInputs(page, { ...spec, id: "post-another" }, null, { prebuilt: true });
    assert.ok(!unrelated.brand);
    assert.equal(await page.evaluate(() => JSON.parse(document.getElementById("cs-brand").textContent)), null,
      "automation falls back to the DOM's brand on null; an unrelated source page must boot with that block cleared");
  } finally { await browser.close(); }
});
