import assert from "node:assert/strict";
import fs from "node:fs";
import { spawnSync } from "node:child_process";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
import test from "node:test";
import { loadPlanner } from "../../plugins/carousel-studio/skills/carousel-design/scripts/plan.mjs";

const scripts = "plugins/carousel-studio/skills/carousel-design/scripts";
const base = JSON.parse(fs.readFileSync("tests/conformance/approval-specs/shots.json", "utf8"));
const api = () => loadPlanner().CS.core.approval;
const values = s => ["script", "design"].map(k => api().fingerprint(s, k));
const python = (code, input) => {
  const r = spawnSync("python", ["-B", "-c", code, scripts], { input: JSON.stringify(input), encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  assert.equal(r.status, 0, r.stderr);
  return JSON.parse(r.stdout);
};

test("a prepared shot and its callouts are inside the design fingerprint, words only in the script one", () => {
  const reference = values(base);
  const variants = [
    ["a callout moves", s => { s.assets[0].shot.callouts[0].at.x = 0.25; s.slides[1].free.css = s.slides[1].free.css.replace("20%", "25%"); }, ["design"]],
    ["a callout moves in the record only", s => { s.assets[0].shot.callouts[0].at.y = 0.35; }, ["design"]],
    ["the crop changes", s => { s.assets[0].shot.steps[0].rect.w = 700; }, ["design"]],
    ["a private block is added", s => { s.assets[0].shot.steps.unshift({ op: "cover", rect: { x: 1, y: 1, w: 50, h: 20 }, color: "#2B2B2B" }); }, ["design"]],
    ["the picture bytes change", s => { s.assets[0].ref = s.assets[0].ref.replace("AAAA", "AAAB"); }, ["design"]],
    ["a zoom inset is attached", s => { s.assets[0].shot.callouts[0].kind = "zoom"; s.assets[0].shot.callouts[0].zoom = { asset: "shot-1-z1" }; }, ["design"]],
    ["the label is edited", s => { s.slides[1].free.html = s.slides[1].free.html.replace("دوس هنا", "اضغط هنا"); }, ["script", "design"]],
    ["the label copy in the record changes", s => { s.assets[0].shot.callouts[0].label = "كلام تاني"; }, []],
    ["the step number, source note, text size and list row change", s => { const t = s.assets[0].shot; t.step = 2; t.source.page = "https://tool.example/other"; t.textPx = 40; t.listed.screen = "شاشة"; }, []],
    ["the revision and the layout record change", s => { s.rev++; s.assets[0].shot.layout.slide = "s03"; }, []]
  ];
  for (const [name, change, expected] of variants) {
    const next = structuredClone(base);
    change(next);
    const result = values(next);
    assert.deepEqual(["script", "design"].filter((_, i) => reference[i] !== result[i]), expected, name);
  }
});

test("a post without screenshots keeps exactly the fingerprints it had before shots existed", () => {
  const plain = structuredClone(base);
  plain.assets.forEach(a => delete a.shot);
  // computed with the approval module of wp/integ (056647a, before this change; at 116e140 the design value was 4d7a69fc41286e7b, the integration fixes changed it): see the report
  assert.deepEqual(values(plain), ["6a13483feacd89ec", "396f55e0c01f0b2e"]);
  const py = python("import json,sys\nsys.path.insert(0,sys.argv[1])\nfrom _cs.approval import fingerprint\ns=json.load(sys.stdin)\nprint(json.dumps([fingerprint(s,k) for k in ('script','design')]))", plain);
  assert.deepEqual(py, ["6a13483feacd89ec", "396f55e0c01f0b2e"]);
});

test("Python and the Studio sign the same shot fingerprints", () => {
  const cases = [base];
  for (const change of [s => { s.assets[0].shot.callouts[0].at.x = 0.3; }, s => { s.assets[0].shot.steps = []; }, s => { s.assets[0].shot.callouts.push({ id: "c2", kind: "arrow", at: { x: 0.5, y: 0.5, w: 0.1, h: 0.1 }, n: 2 }); }]) {
    const s = structuredClone(base); change(s); cases.push(s);
  }
  const py = python("import json,sys\nsys.path.insert(0,sys.argv[1])\nfrom _cs.approval import fingerprint\nprint(json.dumps([[fingerprint(s,k) for k in ('script','design')] for s in json.load(sys.stdin)]))", cases);
  assert.deepEqual(py, cases.map(values));
});

test("one decision names a screenshot, and both engines make it the same way", () => {
  const good = structuredClone(base.assets[0]);
  const corpus = [
    ["a registered screenshot", good, true],
    ["a captured shot", { ...good, shot: { ...good.shot, source: { by: "captured", page: "https://x.example/" } } }, true],
    ["flagged AI-made", { ...good, aiGenerated: true }, false],
    ["no aiGenerated flag", (() => { const a = structuredClone(good); delete a.aiGenerated; return a; })(), false],
    ["a plate with no record", (() => { const a = structuredClone(good); delete a.shot; a.aiGenerated = true; return a; })(), false],
    ["a plate named like a shot", { id: "shot-9", kind: "image", ref: good.ref, aiGenerated: true }, false],
    ["an unknown source", { ...good, shot: { ...good.shot, source: { by: "generated" } } }, false],
    ["no original fingerprint", { ...good, shot: { ...good.shot, original: { ...good.shot.original, sha256: "x" } } }, false],
    ["wrong record version", { ...good, shot: { ...good.shot, v: 2 } }, false],
    ["wrong kind of record", { ...good, shot: { ...good.shot, kind: "photo" } }, false],
    ["a video", { ...good, kind: "video" }, false],
    ["a record that is not an object", { ...good, shot: "screenshot" }, false],
    ["prepared bytes that are not the recorded ones (a hand-written record on another picture)", { ...good, ref: good.ref.replace("AAAA", "AAAB") }, false],
    ["no fingerprint of the prepared bytes", { ...good, shot: { ...good.shot, output: undefined } }, false],
    ["a wrong fingerprint", { ...good, shot: { ...good.shot, output: { hash: "0000000000000000" } } }, false],
    ["a hosted picture", { ...good, ref: "asset:abc", shot: good.shot }, false],
    ["a record in ext only", { id: "plate-s02", kind: "image", ref: good.ref, aiGenerated: false, ext: { shot: good.shot } }, false]
  ];
  const js = corpus.map(([, a]) => api().isScreenshot(a));
  assert.deepEqual(js, corpus.map(c => c[2]));
  const py = python("import json,sys\nsys.path.insert(0,sys.argv[1])\nfrom _cs.approval import is_screenshot\nprint(json.dumps([is_screenshot(a) for a in json.load(sys.stdin)]))", corpus.map(c => c[1]));
  assert.deepEqual(py, js);
  // the no-text check reads that one decision: a screenshot holds with no recorded check, every other picture still needs it
  assert.equal(api().holds(good, undefined), true);
  assert.equal(api().holds({ ...good, aiGenerated: true }, undefined), false);
  assert.equal(api().holds({ id: "plate-s02", kind: "image", ref: good.ref, aiGenerated: true }, undefined), false);
  assert.equal(api().holds({ id: "plate-s02", kind: "image", ref: good.ref, aiGenerated: true }, { textChecked: true }), true);
});

test("with the post folder, the original kept in shots/original must be the recorded file (Python lane, the one that approves)", () => {
  const os = require("node:os"), path = require("node:path"), crypto = require("node:crypto");
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-shot-root-"));
  try {
    const bytes = Buffer.from("an original");
    fs.mkdirSync(path.join(dir, "shots/original"), { recursive: true });
    fs.writeFileSync(path.join(dir, "shots/original/shot-1.png"), bytes);
    const good = structuredClone(base.assets[0]);
    good.shot.original.sha256 = crypto.createHash("sha256").update(bytes).digest("hex");
    const code = ["import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs.approval import is_screenshot, verify_shots", "d=json.load(sys.stdin)",
      "print(json.dumps([is_screenshot(d['asset'],d['root']), verify_shots({'assets':[d['asset']]},d['root'])]))"].join(String.fromCharCode(10));
    const ask = () => python(code, { asset: good, root: dir });
    assert.deepEqual(ask(), [true, []]);
    fs.writeFileSync(path.join(dir, "shots/original/shot-1.png"), "edited");
    assert.deepEqual(ask(), [false, ["shot-1"]], "a changed original");
    fs.rmSync(path.join(dir, "shots/original/shot-1.png"));
    assert.deepEqual(ask(), [false, ["shot-1"]], "a missing original");
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
