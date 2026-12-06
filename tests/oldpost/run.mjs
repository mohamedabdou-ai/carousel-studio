// Run explicitly: node --test tests/oldpost/run.mjs (real engine and Chromium; needs the git history for the engine before the feature).
// A synthetic old post with pictures (a proof slide with a screenshot-style picture, a free layout with a picture placeholder) must render
// byte-identical with the screenshot feature present. The test renders it twice in one run, on the same browser: with this tree's plugin and
// with the plugin as it was at 116e140, the integration engine before the feature, taken out of git into a temp folder. Pixels depend on the
// browser build and on the system's text smoothing, so stored hashes hold only on the machine that took them; two renders on one browser hold
// on any machine, CI's Linux runner included.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const BEFORE = "116e140", PLUGIN = "plugins/carousel-studio";

/** The plugin folder at BEFORE, written into `dir` by `git archive`; null when this clone does not have that commit. */
function pluginBefore(dir) {
  if (spawnSync("git", ["cat-file", "-e", BEFORE + "^{commit}"], { cwd: root, windowsHide: true }).status !== 0) return null;
  const tar = spawnSync("git", ["archive", "--format=tar", BEFORE, PLUGIN], { cwd: root, windowsHide: true, maxBuffer: 1 << 30 });
  assert.equal(tar.status, 0, String(tar.stderr));
  fs.mkdirSync(dir, { recursive: true });
  // Extracted from inside the folder (no path on the command line: GNU tar on Windows reads "C:" as a remote host).
  const x = spawnSync("tar", ["-x", "-f", "-"], { cwd: dir, input: tar.stdout, windowsHide: true, maxBuffer: 1 << 26 });
  assert.equal(x.status, 0, String(x.stderr));
  return path.join(dir, PLUGIN);
}

/** Renders the fixture with the plugin in `plugin` and returns the sha256 of every PNG of the 3:4 crop. */
function render(plugin, out) {
  const r = spawnSync(process.execPath, [path.join(plugin, "skills/carousel-design/scripts/render.mjs"), "--spec", path.join(root, "tests/fixtures/oldpost/spec.json"), "--out", out, "--video", "none", "--formats", "png", "--variants", "3x4", "--format", "text"],
    { cwd: root, env: { ...process.env, PYTHONIOENCODING: "utf-8" }, encoding: "utf8", timeout: 280000, windowsHide: true });
  assert.ok([0, 1, 2].includes(r.status), `${plugin}\n${r.stderr}`);
  return Object.fromEntries(fs.readdirSync(path.join(out, "3x4")).filter(f => f.endsWith(".png")).sort().map(f => [f, crypto.createHash("sha256").update(fs.readFileSync(path.join(out, "3x4", f))).digest("hex")]));
}

test("an old post with pictures renders byte-identical", { timeout: 600000 }, () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "cs-oldpost-"));
  try {
    const before = pluginBefore(path.join(tmp, "before"));
    // CI must not fall back: its checkout fetches the whole history (fetch-depth: 0) so that the commit is there.
    assert.ok(before || !process.env.CI, `${BEFORE} is not in this clone; CI needs actions/checkout with fetch-depth: 0`);
    // Without the history, the hashes 116e140 gave on the machine that took them (Windows, the installed Chrome) are the reference.
    const want = before ? render(before, path.join(tmp, "out-before")) : JSON.parse(fs.readFileSync(path.join(root, "tests/fixtures/oldpost/baseline-116e140.json"), "utf8"));
    assert.equal(Object.keys(want).length, 7, "the engine before the feature rendered the seven slides of the fixture");
    assert.deepEqual(render(path.join(root, PLUGIN), path.join(tmp, "out-now")), want);
  } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
});
