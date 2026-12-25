/* week/live.js · the slides the page draws itself, with the engine the Studio draws them with: every slide of a post that has no pictures (the Claude app and
 * Cowork have no browser to make them in), and any slide a change was made on here. */

/** `live` is the page's cs-week-live block: {brands, pictures: {name: data URI}, posts: {slot: {brand, spec, old}}}, `old` being the post as the
 *  creator saw it before. */
function liveSlides(live) {
  var kept = {}, last = Promise.resolve(), count = 0;
  CS.core.registry.loadPage(document);
  Object.keys(live.posts).forEach(function (slot) {
    [live.posts[slot].spec, live.posts[slot].old].forEach(function (spec) {
      (spec && spec.assets || []).forEach(function (a) { a.ref = live.pictures[a.ref] || a.ref; });
    });
  });

  function resolver(spec, brand) {
    return function (id) {
      var logo = brand && brand.visual && brand.visual.logo, row = (spec.assets || []).filter(function (a) { return a.id === id; })[0];
      var url = id === "logo" ? logo && logo.dataUri : row && row.ref;
      return /^data:/.test(url || "") ? { url: url, mime: row && row.mime || /^data:([^;,]*)/.exec(url)[1], w: row && row.width, h: row && row.height } : null;
    };
  }
  /** A slide designed by hand brings css under its own number, and every post here has a slide 5, a changed one even two: each gets a name of its own. */
  function apart(el) {
    var scope = function (id) { return '[data-cs-slide="' + id + '"]'; }, id = el.getAttribute("data-cs-slide"), name = "wk" + ++count;
    el.setAttribute("data-cs-slide", name);
    el.querySelectorAll("style").forEach(function (s) { s.textContent = s.textContent.split(scope(id)).join(scope(name)); });
    return el;
  }
  /** One slide as its export will draw it, after the ones asked for before it: {el, seen}, where `look` reads it while it is laid out. */
  function draw(slot, spec, id, look) {
    var brand = live.brands[live.posts[slot].brand], now = last.then(function () {
      return CS.core.render.slide(spec, brand, spec.slides.findIndex(function (s) { return s.id === id; }), { mode: "export", assets: resolver(spec, brand) });
    }).then(function (r) {
      try { var seen = look ? look(r) : null; } finally { r.el.remove(); }
      return { el: apart(r.el), seen: seen };
    });
    last = now.catch(function (e) { reportError("slide " + slot + " " + id, e); });
    return now;
  }

  return {
    draw: draw,
    /** A slide as a picture on the page, drawn once under its `name`. `drawn` of the element settles when it is there. */
    frame: function (slot, spec, id, alt, name) {
      var size = spec.canvas || {}, box = makeFrame(size.w || 1080, size.h || 1440, "wk-pic is-loading"), frame = box.frame;
      if (alt) { frame.setAttribute("role", "img"); frame.setAttribute("aria-label", alt); } else frame.setAttribute("aria-hidden", "true");
      if (!kept[name]) kept[name] = draw(slot, spec, id);
      frame.drawn = kept[name].then(function (r) { box.inner.append(r.el.cloneNode(true)); frame.classList.remove("is-loading"); },
        function () { frame.classList.replace("is-loading", "is-failed"); });
      return frame;
    }
  };
}
