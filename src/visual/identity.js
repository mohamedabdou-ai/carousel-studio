/* src/visual/identity.js - a creator's saved identity (CONTRACT 6.4b). style.identity is a frozen copy of the parts of identity.json that draw a post, and the identity
 * preset is the neutral look it is laid over. CS.identity.resolve adds it to the layer model (after the brand, before the post's own overrides), finish computes what the
 * preset's sheet reads, chrome builds the fixed marks (the creator's, the product's, the handle and the counter), and decorate paints the slide's tone and the cover's picture.
 * core calls these four only for a post on the identity preset; nothing here touches another look. */
(function () {
  var V = CS.visual, C = CS.core;
  /* The fixed rows on the 1080 x 1440 canvas. The marks of a bar and a capsule sit between Instagram's corner controls (keepOuts), a split header sits under them; the body
   * takes what is left. */
  var FOOT = { x: 174, y: 1322, w: 732, h: 49 }, TOP = { x: 234, y: 54, w: 612, h: 72 };
  var ROWS = {
    bar: { header: TOP, footer: FOOT, body: { x: 114, y: 206, w: 852, h: 1053 } },
    pill: { header: TOP, footer: FOOT, body: { x: 114, y: 182, w: 852, h: 1077 } },
    split: { header: { x: 114, y: 165, w: 852, h: 80 }, footer: FOOT, body: { x: 114, y: 261, w: 852, h: 998 } }
  };
  var CSS_ROLE = { bg: "bg", surface: "surface", ink: "ink", inkMuted: "ink-muted", accent: "accent", accent2: "accent-2", onAccent: "on-accent", line: "line" };
  var TINT = { bg: { mix: ["bg", "accent", 0.14] }, surface: "surface", ink: "ink", inkMuted: { muted: 4.7 }, accent: "accent" };

  function at(o, path) { return path.split(".").reduce(function (v, k) { return v == null ? v : v[k]; }, o); }
  function light(hex) { return C.color.contrast(hex, "#000000") > C.color.contrast(hex, "#FFFFFF"); }

  /* The snapshot as a layer: only the paths an override may touch, through the same checks. What the identity leaves out follows what it says. */
  function resolve(st, snap, R) {
    var t = snap.tokens, ty = t.type || {}, a = t.art || {}, r = a.radius || 0, line = a.outline || 0, sc = ty.scale || {}, given = JSON.parse(JSON.stringify(t));
    if (!ty.heading) given.type.heading = Object.assign({}, ty.display);
    if (sc.hero) given.type.scale.heroTarget = Math.round((sc.hero[0] + sc.hero[1]) / 2);
    if (sc.title) given.type.scale.h2 = given.type.scale.h1 = sc.title;
    st.artSupport = null;
    st.roles.surface = st.roles.accent2 = null;
    if (!t.roles.inkMuted) given.roles.inkMuted = C.color.mix(t.roles.ink, t.roles.bg, 0.3);
    R.paths.forEach(function (path) {
      var v = at(given, path), ok;
      if (v === undefined) return;
      ok = R.sanitize(path, v);
      if (ok === undefined) R.note(st, path, v, at(st, path), "invalid"); else R.assign(st, path, ok, "identity");
    });
    st.art.radius = { chip: r ? 80 : 0, tile: Math.round(r * 0.6), card: r, panel: r, window: r };
    st.art.container = r ? "app-tile" : "square"; st.art.cap = r ? "round" : "butt"; st.art.join = r ? "round" : "miter";
    st.art.outline = line; st.art.mark = line >= 3 ? "outline" : "fill";
    st.art.shadow = a.shadow === "hard" ? { kind: "hard", dx: line ? 10 : 0, dy: line ? 10 : 16 } : a.shadow === "soft" ? { kind: "soft", dx: 0, dy: 10, blur: 34 } : { kind: "none" };
    if (a.fill === "tint") st.tones.field = { roles: TINT };
    if (st.ctx.visualMode === "off") st.ctx.visualMode = "manual";
    st.variants.cover = [snap.cover.variant].concat(st.variants.cover.filter(function (v) { return v !== snap.cover.variant; }));
    st.identity = JSON.parse(JSON.stringify(snap));
    st.chromeRows = ROWS[snap.chrome.arrangement];
  }

  /* An emphasised word in large type: the accent where it reads on the ground (3:1), else the second accent, else the accent moved until it does. */
  function emphasis(tone) {
    var hit = [tone.accent, tone.accent2].filter(function (c) { return c && C.color.contrast(c, tone.bg) >= 3 && C.color.contrast(c, tone.ink) >= 1.6; })[0];
    return hit || C.color.ensureContrast(tone.accent, tone.bg, 3).hex;
  }

  function finish(tokens) {
    var c = tokens.css, i = tokens.identity, r = tokens.roles, art = tokens.art, ch = i.chrome, mix = C.color.mix;
    var ground = r[ch.ground || (ch.arrangement === "pill" ? "surface" : "bg")], sh = art.shadow;
    Object.keys(tokens.tones).forEach(function (k) { c["--cs-tone-" + k + "-em"] = tokens.tones[k].em = emphasis(tokens.tones[k]); });
    c["--cs-id-em"] = tokens.tones.base.em;
    var top = sizes(tokens.type.scale, 1, 1); Object.keys(top).forEach(function (k) { c["--cs-id-" + k] = top[k]; });
    c["--cs-header-pad-x"] = tokens.chromeRows.header.x + "px";
    c["--cs-id-mark-bg"] = ground;
    c["--cs-id-mark-ink"] = [r.ink, r.bg].filter(function (x) { return C.color.contrast(x, ground) >= 4.5; })[0] || C.color.onColor(ground);
    c["--cs-id-rule"] = (art.outline || (ground === r.bg ? 3 : 0)) + "px";
    // The shadow belongs to the ground it falls on: ink beside an ink outline, else a deeper shade of the ground.
    if (sh.kind !== "none") c["--cs-art-shadow"] = sh.dx + "px " + sh.dy + "px " + (sh.kind === "hard" ? 0 : sh.blur) + "px " + (sh.kind === "soft" ? r.ink + "2E" : art.outline ? r.ink : mix(r.bg, r.accent, 0.34));
  }

  /* ---- the fixed marks ---- */

  function chrome(cx, K) {
    var t = cx.tokens, i = t.identity, ch = i.chrome, p = i.product, split = ch.arrangement === "split", ground = t.css["--cs-id-mark-bg"], cover = cx.type === "cover";
    var header = K.set(K.el("header", "cs-header"), { "data-layer": "chrome", "data-m": "chrome" });
    var footer = K.set(K.el("footer", "cs-footer"), { "data-layer": "chrome", "data-m": "footer", "data-swipe": cx.swipe });
    function url(id) { var a = id && K.asset(cx, id); return a && a.url; }
    function mark(cls, name, pos, o) {
      var m = K.item(cx, cls, name, "header-" + pos).el, src = o.show !== "name" && o.url, text = src && o.show === "logo" ? "" : o.text;
      if (!src && !text) return null;
      m.innerHTML = (src ? '<img alt="" data-logo decoding="async" draggable="false" src="' + K.esc(src) + '">' : "") + (text ? "<bdi>" + K.html(text, cx, { markup: false, words: false }) + "</bdi>" : "");
      if (src && o.ground && (o.ground === "light") !== light(ground)) { m.dataset.plate = o.ground; m.firstElementChild.style.backgroundColor = o.ground === "dark" ? "#151515" : "#ffffff"; }
      return m;
    }
    var logo = url(ch.logo) || (typeof cx.opts.assets === "function" && cx.opts.assets("logo")?.url) || cx.brand?.visual?.logo?.dataUri;
    var own = mark("cs-own", "own", "start", { show: ch.own, url: logo, text: ch.name || cx.brand?.name || "" });
    var product = p && mark("cs-product", "product", "end", { show: p.show || "logo+name", url: url(p.assetId), text: p.name, ground: p.ground });
    if (split) [own, product].forEach(function (m) { if (m) header.appendChild(m); });
    else if (own || product) {
      var pill = K.set(K.el("span", "cs-id-pill"), { "data-pos": "center" });
      if (own) pill.appendChild(own);
      if (own && product) { var join = K.set(K.el("span", "cs-id-join"), { "data-part": "join", "aria-hidden": "true" }); if (ch.arrangement === "pill") join.textContent = "\u00D7"; pill.appendChild(join); }
      if (product) pill.appendChild(product);
      header.appendChild(pill);
    }
    var multi = cx.total > 1 && !cover, handle = !cover && ch.handle !== "none" && cx.brand?.handle, dots = ch.counter === "dots" && cx.total <= 12;
    if (handle) {
      var h = K.item(cx, "cs-handle", "handle", "footer-start").el;
      h.innerHTML = C.text.toHTML("@" + String(handle).replace(/^@/, ""), { digits: cx.digits, lang: cx.lang, markup: false, wordSpans: false });
      footer.appendChild(h);
    }
    if (multi && ch.counter !== "none") {
      var n = K.item(cx, "cs-counter", "counter", handle ? "footer-end" : "footer-center").el, conv = function (x) { return C.text.digits.convert(String(x), cx.digits); };
      if (dots) {
        var row = K.set(K.el("span", "cs-id-dots"), { "aria-hidden": "true" });
        for (var j = 0; j < cx.total; j++) row.appendChild(K.set(K.el("i"), { "data-on": j === cx.index ? 1 : 0 }));
        n.appendChild(row);
      } else n.innerHTML = '<bdi dir="ltr" class="cs-ltr" data-run="number">' + K.esc(conv(cx.index + 1) + " / " + conv(cx.total)) + "</bdi>";
      footer.appendChild(n);
    }
    return { header: header, footer: footer };
  }

  /* ---- tone and cover ---- */

  function toneOf(cx) {
    if (cx.type === "cover") return cx.variant === "id-band" ? "field" : "base";
    return cx.slide.visual?.tone || "base";
  }
  function paint(root, tone, name) {
    Object.keys(CSS_ROLE).forEach(function (k) { if (tone[k]) root.style.setProperty("--cs-" + CSS_ROLE[k], tone[k]); });
    root.style.setProperty("--cs-id-em", tone.em); root.style.setProperty("--cs-bg-image", "none");
    root.dataset.tone = name;
  }

  function box(cls, m) { var n = document.createElement("div"); n.className = cls; n.dataset.m = m; return n; }
  function photo(cx, id, kind, slot) {
    var n = box("cs-media-slot " + (kind === "person" || slot === "main" ? "cs-id-photo" : "cs-id-object"), "media");
    n.dataset.slot = kind === "person" ? "presenter" : "media"; n.dataset.kind = "media"; n.dataset.optional = "";
    return C.compose.media(n, { slot: kind === "person" ? "cutout" : "photo", assetId: id, imageOnly: true }, cx) && n.querySelector("img") ? n : null;
  }
  /* The topic's own drawing (visual.anchor: an icon of the pack or one of the drawn objects), when the post brings no picture. */
  function drawing(cx, tone, size, main) {
    var a = cx.slide.visual?.anchor, A = CS.art, o, art, n;
    if (!a || !A || !(a.icon || a.object)) return null;
    o = { ctx: { slideId: cx.id, seed: C.canon.fnv1a64(cx.id + "|cover"), rtl: cx.dir !== "ltr", lang: cx.lang, tokens: tone, art: cx.tokens.art,
      data: { pack: V._.block("cs-icon-pack"), objects: V._.block("cs-icon-objects") } }, size: size, treatment: "bare" };
    art = (a.object && A.object?.(a.object, o)) || (a.icon && A.icon?.(a.icon, o));
    if (!art) return null;
    n = box("cs-media-slot " + (main ? "cs-id-photo" : "cs-id-object"), "media");
    n.dataset.slot = "media"; n.dataset.kind = "media"; n.dataset.mediaKind = "drawing"; n.appendChild(art);
    return n;
  }

  function cover(root, cx) {
    var i = cx.tokens.identity, v = cx.variant, main = root.querySelector(".cs-content"), own = i.cover, spec = cx.spec, clip = main.querySelector('[data-slot="media"]');
    var tones = cx.tokens.tones, person = spec.cover?.presenter?.assetId || (own.photoKind === "person" && own.photo), subject = box("cs-id-subject", "decor-item"), first, second;
    delete subject.dataset.m;
    // The post's own picture is already in the slot the template filled (footage and still pictures alike).
    if (clip && clip.dataset.mediaState === "missing") { if (!cx.isEdit) clip.remove(); clip = null; }
    if (person) {
      first = photo(cx, person, "person", "main");
      if (first && !root.dataset.coverClip) {
        first.dataset.presenterPose = "cover"; root.dataset.presenter = "1";
        if (own.face && person === own.photo) first.dataset.presenterFace = [own.face.x, own.face.y, own.face.w, own.face.h].join(",");
        var recipe = spec.cover?.motion?.recipe;
        if (recipe && CS.motion?.presenter?.excluded(recipe, cx.tokens.presetId)) root.dataset.presenterMotionFallback = recipe;
      }
    }
    if (clip) { clip.classList.add(first ? "cs-id-object" : "cs-id-photo"); if (first) second = clip; else first = clip; }
    if (!first && own.photo) first = photo(cx, own.photo, "object", "main");
    if (!first) first = drawing(cx, v === "id-stage" ? tones.base : v === "id-band" ? tones.field : tones.field, 620, true);
    else if (!second && person) second = drawing(cx, tones.invert, 220, false);
    if (first) subject.appendChild(first);
    if (second) { subject.appendChild(second); subject.dataset.pair = "1"; }
    if (!first) subject.dataset.empty = "1";
    main.appendChild(subject);
  }

  function decorate(root, cx) {
    var t = cx.tokens, name = toneOf(cx);
    root.dataset.idMarks = t.identity.chrome.arrangement;
    if (name !== "base" && t.tones[name]) paint(root, t.tones[name], name);
    // A panel of a free slide has its own tone: its emphasis and its second accent follow it.
    root.querySelectorAll(".cs-free [data-tone]").forEach(function (n) {
      var k = t.tones[n.dataset.tone];
      if (k) { n.style.setProperty("--cs-id-em", k.em); n.style.setProperty("--cs-accent-2", k.accent2 || k.accent); }
    });
    if (cx.type === "cover" && /^id-/.test(cx.variant)) cover(root, cx);
  }

  /* ---- the type of a free slide ---- */

  /* A template writes its type in the --cs-id-* sizes. k = 1 is the top of the identity's own ranges and 0 the bottom, which is never under the size floors. */
  function sizes(sc, k, q) {
    function at(a, b, x) { return Math.round(a + (b - a) * (x == null ? k : x)) + "px"; }
    return { hero: at(sc.title[1], Math.max(sc.title[1], sc.hero[1])), title: at(sc.title[0], sc.title[1]), h: at(Math.max(44, sc.body[0] * 1.1), Math.max(sc.body[1], sc.title[0] * 0.9)), body: at(sc.body[0], sc.body[1]), num: at(150, 400, Math.min(q, 0.35 + k * 0.65)) };
  }
  function spills(free, onlyNumbers) {
    var z = free.getBoundingClientRect(), s = z.width / free.offsetWidth || 1;
    return Array.prototype.some.call(free.querySelectorAll("*"), function (n) {
      if (n.closest("svg,style") || n.parentElement.closest("[data-fit]")) return false;
      var text = n.dataset.fit === "css";
      if (text && n.scrollWidth > n.clientWidth + 1 && n.clientWidth) return true;
      if (onlyNumbers) return false;
      var cs = getComputedStyle(n), r = n.getBoundingClientRect(), p = n.parentElement.getBoundingClientRect(), e = 1.5 * s;
      if (cs.position === "absolute" || cs.display === "inline") return false;
      if (n.tagName === "H2" && r.height > 3.4 * parseFloat(cs.lineHeight) * s) return true;
      return r.top < p.top - e || r.bottom > p.bottom + e || r.left < p.left - e || r.right > p.right + e;
    });
  }
  function fit(el, tokens) {
    var free = el.querySelector(".cs-free"), n = 10, q = n, k = n, sc = tokens.type.scale;
    if (!free || !/--cs-id-/.test(free.querySelector("style")?.textContent || "")) return;
    function set() { var z = sizes(sc, k / n, q / n); Object.keys(z).forEach(function (x) { free.style.setProperty("--cs-id-" + x, z[x]); }); }
    for (set(); q > 0 && spills(free, true); set()) q--;
    for (; k > 0 && spills(free); set()) k--;
  }

  /** Does this post's cover show a person? The motion list leaves out the recipes that cross a face. */
  function person(spec, lookup) {
    var c = spec?.style?.identity?.cover, id = spec?.cover?.presenter?.assetId || (c?.photoKind === "person" && c.photo);
    return !!(id && lookup({ spec: spec, opts: {} }, id));
  }

  CS.identity = { ROWS: ROWS, resolve: resolve, finish: finish, chrome: chrome, decorate: decorate, fit: fit, person: person };
})();
