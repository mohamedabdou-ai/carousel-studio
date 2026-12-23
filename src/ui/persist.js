/* ui/persist.js · the hosted revision, its chat patch and the local recovery journal (CONTRACT 8.6). */

function stashKey(specId) { return "cs-stash:" + specId; }

function attachPersist(ctx) {
  var key = stashKey(ctx.spec.id);
  var stored = null;
  var pending = null;
  var deviceSave = null;
  ctx.draftDurable = true;

  function bumped(spec) {
    var current = Object.assign({}, spec, { rev: ctx.base.rev });
    if (CS.core.spec && CS.core.spec.bump) return CS.core.spec.bump(current, "studio");
    return Object.assign({}, current, { rev: ctx.base.rev + 1, meta: Object.assign({}, current.meta, { updatedAt: isoNow(), updatedBy: "studio" }) });
  }

  function changes(base, next) {
    return diffSpec(base, next).filter(function (op) { return op.op !== "test"; });
  }

  function forget() {
    // A second tab may already have written a newer draft.
    if (stored && local.get(key) === stored) local.del(key);
    session.del(key);
    stored = null;
  }

  ctx.deviceSavedAt = function () {
    return deviceSave && deviceSave.spec === ctx.spec && ctx.draftDurable ? deviceSave.at : null;
  };

  ctx.stash = function () {
    if (!ctx.dirty && !pending && !deviceSave) { forget(); ctx.draftDurable = true; return true; }
    var record = {
      v: 2, specId: ctx.spec.id, baseRev: ctx.base.rev, at: new Date().toISOString(),
      ops: changes(ctx.base, ctx.spec), savedAt: deviceSave && deviceSave.spec === ctx.spec ? deviceSave.at : null,
      ui: { screen: ctx.screen, tab: ctx.tab, sel: ctx.sel }
    };
    if (pending) {
      record.publication = { rev: pending.next.rev, at: pending.next.meta.updatedAt, after: changes(pending.submitted, ctx.spec) };
    }
    var raw = JSON.stringify(record);
    ctx.draftDurable = local.set(key, raw);
    if (ctx.draftDurable) { stored = raw; session.del(key); }
    else session.set(key, raw);
    return ctx.draftDurable;
  };

  ctx.bus.on("spec", function (d) {
    if (d.origin === "restore") return;
    if (deviceSave && d.quiet) deviceSave.spec = ctx.spec;
    else if (deviceSave && ctx.spec !== deviceSave.spec) deviceSave = null;
    ctx.stash();
  });

  ctx.flushActiveField = function () {
    var field = document.activeElement;
    if (field && ctx.root.contains(field) && (field.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(field.tagName))) field.blur();
  };

  ctx.restoreStash = async function () {
    stored = local.get(key, null);
    var legacy = session.get(key, null);
    function parse(raw) {
      try { var st = JSON.parse(raw); return st && st.specId === ctx.spec.id && Array.isArray(st.ops) ? st : null; }
      catch (e) { return null; }
    }
    var st = parse(stored), tab = parse(legacy);
    if (tab && (!st || Date.parse(tab.at) > Date.parse(st.at))) st = tab;
    if (!st) return;
    var published = st.publication;
    var ours = ctx.spec.meta && ctx.spec.meta.updatedBy === "studio" &&
      (published ? published.rev === ctx.spec.rev && published.at === ctx.spec.meta.updatedAt : st.nextRev === ctx.spec.rev);
    var ops = ours ? (published && published.after || []) : st.ops;
    if (!ours && ctx.spec.rev !== st.baseRev) {
      if (!ops.length) return;
      var yes = await dialog({
        title: t("save.conflict.title"), body: t("save.conflict.text"),
        actions: [{ label: t("save.conflict.drop"), value: false, kind: "ghost" }, { label: t("save.conflict.restore"), value: true, kind: "primary" }]
      });
      if (yes === false) forget();
      if (!yes) return;
    }
    // v1's pending publish also journalled the revision metadata. The embedded document owns that metadata.
    var content = ops.filter(function (op) { return !/^\/(rev|meta)(\/|$)/.test(op.path); });
    if (content.length) {
      var next = guard("patch.apply", function () { return CS.core.patch.apply(ctx.spec, content); }, null);
      if (!next) {
        var original = patchEnvelope({ id: st.specId, rev: st.baseRev }, content);
        await showManualCopy(t("save.patch.label"), JSON.stringify(original), t("save.conflict.failed"));
        return;
      }
      ctx.commit(function () { return next; }, { origin: "restore", layout: false, structure: true });
      ctx.qa.stale = true;
    }
    if (!ours && st.savedAt && st.baseRev === ctx.base.rev) deviceSave = { spec: ctx.spec, at: st.savedAt };
    if (st.ui && (content.length || ours || deviceSave)) {
      if (st.ui.sel && ctx.slide(st.ui.sel)) ctx.select(st.ui.sel, { origin: "restore" });
      if (["style", "text", "visual", "slide"].indexOf(st.ui.tab) >= 0) ctx.setTab(st.ui.tab);
      if (SCREENS.some(function (s) { return s.id === st.ui.screen; })) ctx.go(st.ui.screen);
    }
    ctx.stash();
    ctx.bus.emit("busy");
    if (ours) CS.emit("cs:save-result", { ok: true, mode: "publish", rev: ctx.base.rev });
    else if (content.length && !deviceSave) toast(t("save.restored"), "info");
  };

  function envelope(next) {
    var ops = changes(ctx.base, next), source = ctx.config.assetSource;
    // The local spec retains its full registry. Remap only the outgoing patch, never the page's recovery journal.
    if (source) ops = ops.filter(function (op) {
      var m = /^\/assets\/(\d+)(.*)$/.exec(op.path);
      if (!m) return true;
      var i = Number(m[1]), slot = i < source.slots.length ? source.slots[i] : source.count + i - source.slots.length;
      if (slot === null) return false;
      op.path = "/assets/" + slot + m[2];
      return true;
    });
    return JSON.stringify(patchEnvelope(ctx.base, ops));
  }

  async function copyForChat(text) {
    var copied = await copyText(text);
    if (copied) toast(t("save.paste"), "ok");
    else await showManualCopy(t("save.patch.label"), text, t("save.paste-manual"));
    return copied;
  }

  ctx.copyPatch = async function () {
    ctx.flushActiveField();
    var text = envelope(bumped(ctx.spec));
    await copyForChat(text);
    return text;
  };

  ctx.save = async function (reason) {
    reason = reason || "manual";
    if (ctx.busy.save) return { ok: false, mode: "publish", rev: ctx.spec.rev };
    ctx.flushActiveField();
    ctx.busy.save = true;
    ctx.bus.emit("busy");
    var submitted = ctx.spec;
    var next;
    var result = { ok: false, mode: "publish", rev: ctx.base.rev };
    try {
      next = bumped(submitted);
      CS.emit("cs:save-request", { spec: next, reason: reason });
      var pub = await useCap("publish");
      if (ctx.writer && pub && await canPublish()) {
        pending = { submitted: submitted, next: next };
        ctx.stash();
        try {
          await pub.publish(serializeForPublish(next));
          // The capability can resolve without a navigation. Keep edits made while it was awaiting the host.
          function atSavedRevision(snapshot) {
            return Object.assign({}, snapshot, { rev: next.rev, meta: Object.assign({}, snapshot.meta, {
              updatedAt: next.meta.updatedAt, updatedBy: next.meta.updatedBy
            }) });
          }
          ctx.base = clone(next);
          ctx.past = ctx.past.map(atSavedRevision);
          ctx.future = ctx.future.map(atSavedRevision);
          ctx.spec = ctx.spec === submitted ? next : atSavedRevision(ctx.spec);
          ctx.dirty = !same(ctx.spec, next);
          deviceSave = null;
          result = { ok: true, mode: "publish", rev: next.rev };
        } catch (e) {
          var code = e && e.code;
          if (code === "conflict") { result.conflict = true; toast(t("save.conflict.toast"), "warn"); }
          else if (["not_writer", "not_granted", "consent_required", "capability_disabled", "capability_removed", "not_declared"].indexOf(code) >= 0) ctx.writer = false;
          else { reportError("save", e); toast(t("save.failed"), "error"); }
        } finally { pending = null; ctx.stash(); }
      } else ctx.writer = false;
      if (!ctx.writer) {
        result = { ok: false, mode: "patch", rev: ctx.base.rev };
        if (reason !== "approve") {
          deviceSave = { spec: submitted, at: new Date().toISOString() };
          var durable = ctx.stash();
          var copied = await copyForChat(envelope(next));
          result = { ok: durable || copied, mode: "patch", rev: ctx.base.rev, copied: copied, local: durable };
        }
      }
    } finally {
      ctx.busy.save = false;
      ctx.bus.emit("busy");
    }
    CS.emit("cs:save-result", result);
    return result;
  };

  // A hosted approval can publish. Only a deliberate Save or Copy action writes to the clipboard.
  ctx.requestSave = function (reason) {
    useCap("publish").then(function (pub) { if (pub && ctx.writer) ctx.save(reason); });
  };
}
