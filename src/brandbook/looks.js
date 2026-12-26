/* brandbook/looks.js · the Style tab's looks: the shipped looks, the creator's personal look, the occasion switch.
 *
 * lookEntries() is the pure model (order, one-liner, what a look needs, which one is current); LooksSection() draws it as cards.
 * The phone's quick row reads the same entries, so both places always agree. No family or preset code reaches the creator. */

var LOOK_ORDER = ["creator", "notebook", "poster", "swiss", "interface", "heritage", "presence"];

function presetBase(id) { return String(id || "").split("@")[0]; }

/**
 * The personal look saved in the brand: { id: "personal", kind: "personal", name, presetId, overrides } or null.
 * Shape (the personal-style task): brand.ext.savedLook = { name, presetId, overrides }, a shipped look plus the style overrides it allows.
 * The older savedLook (palette, fonts and a note only) is a reference kept from an earlier skill, never a look.
 */
function personalLookOf(brand, hasPreset) {
  var look = brand && brand.ext && brand.ext.savedLook;
  if (!look || typeof look !== "object") return null;
  var base = presetBase(look.presetId || look.preset || look.base);
  var name = typeof look.name === "string" ? look.name.trim() : look.name ? msgOf(look.name).trim() : "";
  var all = look.overrides;
  if (!base || !name || !all || typeof all !== "object" || Array.isArray(all)) return null;
  if (hasPreset && !hasPreset(base)) return null;
  var overrides = {};
  Object.keys(all).forEach(function (k) { if (typeof all[k] === "string" && all[k]) overrides[k] = all[k]; });
  return { id: "personal", kind: "personal", name: name, presetId: base, overrides: overrides };
}

/** A look whose cover is a person's portrait asks for one. True when the brand or the post already holds a portrait. */
function presenterReady(spec, brand) {
  var cover = spec && spec.cover && spec.cover.presenter;
  if (cover && cover.assetId) return true;
  var lib = brand && brand.visual && brand.visual.presenter;
  return !!(lib && (lib.avatarAssetId || (lib.poses && Object.keys(lib.poses).length)));
}

function usesPresenter(preset) {
  var cover = preset && preset.variants && preset.variants.cover;
  return !!(cover && cover.indexOf("presenter") >= 0);
}

/** The one-line "best for" of a look: the string written for it, else the first sentence of its own description. */
function lookBest(preset) {
  var key = preset.id === "identity" ? "style.identity.description" : "look.best." + preset.id;
  if (hasStr(key)) return t(key);
  var text = msgOf(preset.description).trim();
  var cut = text.search(/[.。]/);
  return cut > 0 ? text.slice(0, cut + 1) : text;
}

function sameOverrides(have, want) {
  return Object.keys(want).every(function (k) { return have && have[k] === want[k]; });
}

/** A post in the creator's saved identity: its pages, sizes and fonts belong to that look alone, so the page offers no other one. */
function isIdentity(spec) { return presetBase(spec.style && spec.style.presetId) === "identity"; }

/** Every look for the Style tab, in display order: the personal look first, then the shipped looks. */
function lookEntries(input) {
  var spec = input.spec, brand = input.brand || null;
  var base = presetBase(spec.style && spec.style.presetId);
  var have = {};
  if (isIdentity(spec)) { brand = null; input = Object.assign({}, input, { presets: input.presets.filter(function (p) { return p.id === base; }) }); }
  input.presets.forEach(function (p) { have[p.id] = true; });
  var personal = personalLookOf(brand, function (id) { return !!have[id]; });
  var ready = presenterReady(spec, brand);
  var shown = input.presets.map(function (p, i) { return { p: p, i: i }; }).sort(function (a, b) {
    var x = LOOK_ORDER.indexOf(a.p.id), y = LOOK_ORDER.indexOf(b.p.id);
    return (x < 0 ? 99 : x) - (y < 0 ? 99 : y) || a.i - b.i;
  });
  var personalOn = !!personal && personal.presetId === base && sameOverrides(spec.style && spec.style.overrides, personal.overrides);
  var out = [];
  if (personal) {
    var host = input.presets.filter(function (p) { return p.id === personal.presetId; })[0];
    out.push(Object.assign({}, personal, { best: t("look.personal.sub"), needs: null, needsText: "", current: personalOn, version: host.version }));
  }
  shown.forEach(function (x) {
    var p = x.p, needs = usesPresenter(p) && !ready ? "photo" : null;
    out.push({ id: p.id, kind: "preset", name: msgOf(p.name), best: lookBest(p), presetId: p.id, version: p.version, needs: needs, needsText: needs ? t("look.needs." + needs) : "", current: !personalOn && p.id === base });
  });
  return out;
}

/** The post's own cover as it looks in `entry`: the shipped look plain, the personal look with its values; occasion and label carry over. */
function lookPreviewSpec(spec, entry, brand) {
  var style = { presetId: entry.presetId + "@" + (entry.version || "1.0") };
  if (spec.style.occasionId) style.occasionId = spec.style.occasionId;
  if (spec.style.metaLabel) style.metaLabel = spec.style.metaLabel;
  if (entry.kind === "personal" && Object.keys(entry.overrides).length) style.overrides = entry.overrides;
  if (entry.presetId === "identity") style.identity = spec.style.identity;
  return specWithLook(spec, style, brand);
}

function specWithLook(spec, style, brand) {
  var next = Object.assign({}, spec, { style: style }), motion = next.cover?.motion;
  var preset = presetBase(style.presetId), rules = CS.motion?.presenter;
  if (motion?.recipe && rules?.excluded(motion.recipe, preset) &&
      guard("look.presenter", function () { return CS.core.compose.presenterCover(next, brand); }, false)) {     // a page may carry the fonts of its own look only
    var recipe = rules.defaultRecipe(preset);
    next.cover = Object.assign({}, next.cover, { motion: Object.assign({}, motion, { recipe: recipe, feel: CS.motion.recipes[recipe].feel }) });
  }
  return next;
}

/** The style after choosing `entry`. The personal look's own values leave with it; the creator's other overrides stay. */
function styleForLook(style, entry, personal, version) {
  var next = Object.assign({}, style, { presetId: entry.presetId + "@" + version });
  var ov = Object.assign({}, style.overrides || {});
  if (personal) Object.keys(personal.overrides).forEach(function (k) { if (ov[k] === personal.overrides[k]) delete ov[k]; });
  if (entry.kind === "personal") Object.assign(ov, entry.overrides);
  if (Object.keys(ov).length) next.overrides = ov; else delete next.overrides;
  return next;
}

function applyLook(ctx, entry) {
  if (entry.current) return false;
  var personal = lookEntries({ presets: ctx.presets(), spec: ctx.spec, brand: ctx.brand }).filter(function (e) { return e.kind === "personal"; })[0] || null;
  var changed = ctx.commit(function (spec) {
    return specWithLook(spec, styleForLook(spec.style, entry, personal, entry.version || "1.0"), ctx.brand);
  }, { path: "/style" });
  if (changed) toast(t("style.preset.applied", { name: entry.name }), "ok", { action: { label: t("common.undo"), fn: function () { ctx.undo(); } } });
  return changed;
}

/** The creator's own cover in one look, as a frame that fills itself once it is on screen. */
function lookFrame(ctx, entry, cls) {
  var variant = lookPreviewSpec(ctx.spec, entry, ctx.brand);
  return thumbFrame(ctx, thumbKey("look:" + entry.id, variant, entry.overrides || null), variant, cls);
}

function lookCard(ctx, entry) {
  var f = lookFrame(ctx, entry, "ui-preset-frame");
  var ids = U.uid("look");
  var kids = [f.frame, h("span", { class: "ui-look-body" },
    h("span", { class: "ui-preset-name" }, h("span", {}, entry.name), entry.current ? icon("check") : null),
    h("span", { class: "ui-look-best", id: ids + "-b" }, entry.best),
    entry.needs ? h("span", { class: "ui-look-needs", id: ids + "-n" }, icon("info"), h("span", {}, entry.needsText)) : null)];
  return h("button", {
    type: "button", class: "ui-preset ui-look" + (entry.kind === "personal" ? " ui-look--personal" : ""), dataset: { preset: entry.id, look: entry.kind },
    "aria-pressed": String(entry.current), "aria-describedby": ids + "-b" + (entry.needs ? " " + ids + "-n" : ""),
    onclick: function () { applyLook(ctx, entry); }
  }, kids);
}

/** One switch for each occasion pack the page carries (the occasion pack of the season). Only one can be on at a time. */
function occasionSwitches(ctx) {
  var packs = guard("occasions", function () { return CS.core.registry.listOccasions(); }, []);
  if (!packs.length) return null;
  var current = ctx.spec.style.occasionId || "";
  var base = presetBase(ctx.spec.style.presetId);
  var box = h("div", { class: "ui-toggles ui-occasions", role: "group", "aria-label": t("style.occasion") });
  packs.forEach(function (pack) {
    var allowed = !(pack.presetsAllowed && pack.presetsAllowed.length) || pack.presetsAllowed.indexOf(base) >= 0;
    var sw = switchBox(msgOf(pack.names), current === pack.id, function (on) { ctx.applyOccasion(on ? pack.id : ""); }, t("style.occasion.hint"));
    sw.dataset.csOccasion = pack.id;
    if (!allowed) sw.querySelector("input").disabled = true;
    box.appendChild(sw);
  });
  return box;
}

/** The Style tab's first section: the looks, then the occasion switch. */
function LooksSection(ctx) {
  var entries = lookEntries({ presets: ctx.presets(), spec: ctx.spec, brand: ctx.brand });
  var grid = h("div", { class: "ui-presets ui-looks" + (entries.length === 3 ? " ui-looks--3" : "") });
  entries.forEach(function (e) { grid.appendChild(lookCard(ctx, e)); });
  var body = [grid];
  var own = isIdentity(ctx.spec), occ = own ? null : occasionSwitches(ctx);
  if (own) body.push(h("p", { class: "ui-note" }, icon("info"), h("span", { html: bidi(t("look.identity.note")) })));
  if (occ) body.push(occ);
  return U.sec(t("style.presets"), null, body, "ui-preset-gallery");
}
