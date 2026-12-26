/*! Carousel Studio runtime chunk cs-approval.js · cs-3.0.0 · Apache-2.0 */
(function () {
  "use strict";
  var CS = (window.CS = window.CS || {});
const approvalInputs = {"angle":["brief.topic","angle","intent","awareness","contentType","architecture"],"script":["hook.cover","hook.text","captionPack"],"scriptSlide":["kicker","headline","sub","title","body","bridge","attribution","bullets","sides","number.value","number.unit","cta.text","items.title","items.text","items.value","demo.lines.text","demo.caption","visual.anchor.captions","visual.anchor.word","visual.anchor.unit","visual.anchor.chart.values.label","visual.anchor.mock.title","visual.anchor.mock.lines.text","visual.anchor.mock.items","visual.anchor.mock.caption","visual.anchor.mock.stamp"],"design":["id","brand.slug","format","canvas","locale","cover","architecture","brief.topic","angle.title","hook.family","hook.cover","hook.text","ext.coverSymbol","captionPack.firstLine","style.presetId","style.occasionId","style.occasionGreeting","style.occasionMoment","style.overrides","style.metaLabel","style.footerAvatarAssetId","style.visualMode","style.planV","style.world","style.motif","style.rail","style.thread","style.panorama","frozen.engine","frozen.tokensHash","frozen.lines","frozen.sizes","frozen.visual"],"designIdentity":["style.identity"],"designSlide":["id","n","type","variant","ord","kashidaWord","overrides","visual","free","media","cta.kind","cta.assetId","items.icon","items.hi","items.mark","demo.lines.kind"],"coverSlide":["kicker","headline","sub"],"asset":["id","kind","ref","mime","width","height","mirror"],"assetShot":["shot.kind","shot.zoomOf","shot.steps","shot.callouts.id","shot.callouts.kind","shot.callouts.at","shot.callouts.n","shot.callouts.zoom"],"brand":["handle","name","visual","ext.savedLook.palette.accent"]};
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
  // A snapshot hash identifies the full source. 2.0 design marks hash a different, smaller group of fields.
  // Use the corresponding full design key only while the editable projection still has its built value.
  function brandKey(brand, hash) {
    const cfg = CS.core.publicPage?.config;
    if (brand === undefined) return cfg && hash === cfg.brandHash ? cfg.designBrandHash : hash || null;
    const key = brand && Object.keys(brand).length ? C.hash(pick(brand, "brand")) : null;
    return cfg && key === cfg.pageBrandHash ? cfg.designBrandHash : key;
  }

  function designHash(spec, payload) {
    const page = CS.core.publicPage, source = page?.config.assetSource;
    if (!source || page.id !== spec.id) return C.hash(payload);
    // "assets" sorts first in the canonical 2.0 payload. Continue the original byte stream after its last
    // asset, before the closing bracket. A new upload appends, while a changed picture invalidates the prefix.
    const n = source.slots.length;
    if (C.hash(payload.assets.slice(0, n)) !== source.page) return C.hash(payload);
    const added = payload.assets.slice(n).map(C.canonicalJSON);
    const suffix = (added.length && source.count ? "," : "") + added.join(",") + "],";
    const rest = Object.assign({}, payload);
    delete rest.assets;
    return C.fnv1a64(suffix + C.canonicalJSON(rest).slice(1), source.prefix);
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

  /* What the creator has not been shown: team additions to his script, source caveats and the team's decisions on claims. The twin of
   * claims.unpresented in _cs/claims.py; the conformance test runs both on the same cases. */
  const DIG = { "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9" };
  function fold(t) {
    return String(t).normalize("NFC").replace(/[ً-ٰٟـ]/g, "").replace(/[٠-٩۰-۹]/g, d => DIG[d])
      .replace(/\p{P}/gu, "").split(/\s+/).filter(Boolean).join(" ");
  }
  function textFields(spec) {
    const out = [], T = CS.core.text;
    (spec.slides || []).forEach(s => {
      if (!s || typeof s !== "object") return;
      const id = s.id || "s00";
      ["kicker", "headline", "title"].forEach(f => out.push([id + "." + f, s[f]]));
      if (s.number && typeof s.number === "object" && s.number.value != null && s.number.value !== "") {
        out.push([id + ".number", s.number.value + (s.number.unit ? " " + s.number.unit : "")]);
      }
      ["sub", "body"].forEach(f => out.push([id + "." + f, s[f]]));
      (s.bullets || []).forEach((b, i) => out.push([id + ".bullets." + i, b]));
      (s.sides || []).forEach((x, i) => { if (x && typeof x === "object") out.push([id + ".sides." + i, x.text]); });
      out.push([id + ".attribution", s.attribution]);
      if (s.cta && typeof s.cta === "object") out.push([id + ".cta", s.cta.text]);
      if (T.visualFields) T.visualFields(s).forEach(f => out.push([id + "." + f[0], f[1]]));
    });
    const pack = spec.captionPack;
    if (pack && typeof pack === "object") ["firstLine", "keywordLine", "body", "cta"].forEach(k => out.push(["caption." + k, pack[k]]));
    return out.filter(([, v]) => typeof v === "string" && v.trim());
  }
  function sentences(spec) {
    const out = [];
    textFields(spec).forEach(([where, text]) => {
      CS.core.text.stripMarkup(text).trim().split(/(?<=[.!?؟۔…])\s+|\n+/).forEach(sentence => {
        const folded = fold(sentence);
        if (folded) out.push({ where, text: sentence.split(/\s+/).filter(Boolean).join(" "), key: C.hash(folded).slice(0, 8) });
      });
    });
    return out;
  }
  function additions(spec) {
    const ext = spec.ext || {}, words = ext.scriptImport && ext.scriptImport.words;
    return ext.source === "creator-script" && words ? sentences(spec).filter(s => !words.includes(s.key)) : [];
  }
  const caveatKey = c => c.id + ":" + C.hash(c.caveat).slice(0, 8);
  const decisionKey = c => [c.id, c.decidedAt || "", c.status, c.review].join(":");
  const claimRows = spec => (spec.claims || []).filter(c => c && typeof c === "object");
  const teamDecisions = spec => claimRows(spec).filter(c => c.decidedBy === "team" && c.reason !== "legacy");
  const caveated = spec => claimRows(spec).filter(c => c.caveat && c.review !== "dismissed");
  function unpresented(spec) {
    const shown = (spec.ext || {}).claimsPresented || {}, has = (list, k) => (list || []).includes(k);
    return {
      added: additions(spec).filter(s => !has(shown.added, s.key)),
      caveats: caveated(spec).filter(c => !has(shown.caveats, caveatKey(c))),
      decided: teamDecisions(spec).filter(c => !has(shown.decided, decisionKey(c)))
    };
  }
  /* The marking half of `claim present`: the creator has now been shown what the team added, every caveat and every team decision. The twin of
   * claims.present in _cs/claims.py; it returns a new spec and changes nothing the script fingerprint reads. */
  function present(spec) {
    const shown = (spec.ext || {}).claimsPresented || { added: [], caveats: [] };
    const keys = list => Array.from(new Set(list)).sort();
    const marked = Object.assign({}, shown, {
      added: keys(additions(spec).map(s => s.key)), caveats: keys(caveated(spec).map(caveatKey)), decided: keys(teamDecisions(spec).map(decisionKey))
    });
    return Object.assign({}, spec, { ext: Object.assign({}, spec.ext, { claimsPresented: marked }) });
  }
  /* The creator's own decision on one claim: exactly the fields `spec_edit.py claim attest --creator` writes (CONTRACT 8.4). A source and a
   * caveat that came with the claim stay; a reason the team gave goes. `words` is what he confirmed, `at` the time as the tools write it. */
  function attest(spec, ref, words, at) {
    if (!claimRows(spec).some(c => c.id === ref)) throw new Error("unknown claim " + ref + "; list them with: claim list");
    const claims = (spec.claims || []).map(c => {
      if (!c || c.id !== ref) return c;
      const row = Object.assign({}, c, { status: "creator-word", review: "confirmed", creatorWords: words, decidedBy: "creator", decidedAt: at });
      delete row.reason;
      return row;
    });
    return Object.assign({}, spec, { claims });
  }

  function fingerprint(spec, kind, brand, brandHash, media) {
    const payload = { kind, post: pick(spec, kind) }, slides = spec.slides || [];
    if (kind === "script") {
      payload.slides = slides.map(s => Object.assign(pick(s, "scriptSlide"), {
        literals: s.free?.html ? freeText(s.free.html) : []
      }));
    }
    if (kind === "design") {
      if (spec.style?.identity) Object.assign(payload.post, pick(spec, "designIdentity"));   // only a post that carries one: a design approved before 2.1 keeps its fingerprint
      const cover = slides.find(s => s.type === "cover" || s.type === "poster") || slides[0];
      Object.assign(payload, {
        slides: slides.map(s => pick(s, "designSlide")), cover: pick(cover, "coverSlide"),
        hasFigure: slides.some(s => Boolean(s.number?.value)), assets: (spec.assets || []).map(a => a && a.shot ? Object.assign(pick(a, "asset"), pick(a, "assetShot")) : pick(a, "asset")),
        brand: brandKey(brand, brandHash), media: media || {}
      });
      return designHash(spec, payload);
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
  async function loadHostedMedia(id) {
    const response = await fetch("/_blob/" + id);
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.blob();
  }
  /* Hosted pictures are read once before the design is approved, so the stamp covers their real bytes. */
  async function hydrate(spec, load = loadHostedMedia) {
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
    const hash = match ? C.hashBytes(unbase64(match[1])) : null;
    const pair = CS.core.publicPage?.config.assetSource?.images[asset.id];
    return pair && hash === pair[0] ? pair[1] : hash;
  }
  /* A «no text inside» check stands for the bytes it was given for. A check without a hash is an older one and stands. When the bytes
   * cannot be read here, the digest registered at upload (the design approval's mediaDigests) stands in; with neither, "unbound". */
  /* The one place that decides which picture is a screenshot. A screenshot is a real capture that a creator supplied or that Claude took in
   * a browser the creator connected: it has text inside by nature, so the no-text check does not apply to it. It needs a complete shot record, the fingerprint of its
   * prepared bytes (a hand-written record on another picture fails) and is never flagged as AI-made; the original files are verified by the tools
   * that can read them (shots.mjs, spec_edit approve). The twin of is_screenshot in _cs/approval.py (tested against each other). */
  function isScreenshot(asset) {
    const s = asset && asset.shot, o = s && typeof s === "object" && !Array.isArray(s) ? s.original : null;
    return !!(s && s.v === 1 && s.kind === "screenshot" && asset.kind === "image" && asset.aiGenerated === false &&
      s.source && (s.source.by === "creator" || s.source.by === "captured") && o && /^[a-f0-9]{64}$/.test(o.sha256 || "") &&
      /^[a-f0-9]{16}$/.test((s.output || {}).hash || "") && imageHash(asset) === s.output.hash);
  }
  function holds(asset, check, stored) {
    if (isScreenshot(asset)) return true;
    if (!check || check.textChecked !== true) return false;
    if (!check.bytesHash) return true;
    const now = imageHash(asset) || (asset?.ref && stored && stored[asset.ref]) || null;
    return now === null ? "unbound" : now === check.bytesHash;
  }
  CS.core.approval = { freeText, unpresented, additions, present, attest, textFields, fold, fingerprint, matches, stamp, reconcile, afterTool, studioEdit, registerMedia, hydrate, mediaFor, imageHash, holds, isScreenshot, reviewed: holds };
})();
})();
