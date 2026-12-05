// The creator's decision in the Studio and the Python command that records the same decision must write the same fields.
// The Python side is the real command (`spec_edit.py claim attest --creator`, `claim present`) run on a real post; the JavaScript side
// is CS.core.approval.attest / present, which the Studio calls. Both start from the same stored spec and are compared row by row.
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync, mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { loadPlanner } from "../../plugins/carousel-studio/skills/carousel-design/scripts/plan.mjs";

const create = "plugins/carousel-studio/skills/carousel-create/scripts";
const A = loadPlanner().CS.core.approval;
const env = { ...process.env, PYTHONIOENCODING: "utf-8", PYTHONDONTWRITEBYTECODE: "1" };
const plain = v => JSON.parse(JSON.stringify(v));

function post() {
  const dir = mkdtempSync(join(tmpdir(), "cs-decide-"));
  const postDir = join(dir, "post-20261201-0011");
  mkdirSync(postDir);
  writeFileSync(join(postDir, "script.md"), "1 — Cover\nMy workshop\n2 — Results\nWe saved 37% last month.\n3 — Some context\nI like this workflow.\n4 — Next\nSave the notes.\n", "utf8");
  const run = (script, ...args) => {
    const r = spawnSync("python", ["-B", join(create, script), ...args, "--format", "json"], { encoding: "utf8", env });
    assert.ok(r.stdout.startsWith("{"), r.stdout + r.stderr);
    return JSON.parse(r.stdout);
  };
  run("script_to_spec.py", "--script", join(postDir, "script.md"), "--out", postDir, "--no-split", "--dialect", "en");
  const file = join(postDir, "spec.json");
  return {
    dir, file,
    edit: (...args) => run("spec_edit.py", "--spec", file, ...args),
    spec: () => JSON.parse(readFileSync(file, "utf8")),
    done: () => rmSync(dir, { recursive: true, force: true })
  };
}

test("a creator's tap writes exactly what `claim attest --creator` writes, on every kind of row", () => {
  const p = post();
  try {
    p.edit("text", "s03", "--field", "body", "--text", "I like this workflow. We got 40% more saves. Prices start in 2026. It is free.");
    p.edit("claim", "list");
    const rows = p.spec().claims;
    const by = word => rows.find(c => c.text.includes(word));
    const own = by("37%"), team = by("40%"), priced = by("2026"), free = by("free");
    assert.equal(own.introducedBy, "creator-script");
    assert.equal(team.introducedBy, "team");
    p.edit("claim", "source", priced.id, "--type", "official", "--url", "https://example.test/p", "--title", "Pricing", "--quote", "q", "--page-date", "2026-11-01", "--caveat", "Only in some regions.");
    p.edit("claim", "dismiss", free.id, "--reason", "name");
    const cases = [own, team, priced, free].map(c => c.id);
    for (const id of cases) {
      p.edit("claim", "list");                       // the stored record is a fixed point of the helper's refresh
      const before = p.spec();
      const words = "[Studio] " + (id === own.id ? "ده كلامي" : "That is mine");
      p.edit("claim", "attest", id, "--creator", "--words", words);
      const after = p.spec();
      const row = after.claims.find(c => c.id === id);
      assert.match(row.decidedAt, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/);
      const js = A.attest(before, id, words, row.decidedAt);
      assert.deepEqual(plain(js.claims), after.claims, id);
      assert.equal(row.decidedBy, "creator");
      assert.equal("reason" in row, false, "a team reason does not survive the creator's word");
      assert.deepEqual(plain(before.claims.filter(c => c.id !== id)), plain(js.claims.filter(c => c.id !== id)), "no other row moves");
    }
    // the source and the caveat that came with a row stay where they were, exactly as the command leaves them
    const kept = A.attest(p.spec(), priced.id, "[Studio] x", "2026-12-05T10:00:00Z").claims.find(c => c.id === priced.id);
    assert.equal(kept.caveat, "Only in some regions.");
    assert.equal(kept.source.type, "official");
    // the input is not touched
    const frozen = structuredClone(p.spec());
    A.attest(frozen, own.id, "[Studio] x", "2026-12-05T10:00:00Z");
    assert.deepEqual(frozen, p.spec());
    assert.throws(() => A.attest(p.spec(), "clm-00000000", "x", "2026-12-05T10:00:00Z"), /unknown claim/);
  } finally { p.done(); }
});

test("marking what was shown writes what `claim present` writes, and leaves nothing unpresented", () => {
  const p = post();
  try {
    // each state is built on a fresh post: the stored file before `claim present`, then what the command and the Studio's marker write
    for (const build of [
      q => { q.edit("caption", "--field", "body", "A brand new caption line."); q.edit("text", "s03", "--field", "body", "I like this workflow. A sentence the team wrote. Another team sentence!"); },
      q => { q.edit("text", "s04", "--field", "body", "We got 40% more saves."); const c = q.spec().claims.find(x => x.text.includes("40%")); q.edit("claim", "dismiss", c.id, "--reason", "count"); },
      q => { q.edit("text", "s03", "--field", "body", "Prices start in 2026."); const c = q.spec().claims.find(x => x.text.includes("2026")); q.edit("claim", "source", c.id, "--type", "third-party", "--url", "https://example.test/y", "--quote", "q", "--caveat", "Check the date."); }
    ]) {
      const q = post();
      try {
        build(q);
        q.edit("claim", "list");
        const before = q.spec();
        assert.ok(["added", "caveats", "decided"].some(k => A.unpresented(before)[k].length), "something is waiting to be shown");
        const marked = A.present(before);
        q.edit("claim", "present");
        const after = q.spec();
        assert.deepEqual(plain(marked.ext.claimsPresented), after.ext.claimsPresented);
        for (const k of ["added", "caveats", "decided"]) assert.equal(A.unpresented(marked)[k].length, 0, k);
        assert.deepEqual(plain(A.present(marked).ext.claimsPresented), after.ext.claimsPresented, "marking twice changes nothing");
        assert.notEqual(marked, before);
      } finally { q.done(); }
    }
  } finally { p.done(); }
});

test("presenting never touches the words or the fingerprint of the script", () => {
  const p = post();
  try {
    p.edit("text", "s03", "--field", "body", "I like this workflow. A sentence the team wrote.");
    p.edit("claim", "list");
    const before = p.spec();
    const marked = A.present(before);
    assert.equal(A.fingerprint(marked, "script"), A.fingerprint(before, "script"));
    const decided = A.attest(before, before.claims[0].id, "[Studio] x", "2026-12-05T10:00:00Z");
    assert.equal(A.fingerprint(decided, "script"), A.fingerprint(before, "script"), "a decision does not un-approve the script");
  } finally { p.done(); }
});
