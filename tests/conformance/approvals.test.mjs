import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { loadPlanner } from "../../plugins/carousel-studio/skills/carousel-design/scripts/plan.mjs";

const scripts = "plugins/carousel-studio/skills/carousel-design/scripts";
const base = {
  id: "post-20261201-0001", rev: 7, style: { presetId: "creator@1.0" },
  slides: [{ id: "s01", type: "cover", headline: "بـClaude" }, { id: "s02", body: "نص" }],
  captionPack: { firstLine: "خبر اليوم", body: "Summary" },
  assets: [{ id: "one", kind: "image", ref: "data:image/png;base64,YWJj" }],
  cover: { motion: { recipe: "story" } }
};

test("Python and Studio sign the same words and appearance independently", () => {
  const api = loadPlanner().CS.core.approval;
  const brand = { handle: "@test", visual: { palette: { accent: "#334455" } } };
  const cases = [[base, brand]];
  const variants = [
    [s => { s.rev++; s.qa = {}; }, []],
    [s => { s.slides[1].body += " جديد"; }, ["script"]],
    [s => { s.captionPack.body = "Different"; }, ["script"]],
    [s => { s.slides[1].visual = { tone: "accent" }; }, ["design"]],
    // the creator's person choice (Presence part 3) moves the design approval and never the script approval, in both engines
    [s => { s.slides[1].visual = { person: { pose: "thinking" } }; }, ["design"]],
    [s => { s.slides[0].visual = { person: { pose: "talking" } }; }, ["design"]],
    [s => { s.slides[1].visual = { person: { show: false } }; }, ["design"]],
    [s => { s.slides[1].visual = { person: { show: true, side: "right" } }; }, ["design"]],
    [s => { s.slides[1].free = { html: '<div data-slot="body"></div>', css: ".x{color:red}" }; }, ["design"]],
    [s => { s.assets[0].ref = "data:image/png;base64,YWJk"; }, ["design"]],
    [s => { s.slides[0].variant = "presenter"; }, ["design"]],
    [s => { s.ext = { coverSymbol: "clock" }; }, ["design"]],
    [s => { s.captionPack.firstLine += "!"; }, ["script", "design"]],
    [s => { s.cover.motion.seconds = 4.5; }, ["design"]],
    // a personal look reaches the post as style.presetId + style.overrides: changing the base, adding the look or changing one of its values clears a design approval
    [s => { s.style.overrides = { "roles.accent": "#F7C873", "decor.texture": "grid" }; }, ["design"]],
    [s => { s.style.overrides = { "roles.accent": "#F7C874", "decor.texture": "grid" }; }, ["design"]],
    [s => { s.style.presetId = "heritage@2.0"; }, ["design"]],
    [s => { s.slides[1].free = { html: '<div data-slot="body"></div><p class="f-note">نص ثابت &amp; Claude</p>', css: ".f-note{color:red}" }; }, ["script", "design"]]
  ];
  const values = (s, b) => ["script", "design"].map(k => api.fingerprint(s, k, b));
  const reference = values(base, brand);
  for (const [change, expected] of variants) {
    const next = structuredClone(base);
    change(next);
    const result = values(next, brand);
    assert.deepEqual(["script", "design"].filter((_, i) => reference[i] !== result[i]), expected);
    cases.push([next, brand]);
  }
  cases.push([base, { ...brand, handle: "@changed" }]);
  assert.notEqual(values(...cases.at(-1))[1], reference[1]);
  // the older palette-only savedLook accent is covered; the personal look's own keys (name, presetId, overrides) live in the post, not in the brand part of the fingerprint
  cases.push([base, { ...brand, ext: { savedLook: { palette: { accent: "#112233" } } } }]);
  assert.notEqual(values(...cases.at(-1))[1], reference[1]);
  cases.push([base, { ...brand, ext: { savedLook: { name: "x", presetId: "heritage", overrides: { "roles.accent": "#F7C873" } } } }]);
  assert.equal(values(...cases.at(-1))[1], reference[1]);
  const py = spawnSync("python", ["-B", "-c", [
    "import json,sys", "sys.path.insert(0,sys.argv[1])", "from _cs.approval import fingerprint",
    "print(json.dumps([[fingerprint(s,k,b) for k in ('script','design')] for s,b in json.load(sys.stdin)]))"
  ].join("\n"), scripts], { input: JSON.stringify(cases), encoding: "utf8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
  assert.equal(py.status, 0, py.stderr);
  assert.deepEqual(JSON.parse(py.stdout), cases.map(([s, b]) => values(s, b)));
});
