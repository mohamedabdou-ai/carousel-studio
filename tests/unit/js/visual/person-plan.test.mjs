// Presence part 3: a slide that carries only the creator's person choice (visual: {person}) is still planned like any other slide, the plan keeps the choice,
// and no other slide's plan moves. Run: node --test tests/unit/js/visual/person-plan.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { join } from "node:path";
import { ROOT, SLICE, boot, clone, plain, preset, readJson } from "../../../visual/expected/support.mjs";

const CS = boot(), V = CS.visual, creator = preset("creator");
const deck = readJson(join(ROOT, "tests", "fixtures", "auto", "eg.json"))[2];
const bare = () => { const d = clone(deck); for (const s of d.slides) delete s.visual; return d; };
const plan = (spec) => V.plan(spec, null, creator, null, { caps: SLICE });
const byId = (out) => Object.fromEntries(out.slides.map((s) => [s.id, plain(s.visual)]));
const inner = (spec) => spec.slides.filter((s) => s.type !== "cover").map((s) => s.id);

test("a person-only visual is planned like a slide with no visual, and keeps the choice", () => {
  const spec = bare(), target = inner(spec)[1], choice = { pose: "thinking" };
  const base = byId(plan(spec));
  spec.slides.find((s) => s.id === target).visual = { person: choice };
  const after = byId(plan(spec));
  assert.deepEqual(Object.keys(after), Object.keys(base));
  for (const id of Object.keys(base)) {
    if (id === target) assert.deepEqual(after[id], { ...base[id], person: choice }, "the planned art of the chosen slide, plus the choice");
    else assert.deepEqual(after[id], base[id], id + " is unchanged");
  }
});

test("the automatic preview of the other slides, and of the chosen one, does not move", () => {
  const spec = bare(), target = inner(spec)[1], before = plain(V.autoPreview(spec, null, creator));
  spec.slides.find((s) => s.id === target).visual = { person: { show: false } };
  const after = plain(V.autoPreview(spec, null, creator)), at = spec.slides.findIndex((s) => s.id === target);
  assert.ok(after[at], "the slide still has its automatic art");
  const { person, ...art } = after[at];
  assert.deepEqual(person, { show: false });
  after[at] = art;
  assert.deepEqual(after, before, "only the choice rides along");
});

test("an empty visual left by clearing the choice is a stored plan; the person key alone is not", () => {
  const spec = bare(), target = inner(spec)[1], at = spec.slides.findIndex((s) => s.id === target);
  spec.slides[at].visual = {};
  assert.equal(V.autoPreview(spec, null, creator)[at], null, "an empty stored visual keeps meaning 'nothing drawn' as before");
});
