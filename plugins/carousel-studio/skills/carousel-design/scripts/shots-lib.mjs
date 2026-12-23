// Screenshots on slides: pure records and geometry. No browser, no network, no file access here.
// A shot record lives on the picture's asset (asset.shot). Rectangles in `steps` are in pixels of the ORIGINAL file;
// callouts are rectangles in 0..1 of the original, so a re-crop moves them with the picture or flags them.
// Labels are real text in the slide's free layout (data-edit literals); the record keeps a copy only to place them before the layout exists.
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const MAX_CALLOUTS = 3;            // more than this on one slide is a FIX
export const MIN_TEXT_SLIDE_PX = 22;      // FIX floor: the smallest text of a shot, as drawn on the 1080 px slide (about 8 px on a 390 px phone)
export const BLOCK_TEXT_SLIDE_PX = 12;    // BLOCK floor: under this no text in the shot can be read (4 px on a phone)
export const PHONE_WIDTH = 390;
export const SLIDE_WIDTH = 1080;
export const TEXT_RATIO = 0.0135;         // assumed height of the smallest interface text, as a share of the original's height
export const COVER_COLOR = "#2B2B2B";
const ID = /^[a-z0-9][a-z0-9_-]{0,31}$/;
const clamp = (n, a, b) => Math.max(a, Math.min(b, n));
const round = (n, d = 4) => Math.round(n * 10 ** d) / 10 ** d;
const object = v => v !== null && typeof v === "object" && !Array.isArray(v);
const sha = bytes => createHash("sha256").update(bytes).digest("hex");
export { sha as sha256 };

/* ------------------------------------------------------------------ rectangles in the original */

export const fullRect = original => ({ x: 0, y: 0, w: original.width, h: original.height });

export function validRect(r, original) {
  return object(r) && ["x", "y", "w", "h"].every(k => Number.isFinite(r[k])) && r.x >= 0 && r.y >= 0 && r.w > 0 && r.h > 0 &&
    r.x + r.w <= original.width + 1e-6 && r.y + r.h <= original.height + 1e-6;
}

export function parseRect(text) {
  const a = String(text).split(",").map(s => Number(s.trim()));
  if (a.length !== 4 || a.some(n => !Number.isFinite(n))) throw new Error("a rectangle is x,y,w,h");
  return { x: a[0], y: a[1], w: a[2], h: a[3] };
}

/** The part of the original the prepared picture shows. */
export function view(shot) {
  const crop = (shot.steps || []).find(s => s.op === "crop");
  return crop ? { ...crop.rect } : fullRect(shot.original);
}

/** A callout rectangle (0..1 of the original) as a rectangle of the prepared picture (0..1 of what it shows). `inside` is false when any
 * part of it falls outside the picture, which is what a re-crop must flag. */
export function toPicture(shot, at) {
  const v = view(shot), o = shot.original;
  const x = (at.x * o.width - v.x) / v.w, y = (at.y * o.height - v.y) / v.h, w = at.w * o.width / v.w, h = at.h * o.height / v.h;
  const e = 0.002;
  return { x: round(x), y: round(y), w: round(w), h: round(h), inside: x >= -e && y >= -e && x + w <= 1 + e && y + h <= 1 + e };
}

export function toNormal(px, original) {
  return { x: round(px.x / original.width), y: round(px.y / original.height), w: round(px.w / original.width), h: round(px.h / original.height) };
}

/** Expand or shrink a crop rectangle (in original pixels) to a width:height ratio around its centre, staying inside the original. */
export function withRatio(rect, ratio, original) {
  let w = rect.w, h = rect.h;
  if (w / h < ratio) w = h * ratio; else h = w / ratio;
  if (w > original.width) { w = original.width; h = w / ratio; }
  if (h > original.height) { h = original.height; w = h * ratio; }
  w = Math.floor(w); h = Math.floor(h);
  const cx = rect.x + rect.w / 2, cy = rect.y + rect.h / 2;
  return { x: Math.round(clamp(cx - w / 2, 0, original.width - w)), y: Math.round(clamp(cy - h / 2, 0, original.height - h)), w, h };
}

/* ------------------------------------------------------------------ crop edges that cut a line of text */

/** True when the boundary between row y-1 and row y of the original runs through a line of text. `ink` is one 0/1 per row of the original
 * (the row projection the browser makes: rows that carry ink without being a rule across the picture). */
export const cutsLine = (ink, y) => y > 0 && y < ink.length && !!ink[y - 1] && !!ink[y];

/** Moves the top and bottom edges of a crop to the nearest place between two lines of text, outward first (so nothing is lost), inward only when no gap lies outward, within
 * `window` of the crop's height. With a ratio the width follows the new height around the same centre. Returns {rect, moved, clean}: `clean`
 * is false when an edge still cuts a line (no gap near enough). */
export function snapRect(rect, ink, { ratio = null, original, window = 0.2 }) {
  const H = original.height, win = Math.max(6, Math.round(rect.h * window));
  const nearest = (y, out) => {
    if (!cutsLine(ink, y)) return y;
    for (const dir of [out, -out]) for (let d = 1; d <= win; d++) { const t = y + dir * d; if (t >= 0 && t <= H && !cutsLine(ink, t)) return t; }
    return y;
  };
  const y0 = nearest(rect.y, -1), y1 = nearest(rect.y + rect.h, 1);
  let out = { x: rect.x, y: y0, w: rect.w, h: y1 - y0 };
  if (ratio && y1 - y0 > 0) {
    const w = Math.round((y1 - y0) * ratio);
    if (w <= original.width) out = { x: Math.round(clamp(rect.x + rect.w / 2 - w / 2, 0, original.width - w)), y: y0, w, h: y1 - y0 };
  }
  return { rect: out, moved: y0 !== rect.y || y1 !== rect.y + rect.h, clean: !cutsLine(ink, y0) && !cutsLine(ink, y1) };
}

/** Closes the gaps of a 0/1 column profile shorter than `gap`, so the words of a line (and the parts of a control) are one run. */
export function closeRuns(cols, gap = 40) {
  const out = Array.from(cols, v => v ? 1 : 0);
  let last = -1;
  for (let x = 0; x < out.length; x++) { if (cols[x]) { if (last >= 0 && x - last - 1 > 0 && x - last - 1 <= gap) for (let k = last + 1; k < x; k++) out[k] = 1; last = x; } }
  return out;
}

/** Moves the left and right edges of a crop (with its rows already settled) off any line of text or control. With a ratio the width is
 * fixed by the height, so the crop slides sideways to the nearest place where both edges are clear; without one each edge moves outward
 * to the nearest clear column. `cols` is the column profile of the rows the crop shows. Returns {rect, moved, clean}. */
export function snapColumns(rect, cols, { ratio = null, original, window = 0.25 }) {
  const closed = closeRuns(cols), W = original.width, cut = x => cutsLine(closed, x);
  if (ratio) {
    const reach = Math.max(8, Math.round(rect.w * window));
    for (let d = 0; d <= reach; d++) for (const x of d ? [rect.x + d, rect.x - d] : [rect.x]) {
      if (x >= 0 && x + rect.w <= W && !cut(x) && !cut(x + rect.w)) return { rect: { ...rect, x }, moved: x !== rect.x, clean: true };
    }
    return { rect, moved: false, clean: !cut(rect.x) && !cut(rect.x + rect.w) };
  }
  const reach = Math.max(8, Math.round(rect.w * window));
  const edge = (x, out) => { if (!cut(x)) return x; for (const dir of [out, -out]) for (let d = 1; d <= reach; d++) { const t = x + dir * d; if (t >= 0 && t <= W && !cut(t)) return t; } return x; };
  const x0 = edge(rect.x, -1), x1 = edge(rect.x + rect.w, 1);
  return { rect: { ...rect, x: x0, w: x1 - x0 }, moved: x0 !== rect.x || x1 !== rect.x + rect.w, clean: !cut(x0) && !cut(x1) };
}

/* ------------------------------------------------------------------ the steps that make a prepared picture */

/** Steps are kept in one canonical order: every cover, one crop, one scale. */
export function setStep(steps, step) {
  const rest = (steps || []).filter(s => step.op === "cover" ? true : s.op !== step.op);
  const out = [...rest, step];
  const rank = { cover: 0, crop: 1, scale: 2 };
  return out.map((s, i) => [s, i]).sort((a, b) => rank[a[0].op] - rank[b[0].op] || a[1] - b[1]).map(x => x[0]);
}

export const dropSteps = (steps, op) => (steps || []).filter(s => s.op !== op);

/** The scale step: never past `limit` times the source (1 = never upsample). Returns the width actually reached and whether it was held back. */
export function scaleStep(shot, width, limit = 1) {
  const source = view(shot).w, max = Math.floor(source * limit);
  const reached = Math.min(width, max);
  return { step: { op: "scale", width: reached, limit }, reached, held: reached < width, source };
}

/* ------------------------------------------------------------------ readability (BLOCK measure) */

/** The smallest text of the step, as drawn on the slide: its height in original pixels times the slide's display width over the width of the
 * part of the original that is shown. A phone shows the 1080 px slide about 390 px wide, so phone px = slide px * 390 / 1080. */
export function textOnSlide(shot, frameWidth) {
  const text = shot.textPx || Math.max(1, Math.round(shot.original.height * TEXT_RATIO));
  const slidePx = text * frameWidth / view(shot).w;
  return { slidePx: round(slidePx, 1), phonePx: round(slidePx * PHONE_WIDTH / SLIDE_WIDTH, 1), source: shot.textPxFrom || (shot.textPxAssumed ? "assumed" : "stated"), assumed: (shot.textPxFrom || "assumed") !== "stated" };
}

/** The smallest text height of a shot from its pixels: `runs` are the heights of the runs of rows that carry ink (what the browser's row
 * projection found on the prepared picture); a text line is a run between 6 px and a tenth of the picture, and the smallest of the usual
 * lines is a low percentile of them (a stray icon or border is not the smallest text). Returns null when no run looks like text. */
export function estimateTextPx(runs, height) {
  const lines = (runs || []).filter(r => r >= 6 && r <= Math.max(24, height * 0.1)).sort((a, b) => a - b);
  return lines.length ? lines[Math.floor((lines.length - 1) * 0.2)] : null;
}

/* ------------------------------------------------------------------ validation of a record */

export function validateShot(asset, spec) {
  const problems = [], s = asset?.shot, add = m => problems.push(`${asset?.id}: ${m}`);
  if (!object(s)) return [`${asset?.id}: no shot record`];
  if (!ID.test(asset.id || "")) add("asset id must be lowercase letters, digits, - or _");
  if (asset.kind !== "image" || asset.aiGenerated !== false) add("a screenshot is an image with aiGenerated false");
  const o = s.original;
  if (!object(o) || !/^[a-f0-9]{64}$/.test(o.sha256 || "")) { add("original fingerprint is missing"); return problems; }
  if (s.source?.by === "captured" && !s.source.page) add("a captured shot names the page the creator gave");
  (s.steps || []).forEach((st, i) => {
    if (st.op !== "scale" && !validRect(st.rect, o)) add(`steps[${i}] ${st.op} leaves the original`);
    if (st.op === "scale" && !(st.width > 0)) add(`steps[${i}] scale needs a width`);
  });
  if ((s.steps || []).filter(x => x.op === "crop").length > 1 || (s.steps || []).filter(x => x.op === "scale").length > 1) add("one crop and one scale at most");
  const ids = new Set();
  (s.callouts || []).forEach(c => {
    if (ids.has(c.id)) add(`callout ${c.id} repeats`);
    ids.add(c.id);
    if (c.kind === "zoom" && !(spec?.assets || []).some(a => a.id === c.zoom?.asset)) add(`callout ${c.id}: zoom picture ${c.zoom?.asset} is missing`);
  });
  return problems;
}

/** Callouts that fall outside the prepared picture, for the command output after a re-crop and for the gate. */
export function flagged(shot) {
  return (shot.callouts || []).filter(c => !toPicture(shot, c.at).inside).map(c => c.id);
}

/** Two page addresses name the same page when origin and path agree (query, hash and a trailing slash are ignored). */
export function samePage(a, b) {
  const norm = u => { try { const x = new URL(u); return (x.origin + x.pathname).replace(/\/+$/, "").toLowerCase(); } catch { return String(u || "").trim().replace(/\/+$/, "").toLowerCase(); } };
  return norm(a) === norm(b);
}

/* ------------------------------------------------------------------ the shot list */

export function validateShotList(list) {
  const problems = [];
  if (!object(list) || list.version !== 1 || !Array.isArray(list.shots) || !list.shots.length || list.shots.length > 12) return ["shot list: expected {version: 1, shots: [1..12 rows]}"];
  const seen = new Set();
  list.shots.forEach((r, i) => {
    const p = `shots[${i}]`;
    if (!Number.isInteger(r.step) || r.step < 1) problems.push(`${p}: step number`);
    if (seen.has(r.step)) problems.push(`${p}: step ${r.step} repeats`);
    seen.add(r.step);
    ["screen", "control"].forEach(k => { if (typeof r[k] !== "string" || !r[k].trim()) problems.push(`${p}: ${k} is required`); });
    if (r.page !== undefined && typeof r.page !== "string") problems.push(`${p}: page is text`);
    if (r.show !== undefined && typeof r.show !== "string") problems.push(`${p}: show is text`);
    if (r.hide !== undefined && (!Array.isArray(r.hide) || r.hide.some(x => typeof x !== "string"))) problems.push(`${p}: hide is a list of text`);
  });
  return problems;
}

/* ------------------------------------------------------------------ the layout of one picture with its callouts */

const PIN = 64, GAP = 16, BAND_PAD = 16, FONT_FALLBACK = 36, CHIP_PAD = 52;

/** Estimated width of a label chip before it has been measured (the place command measures and calls again). */
export function estimateChip(label) { return Math.round(CHIP_PAD + Array.from(label || "").length * FONT_FALLBACK * 0.52); }

/** How much is drawn inside a rectangle of the picture (0..1 of it): the mean distance of its pixels' brightness from their mean, read from a
 * small brightness grid {w, h, data}. Used to put an inset where the screenshot is quiet. */
export function busyness(grid, r) {
  if (!grid) return 0;
  const x0 = clamp(Math.floor(r.x * grid.w), 0, grid.w - 1), x1 = clamp(Math.ceil((r.x + r.w) * grid.w), x0 + 1, grid.w);
  const y0 = clamp(Math.floor(r.y * grid.h), 0, grid.h - 1), y1 = clamp(Math.ceil((r.y + r.h) * grid.h), y0 + 1, grid.h);
  let sum = 0, n = 0;
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { sum += grid.data[y * grid.w + x]; n++; }
  const mean = sum / n; let dev = 0;
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) dev += Math.abs(grid.data[y * grid.w + x] - mean);
  return Math.round(dev / n * 100) / 100;
}

const intersects = (a, b, pad = 0) => a.x < b.x + b.w + pad && b.x < a.x + a.w + pad && a.y < b.y + b.h + pad && b.y < a.y + a.h + pad;

/** How many lines the legend takes when its chips flow in a width. Each entry is a marker, a gap and a chip. */
export function legendLines(widths, available) {
  let lines = 1, used = 0;
  for (const w of widths) {
    const need = PIN + 12 + w;
    if (used && used + GAP + need > available) { lines++; used = need; } else used += (used ? GAP : 0) + need;
  }
  return widths.length ? lines : 0;
}
export const bandHeight = lines => lines ? lines * PIN + (lines - 1) * GAP + 2 * BAND_PAD : 0;

/**
 * Where the things that sit ON the picture go, in pixels of the picture (W x H): the target boxes, a numbered pin on each (at the target's
 * reading-side top corner), arrows, and the corner insets of zoom callouts. The labels are not here: they sit in the legend band above the
 * picture, so no label ever hides a part of the screenshot.
 */
export function layoutCallouts(shot, frame, { rtl = true, zoomRatios = {}, grid = null } = {}) {
  const { w: W, h: H } = frame, out = [], pins = [];
  const px = p => ({ x: p.x * W, y: p.y * H, w: p.w * W, h: p.h * H });
  // arrows first (their pin is the tail), then boxes: a box's pin tries its reading-side corner, the other corner, then the middle of its top edge
  const ordered = [...(shot.callouts || [])].sort((a, b) => (b.kind === "arrow") - (a.kind === "arrow"));
  for (const c of ordered) {
    const p = toPicture(shot, c.at);
    if (!p.inside) continue;
    const t = px(p), e = { id: c.id, kind: c.kind, n: c.n, target: t, arrow: null };
    // a pin sits OUTSIDE its box (a small gap away), on the side with free room: never on the box, never on another callout's target
    const g = 6, nearX = rtl ? t.x + t.w - PIN : t.x, farX = rtl ? t.x : t.x + t.w - PIN, midY = t.y + t.h / 2 - PIN / 2, midX = t.x + t.w / 2 - PIN / 2;
    const corners = [{ x: nearX, y: t.y - PIN - g }, { x: farX, y: t.y - PIN - g }, { x: nearX, y: t.y + t.h + g }, { x: farX, y: t.y + t.h + g },
      { x: rtl ? t.x + t.w + g : t.x - PIN - g, y: midY }, { x: rtl ? t.x - PIN - g : t.x + t.w + g, y: midY }, { x: midX, y: t.y - PIN - g }, { x: midX, y: t.y + t.h + g },
      // along the top and bottom edges, so a pin can find a quiet stretch of the picture
      ...[0.2, 0.35, 0.65, 0.8].flatMap(f => [{ x: t.x + t.w * f - PIN / 2, y: t.y - PIN - g }, { x: t.x + t.w * f - PIN / 2, y: t.y + t.h + g }])];
    let pinAt = corners[0];
    if (c.kind === "arrow") {
      // an arrow comes in from the side where the picture is quietest and has room: its pin is the tail
      const len = 90, g = 8, cx = t.x + t.w / 2, cy = t.y + t.h / 2;
      const tries = [
        { dir: "down", box: { x: cx - 6, y: t.y - len - g, w: 12, h: len }, pin: { x: cx - PIN / 2, y: t.y - len - g - PIN + 6 } },
        { dir: "up", box: { x: cx - 6, y: t.y + t.h + g, w: 12, h: len }, pin: { x: cx - PIN / 2, y: t.y + t.h + g + len - 6 } },
        { dir: "inline-end", box: { x: t.x - len - g, y: cy - 6, w: len, h: 12 }, pin: { x: t.x - len - g - PIN + 6, y: cy - PIN / 2 } },
        { dir: "inline-start", box: { x: t.x + t.w + g, y: cy - 6, w: len, h: 12 }, pin: { x: t.x + t.w + g + len - 6, y: cy - PIN / 2 } }
      ].map((o, i) => { const u = { x: Math.min(o.box.x, o.pin.x), y: Math.min(o.box.y, o.pin.y), w: 0, h: 0 }; u.w = Math.max(o.box.x + o.box.w, o.pin.x + PIN) - u.x; u.h = Math.max(o.box.y + o.box.h, o.pin.y + PIN) - u.y; return { ...o, i, u, fits: u.x >= 0 && u.y >= 0 && u.x + u.w <= W && u.y + u.h <= H }; });
      const ok = tries.filter(o => o.fits).map(o => ({ ...o, score: busyness(grid, { x: o.u.x / W, y: o.u.y / H, w: o.u.w / W, h: o.u.h / H }) })).sort((a, b) => a.score - b.score || a.i - b.i);
      const pick = ok[0] || tries[0];
      e.arrow = { dir: pick.dir, len }; e.arrowBox = pick.box; pinAt = pick.pin; e.target = null; e.aim = t;
    } else {
      // of the free spots, the one over the quietest part of the picture (kept 8 px inside the frame)
      const others = ordered.filter(x => x !== c && toPicture(shot, x.at).inside).map(x => px(toPicture(shot, x.at)));
      const free = corners.map((k, i) => ({ x: k.x, y: k.y, w: PIN, h: PIN, i }))
        .filter(k => k.x >= 8 && k.y >= 8 && k.x + PIN <= W - 8 && k.y + PIN <= H - 8)
        .filter(k => !intersects(k, t, 2) && !others.some(o => intersects(k, o, 2)) && !pins.some(o => intersects(k, o, 24)) && !out.some(o => o.arrowBox && intersects(k, o.arrowBox, 24)))
        .map(k => ({ ...k, score: busyness(grid, { x: k.x / W, y: k.y / H, w: PIN / W, h: PIN / H }) + (k.i ? 2 : 0) })).sort((a, b) => a.score - b.score || a.i - b.i)[0];
      if (free) pinAt = free;
    }
    let pin = { x: clamp(pinAt.x, 8, Math.max(8, W - PIN - 8)), y: clamp(pinAt.y, 8, Math.max(8, H - PIN - 8)), w: PIN, h: PIN };
    for (const o of pins) if (intersects(pin, o, 4)) pin = { ...pin, y: clamp(o.y + o.h + 6, 0, H - PIN) };
    e.pin = pin; pins.push(pin);
    out.push(e);
  }
  // insets last: the quietest corner that touches no target, pin or arrow
  out.forEach(e => {
    const c = shot.callouts.find(x => x.id === e.id);
    if (c.kind !== "zoom") return;
    const ratio = zoomRatios[e.id] || 1.6, m = 14;
    let pick = null, iw2 = 0, ih = 0, clear = [];
    for (const share of [0.46, 0.38, 0.3, 0.24]) {
      ih = Math.min(Math.round(W * share / ratio), Math.round(H * 0.42)); iw2 = Math.round(ih * ratio);
      const corners = [{ x: W - iw2 - m, y: H - ih - m }, { x: m, y: H - ih - m }, { x: W - iw2 - m, y: m }, { x: m, y: m }];
      const box = k => ({ ...k, w: iw2, h: ih });
      clear = corners.filter(k => out.every(o => (!o.target || !intersects(box(k), o.target, 10)) && !intersects(box(k), o.pin, 10) && (!o.arrowBox || !intersects(box(k), o.arrowBox, 10)) && (!o.aim || !intersects(box(k), o.aim, 10))))
        .map((k, i) => ({ ...k, i, score: busyness(grid, { x: k.x / W, y: k.y / H, w: iw2 / W, h: ih / H }) })).sort((a, b) => a.score - b.score || a.i - b.i);
      pick = clear[0] || corners[0];
      if (clear.length) break;
    }
    e.inset = { x: pick.x, y: pick.y, w: iw2, h: ih, clear: !!clear.length };
  });
  return out;
}

/* ------------------------------------------------------------------ the free layout: html and css */

const pct = (v, d = 2) => `${round(v * 100, d)}%`;
const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const FIELD_ORDER = ["kicker", "headline", "title", "sub", "body", "bullets", "attribution", "bridge"];
export const LOC_H = 112;                 // height of the locator thumbnail in the legend band of a zoom slide
export const STAGE_GAP = 16;              // between the legend band and the picture
export const PAIR_GAP = { stack: 32, side: 24 };

/** Which text fields the slide holds. Every one appears once in the layout (C2.text-dropped), so the layout is built from what the slide has. */
export function slideFields(slide) {
  const f = [];
  if (slide.ord !== undefined && slide.ord !== null && slide.ord !== "") f.push("ord");
  for (const k of FIELD_ORDER) {
    if (k === "bullets") (slide.bullets || []).forEach((b, i) => { if (typeof b === "string" && b.trim()) f.push("bullets." + i); });
    else if (typeof slide[k] === "string" && slide[k].trim()) f.push(k);
  }
  return f;
}

const field = (path, cls) => {
  const tag = path === "title" || path === "headline" ? "h2" : "p", role = path === "bridge" || path === "kicker" ? ' data-role="small"' : "";
  return `<${tag} class="${cls}" data-field="${path}"${role}></${tag}>`;
};

/* The legend band sits ABOVE the picture, outside it: a numbered pin and a label for each callout (and, on a pair, the tab word, on a zoom
 * slide, the locator). The frame under it takes whatever room is left, as large as its shape allows, in every look: the box that holds it
 * grows to the room (flex), its width follows from the picture's ratio, and the frame inside is exactly that wide, so the ratio is exact
 * and the callouts, which are percentages of the picture, stay on their targets. Nothing about the room is measured into the layout. */

/** The legend entries of one picture: [{c (callout record), e (laid-out element), label}]. */
function legendOf(asset, layout, labels, tag) {
  return layout.map(e => ({ e, c: asset.shot.callouts.find(x => x.id === e.id) })).map(x => ({ ...x, label: labels[tag + x.c.id] ?? labels[x.c.id] ?? x.c.label ?? "" })).filter(x => x.label);
}

/** The legend band of one picture: tab word, one marker and chip per callout, then the locator of a close-up. */
export function bandParts(asset, { layout, tag = "", rtl = true, labels = {}, tab = null, locator = null, digits = "western" }) {
  const num = n => n === undefined || n === null ? "" : digits === "arabic-indic" ? String(n).replace(/[0-9]/g, d => String.fromCharCode(0x660 + Number(d))) : String(n);
  const dirAttr = rtl ? ' dir="rtl"' : "", legend = legendOf(asset, layout, labels, tag), html = [], css = [];
  if (!legend.length && !tab && !locator) return { html, css };
  html.push(' <div class="f-band">');
  if (tab) html.push(`  <p class="f-tab" data-role="small"${dirAttr} data-edit="tab-${tag}">${esc(tab)}</p>`);
  legend.forEach(x => html.push('  <div class="f-leg">', `   <div class="f-mk" data-role="small">${num(x.c.n)}</div>`, `   <p class="f-chip" data-role="small"${dirAttr} data-edit="label-${tag}${x.c.id}">${esc(x.label)}</p>`, "  </div>"));
  if (locator) {
    html.push(`  <div class="f-loc f-${tag}wh"><div class="f-zpic" data-picture="${locator.asset}" data-fit="contain"></div><div class="f-lbx f-${tag}hb"></div></div>`);
    css.push(`.f-${tag}wh{inline-size:${locator.w}px;block-size:${locator.h}px}`,
      `.f-${tag}wh .f-${tag}hb{inset-inline-start:${pct(locator.at.x)};inset-block-start:${pct(locator.at.y)};inline-size:${pct(locator.at.w)};block-size:${pct(locator.at.h)}}`);
  }
  html.push(" </div>");
  return { html, css };
}

/** One framed picture with its boxes, pins, arrows and insets over it. `ratio` is width / height of the prepared picture; `frame` the
 * reference size the callouts were laid out at (their positions are percentages of it); `tag` keeps several frames on one slide apart. */
export function frameParts(asset, { frame, layout, tag = "", ratio, digits = "western" }) {
  const num = n => n === undefined || n === null ? "" : digits === "arabic-indic" ? String(n).replace(/[0-9]/g, d => String.fromCharCode(0x660 + Number(d))) : String(n);
  const shot = asset.shot, cls = n => `f-${tag}${n}`, w = `.f-${tag}shot`, html = [], css = [];
  html.push(` <div class="f-fit${tag ? ` f-${tag}fit` : ""}">`, `  <div class="f-shot${tag ? ` f-${tag}shot` : ""}" dir="ltr">`, '   <div class="f-area">', `    <div class="f-pic" data-picture="${asset.id}" data-fit="contain"></div>`);
  css.push(`.f-${tag}fit{aspect-ratio:${round(ratio, 5)}}`, `${w}{aspect-ratio:${round(ratio, 5)}}`);
  for (const e of layout) {
    const c = shot.callouts.find(x => x.id === e.id), id = cls(e.id), at = toPicture(shot, c.at);
    if (e.target) {
      html.push(`    <div class="f-bx ${id}"></div>`);
      css.push(`${w} .${id}{inset-inline-start:${pct(at.x)};inset-block-start:${pct(at.y)};inline-size:${pct(at.w)};block-size:${pct(at.h)}}`);
    }
    if (e.arrowBox) {
      const a = e.arrowBox, dir = e.arrow.dir, ar = `${id}a`, vertical = dir === "down" || dir === "up";
      html.push(`    <div class="f-ar f-ar-${dir} ${ar}"></div>`);
      css.push(`${w} .${ar}{inset-inline-start:${pct(a.x / frame.w)};inset-block-start:${pct(a.y / frame.h)};${vertical ? `block-size:${pct(a.h / frame.h)}` : `inline-size:${pct(a.w / frame.w)}`}}`);
    }
    html.push(`    <div class="f-mk f-pin ${id}p" data-role="small">${num(c.n)}</div>`);
    css.push(`${w} .${id}p{inset-inline-start:${pct(e.pin.x / frame.w)};inset-block-start:${pct(e.pin.y / frame.h)}}`);
    if (e.inset) {
      html.push(`    <div class="f-zm ${id}z"><div class="f-zpic" data-picture="${c.zoom.asset}" data-fit="contain"></div></div>`);
      css.push(`${w} .${id}z{inset-inline-start:${pct(e.inset.x / frame.w)};inset-block-start:${pct(e.inset.y / frame.h)};inline-size:${pct(e.inset.w / frame.w)};block-size:${pct(e.inset.h / frame.h)}}`);
    }
  }
  html.push("   </div>", "  </div>", " </div>");
  return { html, css };
}

/** Rules shared by every frame; written once per slide. */
export const SHOT_CSS = [
  ".f-fit{flex:1 1 0;min-block-size:0;max-inline-size:100%;display:flex;align-items:center;justify-content:center}",
  ".f-shot{flex:none;inline-size:100%;box-sizing:border-box;background:var(--cs-ink);border-radius:14px;box-shadow:0 0 0 4px var(--cs-ink)}",
  ".f-band{flex:none;inline-size:100%;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:16px}",
  ".f-leg{display:flex;align-items:center;gap:12px}",
  ".f-area{position:relative;inline-size:100%;block-size:100%;background:var(--cs-surface);border-radius:14px;overflow:hidden}",
  ".f-pic,.f-zpic{border:0;border-radius:0;box-shadow:none}",
  ".f-pic{position:absolute;inset-inline-start:0;inset-block-start:0;inline-size:100%;block-size:100%}",
  ".f-bx,.f-ar,.f-zm,.f-pin{position:absolute}",
  ".f-bx{box-sizing:border-box;border:6px solid var(--cs-accent);border-radius:12px;box-shadow:0 0 0 3px var(--cs-on-accent)}",
  ".f-mk{flex:none;display:grid;place-items:center;inline-size:64px;block-size:64px;box-sizing:border-box;border:4px solid var(--cs-ink);border-radius:50%;background:var(--cs-accent);color:var(--cs-on-accent);font-family:var(--cs-font-latin);font-size:38px;font-weight:800;line-height:1}",
  ".f-pin{z-index:3;box-shadow:0 0 0 3px var(--cs-bg)}",
  ".f-chip,.f-tab{margin:0;box-sizing:border-box;block-size:64px;display:flex;align-items:center;padding-inline:26px;border-radius:32px;font-size:var(--cs-fs-small);font-weight:700;line-height:1;white-space:nowrap}",
  ".f-chip{background:var(--cs-accent);color:var(--cs-on-accent)}",
  ".f-tab{flex:none;background:var(--cs-ink);color:var(--cs-bg)}",
  ".f-ar{background:var(--cs-accent);box-shadow:0 0 0 3px var(--cs-on-accent);z-index:2}",
  ".f-ar-down,.f-ar-up{inline-size:12px}",
  ".f-ar-inline-end,.f-ar-inline-start{block-size:12px}",
  ".f-ar::after{content:\"\";position:absolute;inline-size:30px;block-size:30px;box-sizing:border-box;transform:rotate(45deg)}",
  ".f-ar-down::after{inset-block-end:-4px;inset-inline-start:50%;margin-inline-start:-15px;border-block-end:12px solid var(--cs-accent);border-inline-end:12px solid var(--cs-accent)}",
  ".f-ar-up::after{inset-block-start:-4px;inset-inline-start:50%;margin-inline-start:-15px;border-block-start:12px solid var(--cs-accent);border-inline-start:12px solid var(--cs-accent)}",
  ".f-ar-inline-end::after{inset-inline-end:-4px;inset-block-start:50%;margin-block-start:-15px;border-block-start:12px solid var(--cs-accent);border-inline-end:12px solid var(--cs-accent)}",
  ".f-ar-inline-start::after{inset-inline-start:-4px;inset-block-start:50%;margin-block-start:-15px;border-block-end:12px solid var(--cs-accent);border-inline-start:12px solid var(--cs-accent)}",
  ".f-zm{box-sizing:border-box;border:6px solid var(--cs-accent);border-radius:12px;box-shadow:0 0 0 3px var(--cs-on-accent);background:var(--cs-surface);z-index:2;overflow:hidden}",
  ".f-zpic{position:absolute;inset-inline-start:0;inset-block-start:0;inline-size:100%;block-size:100%}",
  ".f-loc{flex:none;position:relative;box-sizing:border-box;border:6px solid var(--cs-ink);border-radius:12px;background:var(--cs-surface);overflow:hidden}",
  ".f-lbx{position:absolute;box-sizing:border-box;border:4px solid var(--cs-accent);box-shadow:0 0 0 2px var(--cs-on-accent)}"
].join("");

/* ------------------------------------------------------------------ whole slides */

export const SKELETON_CSS = [
  ".f-root{gap:24px}",
  ".f-head{display:flex;align-items:center;gap:28px}",
  ".f-ord{flex:none;margin:0;display:grid;place-items:center;inline-size:96px;block-size:96px;box-sizing:border-box;border:4px solid var(--cs-ink);border-radius:50%;background:var(--cs-accent);color:var(--cs-on-accent);font-family:var(--cs-font-latin);font-size:52px;font-weight:800;line-height:1}",
  ".f-stage{flex:1;min-block-size:0;display:flex;flex-direction:column;align-items:center;gap:16px}",
  ".f-stack{flex:1;min-block-size:0;display:flex;flex-direction:column;gap:32px}",
  ".f-stack.f-side{flex-direction:row;gap:24px}",
  ".f-slot{flex:1 1 0;min-block-size:0;min-inline-size:0;display:flex;flex-direction:column;align-items:center;gap:16px}"
].join("");

export const ratioOf = asset => asset.width / asset.height;

function textBlocks(slide) {
  const f = slideFields(slide), head = [], tail = [];
  if (f.includes("ord")) head.push('<p class="f-ord" data-field="ord"></p>');
  for (const x of f) {
    if (x === "ord") continue;
    if (["kicker", "headline", "title"].includes(x)) head.push(field(x, x === "kicker" ? "f-kick" : "f-title"));
    else tail.push(field(x, x === "bridge" ? "f-bridge" : "f-body"));
  }
  const title = head.filter(h => !h.includes("f-ord")), ord = head.filter(h => h.includes("f-ord"));
  return { top: ord.length ? ['<div class="f-head">', ...ord, ...title, "</div>"] : title, tail };
}

const NL = String.fromCharCode(10);

export function skeletonHtml(recipe, slide) {
  const { top, tail } = textBlocks(slide);
  return ['<div class="f-root">', ...top.map(l => " " + l), recipe === "pair" ? ' <div class="f-stack"></div>' : ' <div class="f-stage"></div>', ...tail.map(l => " " + l), "</div>"].join(NL);
}

/* ------------------------------------------------------------------ how large each look lets the frame be */

/** The legend entries of an asset as [{id, label}], with the chip widths they will have (measured, or estimated before the first render). */
function legendWidths(asset, labels, chips, tag, extra = []) {
  const ws = (asset.shot.callouts || []).filter(c => toPicture(asset.shot, c.at).inside).map(c => ({ id: c.id, label: labels[tag + c.id] ?? labels[c.id] ?? c.label ?? "" })).filter(x => x.label)
    .map(x => chips[tag + x.id] ?? chips[x.id] ?? estimateChip(x.label));
  return [...extra, ...ws.map(w => w)];
}

/** Lines the legend band takes in a width: each entry is a marker, a gap and a chip (a tab or a locator is a single item of its own width). */
function bandLines(asset, labels, chips, tag, width, { tabW = 0, locW = 0 } = {}) {
  const items = [];
  if (tabW) items.push(tabW);
  for (const w of legendWidths(asset, labels, chips, tag)) items.push(PIN + 12 + w);
  if (locW) items.push(locW);
  let lines = items.length ? 1 : 0, used = 0;
  for (const w of items) { if (used && used + GAP + w > width) { lines++; used = w; } else used += (used ? GAP : 0) + w; }
  return lines;
}

/** The height of a legend band of `lines` lines (a locator makes its line taller). */
export const bandPx = (lines, loc = 0) => lines ? lines * PIN + (lines - 1) * GAP + (loc ? Math.max(0, loc - PIN) : 0) : 0;

/** The frame one picture gets in one room: the band takes its lines first, the picture fills the rest as far as its ratio allows. */
export function frameIn(asset, room, { labels = {}, chips = {}, tag = "", tab = false, tabW = 0, locator = null } = {}) {
  const r = ratioOf(asset), locW = locator ? locator.w : 0;
  const lines = bandLines(asset, labels, chips, tag, room.w, { tabW: tab ? tabW || 120 : 0, locW });
  const band = bandPx(lines, locator ? locator.h : 0), avail = Math.max(1, room.h - (band ? band + STAGE_GAP : 0));
  const w = Math.max(1, Math.floor(Math.min(room.w, avail * r)));
  return { w, h: Math.round(w / r), band, lines, availH: avail, ratio: r };
}

/** The room a picture of a given ratio would fill exactly (what a crop should be shaped like), for the tightest look. */
export const fillRatio = (room, band) => round(room.w / Math.max(1, room.h - (band ? band + STAGE_GAP : 0)), 3);

/** The crop shape to propose for a picture. `byLook` is the room it gets in each look, as {w, h}: the width and the height left after its legend.
 * The best ratio fills the look the post is in now (the picture is as large as that look's room allows); a restyle then gives a smaller,
 * still whole picture in a tighter look. It is stretched toward the tightest look's shape only as far as needed to keep the picture's text at
 * the readable size in every look, so a restyle raises no finding. Returns {ratio, readable} (readable false: no shape keeps it readable). */
export function bestRatio(asset, byLook, current) {
  const looks = Object.keys(byLook), fill = l => byLook[l].w / Math.max(1, byLook[l].h);
  const tight = looks.reduce((m, l) => byLook[l].h < byLook[m].h ? l : m, looks[0]), start = fill(byLook[current] ? current : tight), stop = Math.max(start, fill(tight));
  const worst = r => {
    const rect = withRatio(view(asset.shot), r, asset.shot.original), shot = { ...asset.shot, steps: setStep(asset.shot.steps, { op: "crop", rect }) };
    return Math.min(...looks.map(l => textOnSlide(shot, Math.min(byLook[l].w, byLook[l].h * r)).slidePx));
  };
  for (let r = start; r <= stop * 1.0001; r *= 1.03) if (worst(r) >= MIN_TEXT_SLIDE_PX) return { ratio: round(r, 3), readable: true };
  return { ratio: round(stop, 3), readable: worst(stop) >= MIN_TEXT_SLIDE_PX };
}

/** How the slide's pictures sit in every look measured: for each look, each picture's frame; the choice of a pair (side by side or
 * stacked, decided against the tightest look); and the smallest frame of each picture, which the callouts are laid out at (pins keep their
 * clearance when a frame grows, so a layout made for the smallest one holds in all of them). */
export function planFrames({ recipe, assets, rooms, labels = {}, chips = {}, tabs = [], locators = {} }) {
  const looks = Object.keys(rooms), tags = recipe === "pair" ? ["a", "b"] : [""];
  const frames = (side, look) => {
    const room = rooms[look];
    if (recipe !== "pair") return [frameIn(assets[0], room, { labels, chips, tag: "", locator: locators[assets[0].id] })];
    const slot = side ? { w: Math.floor((room.w - PAIR_GAP.side) / 2), h: room.h } : { w: room.w, h: Math.floor((room.h - PAIR_GAP.stack) / 2) };
    return assets.map((a, i) => frameIn(a, slot, { labels, chips, tag: tags[i], tab: true, tabW: chips["tab-" + tags[i]] || estimateChip(tabs[i] || "") - 26 }));
  };
  let side = false;
  if (recipe === "pair") {
    const tight = looks.reduce((m, l) => rooms[l].h < rooms[m].h ? l : m, looks[0]);
    const score = sd => { const fs = frames(sd, tight); const unreadable = fs.some((f, i) => textOnSlide(assets[i].shot, f.w).slidePx < MIN_TEXT_SLIDE_PX); return { area: fs.reduce((s, f) => s + f.w * f.h, 0), unreadable }; };
    const a = score(false), b = score(true);
    side = a.unreadable !== b.unreadable ? !b.unreadable : b.area > a.area * 1.05;
  }
  const perLook = Object.fromEntries(looks.map(l => [l, frames(side, l)]));
  const ref = assets.map((a, i) => looks.reduce((m, l) => perLook[l][i].w < m.w ? perLook[l][i] : m, perLook[looks[0]][i]));
  return { side, tags, perLook, ref, tight: looks.reduce((m, l) => rooms[l].h < rooms[m].h ? l : m, looks[0]) };
}

/** The free layout of a slide, from its fields and the shots it shows. `rooms` is the measured room of the picture in each installed look
 * (`{look: {w, h}}`, slide px; or one `stage`). `chips` and `labels` are keyed like the layout's own edit names: "c1", or "ac1" and "bc1" on a pair. */
export function buildSlide({ recipe, slide, assets, byId, rooms, stage, rtl = true, chips = {}, labels = {}, tabs = ["Before", "After"], grids = {}, digits = "western", refs = null }) {
  rooms = rooms || { only: stage };
  const { top, tail } = textBlocks(slide);
  const html = ['<div class="f-root">', ...top.map(l => " " + l)], css = [SKELETON_CSS, SHOT_CSS], frames = [];
  // the locator of a close-up: the whole picture it was cut from, a small thumbnail in the legend band
  const locators = {};
  if (recipe === "zoom") {
    const a = assets[0], parent = byId[a.shot.zoomOf], pr = ratioOf(parent), lh = LOC_H;
    locators[a.id] = { asset: parent.id, h: lh, w: Math.min(280, Math.round(lh * pr)), at: toPicture(parent.shot, toNormal(view(a.shot), a.shot.original)) };
    if (locators[a.id].w < Math.round(lh * pr)) locators[a.id].h = Math.round(locators[a.id].w / pr);
  }
  const plan = planFrames({ recipe, assets, rooms, labels, chips, tabs: tabs, locators });
  const laid = (a, i, tag) => {
    const frame = refs?.[a.id] ? { w: refs[a.id].w, h: Math.round(refs[a.id].w / ratioOf(a)) } : { w: plan.ref[i].w, h: plan.ref[i].h };
    const layout = layoutCallouts(a.shot, frame, { rtl, zoomRatios: zoomRatios(a, byId), grid: grids[a.id] });
    const band = bandParts(a, { layout, tag, rtl, labels, tab: recipe === "pair" ? tabs[i] : null, locator: locators[a.id] || null, digits });
    const fr = frameParts(a, { frame, layout, tag, ratio: ratioOf(a), digits });
    css.push(...band.css, ...fr.css);
    const f = { id: a.id, w: plan.ref[i].w, h: plan.ref[i].h, band: plan.ref[i].band, layout, ref: frame, fit: Object.fromEntries(Object.entries(plan.perLook).map(([l, fs]) => [l, fs[i].w])), ...(plan.side ? { side: true } : {}), ...(locators[a.id] ? { locator: { w: locators[a.id].w, h: locators[a.id].h } } : {}) };
    frames.push(f);
    return [...band.html, ...fr.html];
  };
  if (recipe === "step" || recipe === "zoom") {
    html.push(' <div class="f-stage">', ...laid(assets[0], 0, "").map(l => " " + l), " </div>");
  } else if (recipe === "pair") {
    html.push(` <div class="f-stack${plan.side ? " f-side" : ""}">`);
    assets.forEach((a, i) => html.push(' <div class="f-slot">', ...laid(a, i, plan.tags[i]).map(l => " " + l), " </div>"));
    html.push(" </div>");
  } else throw new Error("recipe is step, zoom or pair");
  html.push(...tail.map(l => " " + l), "</div>");
  return { html: html.join(NL), css: css.join(NL), frames, plan };
}

function zoomRatios(asset, byId) {
  const out = {};
  for (const c of asset.shot.callouts) if (c.kind === "zoom" && byId[c.zoom?.asset]) out[c.id] = ratioOf(byId[c.zoom.asset]);
  return out;
}

/** The label of each callout read back from a free layout, so a person's edit in the Studio survives a rebuild of it. */
export function labelsFromHtml(html) {
  const out = {};
  for (const m of String(html || "").matchAll(/<p\b[^>]*\sdata-edit="((?:label-)?[a-z]?c[0-9]{1,2}|tab-[ab])"[^>]*>([^<]*)<\/p>/g)) out[m[1].replace(/^label-/, "")] = m[2].replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");
  return out;
}

/** Picture ids in drawing order. Only f-pic is a main frame; f-zpic is an inset or a locator. */
export function picturesOf(html, framesOnly = false) {
  const ids = [];
  for (const [tag] of String(html || "").matchAll(/<[^>]*>/g)) {
    if (framesOnly && !/\sclass\s*=\s*["']f-pic["']/i.test(tag)) continue;
    const picture = /\sdata-picture\s*=\s*(?:"([^"]+)"|'([^']+)'|([\w-]+))/i.exec(tag);
    if (picture) ids.push(picture[1] || picture[2] || picture[3]);
  }
  return ids;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url) && process.argv.includes("--help")) process.stdout.write("usage: import the pure helpers from shots-lib.mjs; run node shots.mjs --help for the screenshot commands\n");
