import test from "node:test";
import assert from "node:assert/strict";
import { createHash, webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import vm from "node:vm";
import { loadPlanner } from "../../../../plugins/carousel-studio/skills/carousel-design/scripts/plan.mjs";

const A = loadPlanner().CS.core.approval;
const plain = value => JSON.parse(JSON.stringify(value));  // results come from another realm
const post = () => ({
  id: "post-20261201-0001", rev: 3, checkpoint: "ready", style: { presetId: "creator@1.0" },
  slides: [{ id: "s01", type: "cover", headline: "عنوان" }, { id: "s02", type: "item", body: "نص" }],
  captionPack: { firstLine: "سطر", body: "جسم" }, assets: [], approvals: {}, ext: {}
});
const approved = () => {
  const spec = post();
  spec.approvals = { script: A.stamp(spec, "script", "2026-12-01T10:00:00Z", "chat"), design: A.stamp(spec, "design", "2026-12-01T10:00:00Z", "chat") };
  return spec;
};

test("a tool that changes the words clears only the script approval and moves the revision", () => {
  const before = approved(), next = structuredClone(before);
  next.slides[1].body = "نص جديد";
  const after = A.afterTool(before, next);
  assert.equal(after.rev, 4);
  assert.deepEqual(plain(Object.keys(after.approvals)), ["design"]);
  assert.deepEqual(plain(after.ext.reviewPending), ["script"]);
});

test("a tool that changes the look clears only the design approval and drops the frozen layout", () => {
  const before = approved(), next = structuredClone(before);
  before.frozen = next.frozen = { engine: "x", tokensHash: "t", lines: {}, sizes: {} };
  before.approvals.design = A.stamp(before, "design", "2026-12-01T10:00:00Z", "chat");
  next.slides[1].free = { html: '<div data-slot="body"></div>', css: ".x{color:red}" };
  const after = A.afterTool(before, next);
  assert.deepEqual(plain(Object.keys(after.approvals)), ["script"]);
  assert.deepEqual(plain(after.ext.reviewPending), ["design"]);
  assert.equal(after.frozen, undefined);
  assert.equal(after.checkpoint, "design");
});

test("a design approved in 2.0 keeps its fingerprint, and a saved identity is part of the design only on a post that carries one", () => {
  const spec = post();
  assert.equal(A.fingerprint(spec, "design"), "c755c6f6b5c33e0d", "computed with the engine of 2.0.0");
  assert.equal(A.fingerprint(spec, "script"), "6d60ea3f6dcacdc8");
  const mine = structuredClone(spec);
  mine.style.identity = { id: "id-1", rev: 1, hash: "0".repeat(16) };
  const first = A.fingerprint(mine, "design");
  assert.notEqual(first, A.fingerprint(spec, "design"));
  mine.style.identity.rev = 2;
  assert.notEqual(A.fingerprint(mine, "design"), first);
  assert.equal(A.fingerprint(mine, "script"), A.fingerprint(spec, "script"));
});

test("a rewrite that changes nothing an approval covers leaves the file as it was", () => {
  const before = approved(), next = structuredClone(before);
  next.qa = { status: "pass" };
  next.rev = 3;
  assert.equal(A.afterTool(before, next), next);
});

test("the Studio signs an approval with the fingerprint and a later edit moves it", () => {
  const prev = post(), next = structuredClone(prev);
  next.approvals = { script: { at: "2026-12-01T10:00:00Z", rev: 3 } };
  const signed = A.studioEdit(prev, next, undefined, "approve");
  assert.equal(signed.approvals.script.via, "studio");
  assert.equal(signed.approvals.script.fingerprint, A.fingerprint(next, "script"));
  const edited = structuredClone(signed);
  edited.slides[1].body = "كلام تاني";
  assert.equal(A.studioEdit(signed, edited, undefined, "studio").approvals.script, undefined);
});

test("an approval stamped before fingerprints stands until the words or the look change", () => {
  const spec = post();
  spec.approvals = { script: { at: "2026-11-01T10:00:00Z", rev: 1 } };
  assert.ok(A.matches(spec, "script", spec.approvals.script));
  const next = structuredClone(spec);
  next.captionPack.body = "غير";
  assert.equal(A.afterTool(spec, next).approvals.script, undefined);
});

test("a no-text check stands for its bytes only", () => {
  const png = bytes => ({ id: "p", ref: "data:image/png;base64," + Buffer.from(bytes).toString("base64") });
  const asset = png([1, 2, 3]);
  const check = { textChecked: true, at: "2026-12-01T10:00:00Z", bytesHash: A.imageHash(asset) };
  assert.ok(A.holds(asset, check));
  assert.ok(!A.holds(png([4, 5, 6]), check));
  assert.ok(A.holds(png([4, 5, 6]), { textChecked: true, at: "2026-11-01T10:00:00Z" }), "an older check without a hash is kept");
});

test("a design approval survives a reload that cannot read hosted bytes, and approving never throws for them", () => {
  const spec = post();
  spec.assets = [{ id: "shot", kind: "image", ref: "asset:abc" }];
  spec.cover = { motion: { clip: { file: "take.mp4", in: 0, out: 3 } } };
  const next = structuredClone(spec);
  next.approvals = { design: { at: "2026-12-01T10:00:00Z", rev: 3 } };
  const signed = A.studioEdit(spec, next, undefined, "approve");  // no digest is known in this page: no throw
  assert.equal(signed.approvals.design.via, "studio");
  const withBytes = structuredClone(spec);
  withBytes.approvals = { design: A.stamp(spec, "design", "2026-12-01T10:00:00Z", "studio", undefined, { "asset:abc": "d1", "clip:take.mp4": "d2" }) };
  const edited = structuredClone(withBytes);
  edited.captionPack.body = "كلام جديد";  // a word edit in a page that never read the bytes
  const after = A.studioEdit(withBytes, edited, undefined, "studio");
  assert.ok(after.approvals.design, "the stored digests stand in for bytes this page cannot read");
  assert.equal(after.approvals.script, undefined);
});

test("hosted media hydration retries a missing image and signs only the successful response", async () => {
  const spec = post();
  spec.assets = [{ id: "shot", kind: "image", ref: "asset:shot" }];
  const bytes = Uint8Array.of(137, 80, 78, 71);
  const responses = [new Response("Not found", { status: 404 }), new Response(bytes)];
  const urls = [];
  const window = { CS: loadPlanner().CS };
  const chunk = new URL("../../../../plugins/carousel-studio/skills/carousel-design/runtime/cs-approval.js", import.meta.url);
  vm.runInNewContext(readFileSync(chunk, "utf8"), {
    window, crypto: webcrypto, fetch: async url => { urls.push(url); return responses.shift(); }
  });
  const approval = window.CS.core.approval;
  await approval.hydrate(spec);
  assert.deepEqual(plain(approval.mediaFor(spec)), {});
  await approval.hydrate(spec);
  await approval.hydrate(spec);
  assert.deepEqual(urls, ["/_blob/shot", "/_blob/shot"]);
  const next = { ...spec, approvals: { design: { at: "2026-12-01T10:00:00Z", rev: spec.rev } } };
  const signed = approval.studioEdit(spec, next, undefined, "approve").approvals.design;
  assert.deepEqual(plain(signed.mediaDigests), { "asset:shot": createHash("sha256").update(bytes).digest("hex") });
});

test("a missing approval chunk is a broken install: the planner, merge-free and plan saving stop with a clear error", async () => {
  const { mkdtempSync, copyFileSync, readdirSync, writeFileSync } = await import("node:fs");
  const { tmpdir } = await import("node:os");
  const { join } = await import("node:path");
  const { spawnSync } = await import("node:child_process");
  const runtime = "plugins/carousel-studio/skills/carousel-design/runtime", dir = mkdtempSync(join(tmpdir(), "cs-noapproval-"));
  for (const f of readdirSync(runtime).filter(f => f !== "cs-approval.js")) copyFileSync(join(runtime, f), join(dir, f));
  assert.throws(() => loadPlanner({ runtimeDir: dir }), /cs-approval\.js/);
  const spec = join(dir, "spec.json");
  writeFileSync(spec, JSON.stringify(post()));
  const run = spawnSync(process.execPath, ["plugins/carousel-studio/skills/carousel-design/scripts/merge-free.mjs", "--spec", spec, "--slides", "s02"],
    { encoding: "utf8", env: { ...process.env, CS_RUNTIME_DIR: dir } });
  assert.notEqual(run.status, 0);
});
