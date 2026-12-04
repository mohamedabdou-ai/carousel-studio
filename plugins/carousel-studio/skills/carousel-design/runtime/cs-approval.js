/*! Carousel Studio runtime chunk cs-approval.js · cs-1.2.0 · Apache-2.0 */
(function () {
  "use strict";
  var CS = (window.CS = window.CS || {});
const approvalInputs = {"angle":["brief.topic","angle","intent","awareness","contentType","architecture"],"script":["hook.cover","hook.text","captionPack"],"scriptSlide":["kicker","headline","sub","title","body","bridge","attribution","bullets","sides","number.value","number.unit","cta.text","items.title","items.text","items.value","demo.lines.text","demo.caption","visual.anchor.captions","visual.anchor.word","visual.anchor.unit","visual.anchor.chart.values.label","visual.anchor.mock.title","visual.anchor.mock.lines.text","visual.anchor.mock.items","visual.anchor.mock.caption","visual.anchor.mock.stamp"],"design":["id","brand.slug","format","canvas","locale","cover","architecture","brief.topic","angle.title","hook.family","hook.cover","hook.text","ext.coverSymbol","captionPack.firstLine","style.presetId","style.occasionId","style.overrides","style.metaLabel","style.footerAvatarAssetId","style.visualMode","style.planV","style.world","style.motif","style.rail","style.thread","style.panorama","frozen.engine","frozen.tokensHash","frozen.lines","frozen.sizes","frozen.visual"],"designSlide":["id","n","type","variant","ord","kashidaWord","overrides","visual","free","media","cta.kind","cta.assetId","items.icon","items.hi","items.mark","demo.lines.kind"],"coverSlide":["kicker","headline","sub"],"asset":["id","kind","ref","mime","width","height","mirror"],"brand":["handle","name","visual","ext.savedLook.palette.accent"]};
  /* ---- file: approval.js ---- */
/* The build embeds the same data/approval-inputs.json that the Python writer reads. */
(function () {
  const C = CS.core.canon;

  function value(object, path) {
    if (!path.length) return object == null ? null : object;
    if (Array.isArray(object)) return object.map(row => value(row, path));
    return object == null ? null : value(object[path[0]], path.slice(1));
  }
  function pick(object, group) {
    return Object.fromEntries(approvalInputs[group].map(key => [key, value(object, key.split("."))]));
  }
  function brandKey(brand) {
    return brand && Object.keys(brand).length ? C.hash(pick(brand, "brand")) : null;
  }
  /* The literal text of a free design, in document order: the twin of text.free_text in _cs/text.py (one parser per engine, tested against
   * each other on the same snippets). data-field subtrees, script and style are left out; comments are not text; whitespace collapses. */
  const VOID = new Set(["area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"]);
  const ENT = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " ", copy: "©", reg: "®", hellip: "…", mdash: "—", ndash: "–", laquo: "«", raquo: "»", middot: "·" };
  function unescapeHtml(t) {
    return t.replace(/&(?:#[xX]([0-9a-fA-F]+)|#([0-9]+)|([A-Za-z][A-Za-z0-9]*));/g, (m, hex, dec, name) => {
      if (name) return name in ENT ? ENT[name] : m;
      const code = hex ? parseInt(hex, 16) : parseInt(dec, 10);
      return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : m;
    });
  }
  function freeText(html) {
    const nodes = [], stack = [];
    let skip = null;
    const re = /<!-{2}[^]*?-{2}>|<![^>]*>|<\/([A-Za-z][^\s>\/]*)[^>]*>|<([A-Za-z][^\s>\/]*)((?:"[^"]*"|'[^']*'|[^>"'])*)>|[^<]+|</g;
    let m;
    while ((m = re.exec(html)) !== null) {
      if (m[1] !== undefined) {
        const tag = m[1].toLowerCase(), at = stack.lastIndexOf(tag);
        if (at < 0) continue;
        stack.length = at;
        if (skip !== null && stack.length < skip) skip = null;
      } else if (m[2] !== undefined) {
        const tag = m[2].toLowerCase();
        if (VOID.has(tag) || /\/\s*$/.test(m[3])) continue;
        stack.push(tag);
        const named = Array.from(m[3].matchAll(/([^\s"'<>\/=]+)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?/g), x => x[1].toLowerCase());
        if (skip === null && (tag === "script" || tag === "style" || named.includes("data-field"))) skip = stack.length;
        if (tag === "script" || tag === "style") {
          const close = html.toLowerCase().indexOf("</" + tag, re.lastIndex);
          re.lastIndex = close < 0 ? html.length : close;
        }
      } else if (m[0][0] !== "<" || m[0] === "<") {
        if (skip === null) {
          const node = unescapeHtml(m[0]).replace(/[\x20\t\n\r\f\v\u00a0\u202f]+/g, " ").replace(/^ +| +$/g, "");
          if (node) nodes.push(node);
        }
      }
    }
    return nodes;
  }

  function fingerprint(spec, kind, brand, brandHash, media) {
    const payload = { kind, post: pick(spec, kind) }, slides = spec.slides || [];
    if (kind === "script") {
      payload.slides = slides.map(s => Object.assign(pick(s, "scriptSlide"), {
        literals: s.free?.html ? freeText(s.free.html) : []
      }));
    }
    if (kind === "design") {
      const cover = slides.find(s => s.type === "cover" || s.type === "poster") || slides[0];
      Object.assign(payload, {
        slides: slides.map(s => pick(s, "designSlide")), cover: pick(cover, "coverSlide"),
        hasFigure: slides.some(s => Boolean(s.number?.value)), assets: (spec.assets || []).map(a => pick(a, "asset")),
        brand: brand === undefined ? brandHash || null : brandKey(brand), media: media || {}
      });
    }
    return C.hash(payload);
  }

  function stamp(spec, kind, at, via, brand, media) {
    const result = { at, rev: spec.rev, via, fingerprint: fingerprint(spec, kind, brand, null, media) };
    if (kind === "design") {
      const key = brandKey(brand);
      if (key) result.brandFingerprint = key;
      if (media && Object.keys(media).length) result.mediaDigests = media;
    }
    return result;
  }
  function matches(spec, kind, mark, brand, media) {
    if (!mark?.at) return false;
    if (!mark.fingerprint) return !mark.via;
    // Bytes this runtime cannot read (a hosted picture after a reload, a clip the page never sees) keep the digest the approval stored.
    const stored = mark.mediaDigests || {}, seen = Object.fromEntries(Object.keys(stored).map(k => [k, media && k in media ? media[k] : stored[k]]));
    return mark.fingerprint === fingerprint(spec, kind, brand, mark.brandFingerprint, seen);
  }
  function reconcile(previous, next, brand, media) {
    const result = Object.assign({}, next), marks = Object.assign({}, next.approvals);
    const layout = previous.frozen || ["ready", "exported"].includes(previous.checkpoint);
    for (const kind of ["angle", "script", "design"]) {
      const mark = marks[kind];
      if (!mark && !(kind === "design" && layout)) continue;
      const changed = mark?.fingerprint ? !matches(next, kind, mark, brand, media) :
        fingerprint(previous, kind) !== fingerprint(next, kind);
      if (!changed) continue;
      delete marks[kind];
      if (mark?.fingerprint) pending(result, kind, true);
      if (kind === "design") {
        delete result.frozen;
        if (next.style?.resolvedHash) {
          result.style = Object.assign({}, next.style);
          delete result.style.resolvedHash;
        }
        if (["ready", "exported"].includes(result.checkpoint)) result.checkpoint = "design";
      }
      if (kind === "script" && next.mode === "guided") result.checkpoint = "script";
    }
    if (next.approvals) result.approvals = marks;
    return result;
  }
  /* A tool (not the Studio) rewrote the spec file. Words or look moved: the revision goes up and the approvals follow the change. */
  function afterTool(previous, next, brand) {
    if (!["script", "design"].some(kind => fingerprint(previous, kind) !== fingerprint(next, kind))) return next;
    const result = JSON.parse(JSON.stringify(next));
    if (result.rev === previous.rev) {
      result.rev = (previous.rev || 0) + 1;
      result.meta = Object.assign({}, result.meta, { updatedAt: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"), updatedBy: "tool" });
    }
    return reconcile(previous, result, brand, undefined);
  }
  function pending(spec, kind, on) {
    const list = new Set(spec.ext?.reviewPending || []);
    if (on) list.add(kind); else list.delete(kind);
    spec.ext = Object.assign({}, spec.ext);
    if (list.size) spec.ext.reviewPending = Array.from(list);
    else delete spec.ext.reviewPending;
  }

  const digests = new Map();
  /* Hosted pictures are read once before the design is approved, so the stamp covers their real bytes. */
  async function hydrate(spec, load) {
    for (const a of spec.assets || []) {
      if (!a.ref?.startsWith("asset:") || digests.has(a.ref)) continue;
      try { await registerMedia(a.ref, await load(a.ref.slice(6))); } catch (_) { /* approving then asks for the bytes */ }
    }
  }
  function mediaFor(spec) {
    const names = (spec.assets || []).map(a => a.ref).filter(ref => ref?.startsWith("asset:"));
    const clip = spec.cover?.motion?.clip?.file;
    if (clip) names.push("clip:" + clip);
    return Object.fromEntries(names.filter(name => digests.has(name)).map(name => [name, digests.get(name)]));
  }
  async function registerMedia(name, blob) {
    const bytes = await blob.arrayBuffer(), hash = await crypto.subtle.digest("SHA-256", bytes);
    const digest = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
    digests.set(name, digest);
    return digest;
  }
  function studioEdit(previous, next, brand, origin) {
    const media = mediaFor(next);
    if (origin !== "approve") return reconcile(previous, next, brand, media);
    const result = Object.assign({}, next, { approvals: Object.assign({}, next.approvals) });
    for (const kind of ["script", "design"]) {
      const mark = next.approvals?.[kind];
      if (!mark || mark === previous.approvals?.[kind]) continue;
      result.approvals[kind] = stamp(next, kind, mark.at, "studio", brand, media);
      pending(result, kind, false);
    }
    return result;
  }
  const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  function unbase64(text) {
    const clean = text.replace(/[^A-Za-z0-9+/]/g, ""), out = [];
    let bits = 0, acc = 0;
    for (let i = 0; i < clean.length; i++) {
      acc = (acc << 6) | B64.indexOf(clean[i]); bits += 6;
      if (bits >= 8) { bits -= 8; out.push((acc >> bits) & 255); acc &= (1 << bits) - 1; }
    }
    return Uint8Array.from(out);
  }
  /* The bytes of an embedded picture, hashed the same way in every runtime. Hosted pictures are hashed when the Studio has read them. */
  function imageHash(asset) {
    if (!asset?.ref) return null;
    if (asset.ref.startsWith("asset:")) return digests.get(asset.ref) || null;
    const match = /^data:image\/[^,]+;base64,(.+)$/i.exec(asset.ref);
    return match ? C.hashBytes(unbase64(match[1])) : null;
  }
  /* A «no text inside» check stands for the bytes it was given for. A check without a hash is an older one and stands. When the bytes
   * cannot be read here, the digest registered at upload (the design approval's mediaDigests) stands in; with neither, "unbound". */
  function holds(asset, check, stored) {
    if (!check || check.textChecked !== true) return false;
    if (!check.bytesHash) return true;
    const now = imageHash(asset) || (asset?.ref && stored && stored[asset.ref]) || null;
    return now === null ? "unbound" : now === check.bytesHash;
  }
  CS.core.approval = { freeText, fingerprint, matches, stamp, reconcile, afterTool, studioEdit, registerMedia, hydrate, mediaFor, imageHash, holds, reviewed: holds };
})();
})();
