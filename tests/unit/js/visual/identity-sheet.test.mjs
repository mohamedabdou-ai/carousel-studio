import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath, pathToFileURL } from "node:url";
import { buildStudioPage, launchChromium, openStudio } from "../../../../plugins/carousel-studio/skills/carousel-design/scripts/cover_video.mjs";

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
    run(false,save,65);
  }
  write(record,data);
  for (const changed of [{name:"Other"},{handle:"@other"},{locale:{...original.locale,digits:"arabic-indic"}},
                          {locale:{...original.locale,dialect:"gulf"}}]) {
    write(brand,{...original,...changed});
    run(false,save,65);
  }
  write(brand,original);
  run(false,save);
  assert.equal(read(brand).ext.identity.hash,entry.look);
});

test("private Brand Home draws the saved cover and two pages, with no horizontal overflow", { timeout: 120000 }, async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-private-home-"));
  t.after(() => fs.rmSync(dir, {recursive:true,force:true}));
  const brand = read(path.join(root,"tests/fixtures/brand.eg.creator.json"));
  const profile = path.join(dir,"brands",brand.slug,"brand.json");
  fs.mkdirSync(path.dirname(profile),{recursive:true});
  write(profile,brand);
  function run(script, ...args) {
    const r = spawnSync(process.env.PYTHON || "python",[path.join(scripts,script),...args,"--format","json"],
      {encoding:"utf8",env:{...process.env,CS_WORKSPACE:dir,PYTHONUTF8:"1"}});
    assert.equal(r.status,0,r.stdout + r.stderr);
    return JSON.parse(r.stdout);
  }
  const draft = run("identity.py","propose","--slug",brand.slug,"--count","1","--out",dir).drafts[0];
  run("identity.py","demo","--file",draft.file,"--brand",profile,"--out",dir);
  run("identity.py","save","--slug",brand.slug,"--file",draft.file,"--approved",draft.look,"--via","page");
  const logo = path.join(dir,"leaf.svg");
  fs.writeFileSync(logo,'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20"><circle cx="10" cy="10" r="9" fill="#176540"/></svg>');
  run("identity.py","product","add","--slug",brand.slug,"--name","Lime","--logo",logo);
  const file = path.join(dir,"home.html");
  run("build_studio.py","--brand-home","--brand",profile,"--standalone","--out",file);
  const browser = await launchChromium({chromium:process.env.CS_CHROME});
  t.after(() => browser.close());
  const page = await browser.newPage({offline:true});
  const errors = [];
  page.on("pageerror", e=>errors.push(e.message));
  await page.goto(pathToFileURL(file).href);
  const panel = page.locator(".bb-fixed");
  await panel.waitFor({timeout:12000});
  await panel.locator(".ui-frame-in > *").nth(2).waitFor({timeout:10000});
  assert.match(await panel.innerText(),/شكلك الثابت/);
  assert.equal(await panel.locator("button,input,select").count(),0);
  assert.equal(await panel.locator("img[alt=Lime]").count(),1);
  for (const width of [390,1440]) for (const theme of ["dark","light"]) {
    await page.setViewportSize({width,height:900});
    await page.emulateMedia({colorScheme:theme});
    await panel.scrollIntoViewIfNeeded();
    await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
    const result = await panel.evaluate(el=>({
      fits:el.scrollWidth<=el.clientWidth+1 && document.documentElement.scrollWidth<=innerWidth+1,
      widths:Array.from(el.querySelectorAll(".ui-frame-in > *"), s=>s.getBoundingClientRect().width),
      logos:[...el.querySelectorAll("img")].every(i=>i.naturalWidth>0),
    }));
    assert.ok(result.fits && result.logos && result.widths.length===3 && result.widths.every(w=>w>=240 && w<=390),JSON.stringify(result));
  }
  assert.deepEqual(errors,[]);
});

test("the Brand Book reads with any palette, and a saved look replaces the ready-made style in it", { timeout: 120000 }, async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "cs-book-"));
  t.after(() => fs.rmSync(dir, {recursive:true,force:true}));
  const browser = await launchChromium({chromium:process.env.CS_CHROME});
  t.after(() => browser.close());
  const dark = {bg:"#180D0E",ink:"#FFEAEC",accent:"#6D1F2F",accent2:"#D8B260"}, pale = {bg:"#FFFDF5",ink:"#1B1B1B",accent:"#F5D90A"};
  for (const [i,[palette,saved]] of [[dark,true],[dark,false],[pale,false]].entries()) {
    const home = path.join(dir,String(i)), file = path.join(home,"home.html");
    const brand = read(path.join(root,"tests/fixtures/brand.eg.creator.json")), profile = path.join(home,"brands",brand.slug,"brand.json");
    brand.visual.palette = palette;
    brand.voice.ctaStyle = "save";
    brand.locale.countries = ["KW"];
    brand.strategy.intentMix = {save:0.3,send:0.2,reach:0.2,sell:0.3};
    fs.mkdirSync(path.dirname(profile),{recursive:true});
    write(profile,brand);
    function run(script, ...args) {
      const r = spawnSync(process.env.PYTHON || "python",[path.join(scripts,script),...args,"--format","json"],
        {encoding:"utf8",env:{...process.env,CS_WORKSPACE:home,PYTHONUTF8:"1"}});
      assert.equal(r.status,0,r.stdout + r.stderr);
      return JSON.parse(r.stdout);
    }
    if (saved) {
      const draft = run("identity.py","propose","--slug",brand.slug,"--count","1","--out",home).drafts[0];
      const spec = read(path.join(scripts,"../data/look-sample.spec.json")), post = path.join(home,"demo-post.json");
      spec.brand = {slug:brand.slug};
      write(post,spec);
      run("identity.py","demo","--file",draft.file,"--spec",post,"--brand",profile,"--out",home);
      run("identity.py","save","--slug",brand.slug,"--file",draft.file,"--approved",draft.look,"--via","page");
    }
    run("build_studio.py","--brand-home","--brand",profile,"--standalone","--out",file);
    const page = await browser.newPage({offline:true,viewport:{width:1100,height:900}});
    await page.goto(pathToFileURL(file).href);
    await page.locator(".bb-foot").waitFor({timeout:12000});
    const seen = await page.evaluate(() => {
      const hex = value => { const n = value.match(/[\d.]+/g).map(Number); return n.length > 3 && !n[3] ? null : "#" + n.slice(0,3).map(v => Math.round(v).toString(16).padStart(2,"0")).join(""); };
      const faint = Array.from(document.querySelectorAll(".bb *")).filter(el => !el.closest(".ui-frame-in,.bb-pairchip") && el.getClientRects().length
        && Array.from(el.childNodes).some(n => n.nodeType === 3 && n.textContent.trim())).filter(el => {
        let at = el, ground = null;
        while (at && !(ground = hex(getComputedStyle(at).backgroundColor))) at = at.parentElement;
        return CS.core.color.contrast(hex(getComputedStyle(el).color), ground || "#ffffff") < 4.5;
      }).map(el => el.className + ": " + el.textContent.trim().slice(0,40));
      return {faint, text:document.querySelector(".bb").innerText, sections:document.querySelectorAll(".bb-sec").length, styled:!!document.getElementById("bb-preset"), fonts:document.querySelectorAll(".bb-fontbtn").length};
    });
    assert.deepEqual(seen.faint,[]);
    assert.match(seen.text,/الكويت/);
    assert.match(seen.text,/أسلوب الدعوة\s+احفظ/);
    assert.deepEqual([seen.sections,seen.styled,seen.fonts > 0],saved ? [6,true,false] : [6,true,true]);
    assert.match(seen.text,/القسم 6\s+الاستراتيجية/);
    if (saved) assert.equal(await page.locator("#bb-preset .bb-fixed").count(),1);
    await page.close();
  }
});

test("all seven saved presets paint the same PNG as a hand-written post", {timeout:160000}, async t => {
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),"cs-look-pixels-"));
  t.after(()=>fs.rmSync(dir,{recursive:true,force:true}));
  const brandFile=path.join(root,"tests/fixtures/brand.eg.creator.json"), brand=read(brandFile);
  const sample=read(path.join(scripts,"../data/look-sample.spec.json"));
  sample.brand={slug:brand.slug};
  sample.slides=[
    {id:"s01",n:1,type:"cover",headline:"خطّة صغيرة",variant:"center",visual:{tone:"field",anchor:{kind:"icon",icon:"target"}}},
    {id:"s02",n:2,type:"step",title:"اختار هدف",body:"خلّي أول خطوة بسيطة",
      free:{html:'<div class="f-root"><h2 data-field="title"></h2><p data-field="body"></p></div>',
            css:".f-root{display:flex;flex-direction:column;gap:40px;justify-content:center}"}},
    {id:"s03",n:3,type:"cta",title:"ابدأ النهارده",cta:{kind:"save",text:"احفظ الخطة"}}
  ];
  const presets=["creator","notebook","poster","swiss","interface","heritage","presence"];
  const hand=presets.map(id=>({...sample,style:{presetId:id+"@1.0",overrides:{"roles.accent":"#327154"}}}));
  const script = [
    "import sys,json,copy",
    "sys.path.insert(0,sys.argv[1])",
    "from _cs import identity as I, identity_templates as tpl, schema",
    "out=[]",
    "for s in json.load(sys.stdin):",
    " source=copy.deepcopy(s)",
    " source['slides'][0]['headline']='New words'",
    " source['slides'][0]['visual']['anchor']['icon']='book-open'",
    " doc, skipped=tpl.recover(source)",
    " assert not skipped and not schema.validate_named('identity',doc)",
    " s['style']={}",
    " del s['slides'][0]['variant'],s['slides'][0]['visual']['tone'],s['slides'][1]['free']",
    " spec, report=I.compile_post(s,doc)",
    " assert report['templates']==['own-s02'] and 'identity' not in spec['style']",
    " out.append([spec,doc])",
    "print(json.dumps(out))"
  ].join("\n");
  const run=spawnSync(process.env.PYTHON||"python",["-c",script,scripts],{encoding:"utf8",input:JSON.stringify(hand),env:{...process.env,PYTHONUTF8:"1"}});
  assert.equal(run.status,0,run.stderr);
  const outputs=JSON.parse(run.stdout);
  const file=path.join(dir,"spec.json");
  write(file,hand[0]);
  const studioFile=buildStudioPage({specFile:file,brandFile,outFile:path.join(dir,"studio.html")});
  const browser=await launchChromium({chromium:process.env.CS_CHROME});
  const studio=await openStudio({browser,studioFile,timeout:50000});
  try {
    const schema=read(path.join(scripts,"../schemas/identity.schema.json"));
    await studio.page.evaluate(s=>CS.core.schema.register("identity",s),schema);
    for (const [i,[spec,doc]] of outputs.entries()) {
      const result=await studio.page.evaluate(async ({spec,doc,hand,brand})=>{
        const errors=CS.core.schema.validate("identity",doc).errors;
        async function png(data) {
          const deck=await CS.core.render.deck(data,brand,{mode:"export",useFrozen:false});
          try {
            await document.fonts.ready;
            const pictures=[];
            for(const sl of deck.slides) pictures.push((await CS.paint.toCanvas(sl.el,{scale:1,painter:"svg"})).toDataURL());
            return pictures;
          } finally { deck.dispose(); }
        }
        const manual=await png(hand), compiled=await png(spec);
        return {errors,identical:manual.map((a,j)=>a===compiled[j])};
      },{spec,doc,hand:hand[i],brand});
      assert.deepEqual(result,{errors:[],identical:[true,true,true]},presets[i]);
    }
  } finally {await studio.close();await browser.close();}
});

test("a cover finding cannot reject an unrelated hand page during extraction", async () => {
  const { draw } = await import(pathToFileURL(path.join(scripts,"identity_sheet.mjs")).href);
  const page = {evaluate: async (callback, data) => {
    const CS = {core:{resolve:{post:()=>({})},render:{deck:async()=>({slides:[],dispose(){}})}},
      qa:{runRendered:async()=>[
        {slide:"s01",sev:"BLOCK",rule:"cover-only"},
        {slide:"s02",sev:"FIX",rule:"this-page"},
        {sev:"BLOCK",rule:"whole-deck"},
      ]}};
    const {runInNewContext} = await import("node:vm");
    return runInNewContext("("+callback.toString()+")(data)",{data,window:{CS},document:{fonts:{ready:Promise.resolve()}}});
  }};
  const out=await draw(page,{}, {}, [{id:"s02",template:"own-s02",size:"max"}], false);
  assert.equal(out.pages[0].BLOCK.map(x=>x.rule).join(","),"whole-deck");
  assert.equal(out.pages[0].FIX.map(x=>x.rule).join(","),"this-page");
});

test("sheet labels and order follow the post locale", async () => {
  const {sheetHTML} = await import(pathToFileURL(path.join(scripts,"review_sheet.mjs")).href);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),"cs-sheet-"));
  try {
    const f = path.join(dir,"01-cover.png");
    fs.writeFileSync(f,Buffer.from([137,80,78,71,13,10,26,10]));
    const ar = sheetHTML([f],{locale:{dialect:"gulf",digits:"arabic-indic"}});
    assert.match(ar,/dir="rtl"/);
    assert.match(ar,/>٠١</);
    const en = sheetHTML([f],{locale:{dialect:"en",digits:"western"}});
    assert.match(en,/dir="ltr"/);
    assert.match(en,/>01</);
  } finally { fs.rmSync(dir,{recursive:true,force:true}); }
});

test("demo pages only show the look, and first-run steps leave the cover visible on real posts", {timeout:150000}, async t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),"cs-demo-page-"));
  t.after(() => fs.rmSync(dir,{recursive:true,force:true}));
  const brand = read(path.join(root,"tests/fixtures/brand.msa.indic.json"));
  brand.ext = {coverKind:"still"};
  const profile = path.join(dir,"brands",brand.slug,"brand.json");
  fs.mkdirSync(path.dirname(profile),{recursive:true});
  write(profile,brand);
  function run(script,...args) {
    const r = spawnSync(process.env.PYTHON || "python",[path.join(scripts,script),...args,"--format","json"],
      {encoding:"utf8",env:{...process.env,CS_WORKSPACE:dir,PYTHONUTF8:"1"}});
    assert.equal(r.status,0,r.stdout+r.stderr);
    return JSON.parse(r.stdout);
  }
  const draft = run("identity.py","propose","--slug",brand.slug,"--count","1","--out",dir).drafts[0];
  run("identity.py","demo","--file",draft.file,"--brand",profile,"--out",dir);
  const browser = await launchChromium({chromium:process.env.CS_CHROME});
  t.after(()=>browser.close());
  for (const demo of [false,true]) {
    const file = path.join(dir,"post.html"), post = path.join(dir,"post.json");
    const spec = read(path.join(dir,"demo.json"));
    spec.brief.topic = "عنوان آخر";
    spec.slides[0].headline = "أسبوعك\nفي ==صفحة==";
    if (!demo) delete spec.ext.identityDemo;
    write(post,spec);
    run("build_studio.py","--view","design","--spec",post,"--brand",profile,"--standalone","--out",file);
    const page = await browser.newPage({offline:true,viewport:{width:390,height:844}});
    await page.goto(pathToFileURL(file).href);
    await page.locator(".ui-big .ui-frame-in > *").first().waitFor({timeout:15000});
    const seen = await page.evaluate(() => {
      const el = s => document.querySelector(s);
      const hint = el(".ui-firstrun");
      return [el(".ui-doc-title").textContent, el(".ui-stage-count").textContent,
        !!hint, !hint || hint.getBoundingClientRect().bottom <= el(".ui-big").getBoundingClientRect().top,
        !!el(".ui-qachip"), !!el('[data-screen="export"]'), !!el('[data-screen="check"]')];
    });
    if (demo) assert.equal(await page.locator(".ui-film-dot").count(),0);
    if (!demo) assert.equal(await page.locator(".ui-cover-play:visible").count(),0);
    assert.deepEqual(seen,["أسبوعك في صفحة","١ من ٦",!demo,true,!demo,!demo,!demo]);
    await page.close();
  }
});
