/*
 * CS.motion · public API (CONTRACT 4.6).
 *
 *   recipes / list() / register()   what can be chosen
 *   recommend(spec)                 topic -> recipe (+ metaphor and a bilingual reason)
 *   inspect(slideEl)                {number, presenter, words}: what the cover offers a recipe
 *   build(slideEl, opts)            slide -> Timeline (data)
 *   mount(slideEl, timeline)        live player
 *   tween                           ease / lerp / counter (the engine's own helpers)
 *   metaphors                       the drawn symbols of the story recipe
 */

function registerRecipe(recipe) {
  if (!recipe || typeof recipe.id !== "string" || typeof recipe.build !== "function") throw motionError("E_USAGE", "A recipe needs an id and a build(ctx) function.");
  defineRecipe({ id: recipe.id, label: recipe.label || { ar: recipe.id, en: recipe.id }, feel: recipe.feel === "story" ? "story" : "calm", ships: recipe.ships || "1.0", topics: recipe.topics, requires: recipe.requires }, function (ctx, P) {
    var out = recipe.build(ctx) || {};
    (out.tracks || []).forEach(function (t) { P.tracks.push(t); });
    (out.counters || []).forEach(function (c) { P.counters.push(c); });
    (out.overlays || []).forEach(function (o) { P.overlays.push(o); });
  });
  CS.motion.recipes[recipe.id] = metaOf(RECIPE_REGISTRY[recipe.id]);
}

function metaOf(r) { return { id: r.id, label: r.label, feel: r.feel, ships: r.ships, topics: r.topics.slice(), requires: r.requires.slice() }; }

/* A preset whose cover can show a person (capabilities.presenterCover, or a saved identity) names the recipes that cross a photographed face (motion.presenterExcluded); every other allowed recipe stays available. */
function presetIdOf(spec, brand) { return ((spec && spec.style && spec.style.presetId) || (brand && brand.visual && brand.visual.presetId) || "").split("@")[0]; }
function presenterRules(id) {
  var p = CS.core.registry.getPreset(id), m = p.motion && p.motion.presenterExcluded ? p.motion : null;
  return m ? { excluded: m.presenterExcluded || [], allowed: m.allowed } : { excluded: [], allowed: [] };
}
function presenterRecipes(preset) {
  var rules = presenterRules(preset), ids = rules.allowed.filter(function (r) { return rules.excluded.indexOf(r) < 0; });
  var first = ["highlight-sweep", "calm"].filter(function (r) { return ids.indexOf(r) >= 0; });
  return first.concat(ids.filter(function (r) { return first.indexOf(r) < 0; }).sort(), "none");
}
function presenterExcluded(recipe, preset) { return presenterRules(preset).excluded.indexOf(ALIASES[recipe] || recipe) >= 0; }
function presenterDefault(preset) {
  var recipe = CS.core.registry.getPreset(preset).motion.default;
  return presenterExcluded(recipe, preset) ? presenterRecipes(preset)[0] : recipe;
}
function checkPresenterMotion(recipe, preset) {
  if (!recipe || !presenterExcluded(recipe, preset)) return;
  var ids = presenterRecipes(preset);
  throw new CS.CSError("E_USAGE", 'Motion "' + recipe + '" covers the face of the presenter. Choose ' + ids.slice(0, -1).join(", ") + " or " + ids[ids.length - 1] + ".");
}

function listRecipes(opts) {
  var out = [], id, current = CS.ui?.current;
  var spec = opts?.spec || current?.getSpec?.(), brand = opts?.brand || (spec === current?.getSpec?.() ? current?._ctx?.brand : null);
  var allowed = CS.core?.compose?.presenterCover?.(spec, brand) ? presenterRecipes(presetIdOf(spec, brand)) : null;
  for (id in RECIPE_REGISTRY) {
    if (allowed && !opts?.all && !allowed.includes(id)) continue;
    if (!opts?.shippedOnly || isShipped(RECIPE_REGISTRY[id])) out.push(metaOf(RECIPE_REGISTRY[id]));
  }
  return out;
}

/** What a cover offers a recipe: a number to count and a person to introduce. Read from a copy; the slide is left alone. */
function inspectCover(slideEl) {
  var copy = slideEl.cloneNode(true), ctx = makeContext(copy, { recipe: "calm" }, DEFAULT_TIMES);
  return { number: !!ctx.number, presenter: !!copy.querySelector('[data-slot="presenter"]'), words: ctx.words(ctx.heroSlot).length };
}

var publicRecipes = {};
Object.keys(RECIPE_REGISTRY).forEach(function (id) { publicRecipes[id] = metaOf(RECIPE_REGISTRY[id]); });

CS.motion = CS.motion || {};
CS.motion.FPS = FPS;
CS.motion.TIMES = DEFAULT_TIMES;
CS.motion.alias = ALIASES;
CS.motion.recipes = publicRecipes;
CS.motion.register = registerRecipe;
CS.motion.list = listRecipes;
CS.motion.inspect = inspectCover;
CS.motion.presenter = { recipes: presenterRecipes, excluded: presenterExcluded, defaultRecipe: presenterDefault, check: checkPresenterMotion, presetIdOf: presetIdOf };
CS.motion.recommend = recommendMotion;
CS.motion.detectTopics = detectTopics;
CS.motion.build = buildTimeline;
CS.motion.validate = validateTimeline;
CS.motion.mount = mountPlayer;
CS.motion.metaphors = metaphorRegistry();
CS.motion.tween = {
  ease: function (name, t) { return hfEngine().ease(name, t); },
  lerp: function (a, b, t) { return a + (b - a) * t; },
  counter: function (from, to, t, decimals) { return hfEngine().counter(from, to, t, decimals); }
};
