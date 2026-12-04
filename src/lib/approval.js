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
  function fingerprint(spec, kind, brand, brandHash, media) {
    const payload = { kind, post: pick(spec, kind) }, slides = spec.slides || [];
    if (kind === "script") {
      payload.slides = slides.map(s => Object.assign(pick(s, "scriptSlide"), {
        literals: s.free?.html ? CS.visual.free.literals(s.free.html) : []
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
    return mark.fingerprint === fingerprint(spec, kind, brand, mark.brandFingerprint,
      media === undefined ? mark.mediaDigests : media);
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
      if (kind === "design" && missingMedia(next, media)) {
        throw new CS.CSError("E_USAGE", "Attach the reviewed media bytes before approving the design.");
      }
      result.approvals[kind] = stamp(next, kind, mark.at, "studio", brand, media);
      pending(result, kind, false);
    }
    return result;
  }
  function missingMedia(spec, media) {
    return (spec.assets || []).some(a => a.ref?.startsWith("asset:") && !media[a.ref]) ||
      (spec.cover?.motion?.clip?.file && !media["clip:" + spec.cover.motion.clip.file]);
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
  /* A reviewed «no text inside» check still stands: an old check without a hash is kept, a hashed one needs the same bytes. */
  function holds(asset, check) {
    if (!check || check.textChecked !== true) return false;
    const now = check.bytesHash ? imageHash(asset) : null;
    return !check.bytesHash || now === null || now === check.bytesHash;
  }
  CS.core.approval = { fingerprint, matches, stamp, reconcile, afterTool, studioEdit, registerMedia, hydrate, mediaFor, imageHash, holds, reviewed: holds };
})();
