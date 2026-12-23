(function () {
var U = CS.ui._;
var guardAsync = U.guardAsync;
var serializeSource = CS.ui.serializeSource;
/* brandbook/exportflow.js · the export operations behind the Export screen: publishing kit, single files and the progress state.
 * Everything is derived from the spec by CS.export; the Studio only gates, reports progress and saves. */

var EXPORT_ERRORS = ["E_ENCODER_UNSUPPORTED", "E_DEP_LOAD", "E_PAINT_TAINTED", "E_PAINT_UNSUPPORTED", "E_FONT_MISSING", "E_FIT_OVERFLOW"];
var PROGRESS_KEYS = { prepare: "prepare", frames: "mp4", video: "documents", mp4: "mp4", slides: "png", pdf: "documents", qa: "checks", zip: "archive", kit: "kit" };


/**
 * What the kit holds, in plain words and judged only by what the export itself measured (no check of its own): the slides, the cover video, the caption and the alt text.
 * Wording and order follow the pre-publish card (data/publish-card.json: slides-count, video-missing, video-bad, caption-missing, alt-missing). A failed item
 * carries what to do; a cover video that does not loop also carries the one-tap way out, the still cover.
 * -> { ok, items: [{ id, ok, text, fix, action }] }
 */
function kitSummary(spec, kit, o) {
  o = o || {};
  var files = (kit && kit.files) || [], skipped = (kit && kit.skipped) || [], results = (kit && kit.report && kit.report.results) || [], items = [];
  var motion = spec.cover && spec.cover.motion, wantsVideo = o.video !== false && !!(motion && (motion.clip || motion.recipe !== "none") && spec.format !== "single" && spec.compat?.mp4 !== "off");
  var pngs = files.filter(function (f) { return /^3x4\/.+\.png$/.test(f.path); }), crops = files.filter(function (f) { return /^4x5\/.+\.jpe?g$/.test(f.path); });
  var want = (spec.slides || []).length, size = function (f) { return f && f.w ? f.w + "×" + f.h : ""; };
  var slidesOk = pngs.length === want && want > 0;
  items.push({ id: "slides", ok: slidesOk, text: slidesOk ? t("export.made.slides", { n: want, size: size(pngs[0]) }) + (crops.length ? t("export.made.slides.crop", { size: size(crops[0]) }) : "") :
    t("export.made.slides.bad", { want: want, have: pngs.length }), fix: slidesOk ? "" : t("export.made.fix.redo") });
  var video = files.filter(function (f) { return f.path === "3x4/01-cover.mp4"; })[0];
  var bad = results.filter(function (r) { return /^V1\./.test(r.rule || "") && r.sev === "BLOCK" && !r.overridden; });
  if (!wantsVideo) items.push({ id: "video", ok: true, off: true, text: t("export.made.video.off") });
  else if (!video || skipped.some(function (k) { return k.path === "3x4/01-cover.mp4"; })) items.push({ id: "video", ok: false, text: t("export.made.video.missing"), fix: t("export.made.fix.video"), action: "still" });
  else if (bad.length) items.push({ id: "video", ok: false, text: t("export.made.video.bad", { why: o.finding ? o.finding(bad[0]) : msgOf(bad[0].msg) }), fix: t("export.made.fix.video"), action: "still" });
  else items.push({ id: "video", ok: true, caution: unmeasured(kit), text: t(fileChecked(kit) ? "export.made.video.ok" : "export.made.video.made") });   // a file that could not be read back is drawn as a caution, not as a green line
  var caption = kitText("caption", spec), alt = kitText("alt", spec).replace(/^\d+:/gm, "").trim();   // the text the kit writes into caption.txt and alt-text.txt (alt-text.txt labels each line)
  items.push({ id: "caption", ok: !!caption, text: caption ? t("export.made.caption", { chars: Array.from(caption).length }) : t("export.made.caption.bad"), fix: caption ? "" : t("export.made.fix.caption") });
  items.push({ id: "alt", ok: !!alt, text: alt ? t("export.made.alt") : t("export.made.alt.bad"), fix: alt ? "" : t("export.made.fix.alt") });
  var ok = items.every(function (x) { return x.ok; });
  return { ok: ok, caution: ok && items.some(function (x) { return x.caution; }), items: items };   // caution: the kit is fit to download, but a line could not be proven (the header says so instead of the green tick)
}

/** The text of one of the kit's text files (CS.export.text.caption or .alt), exactly as the kit writes it; empty when it is empty or cannot be made. */
function kitText(name, spec) {
  try { return new TextDecoder().decode(CS.export.text[name](spec).bytes).trim(); } catch (e) { return ""; }
}

/** Was the cover video measured from the encoded file itself (its first frame decoded and compared with the poster)? Only then may the card say it was checked. */
function fileChecked(kit) {
  var infos = (kit && kit.video) || [];
  return infos.length > 0 && infos.every(function (v) { return v.loop && v.loop.source === "file" && !v.loop.jpegUnread; });
}

/** Did the exporter try to measure the encoded file and fail (it fell back to the numbers of the painted canvas, or the 4:5 file's reading against its JPEG failed)? */
function unmeasured(kit) {
  return ((kit && kit.video) || []).some(function (v) { return v.loop && (v.loop.source === "canvas" || v.loop.jpegUnread); });
}

function attachExport(ctx) {
  var videoChosen = false;
  function wantsVideo() {
    var spec = ctx.spec, motion = spec.cover?.motion;
    return !(ctx.config && ctx.config.stillCover) && !!(motion && (motion.clip || motion.recipe !== "none") && spec.format !== "single" && spec.compat?.mp4 !== "off");
  }
  ctx.exp = { running: false, done: 0, total: 0, label: "", ctrl: null, last: null, caps: null,
    options: { video: wantsVideo(), variants4x5: true, pdf: true, source: false } };
  function note(progress) { ctx.bus.emit("export", { progress: !!progress }); }
  function outcome(extra) { return Object.assign({ at: Date.now(), saved: [], declined: [], failed: [], skipped: [] }, extra); }
  function refused(reason) { return { mode: "downloads", saved: [], declined: [], failed: [{ name: "kit", error: reason }] }; }

  function exportCtx(signal) {
    return {
      brand: ctx.brand, assets: ctx.assets, dialect: U.dialect(), signal: signal,
      sourceHtml: function () { return serializeSource(); },
      onProgress: function (p) {
        ctx.exp.done = p.done; ctx.exp.total = p.total;
        ctx.exp.label = t("export.job." + (PROGRESS_KEYS[p.label] || PROGRESS_KEYS[p.job] || "kit"));
        note(true);
      }
    };
  }

  ctx.exportCaps = function () {
    if (!ctx.exp.caps) ctx.exp.caps = guardAsync("export.capabilities", function () { return CS.export.capabilities(); }, null).then(function (c) {
      ctx.exp.capsValue = c; ctx.exp.capsChecked = true; note(); return c;
    });
    return ctx.exp.caps;
  };

  ctx.deliveryMode = function () {
    if (ctx.caps.downloads) return "host";
    var anchor = "download" in document.createElement("a") && typeof URL !== "undefined" && typeof URL.createObjectURL === "function";
    try {
      var frame = window.frameElement;
      if (frame && frame.hasAttribute("sandbox") && !frame.sandbox.contains("allow-downloads")) anchor = false;
    } catch (e) { /* An isolated host may hide its frame. The browser handles the download request. */ }
    if (anchor) return "browser";
    if (ctx.exp.capsValue?.webShareFiles) return "share";
    return !ctx.exp.capsChecked || (ctx.caps.downloads === null && window.claude) ? "pending" : "none";
  };

  ctx.videoIssue = function () {
    var sp = ctx.spec, m = sp.cover && sp.cover.motion, caps = ctx.exp.capsValue;
    if (m?.clip && !CS.export.mp4?.clip?.hasFile(m.clip.file)) return "clip";
    if (ctx.config && ctx.config.stillCover || sp.format === "single" || !m || (!m.clip && m.recipe === "none") || sp.compat?.mp4 === "off") return "motion";
    if (!m.clip && m.source === "external") return "external";
    if (caps && (caps.videoEncoder === false || caps.h264 === false)) return m.clip ? "clip-encoder" : "encoder";
    return "";
  };

  ctx.exportReadiness = function (options) {
    var sp = ctx.spec, approvals = sp.approvals || {}, opts = options || ctx.exp.options;
    var script = !!approvals.script;
    var design = U.designApproval(ctx).ok;
    var blockers = ctx.blockers().filter(function (r) { return opts.video !== false || !(/^V1\./.test(r.rule || "") || /\.mp4$/.test(r.el || "")); }), delivery = ctx.deliveryMode(), video = ctx.videoIssue();
    var pending = ctx.qa.running || ctx.qa.stale || !ctx.qa.all;
    var reason = !script ? "script" : !design ? "design" : blockers.length ? "blocked" : ctx.qa.failed ? "qa-failed" :
      pending || !ctx.exp.capsChecked || delivery === "pending" ? "checking" : delivery === "none" ? "delivery" :
      (opts.video || sp.cover?.motion?.clip) && video ? video : "";
    return { ok: !reason, reason: reason, script: script, design: design, blockers: blockers, delivery: delivery, pending: pending, video: video };
  };

  function clearFiles() {
    ctx.qa.fileFindings = [];
    ctx.exp.prepared = null; ctx.exp.made = null; ctx.exp.fileLoop = null;
    if (ctx.exp.last?.reason === "ready-to-share") ctx.exp.last = null;
  }

  ctx.setExportOption = function (key, on) {
    if (ctx.exp.running || ctx.exp.options[key] === on) return;
    if (key === "video") videoChosen = true;
    ctx.exp.options[key] = on; clearFiles(); ctx.bus.emit("qa", { kind: "options" }); note();
  };
  ctx.bus.on("spec", function (d) {
    if (!videoChosen) ctx.exp.options.video = wantsVideo();
    if ((d.origin === "qa" && !d.layout) || d.origin === "export" || d.origin === "save") return;
    clearFiles();
  });

  /** Retain the last refusal, error or cancellation when the progress indicator disappears. */
  async function job(label, fn) {
    if (ctx.exp.running) return null;
    var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
    ctx.exp.running = true; ctx.exp.ctrl = ctrl; ctx.exp.done = 0; ctx.exp.total = 0; ctx.exp.label = label;
    ctx.exp.last = null; ctx.exp.prepared = null; ctx.exp.made = null; ctx.exp.fileLoop = null; note();
    try {
      return await fn(exportCtx(ctrl && ctrl.signal), ctrl && ctrl.signal);
    } catch (e) {
      var code = e && e.code;
      ctx.exp.last = outcome({ reason: code === "E_ABORTED" ? "cancelled" : EXPORT_ERRORS.indexOf(code) >= 0 ? code : "error", code: code });
      if (code !== "E_ABORTED") { reportError("export", e); CS.emit("cs:export-error", { code: code || "E_USAGE", message: String((e && e.message) || e) }); }
      return null;
    } finally {
      ctx.exp.running = false; ctx.exp.ctrl = null; note();
    }
  }

  ctx.cancelExport = function () { if (ctx.exp.ctrl) ctx.exp.ctrl.abort(); };

  async function saveFiles(files, mode, skipped, onSaved) {
    var res = await CS.export.save(files, { mode: mode, onStatus: function () { ctx.exp.label = t("export.job.save"); note(true); } });
    ctx.exp.last = outcome(Object.assign({}, res, { skipped: skipped || [] }));
    if ((res.saved || []).length) {
      toast(t(res.mode === "anchor" ? "export.download-requested" : "export.saved", { n: res.saved.length }), "ok");
      if (onSaved) onSaved();
    }
    CS.emit("cs:export-done", { files: files.map(function (f) { return { path: f.path || f.name, bytes: f.bytes ? f.bytes.length : 0 }; }) });
    note(); return res;
  }

  async function deliver(files, saveOpts, skipped, onSaved) {
    var list = Array.isArray(files) ? files : [files], mode = saveOpts?.mode || "auto";
    if (ctx.deliveryMode() === "share" || (mode === "share" && ctx.exp.capsValue?.webShareFiles)) {
      // Encoding can outlast a user gesture. The share sheet opens on a fresh tap after the files are ready.
      ctx.exp.prepared = { list: list, skipped: skipped, onSaved: onSaved };
      ctx.exp.last = outcome({ reason: "ready-to-share" }); note();
      return { mode: "share", saved: [], declined: [], failed: [] };
    }
    return saveFiles(list, mode, skipped, onSaved);
  }
  ctx.sharePrepared = function () {
    var p = ctx.exp.prepared;
    if (p) return job(t("export.job.save"), function () { return saveFiles(p.list, "share", p.skipped, p.onSaved); });
  };

  /** The public controller and the button use exactly the same explicit approvals and findings. */
  ctx.exportKit = async function (options) {
    var opts = Object.assign({}, ctx.exp.options, options || {});
    if (ctx.exp.running) return refused("busy");
    return await job(t("export.job.kit"), async function (ectx, signal) {
      var state = ctx.exportReadiness(opts);
      if (state.script && state.design) {
        await ctx.exportCaps();
        if (state.pending) await ctx.runQa();
        state = ctx.exportReadiness(opts);
      }
      if (!state.ok) {
        ctx.exp.last = outcome({ reason: "preflight" });
        return refused(state.reason);
      }
      var spec = ctx.spec, generation = ctx.qa.generation;
      var kit = await CS.export.kit(spec, ectx, Object.assign({}, opts, { zip: true, dialect: U.dialect(), onProgress: ectx.onProgress, signal: signal }));
      if (signal?.aborted) throw new CS.CSError("E_ABORTED", "cancelled");
      if (ctx.qa.generation !== generation) { ctx.exp.last = outcome({ reason: "changed" }); return refused("changed"); }
      if (!kit?.report || !Array.isArray(kit.report.results)) {
        ctx.exp.last = outcome({ reason: "qa-failed" }); return refused("qa-failed");
      }
      var blocks = kit.report.results.filter(function (r) { return r.sev === "BLOCK" && !r.overridden; });
      if (kit.report.status === "block" && !blocks.length) { ctx.exp.last = outcome({ reason: "qa-failed" }); return refused("qa-failed"); }
      ctx.qa.fileFindings = kit.report.results;
      ctx.exp.made = kitSummary(spec, kit, { video: opts.video, finding: ctx.findingText });
      ctx.exp.fileLoop = fileChecked(kit) ? { ok: !kit.report.results.some(function (r) { return r.rule === "V1.loop" && r.sev === "BLOCK" && !r.overridden; }), at: Date.now() } : null;   // what the Motion screen says about the loop after an export
      ctx.bus.emit("qa", { kind: "files" });
      if (blocks.length) {
        ctx.exp.last = outcome({ reason: "pack", blockers: blocks, skipped: kit.skipped || [] });
        return refused("export-qa");
      }
      ctx.exp.done = 0; ctx.exp.total = 0; ctx.exp.label = t("export.job.save"); note(true);
      return deliver(kit.zip ? [kit.zip] : kit.files, null, kit.skipped, function () {
        if (ctx.qa.generation !== generation) return;
        ctx.commit(function (sp) {
          return Object.assign({}, sp, { checkpoint: "exported", qa: { status: kit.report.status, runAt: kit.report.createdAt || isoNow(),
            engine: kit.report.engine || CS.version, results: kit.report.results.slice(0, 400) } });
        }, { layout: false, slides: [], origin: "export" });
      });
    }) || refused("export-failed");
  };

  /** Rerender a previously refused set of files, for example after reconnecting the video library. */
  ctx.retryFileChecks = function () {
    if (!ctx.exp.running && ctx.qa.fileFindings?.some(function (r) { return r.sev === "BLOCK" && !r.overridden; })) {
      clearFiles(); ctx.bus.emit("qa", { kind: "retry" }); return ctx.exportKit();
    }
  };

  /** Single-file exports: png | png-one | jpeg | mp4 | mp4-4x5 | pdf | source | text:<name> | photos. */
  ctx.exportFiles = async function (kind, o) {
    o = o || {};
    var spec = ctx.spec;
    return job(t("export.job." + kind.split(":")[0]), async function (ectx, signal) {
      await ctx.exportCaps();
      if (ctx.deliveryMode() === "none") { ctx.exp.last = outcome({ reason: "delivery" }); return null; }
      var files, saveOpts;
      if (kind === "png" || kind === "photos") {
        files = await CS.export.slides(spec, ectx, { format: "png", onProgress: ectx.onProgress, signal: signal });
        if (kind === "photos") {
          if (spec.cover && spec.cover.motion && spec.cover.motion.recipe !== "none" && o.video !== false) {
            try { files.unshift(await CS.export.cover(spec, ectx, { variant: "3x4", onProgress: ectx.onProgress, signal: signal })); }
            catch (e) { if (e && e.code === "E_ABORTED") throw e; toast(t("export.video.skipped"), "warn"); }
          }
          saveOpts = { mode: ctx.exp.capsValue?.webShareFiles ? "share" : "auto" };
        }
      } else if (kind === "png-one") files = await CS.export.slides(spec, ectx, { format: "png", only: [o.slideId || ctx.sel], onProgress: ectx.onProgress, signal: signal });
      else if (kind === "jpeg") files = await CS.export.slides(spec, ectx, { format: "jpeg4x5", onProgress: ectx.onProgress, signal: signal });
      else if (kind === "mp4") files = [await CS.export.cover(spec, ectx, { variant: "3x4", onProgress: ectx.onProgress, signal: signal })];
      else if (kind === "mp4-4x5") files = [await CS.export.cover(spec, ectx, { variant: "4x5", onProgress: ectx.onProgress, signal: signal })];
      else if (kind === "pdf") {
        var pages = await CS.export.slides(spec, ectx, { format: "png", onProgress: ectx.onProgress, signal: signal });
        files = [await CS.export.pdf(pages, { title: U.postTitle(spec) || "carousel" })];
      } else if (kind === "source") {
        var src = await CS.export.source(spec, ectx, { signal: signal, check: true });
        files = [CS.export.zip(src.files, { name: spec.id + "-source.zip", root: "carousel-source" })];
        if (src.skipped.length) toast(t("export.source.partial"), "warn");
      } else if (kind.indexOf("text:") === 0) {
        var name = kind.slice(5);
        var tx = CS.export.text;
        if (name === "caption") files = [tx.caption(spec)];
        else if (name === "hashtags") files = [tx.hashtags(spec)];
        else if (name === "slideCaptions") files = [tx.slideCaptions(spec)];
        else if (name === "alt") files = [tx.alt(spec)];
        else if (name === "postingGuide") files = [guideFile()];
        else throw new CS.CSError("E_USAGE", "unknown text export " + name);
      } else throw new CS.CSError("E_USAGE", "unknown export " + kind);
      return deliver(files, saveOpts);
    });
  };

  function guideFile() {
    var present = CS.export.kitFiles ? CS.export.kitFiles(ctx.spec, ctx.exp.options) : undefined;
    return CS.export.text.postingGuide(U.dialect(), { anyAi: ctx.anyAi(), present: present });
  }

  /** The posting guide as Markdown text (the Export screen renders it as cards). */
  ctx.postingGuideText = function () {
    var f = guard("export.text.postingGuide", guideFile, null);
    if (!f || !f.bytes) return "";
    try { return new TextDecoder("utf-8").decode(f.bytes); } catch (e) { return ""; }
  };
}

U.attachExport = attachExport;
U.kitSummary = kitSummary;
})();
