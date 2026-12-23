import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../../../", import.meta.url));
const scripts = path.join(root, "plugins/carousel-studio/skills/carousel-design/scripts");
const read = f => JSON.parse(fs.readFileSync(f, "utf8"));
const write = (f, v) => fs.writeFileSync(f, JSON.stringify(v));

test("real identity sheet binds both extremes, the draft and visible brand details", { timeout: 170000 }, t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-identity-test-"));
  t.after(() => fs.rmSync(dir, { recursive:true, force:true }));
  const original = read(path.join(root, "tests/fixtures/brand.eg.creator.json"));
  const brand = path.join(dir, "brands", original.slug, "brand.json");
  fs.mkdirSync(path.dirname(brand), { recursive:true });
  write(brand, original);
  const file = path.join(dir, "1.identity.json"), record = path.join(dir, "identity-render.json");
  const run = (js, args, code = 0) => {
    const result = spawnSync(js ? process.execPath : (process.env.PYTHON || "python"),
      [path.join(scripts, js ? "identity_sheet.mjs" : "identity.py"), ...args, "--format", "json"],
      { env:{...process.env, CS_WORKSPACE:dir, PYTHONUTF8:"1"}, encoding:"utf8", timeout:130000 });
    assert.equal(result.status, code, result.stderr + result.stdout.slice(0,2000));
    return JSON.parse(result.stdout);
  };
  run(false, ["propose", "--slug", original.slug, "--pair","crisp,bold", "--out",dir]);
  const a = read(file);
  const own = structuredClone(a.templates.find(x => x.id==="step-a"));
  own.id = "own-proof";
  own.limits = { title:4, body:8 };
  a.templates.push(own);
  write(file,a);
  run(true, ["--file", file, "--file",path.join(dir,"2.identity.json"), "--brand",brand,"--out",dir]);
  const data = read(record), [entry,other] = data.drafts;
  assert.equal(data.kind, "identity-render");
  assert.ok(data.engine && entry.ok && other.ok);
  const cover = entry.pages[0];
  assert.equal(cover.drawing, "calendar-check");
  assert.ok(cover.drawingContrast >= 3, "the stage illustration must contrast with its panel");
  for (const n of [1,2]) assert.ok(fs.statSync(path.join(dir,"identity-"+n+".png")).size > 10000);
  assert.deepEqual(entry.pages.filter(p => p.template===own.id).map(p => p.size), ["min","max"]);
  const save = ["save","--slug",original.slug,"--file",file,"--approved",entry.look,"--record",record];
  for (const change of [e => {e.ok=false;}, e => {e.look = other.look;}, e => {e.pages.pop();},
                         e => {e.pages[0].BLOCK.push({rule:"test"});}, e => {e.pages[0].FIX.push({rule:"test"}); }]) {
    const bad = structuredClone(data);
    change(bad.drafts[0]);
    write(record,bad);
    run(false,save,2);
  }
  write(record,data);
  for (const changed of [{name:"Other"},{handle:"@other"},{locale:{...original.locale,digits:"arabic-indic"}},
                          {locale:{...original.locale,dialect:"gulf"}}]) {
    write(brand,{...original,...changed});
    run(false,save,2);
  }
  write(brand,original);
  run(false,save);
  assert.equal(read(brand).ext.identity.hash,entry.look);
});
