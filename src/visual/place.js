/* visual/place.js · what the creator asked to move or resize by hand (slide.visual.place), in px of the canvas: x to the right, y down.
 *
 *   {"headline-2": {y: 26}, "media": {y: 40, scale: 1.1}}
 *
 * A part is named by its slot; headline-2 is the second line of the headline, items the whole list. Words move before the fit: what stands under them moves
 * with them, and the text gives way when there is no room. A picture moves after it, alone; it grows from its middle, a person from the ground under their feet. */
(function () {
  var PICTURES = ["media", "presenter", "anchor", "logo"];

  /** The parts of a kind that this slide has: [{node, x, y, scale, line}]. */
  function parts(root, slide, pictures) {
    var place = slide?.visual?.place || {}, out = [];
    Object.keys(place).forEach(function (name) {
      var m = /^([a-z]+)(?:-([2-9]))?$/.exec(name), p = place[name];
      if (!m || !p || PICTURES.includes(m[1]) !== pictures) return;
      var node = root.querySelector('.cs-content [data-slot="' + m[1] + '"], .cs-free [data-field="' + m[1] + '"], :scope > [data-slot="' + m[1] + '"]') ||
        (m[1] === "media" ? root.querySelector(".cs-free [data-picture]") : group(root.querySelectorAll('.cs-free [data-slot^="' + m[1] + '."]')));
      if (node) out.push({ node: node, x: p.x || 0, y: p.y || 0, scale: p.scale || 1, line: +m[2] || 0 });
    });
    return out;
  }
  /** What holds the pieces of a list (items.0.title, items.1.text) on a page drawn by hand. */
  function group(list) {
    var n = list[0], last = list[list.length - 1];
    while (n && !n.contains(last)) n = n.parentElement;
    return n && n.matches(".cs-free, .cs-free *") ? n : null;
  }
  function px(v) { return parseFloat(v) || 0; }

  function words(root, slide) {
    parts(root, slide, false).forEach(function (p) {
      var n = p.node, cs = getComputedStyle(n);
      if (p.line) {
        // fit.wrapLinesBy gives the room to the line once it is a block of its own; until then it stands after the break before the line,
        // or under the words when only the fit will say where that line begins.
        n.dataset.drop = (n.dataset.drop ? n.dataset.drop + " " : "") + p.line + ":" + p.y;
        var br = n.querySelectorAll("br")[p.line - 2], gap = document.createElement("i"), high = br ? 0 : Math.max(p.y, 0);
        gap.style.cssText = "display:block;height:" + high + "px;margin-block-start:" + (p.y - high) + "px";
        if (br) br.after(gap); else n.append(gap);
        return;
      }
      n.style.marginBlockStart = px(cs.marginBlockStart) + p.y + "px";
      if (p.x) { n.style.position = "relative"; n.style.left = p.x + "px"; }
    });
  }

  function pictures(root, slide) {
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

  CS.visual.place = { words: words, pictures: pictures };
})();
