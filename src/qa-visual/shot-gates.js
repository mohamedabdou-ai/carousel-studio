/* Real screenshots on how-to slides (SS1). A picture whose asset carries a shot record is a screenshot: its callouts are rectangles of the
 * ORIGINAL file, drawn over it in the free lane. The measures are the ones in qa-rules.json (params); the CLI (scripts/shots-lib.mjs) reads
 * the same numbers. Static checks read the record; rendered checks read the slide. */
(function () {
  var Q = CS.qav;
  function arr(v) { return Array.isArray(v) ? v : []; }
  function assetsOf(spec) { var m = {}; arr(spec.assets).forEach(function (a) { if (a && a.id) m[a.id] = a; }); return m; }
  function shotsOnSlide(spec, s) {
    var by = assetsOf(spec), html = s.free && typeof s.free.html === "string" ? s.free.html : "", out = [], seen = {};
    html.replace(/data-picture\s*=\s*"([^"]*)"/g, function (_, id) {
      var a = by[id];
      if (a && a.shot && !seen[id]) { seen[id] = 1; out.push(a); }
      return _;
    });
    return out;
  }
  /* The part of the original the prepared picture shows, and a callout rectangle (0..1 of the original) as a rectangle of that picture. */
  function view(shot) {
    var crop = arr(shot.steps).filter(function (x) { return x.op === "crop"; })[0];
    return crop ? crop.rect : { x: 0, y: 0, w: shot.original.width, h: shot.original.height };
  }
  function toPicture(shot, at) {
    var v = view(shot), o = shot.original, e = 0.002;
    var x = (at.x * o.width - v.x) / v.w, y = (at.y * o.height - v.y) / v.h, w = at.w * o.width / v.w, h = at.h * o.height / v.h;
    return { x: x, y: y, w: w, h: h, inside: x >= -e && y >= -e && x + w <= 1 + e && y + h <= 1 + e };
  }
  function samePage(a, b) {
    function norm(u) { try { var x = new URL(u); return (x.origin + x.pathname).replace(/\/+$/, "").toLowerCase(); } catch (e) { return String(u || "").trim().replace(/\/+$/, "").toLowerCase(); } }
    return norm(a) === norm(b);
  }
  function params(ctx, id) { var e = ctx.R && ctx.R.checks[id]; return e && e.def.params || null; }
  function emit(ctx, out, id, S, sev, vars, el) {
    var e = ctx.R && ctx.R.checks[id]; if (!e) return;
    if (ctx.gates && !ctx.gates.has(id) && !ctx.gates.has(e.gate.id)) return;
    out.push(Q._rendered.finding(ctx, id, S, sev || e.def.sev, vars, el));
  }
  var slideRef = function (s) { return { id: s.id }; };

  /* ---- spec scope: the record alone ---- */
  Q.add("text", { id: "SS1.static", ids: ["SS1.callout-outside", "SS1.page-differs"], run: function (ctx) {
    var out = [];
    ctx.slides.forEach(function (s) {
      shotsOnSlide(ctx.spec, s).forEach(function (a) {
        var shot = a.shot, lost = arr(shot.callouts).filter(function (c) { return !toPicture(shot, c.at).inside; }).map(function (c) { return c.id; });
        if (lost.length) emit(ctx, out, "SS1.callout-outside", slideRef(s), null, { el: a.id, ids: lost.join(", ") }, s.id + "." + a.id + ".record");
        if (shot.listed && shot.listed.page && shot.source && shot.source.page && !samePage(shot.listed.page, shot.source.page)) emit(ctx, out, "SS1.page-differs", slideRef(s), null, { el: a.id, page: shot.source.page, listed: shot.listed.page }, s.id + "." + a.id);
      });
    });
    return out;
  } });

  /* ---- rendered scope: what the slide really draws ---- */
  var CALLOUT = ".f-bx,.f-ar,.f-pin,.f-zm,.f-loc";
  function box(el, root, scale) { var b = el.getBoundingClientRect(); return { x: (b.left - root.left) / scale, y: (b.top - root.top) / scale, w: b.width / scale, h: b.height / scale }; }
  var inter = function (a, b) { return Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x) > 4 && Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y) > 4; };
  Q.add("rendered", { id: "SS1.rendered", ids: ["SS1.callout-outside", "SS1.callout-headline", "SS1.unreadable", "SS1.wide-uncropped", "SS1.too-many"], run: function (ctx) {
    var out = [], by = assetsOf(ctx.spec), tol = (params(ctx, "SS1.callout-outside") || {}).tolerancePx || 2;
    var read = params(ctx, "SS1.unreadable") || { minSlidePx: 22, phoneWidth: 390, textRatio: 0.0135 };
    (ctx.S || []).forEach(function (S) {
      if (ctx.slideFilter && !ctx.slideFilter.has(S.id)) return;
      var root = S.el.getBoundingClientRect(), scale = root.width / (S.W || 1080), head = S.el.querySelector('[data-field="title"],[data-field="headline"]');
      var hb = head ? box(head, root, scale) : null, max = (params(ctx, "SS1.too-many") || { max: 3 }).max;
      // one pin sits on every callout the slide draws: more than params.max of them on one slide is too many
      var drawn = S.el.querySelectorAll(".f-pin").length;
      if (drawn > max) emit(ctx, out, "SS1.too-many", S, null, { count: drawn, max: max }, S.id + ".callouts");
      Array.prototype.forEach.call(S.el.querySelectorAll("[data-picture]"), function (pic) {
        var a = by[pic.getAttribute("data-picture")]; if (!a || !a.shot) return;
        var pb = box(pic, root, scale), area = pic.closest(".f-area"), inset = pic.closest(".f-zm,.f-loc");
        // the picture a person looks at must show its text at a size a phone can read
        var shot = a.shot, ratio = (a.width || 1) / (a.height || 1), shown = Math.min(pb.w, pb.h * ratio);
        // the locator is a thumbnail of the whole screen that only says where the close-up came from: its text is not for reading
        if (shown > 0 && !pic.closest(".f-loc")) {
          var text = shot.textPx || Math.max(1, Math.round(shot.original.height * read.textRatio)), sp = text * shown / view(shot).w;
          if (sp < read.minSlidePx) emit(ctx, out, "SS1.unreadable", S, null, { el: a.id, px: Math.round(sp * 10) / 10, phone: Math.round(sp * read.phoneWidth / (S.W || 1080) * 10) / 10, min: read.minSlidePx, assumed: shot.textPxAssumed ? " (assumed)" : "" }, S.id + "." + a.id);
        }
        if (!inset) {
          var fit = pic.getAttribute("data-fit") || "cover", crop = arr(shot.steps).some(function (x) { return x.op === "crop"; });
          if (fit === "cover" && pb.w > 0 && pb.h > 0 && ratio / (pb.w / pb.h) > 1.02 && !crop) emit(ctx, out, "SS1.wide-uncropped", S, null, { el: a.id, ratio: Math.round(ratio * 100) / 100, frame: Math.round(pb.w / pb.h * 100) / 100 }, S.id + "." + a.id);
        }
        if (!area) return;
        var ab = box(area, root, scale);
        Array.prototype.forEach.call(area.querySelectorAll(CALLOUT), function (c) {
          var cb = box(c, root, scale);
          if (cb.x < ab.x - tol || cb.y < ab.y - tol || cb.x + cb.w > ab.x + ab.w + tol || cb.y + cb.h > ab.y + ab.h + tol) emit(ctx, out, "SS1.callout-outside", S, null, { el: a.id, ids: c.className }, S.id + "." + a.id);
        });
        if (hb) {
          var shotEl = area.closest(".f-shot") || area;
          var hits = Array.prototype.some.call(shotEl.querySelectorAll(CALLOUT + ",.f-band,.f-chip"), function (c) { return inter(box(c, root, scale), hb); });
          if (hits) emit(ctx, out, "SS1.callout-headline", S, null, { el: a.id }, S.id + "." + a.id);
        }
      });
    });
    // one finding per rule and place, however many parts of a callout broke it
    var seen = {};
    return out.filter(function (f) { var k = f.rule + "|" + f.el; if (seen[k]) return false; seen[k] = 1; return true; });
  } });
})();
