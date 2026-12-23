import fs from "node:fs";
import path from "node:path";
import { presenceCatalog, presenceLibrary } from "./presence-fixture.mjs";

const textures = ["grain", "none", "ruled", "grid", "dots", "paper", "pattern"];
const highlights = ["bar", "marker", "underline", "color"];
const tones = ["base", "field", "invert"];

function writeOutput(file, bytes) {
  fs.mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
  fs.writeFileSync(file, bytes);
}

async function writeContactSheet(page, file, cases, english) {
  const png = await page.evaluate(async ({ cases, english }) => {
    const cols = 6, w = 240, h = 320, gap = 22, margin = 30, header = 103, row = h + 62;
    const canvas = document.createElement("canvas");
    canvas.width = margin * 2 + cols * w + (cols - 1) * gap;
    canvas.height = header + Math.ceil(cases.length / cols) * row + 8;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#f3f0ea"; ctx.fillRect(0, 0, canvas.width, canvas.height);
    const edge = english ? margin : canvas.width - margin;
    ctx.textAlign = english ? "left" : "right";
    ctx.direction = english ? "ltr" : "rtl";
    ctx.fillStyle = "#211c19"; ctx.font = "700 32px Arial";
    ctx.fillText(english ? "Presence · Slide catalogue" : "حضور · دليل أشكال السلايدات", edge, 42);
    ctx.font = "18px Arial"; ctx.fillStyle = "#65574d";
    const count = new Set(cases.map(c => c.type)).size;
    ctx.fillText(english ? count + " slide types / " + cases.length + " variants · English" :
      count + " نوع سلايد / " + cases.length + " شكل · بالعربي", edge, 74);
    for (const [index, entry] of cases.entries()) {
      const col = english ? index % cols : cols - 1 - index % cols;
      const x = margin + col * (w + gap), y = header + Math.floor(index / cols) * row;
      const img = new Image(); img.src = entry.thumbnail; await img.decode();
      ctx.drawImage(img, x, y, w, h);
      ctx.direction = "ltr"; ctx.textAlign = "left";
      ctx.fillStyle = "#231f1b"; ctx.font = "700 16px Arial";
      ctx.fillText(entry.type + " / " + entry.variant, x, y + h + 23);
      ctx.font = "14px Arial"; ctx.fillStyle = "#68594e";
      ctx.fillText([entry.tone || "cover", entry.texture, entry.highlight].join(" · "), x, y + h + 43);
    }
    return canvas.toDataURL("image/png").split(",")[1];
  }, { cases, english });
  writeOutput(file, Buffer.from(png, "base64"));
}

export async function runPresenceMatrix(page, showcase, { variants, surfaces, sheet, report, verbose, library }) {
  const spec = presenceCatalog(showcase, { library });
  const poses = library ? presenceLibrary().presenter : null;
  const catalog = await page.evaluate(() => {
    const reg = CS.core.registry, look = reg.getPreset("presence"), styled = look.variants;
    for (const type of CS.core.constants.SLIDE_TYPES) {
      const layout = reg.getArchetype(type).variants.filter(v => reg.offersVariant(look, type, v));   // the identity covers belong to one look only
      if (layout.length !== styled[type]?.length || layout.some(v => !styled[type].includes(v)))
        throw new Error("Presence layout coverage drifted for " + type);
    }
    return styled;
  });
  const indices = new Map();
  const cases = spec.slides.flatMap(s => (variants ? catalog[s.type] : catalog[s.type].slice(0, 1)).map((variant, round) => {
    const order = indices.size, key = s.type + ":" + variant;
    indices.set(key, order);
    const offset = order + round;
    return { key, id: s.id, type: s.type, variant, round,
      tone: surfaces ? tones[offset % tones.length] : "base",
      texture: surfaces ? textures[offset % textures.length] : "grain",
      highlight: surfaces ? highlights[offset % highlights.length] : "bar" };
  }));
  const modes = { dialect: spec.locale.dialect, digits: spec.locale.digits, surfaces, poses: !!library };
  const results = [], findings = [];
  for (const round of new Set(cases.map(c => c.round))) {
    const group = cases.filter(c => c.round === round);
    const out = await page.evaluate(async ({ spec, group, collectPng, surfaces, poses }) => {
      const brand = JSON.parse(document.getElementById("cs-brand").textContent);
      if (brand.visual) { delete brand.visual.palette; delete brand.visual.fonts; }
      if (poses) brand.visual.presenter = poses;
      spec.style.presetId = "presence@1.0";
      const plan = CS.visual.autoPreview(spec, brand, CS.core.registry.getPreset("presence"));
      const wanted = new Map(group.map(c => [c.id, c]));
      for (const [index, slide] of spec.slides.entries()) {
        const c = wanted.get(slide.id);
        if (!c) continue;
        slide.variant = c.variant;
        if (surfaces) {
          slide.overrides = { ...slide.overrides, "decor.texture": c.texture, "decor.highlight": c.highlight };
          if (c.type !== "cover") slide.visual = { ...(slide.visual || plan?.[index]), tone: c.tone };
        }
        if (c.variant === "media" || c.variant === "split" && ["cover", "poster"].includes(c.type))
          slide.media = { slot: "screenshot", assetId: "a1" };
        if (c.variant === "photo") slide.media = { slot: "photo", assetId: "demo-presenter" };
      }
      const tokens = CS.core.resolve.post(spec, brand);
      const deck = await CS.core.render.deck(spec, brand, { mode: "export", useFrozen: false, slideIds: group.map(c => c.id) });
      try {
        const findings = (await CS.qa.runRendered({ spec, tokens, deck })).map(r =>
          ({ sev: r.sev, rule: r.rule, id: r.slide || "", message: r.msg.en }));
        const results = [];
        for (const [i, { el }] of deck.slides.entries()) {
          const c = group[i], d = el.dataset;
          const read = { key: c.key, id: c.id, type: d.type, variant: d.variant, direction: el.dir, tone: d.tone || null,
            person: !!el.querySelector("[data-presenter-pose] img"), texture: d.texture || "none", highlight: d.hl, counter: el.querySelector(".cs-counter")?.textContent || "" };
          const shown = c.variant === "ghost-number" && d.anchorKind ? "base" : c.variant;   // a drawing takes the place of the faint number (2.1)
          if (read.type !== c.type || read.variant !== shown || read.direction !== (spec.locale.dialect === "en" ? "ltr" : "rtl"))
            throw new Error("Wrong rendered layout: " + JSON.stringify({ expected: c, actual: read }));
          if (read.texture !== c.texture || read.highlight !== c.highlight || (surfaces && d.tone && read.tone !== c.tone))
            throw new Error("Wrong rendered surface: " + JSON.stringify({ expected: c, actual: read }));
          if (collectPng) read.thumbnail = (await CS.paint.toCanvas(el, { painter: "svg", scale: 1 / 3 })).toDataURL("image/png");
          results.push(read);
        }
        return { results, findings };
      } finally { deck.dispose(); }
    }, { spec, group, surfaces, poses, collectPng: !!sheet });
    results.push(...out.results);
    for (const f of out.findings) {
      const key = group.find(c => c.id === f.id)?.key || f.id;
      findings.push({ ...f, key });
      if (f.sev !== "NOTE" || verbose) console.log("     " + f.sev + " " + f.rule + " " + key + " " + f.message);
    }
  }
  results.sort((a, b) => indices.get(a.key) - indices.get(b.key));
  if (results.length !== cases.length || new Set(results.map(c => c.key)).size !== cases.length)
    throw new Error("Incomplete catalogue " + results.length + "/" + cases.length);
  // With the fixture library, and the plain surfaces, the rules decide who has a person: the layouts the rules give one to show it, steps,
  // grids, timelines and tables never do. (Surface runs add visual anchors, which take the place of the person.)
  const wrong = [];
  if (library && !surfaces) {
    // English bullets are wider, so the summary list falls back to full width at fit time there.
    const must = new Set(["cover:presenter", "item:base", "setup:base", ...(spec.locale.dialect === "en" ? [] : ["summary:list"])]);
    for (const r of results) {
      const none = ["step", "grid", "timeline"].includes(r.type) || r.key === "compare:table" || /media/.test(r.variant);
      if (must.has(r.key) && !r.person) wrong.push(r.key + " should show the person");
      if (none && r.person) wrong.push(r.key + " must not show the person");
    }
    for (const w of wrong) console.log("FAIL person " + w);
    if (!wrong.length) console.log("ok   person present on " + [...must].join(", ") + ", absent on steps, grids, timelines, tables");
  }
  const count = Object.fromEntries(["BLOCK", "FIX", "NOTE"].map(sev => [sev, findings.filter(f => f.sev === sev).length]));
  if (sheet) await writeContactSheet(page, sheet, results, modes.dialect === "en");
  const entries = results.map(({ thumbnail, ...r }) => r);
  if (report) writeOutput(report, JSON.stringify({ ...modes, types: Object.keys(catalog).length, variants: cases.length, count, entries, findings }, null, 2) + "\n");
  console.log("presence " + modes.dialect + "/" + modes.digits + (library ? " +poses " : " ") + results.length + " layouts, " + count.BLOCK + " BLOCK, " + count.FIX + " FIX, " + count.NOTE + " NOTE");
  return count.BLOCK + count.FIX + wrong.length;
}
