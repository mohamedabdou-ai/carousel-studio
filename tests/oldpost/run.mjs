// Run explicitly: node --test tests/oldpost/run.mjs (real engine and Chrome).
// A synthetic old post with pictures (a proof slide with a screenshot-style picture, a free layout with a picture placeholder) must render
// byte-identical with the screenshot feature present. The hashes were taken from the integration engine before the feature (116e140).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
test("an old post with pictures renders byte-identical", { timeout: 300000 }, () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), "cs-oldpost-"));
  try {
    const r = spawnSync(process.execPath, [path.join(root, "plugins/carousel-studio/skills/carousel-design/scripts/render.mjs"), "--spec", path.join(root, "tests/fixtures/oldpost/spec.json"), "--out", out, "--video", "none", "--formats", "png", "--variants", "3x4", "--format", "text"],
      { cwd: root, env: { ...process.env, PYTHONIOENCODING: "utf-8" }, encoding: "utf8", timeout: 280000, windowsHide: true });
    assert.ok([0, 1, 2].includes(r.status), r.stderr);
    const want = JSON.parse(fs.readFileSync(path.join(root, "tests/fixtures/oldpost/baseline-116e140.json"), "utf8"));
    const got = Object.fromEntries(fs.readdirSync(path.join(out, "3x4")).filter(f => f.endsWith(".png")).sort().map(f => [f, crypto.createHash("sha256").update(fs.readFileSync(path.join(out, "3x4", f))).digest("hex")]));
    assert.deepEqual(got, want);
  } finally { fs.rmSync(out, { recursive: true, force: true }); }
});
