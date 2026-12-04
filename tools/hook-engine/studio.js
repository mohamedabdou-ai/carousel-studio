// The Script screen can choose an alternate again after a save. Carry its scored record
// and measured fields through the same commit that changes the visible cover.
const mountHookStudio = CS.ui.mountStudio;
CS.ui.mountStudio = function (...args) {
  const controller = mountHookStudio.apply(this, args);
  const ctx = controller._ctx, commit = ctx.commit;
  ctx.commit = function (edit, options) {
    if (options?.path !== "/hook") return commit.call(this, edit, options);
    return commit.call(this, previous => {
      const next = edit(previous);
      const current = previous.hook;
      const picked = current?.alternates?.find(a => a.id === next.hook?.id);
      if (!picked?.source || !picked.fitted) return next;
      const { alternates, ...old } = current;
      const slide = { ...next.slides[0] };
      for (const field of ["headline", "sub", "kicker"]) delete slide[field];
      Object.assign(slide, picked.fitted);
      return { ...next, slides: [slide, ...next.slides.slice(1)],
        hook: { ...picked, alternates: [old, ...alternates.filter(a => a !== picked)] } };
    }, options);
  };
  return controller;
};
