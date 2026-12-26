// Shared offline Chromium launcher for the Studio and brand photo preparation.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import { seen } from "./usage.mjs";

export const EXIT = { OK: 0, FIX: 1, BLOCK: 2, USAGE: 64, DATA: 65, NOINPUT: 66, INTERNAL: 70, NOWRITE: 73 };

export class LaneError extends Error {
  constructor(code, message, exit = EXIT.INTERNAL) { super(message); this.code = code; this.exit = exit; seen(this); }
}

export function run(cmd, args, opts = {}) {
  const r = spawnSync(cmd, args, { encoding: "utf8", windowsHide: true, maxBuffer: 256 * 1024 * 1024, ...opts });
  return { code: r.status, stdout: r.stdout || "", stderr: r.stderr || "", error: r.error };
}

function globalNodeModules() {
  const r = process.platform === "win32" ? run("npm root -g", [], { shell: true }) : run("npm", ["root", "-g"]);   // one string: Node warns about a list with a shell
  return r.code === 0 ? r.stdout.trim() : "";
}

/** Where the creator may have installed it: the working directory, CS_PLAYWRIGHT_PATH, the folder a `cd` to this skill left, the global one.
 *  Never a folder this command names: what is found here is run, and a post or a whole workspace can come from somebody else. */
function* creatorFolders() {
  yield process.cwd();
  yield process.env.CS_PLAYWRIGHT_PATH;
  yield process.env.OLDPWD;
  const all = globalNodeModules();
  yield all && path.join(all, "..");
}

/** playwright-core (or playwright): what this script finds by itself, then in each of the creator's folders and those above it. */
export async function loadPlaywright() {
  const names = ["playwright-core", "playwright"];
  for (const name of names) {
    try { return await import(name); } catch { /* try the next place */ }
  }
  for (const root of creatorFolders()) {
    if (root) for (const name of names) {
      try { return await import(pathToFileURL(createRequire(path.join(root, "noop.js")).resolve(name)).href); } catch { /* keep looking */ }
    }
  }
  throw new LaneError("E_NO_CAPABILITY", "playwright-core is not installed. Fix: run `npm install playwright-core` in your project folder (the browser it needs is usually already on this machine: set --chromium PATH if not).", EXIT.INTERNAL);
}

/** Newest Chromium that a previous Playwright install left on this machine (no download is ever started). */
export function findInstalledChromium() {
  const bases = [];
  if (process.env.PLAYWRIGHT_BROWSERS_PATH && process.env.PLAYWRIGHT_BROWSERS_PATH !== "0") bases.push(process.env.PLAYWRIGHT_BROWSERS_PATH);
  if (process.platform === "win32" && process.env.LOCALAPPDATA) bases.push(path.join(process.env.LOCALAPPDATA, "ms-playwright"));
  if (process.platform === "darwin") bases.push(path.join(os.homedir(), "Library", "Caches", "ms-playwright"));
  bases.push(path.join(os.homedir(), ".cache", "ms-playwright"));
  const tails = ["chrome-win64/chrome.exe", "chrome-win/chrome.exe", "chrome-linux64/chrome", "chrome-linux/chrome",
    "chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing", "chrome-mac-x64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
    "chrome-mac/Chromium.app/Contents/MacOS/Chromium", "chrome-mac-arm64/Chromium.app/Contents/MacOS/Chromium"];
  for (const base of bases) {
    if (!fs.existsSync(base)) continue;
    const dirs = fs.readdirSync(base).filter((d) => /^chromium-\d+$/.test(d)).sort((a, b) => parseInt(b.split("-")[1], 10) - parseInt(a.split("-")[1], 10));
    for (const d of dirs) for (const t of tails) { const exe = path.join(base, d, t); if (fs.existsSync(exe)) return exe; }
  }
  return null;
}

/** Launches Chromium: --chromium PATH, then CS_CHROMIUM, then Playwright's own, an installed one, then the system Chrome or Edge. */
export async function launchChromium({ chromium: exe, headed = false, channelFirst = false } = {}) {
  const pw = await loadPlaywright();
  const engine = pw.chromium || (pw.default && pw.default.chromium);
  const tries = [];
  const explicit = exe || process.env.CS_CHROMIUM;
  if (explicit) tries.push({ executablePath: explicit });
  if (channelFirst) tries.push({ channel: "chrome" }, { channel: "msedge" });
  tries.push({});
  const installed = findInstalledChromium();
  if (installed) tries.push({ executablePath: installed });
  if (!channelFirst) tries.push({ channel: "chrome" }, { channel: "msedge" });
  let why = null;     // a browser that is here and did not start says more than one that is not here
  for (const t of tries) {
    try { return await engine.launch({ headless: !headed, ...t }); } catch (e) { if (!why || /is not found|doesn't exist/.test(why.message)) why = e; }
  }
  throw new LaneError("E_NO_CAPABILITY", `No Chromium could be started (${String(why && why.message).split("\n")[0]}). Fix: pass --chromium PATH, or install Chrome.`, EXIT.INTERNAL);
}

/** True when `target` is `base` or sits inside it. Both are resolved first (links followed, as far as the target exists), then
 *  compared by path parts: a sibling folder that only starts with the same letters, a `..` and a link that points out are all outside. */
export function isInside(base, target) {
  let root;
  try { root = fs.realpathSync(base); } catch { return false; }
  let real = path.resolve(target), rest = "";
  for (;;) {
    try { real = path.join(fs.realpathSync(real), rest); break; }
    catch (e) {
      const up = path.dirname(real);
      if (e.code !== "ENOENT" || up === real) return false;
      rest = path.join(path.basename(real), rest); real = up;
    }
  }
  const rel = path.relative(root, real);
  return rel === "" || (rel !== ".." && !rel.startsWith(".." + path.sep) && !path.isAbsolute(rel));
}

/** The file a name from outside (a page's export list, a manifest) means inside `root`: relative, no `..`, no drive or backslash,
 *  and still inside after links are followed. Anything else is a LaneError, never a write elsewhere. */
export function insideFile(root, name) {
  const bad = typeof name !== "string" || !name || /[\\:\u0000-\u001f]/.test(name) || name.startsWith("/") || name.split("/").some((part) => !part || part === "..");
  const file = bad ? null : path.resolve(root, name);
  if (!file || !isInside(root, file)) throw new LaneError("E_SCHEMA", `${JSON.stringify(String(name).slice(0, 80))} is not a file inside ${root}`, EXIT.DATA);
  return file;
}

// A library for the other scripts; asked for help it says so.
if (process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url && process.argv.slice(2).some((a) => a === "--help" || a === "-h")) {
  process.stdout.write("usage: chromium.mjs is a module (import { launchChromium } from it), not a command; pose_image.mjs and the render scripts use it.\n");
}
