/* week/live.js · a post without ready pictures: the Claude app and Cowork have no browser to make them in, so the page draws its slides itself, with
 * the engine the Studio draws them with. */

/** `live` is the page's cs-week-live block: {brands, pictures: {name: data URI}, posts: {slot: {brand, spec, old}}}, `old` being the post as the
 *  creator saw it before. Returns slide(post, slide, alt, old) -> element; a post that has pictures goes on to `ready`. */
function liveSlides(live, ready) {
  var kept = {}, last = Promise.resolve();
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
  function apart(el, name) {
    var scope = function (id) { return '[data-cs-slide="' + id + '"]'; }, id = el.getAttribute("data-cs-slide");
    el.setAttribute("data-cs-slide", name);
    el.querySelectorAll("style").forEach(function (s) { s.textContent = s.textContent.split(scope(id)).join(scope(name)); });
    return el;
  }
  /** One slide as its export will draw it, once, after the ones asked for before it. */
  function drawn(slot, id, old) {
    var key = slot + " " + id + (old ? " old" : ""), post = live.posts[slot], spec = old ? post.old : post.spec, brand = live.brands[post.brand];
    if (!kept[key]) {
      kept[key] = last.then(function () {
        var i = spec.slides.findIndex(function (s) { return s.id === id; });
        return CS.core.render.slide(spec, brand, i, { mode: "export", assets: resolver(spec, brand) });
      }).then(function (r) { r.el.remove(); return apart(r.el, key.replace(/ /g, "-")); });
      last = kept[key].catch(function (e) { reportError("slide " + key, e); });
    }
    return kept[key];
  }

  return function (post, slide, alt, old) {
    var own = live.posts[post.slot];
    if (!own) return ready(post, slide, alt, old);
    var size = own.spec.canvas || {}, box = makeFrame(size.w || 1080, size.h || 1440, "wk-pic is-loading"), frame = box.frame;
    if (alt) { frame.setAttribute("role", "img"); frame.setAttribute("aria-label", alt); } else frame.setAttribute("aria-hidden", "true");
    drawn(post.slot, slide.id, old).then(function (el) { box.inner.append(el.cloneNode(true)); frame.classList.remove("is-loading"); },
      function () { frame.classList.replace("is-loading", "is-failed"); });
    return frame;
  };
}
