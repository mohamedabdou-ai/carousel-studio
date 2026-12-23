#!/usr/bin/env node
// Merge named free blocks into the current spec while holding its shared pen lock.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {spawnSync} from 'node:child_process';
import {loadPlanner, withPostLock} from './plan.mjs';
import {seen} from './usage.mjs';

export const BASE = '.f-root{height:100%;display:flex;flex-direction:column;gap:32px;padding-block-end:32px}.f-title{margin:0;font-family:var(--cs-font-display);font-size:var(--cs-fs-title)}.f-body{margin:0;font-size:var(--cs-fs-body);line-height:1.5}.f-bridge{margin:0;line-height:1.5;font-size:var(--cs-fs-small);font-weight:700;color:var(--cs-ink)}';
const USAGE = 'usage: node merge-free.mjs --spec FILE [--free-dir DIR] --slides s02 [s03 ...]';

function fail(code, message) {
  const error = new Error(message);
  error.exitCode = code;
  throw error;
}

function read(file) {
  try {
    return new TextDecoder('utf-8', {fatal: true}).decode(fs.readFileSync(file)).replace(/\r\n?/g, '\n');
  } catch (error) {
    fail(error.code === 'ENOENT' ? 66 : 65, `${file}: ${error.message}`);
  }
}

// Use validate.py's parser and contract for the edited slides only. The rest of
// the post can still be a draft. No paths or slide text are interpolated into code.
function validateFree(slides, limits) {
  const check = `
import json, sys
from _cs import free
slides = json.load(sys.stdin.buffer)
print(json.dumps([free.check_slide(s)[0] for s in slides]))
`;
  let run;
  for (const python of [process.env.PYTHON, 'python3', 'python', 'py'].filter(Boolean)) {
    run = spawnSync(python, ['-B', '-c', check], {
      cwd: fileURLToPath(new URL('.', import.meta.url)), input: JSON.stringify(slides), encoding: 'utf8',
      timeout: 30000, windowsHide: true
    });
    // On Windows python3 can be a shortcut to the store that answers nothing.
    if (!run.error && (run.status === 0 || /Traceback/.test(run.stderr))) break;
  }
  if (run.error?.code === 'ENOENT') fail(65, 'Python 3.11 or newer is needed to check free designs. Install it from python.org, then run this again.');
  if (run.error || run.status !== 0) fail(65, 'Cannot check free designs: ' + (run.error?.message || run.stderr));
  for (const [index, findings] of JSON.parse(run.stdout).entries()) {
    if (!findings.length) continue;
    const {id} = slides[index];
    const {part, message} = findings[0];
    let hint;
    if (part === 'free/html') {
      hint = 'Use an allowed tag such as <div>, an f-* class and only these attributes: ' + limits.html.attributes.join(', ');
    } else {
      hint = 'Use a selector such as .f-title and a flat rule such as .f-title{color:var(--cs-ink)}.';
    }
    fail(2, (message.startsWith(id + ' ') ? '' : id + ' ') + message + '. ' + hint);
  }
}

export function mergeFree(specFile, freeDir, ids) {
  if (!ids.length || new Set(ids).size !== ids.length || ids.some(id => !/^s[0-9]{2}$/.test(id))) {
    fail(64, 'name each slide once, using its stable id (s02)');
  }
  // Read only the explicitly named assets. An old s01 file never replays a cover.
  const blocks = ids.map(id => {
    const html = read(path.join(freeDir, `${id}.html`)).trim();
    const source = read(path.join(freeDir, `${id}.css`));
    // BASE occupies no extra line. Keep the original line numbers even though we store trimmed CSS.
    const skipped = source.slice(0, source.length - source.trimStart().length).split('\n').length - 1;
    return [id, {html, css: BASE + source.trim()}, skipped];
  });
  let temp;
  try {
    withPostLock(specFile, () => {
    // No cached spec is accepted. Read the latest bytes only after taking the pen.
    const original = fs.readFileSync(specFile);
    let spec;
    try {
      spec = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(original));
    } catch (error) {
      fail(65, `${specFile}: ${error.message}`);
    }
    if (!spec || !Array.isArray(spec.slides)) fail(2, 'spec.slides must be an array');
    const {CS} = loadPlanner();
    const limits = CS.visual.free.contract();
    const changed = [];
    let cssError;
    for (const [id, free, skipped] of blocks) {
      const matches = spec.slides.filter(slide => slide?.id === id);
      if (matches.length !== 1 || matches[0].type === 'cover') fail(2, `${id}: name one existing inner slide`);
      if (!free.html || Buffer.byteLength(free.html) > limits.html.maxBytes || Buffer.byteLength(free.css) > limits.css.maxBytes) {
        fail(2, `${id}: free html must be nonempty and at most ${limits.html.maxBytes} bytes; css including the base at most ${limits.css.maxBytes}`);
      }
      try {
        CS.visual.free.css(free.css, id, skipped);
      } catch (error) {
        if (error.code !== 'E_FREE_CSS') throw error;
        // Keep the engine's source line and property-specific tip. For its
        // generic refusal use the precise selector diagnosis from the parser.
        if (!error.message.includes('Invalid or unsafe free.css')) fail(2, error.message);
        cssError ??= error.message.replace('Invalid or unsafe free.css', 'Use a flat .f-* rule, e.g. .f-title{color:var(--cs-ink)}');
      }
      matches[0].free = free;
      changed.push(matches[0]);
    }
    validateFree(changed, limits);
    if (cssError) fail(2, cssError);
    // The pen holder changes what the slide shows, so the revision and the approvals follow it.
    spec = CS.core.approval.afterTool(JSON.parse(new TextDecoder('utf-8').decode(original)), spec);
    temp = `${specFile}.${process.pid}.${Date.now()}.tmp`;
    const fd = fs.openSync(temp, 'wx');
    try {
      fs.writeFileSync(fd, JSON.stringify(spec, null, 2) + '\n', 'utf8');
      fs.fsyncSync(fd);
    } finally {
      fs.closeSync(fd);
    }
    if (!fs.readFileSync(specFile).equals(original)) fail(75, 'spec changed while the pen was held; re-read after the handoff');
    fs.renameSync(temp, specFile);
    temp = undefined;
    });
  } catch (error) {
    if (error.exitCode) throw error;
    if (error.exit) { error.exitCode = error.exit; throw error; }
    fail(error.code === 'ENOENT' ? 66 : 73, error.message);
  } finally {
    if (temp) fs.rmSync(temp, {force: true});
  }
}

export function main(argv = process.argv.slice(2)) {
  try {
    if (argv.length === 1 && argv[0] === '--help') {
      console.log(USAGE);
      return 0;
    }
    let spec, freeDir;
    const ids = [];
    for (let i = 0; i < argv.length; i++) {
      const arg = argv[i];
      if ((arg === '--spec' || arg === '--free-dir') && argv[i + 1] && !argv[i + 1].startsWith('--')) {
        if (arg === '--spec') spec = argv[++i];
        else freeDir = argv[++i];
      } else if (arg === '--slides') {
        while (argv[i + 1] && !argv[i + 1].startsWith('--')) ids.push(argv[++i]);
      } else fail(64, USAGE);
    }
    if (!spec) fail(64, USAGE);
    spec = path.resolve(spec);
    mergeFree(spec, freeDir ? path.resolve(freeDir) : path.join(path.dirname(spec), 'free'), ids);
    console.log(`Merged free blocks: ${ids.join(', ')}`);
    return 0;
  } catch (error) {
    const code = error.exitCode || 70;
    const name = {2: 'E_SCHEMA', 64: 'E_USAGE', 65: 'E_DATA', 66: 'E_NO_INPUT', 73: 'E_WRITE', 75: 'E_CONFLICT'}[code] || 'E_INTERNAL';
    seen(error);
    console.error(`cs-error: ${name}: ${error.message}`);
    return code;
  }
}

if (process.argv[1] && pathToFileURL(path.resolve(process.argv[1])).href === import.meta.url) process.exitCode = main();
