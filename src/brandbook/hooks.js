// The Script screen can choose an alternate again after a save. Carry its scored record
// and measured fields through the same commit that changes the visible cover.
// swapHookSpec is the one place that knows how a cover is swapped: the commit below and the Studio's cover previews both call it.
const COVER_FIELDS = ["headline", "sub", "kicker"];
function swapHookSpec(spec, altId, opts) {
  const cur = spec.hook, alt = cur?.alternates?.find(a => a.id === altId);
  if (!alt) return spec;
  const rest = cur.alternates.filter(a => a !== alt);
  const slides = spec.slides.slice(), first = slides[0] && { ...slides[0] };
  if (alt.source && alt.fitted) {
    const { alternates, ...old } = cur;
    if (first) { for (const field of COVER_FIELDS) delete first[field]; slides[0] = Object.assign(first, alt.fitted); }
    return { ...spec, slides, hook: { ...alt, alternates: [old, ...rest] } };
  }
  // an older alternate has no fitted record: place its cover text with the shared cover rule
  const old = { id: cur.id, family: cur.family, cover: cur.cover };
  for (const k of ["text", "score", "slide2", "source", "candidateId", "templateId", "pack", "freeReason", "fitted"]) if (cur[k] !== undefined) old[k] = cur[k];
  if (first && (first.type === "cover" || first.type === "poster") && alt.cover) {
    const place = CS.ui._pure.placeCover(alt.cover, opts?.heroMax, opts?.words);
    first.headline = place.headline;
    if (place.sub) first.sub = place.sub;
    slides[0] = first;
  }
  return { ...spec, slides, hook: { ...alt, alternates: [old, ...rest].slice(0, 2) } };
}
const mountHookStudio = CS.ui.mountStudio;
CS.ui.mountStudio = function (...args) {
  const controller = mountHookStudio.apply(this, args);
  const ctx = controller._ctx, commit = ctx.commit;
  ctx.commit = function (edit, options) {
    if (options?.path !== "/hook") return commit.call(this, edit, options);
    return commit.call(this, previous => {
      const next = edit(previous);
      const id = next.hook?.id;
      if (!id || id === previous.hook?.id || !previous.hook?.alternates?.some(a => a.id === id)) return next;
      return swapHookSpec(previous, id, { heroMax: ctx.plugin?.cover?.heroMaxWords, words: ctx.words });
    }, options);
  };
  return controller;
};
