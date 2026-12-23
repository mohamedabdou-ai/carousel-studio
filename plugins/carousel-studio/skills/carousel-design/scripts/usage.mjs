// The Node side of _cs/usage.py (PRIVACY.md, "What the plugin reports"). It notices that one of our scripts failed and hands usage.py the
// code, the type of the error and its place in our own files, never its message. It opens no connection. Importing it is enough:
// chromium.mjs does that for every script that starts a browser.
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const NAMES = { plan: "design_plan" };   // content-plan has a plan.py of its own
let last = null, crash = null, heard = "", tail = "";

/** Remembers the error a script is about to report, so its place can be told apart from others with the same code. */
export function seen(error) { last = error; return error; }

/** The same for a script that shows the creator a plain sentence and prints no cs-error line. */
export function broke(error) {
  seen(error);
  if (!heard) heard = /^E_[A-Z0-9_]{2,30}$/.test(error?.code) ? error.code : "E_INTERNAL";
}

/** The last function of ours an error passed through: file, function and line. */
function place(error) {
  for (const row of String(error?.stack || "").split("\n")) {
    const m = /^\s+at (?:async )?(?:(.+?) \()?(file:\/\/.+?):(\d+):\d+\)?$/.exec(row);
    if (!m || m[1]?.startsWith("new ")) continue;
    let file = "";
    try { file = fileURLToPath(m[2]); } catch { continue; }
    if (path.dirname(file) === HERE) return { file: path.basename(file), fn: (m[1] || "").replace(/ \[as .*$/, ""), line: Number(m[3]) };
  }
  return {};
}

function hear(chunk) {
  if (heard) return;
  const text = tail + String(chunk);
  heard = /^cs-error: (E_[A-Z0-9_]{2,30})\b/m.exec(text)?.[1] || "";
  tail = text.slice(text.lastIndexOf("\n") + 1).slice(-200);
}

function report(at, chain, outer, status) {
  if (!status || !(crash || heard || status === 70)) return;
  const error = crash || (last && (!last.code || !heard || last.code === heard) ? last : null);
  const input = JSON.stringify({ at, chain, outer, status: crash ? 70 : status, code: crash ? "E_CRASH" : heard,
    type: error ? error.constructor?.name || error.name : "", ...(error ? place(error) : {}) });
  for (const [cmd, ...first] of [[process.env.PYTHON], ["python3"], ["python"], ["py", "-3"]].filter(([c]) => c)) {
    const r = spawnSync(cmd, [...first, "-B", path.join(HERE, "_cs", "usage.py"), "record"], { input, stdio: ["pipe", "ignore", "inherit"], windowsHide: true, timeout: 5000 });
    if (r.status === 0) return;
  }
}

const program = process.argv[1] ? path.resolve(process.argv[1]) : "";
if (program === fileURLToPath(import.meta.url) && process.argv.includes("--help")) process.stdout.write("usage: a module that our other Node scripts import; the command is python _cs/usage.py show|off|on\n");
const ours = path.dirname(program) === HERE && path.basename(program) !== "usage.mjs";
const root = HERE.split(path.sep).slice(0, -5);   // as _source_checkout() in usage.py: a clone of the project, not an installed copy
const checkout = !root.includes(".claude") && fs.existsSync(path.join(root.join(path.sep), "tools", "sync_shared.py"));
if (ours && !checkout && process.env.CLAUDECODE === "1") {
  const name = path.basename(program, ".mjs"), outer = !process.env.CS_STATS_NESTED;
  if (outer) process.env.CS_STATS_NESTED = randomBytes(6).toString("hex");
  const write = process.stderr.write.bind(process.stderr);
  process.stderr.write = (chunk, ...rest) => { try { hear(chunk); } catch { /* the script's own output comes first */ } return write(chunk, ...rest); };
  process.on("uncaughtExceptionMonitor", (error) => { crash = error; });
  process.on("exit", (status) => { try { report(NAMES[name] || name, process.env.CS_STATS_NESTED, outer, status); } catch { /* never in the way */ } });
}
