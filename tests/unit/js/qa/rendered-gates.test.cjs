"use strict";
/* Rendered-scope gates of cs-qa (D1-D7, T1, B1) against real layout in
 * headless Chrome. The scenario builds slide DOM in the vocabulary of
 * CONTRACT 5.1, runs CS.qa.runRendered and reports rule ids per case.
 * The suite is skipped when no Chrome/Edge is installed (set CHROME to point
 * at one). */

const test = require("node:test");
const assert = require("node:assert/strict");
const { runScenario, findChrome } = require("./rendered/run-browser.cjs");

const chrome = findChrome();
let out = null;
const rules = (name) => (out[name] || []).map((x) => x.split("@")[0]);
const has = (name, rule, el) => (out[name] || []).some((x) => (el ? x === rule + "@" + el : x.split("@")[0] === rule));
const sev = (name, rule) => ((out[name + ":sev"] || []).find((x) => x.startsWith(rule + "=")) || "").split("=")[1];
const opts = { skip: chrome ? false : "no Chrome or Edge found (set CHROME)" };

test("presenter checks use visible face geometry, stacking and actual deck adjacency", opts, () => {
  if (!out) out = runScenario();
  assert.equal(sev("presenter-card", "D2.presenter-face"), "BLOCK");
  assert.ok(has("presenter-text", "D2.presenter-face", "s01.note"));
  assert.equal(sev("presenter-custom-face", "D2.presenter-face"), "BLOCK");
  assert.equal(has("presenter-hidden", "D2.presenter-face"), false);
  assert.equal(has("presenter-hidden", "D6.presenter-repeat"), false);
  for (const name of ["presenter-behind", "presenter-clear", "clean"]) assert.equal(has(name, "D2.presenter-face"), false, name);
  assert.deepEqual(out["presenter-rhythm"].filter(x => x.startsWith("D6.presenter-repeat")), ["D6.presenter-repeat@s02.presenter"]);
  assert.equal(sev("presenter-rhythm", "D6.presenter-repeat"), "NOTE");
  const wording = out["presenter-rhythm:msg"].find(x => x.startsWith("D6.presenter-repeat=")).split("=").slice(1).join("=");
  assert.match(wording, /تفكير/, "the Arabic message names the pose in Arabic");
  assert.match(wording, /“thinking” pose/, "the English message names the pose in English");
  assert.doesNotMatch(wording, /\{pose|arms-crossed|undefined/, "no raw id or empty slot");
});

test("D9 treats sparse score bars and icon cells as advice while empty panels need fixing", opts, () => {
  if (!out) out = runScenario();
  assert.ok(has('deliberate-panels', 'D9.container-fill'));
  assert.ok(out['deliberate-panels:sev'].every(f => f.endsWith('=NOTE')));
  assert.equal(sev('empty-panels', 'D9.container-fill'), 'FIX');
});

test("painted padding, sibling gaps, clipping, orphans and cover sub-lines", opts, () => {
  if (!out) out = runScenario();
  assert.ok(has("packed-bars", "D2.text-padding"));
  assert.ok(has("packed-bars", "D2.block-gap"));
  assert.equal(has("packed-bars-engine", "D2.text-padding"), false, "the engine's own layouts are not judged by the free-design padding check");
  assert.equal(has("packed-bars-engine", "D2.block-gap"), false);
  assert.equal(has("clipped-shape-engine", "D2.clipped-paint"), false, "a cut shape in an engine layout is the template's own crop");
  assert.equal(has("airy-bars", "D2.text-padding"), false);
  assert.equal(has("airy-bars", "D2.block-gap"), false);
  assert.equal(has("framed-cells", "D2.block-gap"), false, "cells in a shared frame need internal padding, not gaps");
  assert.equal(has("compact-badge", "D2.text-padding"), false, "an inline text badge is not a body panel");
  assert.equal(has("ink-padding", "D2.text-padding"), false, "painted glyphs, not the font em-box, own the inset");
  assert.ok(has("clipped-icon", "D2.clipped-paint"));
  assert.ok(has("clipped-text-ink", "D2.clipped-paint"), "the painted descenders clip even when the line box fits");
  assert.equal(has("transparent-clip", "D2.clipped-paint"), false);
  assert.equal(sev("clipped-icon", "D2.clipped-paint"), "BLOCK");
  assert.equal(sev("clipped-shape", "D2.clipped-paint"), "FIX", "a drawn shape cut by its frame may be a deliberate bleed");
  assert.equal(has("unclipped-icon", "D2.clipped-paint"), false);
  assert.equal(sev("person-as-drawn", "D2.clipped-paint"), "BLOCK", "a layout never cuts the person");
  assert.equal(has("person-moved", "D2.clipped-paint"), false, "the creator may move them past the edge, as in any photo");
  assert.equal(sev("person-moved-far", "D2.clipped-paint"), "BLOCK", "while the face is there");
  assert.equal(has("person-in-card", "D2.clipped-paint"), false);
  assert.equal(sev("drawing-in-card", "D2.clipped-paint"), "BLOCK", "a drawing is cut only by mistake");
  assert.ok(has("orphan-connector", "D6.orphan-connector"));
  assert.equal(has("joined-connector", "D6.orphan-connector"), false);
  assert.equal(rules("direction-controls").some(r => /^D2\./.test(r)), false);
  assert.equal(rules("connector-tatweel").some(r => /^D5\.kashida-/.test(r)), false);
  assert.ok(has("cover-sub-contrast", "D4.hard", "s01.sub"));
  assert.equal(out['empty-panel-count'], 4);
  assert.ok(has('empty-panels', 'D9.container-fill'));
  assert.equal(sev('empty-panels', 'D9.container-fill'), 'FIX');
  assert.deepEqual(out['good-panels'], []);
  for (const [key, value] of Object.entries(out)) if (key.startsWith('visible-copy-')) assert.deepEqual(value, [], key);
});

test("scenario runs in the browser", opts, () => {
  out = out || runScenario();
  assert.ok(out && out.clean, "scenario output");
});

test("a well-built deck passes every rendered gate", opts, () => {
  const bad = (out["clean:sev"] || []).filter((x) => /^(D1|D2|D3|D4|D5|D9|B1|T1)\./.test(x) || x.endsWith("=BLOCK"));
  assert.deepEqual(bad, []);
});

test("D2: overflow, content box, keep-outs, chrome bands and chrome drift", opts, () => {
  ["D2.overflow", "D2.outside-content", "D2.keep-out"].forEach((r) => assert.ok(has("overflow", r), r));
  assert.ok(has("keepout", "D2.keep-out", "s01.note"));
  assert.ok(has("keepout", "D2.outside-content", "s01.note"));
  assert.ok(has("band", "D2.chrome-band", "s01.handle"));
  assert.ok(has("drift", "D2.chrome-drift"), "handle moved 9 px on slide 2");
  assert.equal(has("drift-ok", "D2.chrome-drift"), false, "a wider counter text is not drift");
  assert.equal(sev("overflow", "D2.overflow"), "BLOCK");
  assert.ok(has("slot-overflow", "D2.overflow", "s01.body"), "text running out of a fixed-height slot");
  assert.equal(rules("tight-line-height").some((r) => r.startsWith("D2")), false, "a font content area taller than the line box is trimmed to the line box");
});

test("D2 reports a bridge crossing the keep-out while a fitting story beat keeps its requested icon", opts, async () => {
  const { openGeometryPage } = await import("../../../geometry/page.mjs");
  const page = await openGeometryPage();
  try {
    const spec = structuredClone(require("../../../fixtures/spec.eg.8slides.json"));
    spec.style.presetId = "presence@1.0";
    spec.slides[1] = {
      id: "s02", n: 2, type: "story-beat", title: "القراء اختاروا الحكاية الأقصر",
      body: "اختبرنا طريقتين في الكتابة، وسألنا القراء عن اختيارهم.", bridge: "وبعدها رقم يثبّت الكلام",
      visual: { recipe: "full", anchor: { kind: "icon", icon: "focus" }, tone: "base" }
    };
    const result = await page.page.evaluate(async spec => {
      const r = await CS.core.render.slide(spec, null, 1, { mode: "export", useFrozen: false });
      try {
        const overflow = async () => (await CS.qa.runRendered({ spec, deck: { slides: [r] } }, { gates: ["D2"] }))
          .some(f => f.rule === "D2.overflow" && f.el === "s02.bridge" && f.sev === "BLOCK");
        const anchor = r.el.dataset.anchorKind || null, clean = await overflow();
        const bridge = r.el.querySelector('[data-slot="bridge"]');
        const bottom = bridge.getBoundingClientRect().bottom - r.el.getBoundingClientRect().top;
        const corner = CS.core.registry.geometry(1440, { inner: true }).keepOuts.find(zone => zone.id === "bottom-right");
        // Recreate the subpixel overlap with the original font sizes. The fit report carries this to D2.
        bridge.style.insetBlockStart = (corner.y - bottom + 0.25) + "px";
        const frozenSizes = Object.fromEntries(Object.entries(r.fit.slots).map(([key, slot]) => [key, slot.fontPx]));
        r.fit = CS.core.fit.fitSlide(r.el, r.tokens, { frozenSizes });
        return { anchor, clean, planted: await overflow() };
      } finally { r.el.remove(); }
    }, spec);
    assert.equal(result.anchor, "icon", "an unclipped bridge keeps the requested artwork in the export");
    assert.equal(result.clean, false);
    assert.equal(result.planted, true, "D2 blocks the bridge slot at a subpixel keep-out crossing");
  } finally { await page.close(); }
});

test("D2 accepts Creator's native 1350 footer and blocks text inside its raised bottom corner", opts, async () => {
  const { openGeometryPage } = await import("../../../geometry/page.mjs");
  const studio = await openGeometryPage();
  try {
    const spec = structuredClone(require("../../../fixtures/spec.eg.8slides.json"));
    spec.style.presetId = "creator@1.0";
    spec.canvas = { ...spec.canvas, preset: "ig-4x5", h: 1350, safe: [34, 45, 1012, 1260] };
    const result = await studio.page.evaluate(async spec => {
      const slide = await CS.core.render.slide(spec, null, 0, { mode: "export", useFrozen: false });
      try {
        const findings = () => CS.qa.runRendered({ spec, deck: { slides: [slide] } }, { gates: ["D2"] });
        const clean = await findings();
        // The native bottom-left overlay begins at 1165. This word ends above the old 1255 edge.
        const note = document.createElement("span");
        note.dataset.slot = "note";
        note.textContent = "x";
        note.style.cssText = "position:absolute;left:130px;top:1180px;font:24px/24px Arial";
        slide.el.append(note);
        const corner = await findings();
        note.remove();
        // Return the footer to its 1440 position while keeping the same 1350 slide.
        slide.el.querySelector(".cs-footer").style.transform = "translateY(90px)";
        const footer = await findings();
        return { preset: slide.el.dataset.preset, height: slide.el.offsetHeight,
          declared: !!CS.core.registry.getPreset("creator").chromeRows, clean, corner, footer };
      } finally { slide.el.remove(); }
    }, spec);
    assert.equal(result.preset, "creator");
    assert.equal(result.height, 1350);
    assert.equal(result.declared, false);
    assert.deepEqual(result.clean, []);
    assert.ok(result.corner.some(f => f.rule === "D2.keep-out" && f.el === "s01.note" && f.sev === "BLOCK"));
    assert.ok(result.footer.some(f => f.rule === "D2.chrome-band" && f.el === "s01.counter" && f.sev === "BLOCK"));
  } finally { await studio.close(); }
});

test("D2 measures the registered chrome rows and their corner edges at both native heights", opts, () => {
  out = out || runScenario();
  for (const height of [1440, 1350]) {
    assert.deepEqual(rules("declared-clean-" + height), [], "row and corner edges may meet");
    assert.deepEqual(rules("declared-scaled-" + height), [], "the same row in a phone-width preview");
    assert.ok(has("declared-narrow-" + height, "D2.chrome-band", "s01.header"), "the row itself shrank by one pixel");
    assert.ok(has("declared-item-" + height, "D2.chrome-band", "s01.handle"), "the handle rose one pixel above its row");
    assert.ok(has("declared-corner-" + height, "D2.keep-out", "s01.swipe"), "one pixel of the swipe cue entered the left overlay");
    assert.ok(has("declared-bottom-text-" + height, "D2.keep-out", "s01.note"), "bottom overlays follow the native height");
    assert.equal(has("declared-steady-" + height, "D2.chrome-drift"), false, "the same declared footer applies to cover and inner");
    assert.equal(has("declared-drift-" + height, "D2.chrome-band"), false, "the moved counter still fits its row");
    assert.ok(has("declared-drift-" + height, "D2.chrome-drift"), "a nine-pixel offset inside the declared footer is detected");
  }
});

test("D1/D3: slide size and type floors", opts, () => {
  assert.deepEqual(rules("render-size").filter((r) => r.startsWith("D2")), [], "a mis-sized slide does not cascade into geometry noise");
  assert.ok(has("render-size", "D1.render-size", "s01"));
  assert.ok(has("sizes", "D3.body-floor", "s01.body"));
  assert.ok(has("sizes", "D3.hero-floor", "s01.headline"));
  ["handle", "meta", "counter", "savepill", "swipe"].forEach((k) => assert.ok(has("sizes", "D3.meta-floor", "s01." + k), k));
  assert.deepEqual(out["only-d3"].map((x) => x.split("@")[0]), ["D3.body-floor", "D3.hero-floor"], "opts.gates limits the run");
});

test("D2 preserves off-mode footer geometry and checks art-mode seating", opts, () => {
  for (const name of ["footer-off", "footer-art"]) {
    assert.deepEqual(rules(name).filter((r) => /^D2\.(chrome-band|chrome-drift|outside-content)$/.test(r)), [], name);
  }
  assert.ok(has("footer-art-misplaced", "D2.chrome-band", "s02.counter"));
  assert.equal(sev("footer-art-misplaced", "D2.chrome-band"), "BLOCK");
  assert.ok(has("footer-art-misplaced", "D2.chrome-drift"));
  for (const name of ["footer-off", "footer-art", "footer-art-misplaced"]) assert.equal(out[name + "-deterministic"], true);
  assert.ok(has("chrome-outside", "D2.outside-content", "s01.handle"));
  assert.equal(out["chrome-outside-deterministic"], true);
});

test("D2 checks the decorative rail's own bounds and drift", opts, () => {
  assert.equal(has("rail-clean", "D2.chrome-band", "s01.rail"), false);
  assert.equal(has("rail-clean", "D2.chrome-drift"), false);
  assert.ok(has("rail-band", "D2.chrome-band", "s01.rail"));
  assert.ok(has("rail-drift", "D2.chrome-drift"));
  assert.equal(has("rail-hidden", "D2.chrome-band", "s01.rail"), false);
  assert.equal(out["rail-deterministic"], true);
});

test("rendered extension gates run, retain prospect and report deterministic execution counts", opts, () => {
  assert.ok(has("rendered-hook", "VA2.anchor", "s01"));
  assert.equal(has("rendered-hook-filtered", "VA2.anchor"), false);
  assert.deepEqual(out["rendered-stats"], [3, 1, true, 1]);
  assert.deepEqual(out["rendered-prospect"], [true, true, true]);
});

test("D4 reads computed sRGB and color-mix and keeps indexed art keys", opts, () => {
  assert.ok(has("contrast-srgb", "D4.hard", "s01.body"));
  assert.ok(has("contrast-mix", "D4.hard", "s01.body"));
  assert.ok(has("contrast-gradient-mix", "D4.hard", "s01.body"));
  assert.equal(out["contrast-gradient-mix-deterministic"], true);
  assert.ok(has("art-key", "D4.hard", "s01.art.2"));
});

test("D4: worst-decile contrast, large-text threshold and the pixel path", opts, () => {
  assert.equal(sev("contrast", "D4.contrast"), "FIX");
  assert.ok(has("contrast", "D4.contrast", "s01.body"));
  assert.equal(has("contrast", "D4.contrast", "s01.headline"), false, "large text only needs 3:1");
  assert.equal(sev("contrast-hard", "D4.hard"), "BLOCK");
  assert.ok(has("contrast-hard", "D4.hard", "s01.headline"));
  assert.equal(rules("contrast-pill").some((r) => r.startsWith("D4")), false, "white on the accent pill passes");
  assert.ok(has("contrast-gradient", "D4.hard", "s01.body"), "dark ink against the dark stop of a gradient background");
  assert.ok(has("contrast-photo", "D4.unmeasured", "s01.body"), "a photo background cannot be judged without CS.paint.textMask");
  assert.ok(has("contrast-pixel", "D4.hard", "s01.headline"), "CS.paint.textMask pixels decide when available");
  assert.deepEqual(out.measure, [true, true, true]);
});

test("D5: letter-spacing, slant, justification, opacity, kashida, tashkeel and fallback fonts", opts, () => {
  ["D5.letter-spacing", "D5.italic", "D5.text-opacity"].forEach((r) => assert.ok(has("arabic-basic", r), r));
  assert.ok(has("arabic-justify", "D5.justify"));
  assert.ok(has("arabic-rgba", "D5.text-opacity"));
  assert.equal(has("arabic-group-opacity", "D5.text-opacity"), false, "data-m-group=opacity wrappers are allowed");
  ["D5.kashida-count", "D5.kashida-body", "D5.kashida-preset", "D5.kashida-joining"].forEach((r) => assert.ok(has("kashida", r), r));
  assert.deepEqual(rules("kashida-ok").filter((r) => r.startsWith("D5")), [], "one kashida headline word where the preset allows it");
  assert.deepEqual(rules("kashida-latin-join").filter((r) => r.startsWith("D5.kashida")), [], "«الـAgent» and «بـClaude» are the documented connector, even where the preset bans kashida");
  assert.ok(has("tashkeel", "D5.tashkeel", "s01.body"));
  assert.equal(sev("tashkeel", "D5.tashkeel"), "FIX");
  assert.ok(has("fallback", "D5.fallback-font", "s01.body"));
  if (out.__faceLoaded) assert.equal(has("fallback-loaded", "D5.fallback-font"), false, "a loaded @font-face is not a fallback");
  assert.equal(has("fallback-unknown", "D5.fallback-font"), false, "a family the engine did not resolve is not judged");
});

test("D6: lone word, rows, headline width, families and Latin matching", opts, () => {
  assert.ok(has("lone-word", "D6.lone-word", "s01.body"));
  assert.ok(has("rows", "D6.rows"));
  assert.ok(has("headline-width", "D6.headline-width", "s01.headline"));
  assert.equal(has("headline-852", "D6.headline-width"), false, "a fitted full-width headline is valid");
  assert.ok(has("headline-1030", "D6.headline-width", "s01.headline"), "real overflow still warns");
  assert.ok(has("families", "D6.families"));
  assert.ok(has("latin-match", "D6.latin-match", "s01.body"));
  assert.equal(sev("lone-word", "D6.lone-word"), "FIX");
});

test("D6.lines: per-type line limits from 00-decisions", opts, () => {
  assert.deepEqual(out.lines.filter((x) => x.startsWith("D6.lines")).sort(), ["D6.lines@s01", "D6.lines@s02", "D6.lines@s03"]);
  assert.equal(out["lines-ok"].some((x) => x.startsWith("D6.lines")), false, "3 cover lines and 6 body lines are within the limits");
});

test("B1: a Latin run split over lines and Latin text outside an isolate", opts, () => {
  assert.equal(has("isolation", "B1.isolation", "s01.body"), false, "a Latin phrase may wrap within its isolate");
  assert.ok(has("raw-ltr", "B1.raw-ltr", "s01.body"));
  assert.equal(sev("atomic-isolation", "B1.isolation"), "BLOCK");
  assert.equal(sev("broken-version", "B1.unbound-pair"), "FIX");
  assert.deepEqual([has("broken-range", "B1.unbound-pair", "s01.body"), has("broken-range", "B1.unbound-pair", "s02.body")], [false, true], "a range breaks before its middle word; a number stays with its noun");
});

test("T1: the cover hero at 130 px wide", opts, () => {
  assert.ok(has("thumbnail", "T1.hero-small", "s01.headline"));
  assert.deepEqual(out["thumbnail-api"], [12.04, false, true, true]);
  assert.deepEqual(out["thumbnail-big"], [18.06, true, false]);
  assert.ok(has("thumbnail-contrast", "T1.local-contrast", "s01.headline"));
  assert.equal(has("thumbnail-contrast", "T1.hero-small"), false);
});

test("D9.dead-zone is retired from cs-qa; cs-qa-visual owns its replacement", opts, () => {
  assert.equal(has("dead-zone", "D9.dead-zone"), false);
  assert.equal(has("dead-zone-filled", "D9.dead-zone"), false, "three hero lines fill the sheet");
  assert.equal(has("dead-zone-item", "D9.dead-zone"), false, "only covers and posters are judged");
  assert.equal(has("dead-zone-plate", "D9.dead-zone"), false, "a plate behind the text fills the sheet by design");
});

test("D7: default look is a NOTE and respects the brand's own font choice", opts, () => {
  assert.ok(has("default-look", "D7.no-brand"));
  assert.equal(rules("default-look").filter((r) => r === "D7.default-fonts").length, 2);
  assert.equal(sev("default-look", "D7.no-brand"), "NOTE");
  assert.deepEqual(out["default-look-brand"], [], "a brand-chosen Cairo is not a default look");
  assert.equal(has("default-look-passed-brand", "D7.no-brand"), true, "a brand that binds no token is still the default look: the note is true, so it stays (a real brand with no palette or fonts raised it; accept it once with spec_edit.py accept-note)");
  assert.ok(has("default-look-passed-brand", "D7.default-fonts"), "its default fonts are still noted");
  assert.ok(has("overflow", "D7.default-layout"), "one untouched slide is 100% default layout");
});
