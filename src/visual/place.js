/* visual/place.js · what the creator asked to move or resize by hand (slide.visual.place), in px of the canvas: x to the right, y down.
 *
 *   {"headline-2": {y: 26}, "media": {y: 40, scale: 1.1}}
 *
 * A part is named by its slot; headline-2 is the second line of the headline, items the whole list. Words go down before the fit: what stands under them moves
 * with them, and the text gives way when there is no room. They go up after it, alone and at their size, as far as the corners of the page allow. A picture moves
 * after it too, alone; it grows from its middle, a person from the ground under their feet. */
(function () {
  var PICTURES = ["media", "presenter", "anchor", "logo"];

  /** The element a drawn slide has for a name, or null. */
  function find(root, name) {
    return root.querySelector('.cs-content [data-slot="' + name + '"], .cs-free [data-field="' + name + '"], :scope > [data-slot="' + name + '"]') ||
      (name === "media" ? root.querySelector(".cs-free [data-picture]") : group(root.querySelectorAll('.cs-free [data-slot^="' + name + '."]')));
  }
  /** The parts of a kind that this slide has: [{node, x, y, scale, line}]. */
  function parts(root, slide, pictures) {
    var place = slide?.visual?.place || {}, out = [];
    Object.keys(place).forEach(function (name) {
      var m = /^([a-z]+)(?:-([2-9]))?$/.exec(name), p = place[name], node = m && p && PICTURES.includes(m[1]) === pictures && find(root, m[1]);
      if (node) out.push({ node: node, x: p.x || 0, y: p.y || 0, scale: p.scale || 1, line: +m[2] || 0 });
    });
    return out;
  }
  /** What holds the pieces of a list (items.0.title, items.1.text) on a page drawn by hand, unless the title stands among them. */
  function group(list) {
    var n = list[0], last = list[list.length - 1];
    while (n && !n.contains(last)) n = n.parentElement;
    return n && n.matches(".cs-free, .cs-free *") && !n.querySelector('[data-field="title"], [data-field="headline"]') ? n : null;
  }
  function px(v) { return parseFloat(v) || 0; }

  function words(root, slide) {
    parts(root, slide, false).forEach(function (p) {
      var n = p.node;
      if (!p.line && p.x) { n.style.position = "relative"; n.style.left = p.x + "px"; }
      if (p.y <= 0) return;
      if (!p.line) { n.style.marginBlockStart = px(getComputedStyle(n).marginBlockStart) + p.y + "px"; return; }
      // fit.wrapLinesBy gives the room to the line once it is a block of its own; until then it stands after the break before the line,
      // or under the words when only the fit will say where that line begins.
      n.dataset.drop = (n.dataset.drop ? n.dataset.drop + " " : "") + p.line + ":" + p.y;
      gap(n, p, p.y);
    });
  }
  /** Room before a line that the browser breaks: a height, or a step up. */
  function gap(n, p, y) {
    var br = n.querySelectorAll("br")[p.line - 2], i = document.createElement("i");
    i.style.cssText = "display:block;height:" + Math.max(y, 0) + "px;margin-block-start:" + Math.min(y, 0) + "px";
    if (br) br.after(i); else if (y > 0) n.append(i);
    return br;
  }

  /** Words that go up: a part, or a line of the title with those after it. Everything else stays where it is. */
  function lift(root, p) {
    var n = p.node, s = n.style, cs = getComputedStyle(n), base = root.getBoundingClientRect(), high = (n.getBoundingClientRect().top - base.top) * root.offsetWidth / base.width;
    if (p.line) {
      var lines = n.querySelectorAll(".cs-ln");
      lines.forEach(function (l, i) {
        if (i < p.line - 1) return;
        l.style.position = "relative";
        if (p.y < 0) l.style.top = px(l.style.top) + p.y + "px";
        if (p.x && i === p.line - 1) l.style.left = p.x + "px";
      });
      if (!lines.length && p.y < 0 && gap(n, p, p.y)) s.marginBlockEnd = px(cs.marginBlockEnd) - p.y + "px";
      return;
    }
    if (p.y >= 0) return;
    var up = Math.min(-p.y, Math.max(0, high - Math.max.apply(null, CS.core.constants.KEEP_OUTS.map(function (k) { return k.y < 400 ? k.y + k.h + 1 : 0; }))));
    if (cs.position === "absolute") { s.top = n.offsetTop - px(cs.marginTop) - up + "px"; s.bottom = "auto"; }
    else { s.position = "relative"; s.top = px(cs.top) - up + "px"; }
  }

  function pictures(root, slide) {
    parts(root, slide, false).forEach(function (p) { lift(root, p); });
    parts(root, slide, true).forEach(function (p) {
      var n = p.node, s = n.style, cs = getComputedStyle(n), w = n.offsetWidth, h = n.offsetHeight, wide = (p.scale - 1) * w, tall = (p.scale - 1) * h;
      var up = n.dataset.slot === "presenter" ? 1 : 0.5;
      if (cs.position === "absolute") {
        var left = n.offsetLeft, top = n.offsetTop;
        s.inset = "auto"; s.margin = "0";
        s.left = left + p.x - wide / 2 + "px"; s.top = top + p.y - tall * up + "px";
      } else {
        // The room it takes among the words stays the same.
        s.marginBlock = px(cs.marginBlockStart) - tall * up + "px " + (px(cs.marginBlockEnd) - tall * (1 - up)) + "px";
        s.marginInline = px(cs.marginInlineStart) - wide / 2 + "px " + (px(cs.marginInlineEnd) - wide / 2) + "px";
        s.position = "relative"; s.left = p.x + "px"; s.top = p.y + "px"; s.flex = "none";
      }
      s.minWidth = s.minHeight = "0"; s.maxWidth = s.maxHeight = "none";
      s.width = w * p.scale + "px"; s.height = h * p.scale + "px";
    });
  }

  CS.visual.place = { words: words, pictures: pictures, find: find, PICTURES: PICTURES };
})();
