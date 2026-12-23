#!/usr/bin/env node
/** A pair of six-page proofs in one browser. The same resolver is callable without Chromium for identity.py check. */
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { fileURLToPath } from "node:url";
import { spawnSync } from "node:child_process";
import { parseArgs } from "node:util";
import { loadPlanner } from "./plan.mjs";
import { buildStudioPage, launchChromium, openStudio } from "./cover_video.mjs";
import { broke } from "./usage.mjs";

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.dirname(here);
const read = f => JSON.parse(fs.readFileSync(f,"utf8").replace(/^\uFEFF/,""));
const texts = {
  eg:["المعاينة جاهزة.","راجع الصفحات اللي محتاجة تعديل قبل الحفظ.","معرفتش أعمل المعاينة، راجع الملفات والمتصفح."],
  gulf:["المعاينة جاهزة.","راجع الصفحات اللي تحتاج تعديل قبل الحفظ.","ما قدرت أجهّز المعاينة، تأكّد من الملفات والمتصفح."],
  levant:["المعاينة جاهزة.","راجع الصفحات اللي بدها تعديل قبل الحفظ.","ما قدرت حضّر المعاينة، تأكّد من الملفات والمتصفّح."],
  "msa-white":["المعاينة جاهزة.","راجع الصفحات التي تحتاج إلى تعديل قبل الحفظ.","تعذّر إعداد المعاينة، تحقّق من الملفات والمتصفح."],
  en:["Your preview is ready.","Review the flagged pages before saving.","Could not prepare the preview. Check the files and browser."]
};

export function sanitize(snap) {
  const {CS} = loadPlanner(), reg = CS.core.registry;
  reg.registerFonts({registry:read(path.join(root,"fonts/registry.json")),coverage:read(path.join(root,"fonts/coverage.json"))});
  if (snap.look) {
    const id = snap.base.split("@")[0];
    if (!["creator","notebook","poster","swiss","interface","heritage","presence"].includes(id)) throw Error("preset");
    reg.registerPreset(read(path.join(root,"styles",id,"preset.json")),"");
    const t = CS.core.resolve.post({style:{presetId:snap.base, overrides:snap.look.overrides}});
    CS.core.resolve.slide(t, snap.look.cover);
    return {engine:CS.version,issues:t.adjustments.filter(a=>a.reason==="invalid").map(a=>a.path)};
  }
  reg.registerPreset(read(path.join(root,"styles/identity/preset.json")),"");
  const t = CS.core.resolve.post({style:{presetId:"identity@1.0",identity:snap}});
  const issues = t.adjustments.filter(a => ["invalid","contrast","floor","clamp"].includes(a.reason)).map(a => a.path);
  function compare(a,b,p) {
    if (a && typeof a === "object") for (const [k,v] of Object.entries(a)) compare(v,b?.[k],p+"."+k);
    else if (a !== b) issues.push(p);
  }
  compare(snap.tokens.roles,t.roles,"roles");
  compare(snap.tokens.type,t.type,"type");
  compare(snap.cover,t.identity.cover,"cover");
  compare(snap.chrome,t.identity.chrome,"chrome");
  return { engine:CS.version, issues };
}

function demo(file, brand, spec, dir) {
  const args = [path.join(here,"identity.py"),"demo","--file",file,"--brand",brand,"--out",dir,"--format","json"];
  if (spec) args.push("--spec",spec);
  for (const cmd of [process.env.PYTHON,"python","python3","py"].filter(Boolean)) {
    const r = spawnSync(cmd,args,{encoding:"utf8",env:{...process.env,PYTHONUTF8:"1"},maxBuffer:4*1024*1024});
    if (r.error?.code==="ENOENT") continue;
    if (!r.stdout) throw new Error(r.stderr);
    const result = JSON.parse(r.stdout);
    if (r.status!==0 || !result.ok) throw Object.assign(new Error(result.message),{problem:result});
    return result;
  }
  throw new Error("Python");
}

export async function draw(page,spec,brand,ids,preview) {
  return page.evaluate(async ({spec,brand,ids,preview}) => {
    const {CS} = window;
    const tokens = CS.core.resolve.post(spec,brand);
    const deck = await CS.core.render.deck(spec,brand,{mode:"export",useFrozen:false});
    try {
      await document.fonts.ready;
      const findings = (await CS.qa.runRendered({spec,tokens,deck})).filter(f => ["BLOCK","FIX"].includes(f.sev));
      const pages = ids.map(p => {
        const rows = sev => findings.filter(f => f.sev===sev && (!f.slide || f.slide===p.id || (preview && !ids.some(q=>q.id===f.slide))))
          .map(f => ({rule:f.rule,slide:f.slide,el:f.el,msg:f.msg}));
        return {...p,BLOCK:rows("BLOCK"),FIX:rows("FIX")};
      });
      const cover = pages.find(p=>p.template==="cover");
      const illustration = deck.slides[0]?.el.querySelector('.cs-id-photo[data-media-kind="drawing"]');
      if (cover && illustration) {
        const drawing = spec.slides[0].visual?.anchor || {};
        cover.drawing = drawing.icon || drawing.object;
        cover.drawingContrast = CS.core.color.contrast(illustration.dataset.drawingInk, tokens.tones.field.bg);
      }
      if (!preview) return {pages};
      const w=405,h=540,gap=16,pad=24,bar=60;
      const sheet = document.createElement("canvas");
      sheet.width=pad*2+(w+gap)*deck.slides.length-gap;
      sheet.height=pad+h+bar;
      const ctx=sheet.getContext("2d");
      ctx.fillStyle="#E4E5E8";
      ctx.fillRect(0,0,sheet.width,sheet.height);
      for (const [i,sl] of deck.slides.entries()) {
        const image = await CS.paint.toCanvas(sl.el,{scale:w/1080,painter:"svg"});
        const x=pad+(spec.locale.dialect==="en"?i:deck.slides.length-1-i)*(w+gap);
        ctx.drawImage(image,x,pad,w,h);
        ctx.fillStyle="#242735";
        ctx.textAlign="center";
        ctx.font='600 26px "' + CS.core.registry.fontCss("ibm-plex-sans-arabic") + '",sans-serif';
        ctx.fillText(CS.core.text.digits.convert(String(i+1),spec.locale.digits),x+w/2,h+pad+39);
      }
      return {pages,image:sheet.toDataURL("image/png").split(",")[1],engine:CS.version};
    } finally { deck.dispose(); }
  },{spec,brand,ids,preview});
}

async function sheet(opts,brand) {
  const out=path.resolve(opts.out), work=fs.mkdtempSync(path.join(os.tmpdir(),"cs-identity-"));
  const record={schemaVersion:1,kind:"identity-render",drafts:[]};
  fs.mkdirSync(out,{recursive:true});
  let browser;
  try {
    for (const [i,file] of opts.file.entries()) {
      const run=demo(file,opts.brand,opts.spec,path.join(work,String(i)));
      const studioFile=buildStudioPage({specFile:run.posts[0].file,brandFile:path.resolve(opts.brand),outFile:path.join(work,"studio-"+i+".html")});
      browser ||= await launchChromium({chromium:opts.chromium || process.env.CS_CHROME});
      const studio=await openStudio({browser,studioFile,timeout:40000});
      try {
        const entry={look:run.look,brandHash:run.brandHash,pictures:run.pictures,pages:[],file:"identity-"+(i+1)+".png"};
        for (const post of run.posts) {
          const spec=read(post.file);
          const result=await draw(studio.page,spec,brand,post.pages,post.preview);
          entry.pages.push(...result.pages);
          if (post.preview) {
            record.engine=result.engine;
            fs.writeFileSync(path.join(out,entry.file),Buffer.from(result.image,"base64"));
          }
        }
        if (studio.errors.length) entry.errors=studio.errors.slice(0,3);
        entry.ok=!entry.errors && entry.pages.every(p=>!p.BLOCK.length&&!p.FIX.length);
        record.drafts.push(entry);
      } finally { await studio.close(); }
    }
    record.ok=record.drafts.every(d=>d.ok);
    const target=path.join(out,"identity-render.json"), tmp=target+"."+process.pid+".tmp";
    fs.writeFileSync(tmp,JSON.stringify(record,null,2)+"\n");
    fs.renameSync(tmp,target);
    return record;
  } finally {
    if (browser) await browser.close();
    fs.rmSync(work,{recursive:true,force:true});
  }
}

async function checkProofs({brand, posts}) {
  const dir = path.dirname(posts[0].file);
  const brandFile = path.join(dir,"brand.json");
  if (brand.slug && brand.schemaVersion) fs.writeFileSync(brandFile,JSON.stringify(brand));
  const studioFile = buildStudioPage({specFile:posts[0].file,brandFile:fs.existsSync(brandFile)?brandFile:undefined,
    outFile:path.join(dir,"proof.html")});
  const browser = await launchChromium({chromium:process.env.CS_CHROME});
  try {
    const studio = await openStudio({browser,studioFile,timeout:40000});
    const pages = [];
    try {
      for (const post of posts.slice(1)) {
        try {
          const result = await draw(studio.page,read(post.file),brand,post.pages,false);
          pages.push(...result.pages);
        } catch (error) {
          if (studio.page.isClosed()) throw error;
          pages.push(...post.pages.map(p=>({...p,BLOCK:[{rule:"render"}],FIX:[]})));
        }
      }
      return pages;
    } finally { await studio.close(); }
  } finally { await browser.close(); }
}

async function main() {
  if (process.argv[2]==="--proofs") {
    try {
      console.log(JSON.stringify(await checkProofs(read(0))));
    } catch (e) {
      // The Claude app and Cowork have no browser. The look is still worth keeping without its hand pages.
      if (e.code !== "E_NO_CAPABILITY") throw e;
      console.log(JSON.stringify({noBrowser:true}));
    }
    return;
  }
  if (process.argv[2]==="--sanitize") {
    console.log(JSON.stringify(sanitize(read(0))));
    return;
  }
  if (process.argv.includes("--help")) {
    console.log("usage: node identity_sheet.mjs --file DRAFT [--file DRAFT2] --brand FILE --out DIR [--spec POST] [--format json|text]");
    return;
  }
  let lang="eg", json=process.argv.includes("json");
  try {
    const {values:o}=parseArgs({options:{file:{type:"string",multiple:true},spec:{type:"string"},brand:{type:"string"},out:{type:"string"},format:{type:"string"},chromium:{type:"string"}}});
    json=o.format==="json";
    const brand=read(o.brand);
    lang=brand.locale?.uiDialect || brand.locale?.dialect || "eg";
    if (!o.file?.length || o.file.length>2 || !o.out) throw new Error("usage");
    const data=await sheet(o,brand);
    console.log(json ? JSON.stringify(data) : (texts[lang]||texts.eg)[data.ok?0:1]);
    if (!data.ok) process.exitCode=2;
  } catch (e) {
    if (!e.problem) broke(e);
    const message=e.problem?.message || (texts[lang]||texts.eg)[2];
    console.log(json ? JSON.stringify(e.problem || {ok:false,message,detail:e.message}) : message);
    process.exitCode=2;
  }
}

if (path.resolve(process.argv[1] || "")===fileURLToPath(import.meta.url)) await main();
