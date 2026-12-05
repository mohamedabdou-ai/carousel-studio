import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { withFreeStudio, PRIVATE, SK, ROOT } from './free-harness.mjs';
import { paintBothScored } from '../parity/lib/painters.mjs';

test('a talking portrait alone protects the same cover at the Python design checkpoint and in the JS picker', {timeout:120000}, async () => {
  const fixture = name => JSON.parse(fs.readFileSync(path.join(ROOT,'tests/fixtures',name),'utf8'));
  const spec = fixture('free/sample.spec.json'), brand = fixture('brand.eg.creator.json');
  spec.style = {presetId:'presence@1.0'};
  spec.slides[0] = {id:'s01',n:1,type:'cover',headline:'A short title'};
  spec.cover = {motion:{recipe:'zoom'}};
  spec.assets = [{id:'talk',kind:'image',mime:'image/png',ref:'asset:talk'}];
  brand.visual.presenter = {version:1,poses:{talking:{portraitAssetId:'talk'}}};
  const variants = [null,'top'];
  const check = [
    'import json, sys, validate',
    'spec, brand, variants = json.load(sys.stdin)',
    'issues = []',
    'for variant in variants:',
    '    if variant: spec["slides"][0]["variant"] = variant',
    '    issues.append(any(r["path"] == "/cover/motion/recipe" for r in validate.structure_checks(spec, "design", brand)))',
    'print(json.dumps(issues))'
  ].join('\n');
  const py = spawnSync(process.env.PYTHON || 'python',['-B','-c',check], {
    cwd:path.join(SK,'scripts'),input:JSON.stringify([spec,brand,variants]),encoding:'utf8',
    env:{...process.env,PYTHONIOENCODING:'utf-8'}
  });
  assert.equal(py.status,0,py.stderr);
  assert.deepEqual(JSON.parse(py.stdout),[true,false], 'design checkpoint protects the talking portrait only on a presenter cover');
  await withFreeStudio(async ({page}) => {
    const js = await page.evaluate(({spec,brand,variants}) => variants.map(variant => {
      if (variant) spec.slides[0].variant = variant;
      return !CS.motion.list({spec,brand,shippedOnly:true}).some(r => r.id === 'zoom');
    }),{spec,brand,variants});
    assert.deepEqual(js,JSON.parse(py.stdout));
  });
});

test('Presence presenter protects the active Studio motion picker and resolves a semantic free picture', {timeout: 120000}, async () => {
  await withFreeStudio(async ({page}) => {
    const template = fs.readFileSync(path.join(SK,'templates/cover.hf.html'),'utf8');
    const r = await page.evaluate(async template => {
      const spec = JSON.parse(document.getElementById('cs-spec').textContent);
      const brand = JSON.parse(document.getElementById('cs-brand').textContent);
      const asset = {id:'wave', kind:'image', aiGenerated:false, mime:'image/svg+xml', ref:'data:image/svg+xml;base64,'+btoa('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320"><rect width="320" height="320" fill="red"/></svg>')};
      spec.assets = [asset]; spec.style = {presetId:'presence@1.0'};
      spec.cover = { presenter:{assetId:'wave', treatment:'framed'}, motion:{recipe:'highlight-sweep',feel:'calm',seconds:6,fps:30,source:'internal'} };
      delete spec.frozen;
      spec.slides = [
        {id:'s01',n:1,type:'cover',variant:'presenter',headline:'Urgent deadline today'},
        {id:'s02',n:2,type:'step',title:'First step'},
        {id:'s03',n:3,type:'checklist',title:'List',bullets:['Save'],free:{html:'<div class="f-row"><h2 data-field="title"></h2><div class="f-photo cs-presence-pose" data-picture="presenter"></div></div>',css:'.f-photo { width:360px; height:400px; }'}}
      ];
      brand.visual.presenter = {version:1,poses:{pointing:{portraitAssetId:'wave',face:{x:.3,y:.1,w:.4,h:.5}}}};
      const deck = await CS.core.render.deck(spec,brand,{mode:'export',useFrozen:false});
      try {
        const photo = deck.slides[2].el.querySelector('.cs-presence-pose'), cover = deck.slides[0].el;
        const options = CS.motion.list({spec,brand,shippedOnly:true}).map(x=>x.id).sort();
        const active = CS.ui.current;
        const checked = CS.core.schema.validate('spec',spec);
        if (!checked.ok) throw new Error(JSON.stringify(checked.errors));
        await active.setSpec(spec);
        const picker = CS.motion.list({shippedOnly:true}).map(x=>x.id).sort();
        const blocked = {};
        for (const recipe of ['story','map-dots','drop-clock','zoom','racing-clock']) {
          try { CS.motion.build(cover,{recipe}); } catch(e) { blocked[recipe]=e.message; }
        }
        const rec = CS.motion.recommend(spec).recipe;
        spec.cover.motion.recipe = 'zoom';
        const savedDeck = await CS.core.render.deck(spec,brand,{mode:'export'});
        let note, savedMotion;
        try {
          const results = await CS.qa.runRendered({spec, brand, deck:savedDeck, tokens:savedDeck.tokens}, {gates:['D6']});
          note = results.find(row => row.rule === 'D6.presenter-motion');
          savedMotion = CS.motion.build(savedDeck.slides[0].el,{recipe:'zoom'}).recipe;
        } finally { savedDeck.dispose(); }
        const native = {...spec, style:{presetId:'creator@1.0'}, slides:[{...spec.slides[0],variant:'top'}]};
        const unrestricted = CS.motion.list({shippedOnly:true,spec:native}).some(x=>x.id==='story');
        // An existing excluded recipe still exports a source composition through the same prepareCover as video.
        const hf = document.createElement('script');
        hf.type='text/plain'; hf.id='cs-hf-template'; hf.textContent=template; document.head.append(hf);
        const source = await CS.export.source(spec,{brand});
        const file = source.files.find(f => f.path === 'cover.hf.html');
        if (!file) throw new Error(JSON.stringify(source.skipped));
        const html = new DOMParser().parseFromString(new TextDecoder().decode(file.bytes),'text/html');
        const exportRecipe = JSON.parse(html.getElementById('cs-timeline').textContent).recipe;
        const switched = structuredClone(native);
        delete switched.cover.presenter;
        delete switched.slides[0].variant;
        switched.cover.motion.recipe = 'story';
        brand.visual.presenter.poses = {talking:{portraitAssetId:'wave'}};
        const presence = {id:'presence',presetId:'presence',kind:'preset',version:'1.0'};
        const preview = CS.ui._pure.lookPreviewSpec(switched,presence,brand);
        let chosen;
        const ctx = {spec:switched, brand, canvas:() => switched.canvas, presets:() => [CS.core.registry.getPreset('presence')],
          commit(fn) { chosen=fn(switched); return false; }};
        CS.ui._.looksSection(ctx).querySelector('[data-preset="presence"]').click();
        const switchedDeck = await CS.core.render.deck(chosen,brand,{mode:'export'});
        let applied;
        try {
          const el = switchedDeck.slides[0].el;
          applied = [chosen.cover.motion.recipe, CS.motion.build(el, chosen.cover.motion).recipe,
            el.querySelector('[data-presenter-pose]')?.dataset.presenterPose];
        } finally { switchedDeck.dispose(); }
        const fixedTop = structuredClone(switched);
        fixedTop.slides[0].variant = 'top';
        const keep = CS.ui._pure.lookPreviewSpec(fixedTop,presence,brand).cover.motion.recipe;
        const old = structuredClone(spec);
        old.slides[2].free.html = old.slides[2].free.html.replace('data-picture="presenter"','data-picture="wave"');
        brand.visual.presenter.frequency = 'cover-only';
        const hidden = await CS.core.render.slide(old,brand,2,{mode:'export'});
        const obeys = !hidden.el.querySelector('.cs-presence-pose img'); hidden.el.remove();
        delete brand.visual.presenter;
        const historical = await CS.core.render.slide(old,brand,2,{mode:'export'});
        const archived = historical.el.querySelector('.cs-presence-pose img')?.getAttribute('src') === asset.ref; historical.el.remove();
        return {options,picker,rec,blocked,note,savedMotion,exportRecipe,preview:preview.cover.motion.recipe,applied,keep,original:switched.cover.motion.recipe,unrestricted,obeys,archived,picture:photo?.dataset.asset,pose:photo?.dataset.presenterPose,
          treatment:photo?.dataset.treatment,face:photo?.dataset.presenterFace,image:photo?.querySelector('img')?.getAttribute('src')===asset.ref};
      } finally { deck.dispose(); }
    },template);
    assert.deepEqual(r.options,['arrive','calm','counter','curtain','highlight-sweep','none','notify','read-along','reorder','split','stamp','tally']); assert.deepEqual(r.picker,r.options);
    assert.equal(r.rec,'highlight-sweep'); assert.equal(r.unrestricted,true);
    for (const key of ['story','map-dots','drop-clock','zoom','racing-clock']) assert.match(r.blocked[key] || '',/highlight-sweep.*calm/,key);
    assert.equal(r.savedMotion,'highlight-sweep');
    assert.equal(r.note?.sev,'NOTE'); assert.match(r.note.msg.ar,/الوجه/); assert.match(r.note.msg.en,/face/);
    assert.equal(r.exportRecipe,'highlight-sweep'); assert.equal(r.preview,'highlight-sweep');
    assert.deepEqual(r.applied,['highlight-sweep','highlight-sweep','talking']);
    assert.equal(r.keep,'story'); assert.equal(r.original,'story');
    assert.equal(r.obeys,true); assert.equal(r.archived,true);
    assert.deepEqual([r.pose,r.picture,r.treatment,r.face,r.image],['pointing','wave','framed','0.3,0.1,0.4,0.5',true]);
  });
});

test('free design: real compose, painters, safety QA, Studio editing and determinism', { timeout: 180000 }, async t => {
  await withFreeStudio(async ({ page, errors }) => {
    await t.test('creator and poster compose fields, literals, art, marks, tones and scoped CSS in RTL', async () => {
      const result = await page.evaluate(async () => {
        window.__freeSpec = JSON.parse(document.getElementById('cs-spec').textContent);
        window.__freeBrand = JSON.parse(document.getElementById('cs-brand').textContent);
        const rows = [];
        for (const preset of ['creator', 'poster']) {
          const spec = structuredClone(__freeSpec); spec.style.presetId = preset + '@1.0';
          const r = await CS.core.render.slide(spec, __freeBrand, 1, { mode: 'export', useFrozen: false });
          r.el.dataset.testPreset = preset;
          const field = r.el.querySelector('[data-field="headline"]'), tone = r.el.querySelector('[data-tone="field"]');
          rows.push({ preset, free: !!r.el.querySelector('main.cs-content.cs-free[data-layer="content"]'), dir: r.el.dir, text: field.textContent, expected: spec.slides[1].headline, words: field.querySelectorAll('.w').length, icon: !!r.el.querySelector('.cs-free svg[data-icon]'), object: !!r.el.querySelector('.cs-free svg[data-object]'), marks: r.el.querySelectorAll('.cs-marks path').length, tone: getComputedStyle(tone).backgroundColor, expectedTone: r.tokens.tones.field.bg, scoped: r.el.querySelector('[data-cs-free-css]').textContent, size: getComputedStyle(field).fontSize, chrome: !!r.el.querySelector('.cs-header') && !!r.el.querySelector('.cs-counter'), anchor: !!r.el.querySelector('.cs-art'), html: r.el.outerHTML });
        }
        return rows;
      });
      for (const r of result) {
        assert.equal(r.free, true, r.preset); assert.equal(r.dir, 'rtl'); assert.equal(r.text, r.expected);
        assert.ok(r.words > 0); assert.equal(r.icon, true); assert.equal(r.object, true); assert.ok(r.marks > 0, r.preset + ' marks');
        assert.equal(r.size, '80px'); assert.equal(r.chrome, true); assert.equal(r.anchor, false);
        assert.match(r.scoped, /\.cs-slide\[data-cs-slide="s02"\] \.cs-free/);
        assert.doesNotMatch(r.tone, /rgba\(0, 0, 0, 0\)/);
      }
    });
    await t.test('both painters agree on two free slides at SSIM >= 0.98', async () => {
      await page.evaluate(async () => {
        window.__freeDeck = await CS.core.render.deck(__freeSpec, __freeBrand, { mode: 'export', useFrozen: false, slideIds: ['s02', 's03'] });
        __freeDeck.slides.forEach(r => { r.el.dataset.parity = r.id; });
      });
      for (const id of ['s02', 's03']) {
        const r = await paintBothScored(page, `[data-parity="${id}"]`, { scale: .5 });
        fs.writeFileSync(path.join(PRIVATE, id + '-svg.png'), r.svgPng); fs.writeFileSync(path.join(PRIVATE, id + '-replay.png'), r.replayPng);
        console.log(`${id} painter SSIM ${r.ssim}`); assert.ok(r.ssim >= .98, `${id}: ${r.ssim}`);
      }
    });
    await t.test('all contract mark names settle and every local tone remains readable', async () => {
      const rows = await page.evaluate(async () => {
        const out = [];
        for (const mark of CS.visual.free.contract().art.mark.values) {
          const spec = structuredClone(__freeSpec); spec.slides[1].free.html = '<h2 data-tone="invert" data-field="headline" data-mark="' + mark + '"></h2>'; spec.slides[1].free.css = 'h2{font-size:64px}';
          const r = await CS.core.render.slide(spec, __freeBrand, 1, { mode: 'export', useFrozen: false });
          const path = r.el.querySelector('.cs-marks path');
          out.push({ mark, marks: r.el.querySelectorAll('.cs-marks path').length, contrast: path ? CS.core.color.contrast(path.getAttribute('stroke') || path.getAttribute('fill'), r.tokens.tones.invert.bg) : 0 }); r.el.remove();
        }
        const d = await CS.core.render.deck(__freeSpec, __freeBrand, { mode: 'export', useFrozen: false, slideIds: ['s02', 's03', 's04'] });
        const findings = await CS.qa.runRendered({ spec: __freeSpec, tokens: d.tokens, deck: d }, { gates: ['D3', 'D4', 'D5', 'C2.text-dropped', 'C2.text-duplicated'] });
        d.dispose(); return { out, findings };
      });
      for (const r of rows.out) { assert.ok(r.marks > 0, r.mark); assert.ok(r.contrast >= 3, r.mark + ' contrast'); }
      assert.deepEqual(rows.findings, []);
    });
    await t.test('preset chrome retains the native band geometry on every free slide', async () => {
      const result = await page.evaluate(async () => {
        function chrome(deck) { return deck.slides.slice(1).filter(r => r.el.dataset.type !== 'cta').map(r => {
          const root = r.el.getBoundingClientRect();
          return ['.cs-header', '.cs-footer', '.cs-counter', '.cs-swipe'].map(sel => {
            const n = r.el.querySelector(sel); if (!n) return null;
            const rect = n.getBoundingClientRect(); return { text: n.textContent, x: rect.x - root.x, y: rect.y - root.y, w: rect.width, h: rect.height, color: getComputedStyle(n).color };
          });
        }); }
        const native = structuredClone(__freeSpec); native.slides.forEach(s => { if (s.free) { delete s.free; s.visual = { anchor: { kind: 'none' }, tone: 'base', recipe: 'under' }; } });
        const freeDeck = await CS.core.render.deck(__freeSpec, __freeBrand, { mode: 'export', useFrozen: false });
        const nativeDeck = await CS.core.render.deck(native, __freeBrand, { mode: 'export', useFrozen: false });
        // A free CTA carries its own ask: the save pill steps aside and the counter keeps the place it has on every other slide.
        const counters = freeDeck.slides.slice(1).map(r => { const c = r.el.querySelector('.cs-counter'), p = r.el.querySelector('.cs-savepill'); return { x: Math.round(c.getBoundingClientRect().x - r.el.getBoundingClientRect().x), pill: !!p && getComputedStyle(p).display !== 'none' }; });
        const out = { free: chrome(freeDeck), native: chrome(nativeDeck), counters }; freeDeck.dispose(); nativeDeck.dispose(); return out;
      });
      assert.deepEqual(result.free, result.native);
      assert.equal(new Set(result.counters.map(c => c.x)).size, 1, JSON.stringify(result.counters));
      assert.ok(result.counters.every(c => !c.pill));
    });
    await t.test('frozen free copy verifies and HTML or CSS changes invalidate it', async () => {
      const result = await page.evaluate(async () => {
        const spec = structuredClone(__freeSpec), deck = await CS.core.render.deck(spec, __freeBrand, { mode: 'export', useFrozen: false });
        spec.frozen = CS.core.freeze.capture(deck.slides, spec, deck.tokens);
        const ok = CS.core.freeze.verify(spec, deck.tokens);
        const css = structuredClone(spec); css.slides[1].free.css += 'h2{color:var(--cs-ink)}';
        const html = structuredClone(spec); html.slides[1].free.html += '<p>new literal</p>';
        const again = await CS.core.render.deck(spec, __freeBrand, { mode: 'export' });
        const integrity = await CS.qa.runRendered({ spec, tokens: again.tokens, deck: again }, { gates: ['C2.text-dropped', 'C2.text-duplicated'] });
        deck.dispose(); again.dispose(); return { ok, css: CS.core.freeze.verify(css, deck.tokens), html: CS.core.freeze.verify(html, deck.tokens), integrity };
      });
      assert.equal(result.ok.ok, true, JSON.stringify(result.ok));
      assert.equal(result.css.ok, false); assert.equal(result.html.ok, false); assert.deepEqual(result.integrity, []);
    });
    await t.test('missing text, duplicate text and overflow are caught; planner gates skip free slides', async () => {
      const result = await page.evaluate(async () => {
        const spec = structuredClone(__freeSpec), s = spec.slides[1];
        s.free.html = '<h2 data-field="headline"></h2><p class="f-over">Visible text</p>';
        s.free.css = '.f-over{width:20px;height:20px;white-space:nowrap;font-size:48px}';
        s.visual = { anchor: { kind: 'icon', icon: 'nonexistent', value: '99 99 99' }, tone: 'invert', recipe: 'nonsense' };
        const deck = await CS.core.render.deck(spec, __freeBrand, { mode: 'export', useFrozen: false, slideIds: [s.id] });
        const findings = await CS.qa.runRendered({ spec, brand: __freeBrand, tokens: deck.tokens, deck }, { gates: ['D2', 'D3', 'D4', 'D5', 'D9', 'C2.text-dropped', 'C2.text-duplicated', 'VA2.anchor-size'] });
        const text = CS.qa.runText({ spec, brand: __freeBrand }, { gates: ['VA1', 'VA3', 'VA4', 'VA6', 'VA7', 'VA8', 'D8.anchor-run', 'D8.tone-run', 'C2.figure-repeat'] });
        const duplicateSpec = structuredClone(__freeSpec), ds = duplicateSpec.slides[1]; ds.free.html += '<p data-field="headline"></p>';
        const dup = await CS.core.render.deck(duplicateSpec, __freeBrand, { mode: 'export', useFrozen: false, slideIds: [ds.id] });
        const dupFindings = await CS.qa.runRendered({ spec: duplicateSpec, tokens: dup.tokens, deck: dup }, { gates: ['C2.text-duplicated'] });
        deck.dispose(); dup.dispose();
        return { findings, text, dupFindings };
      });
      assert.ok(result.findings.some(f => f.rule === 'D2.overflow'), JSON.stringify(result.findings));
      assert.ok(result.findings.some(f => f.rule === 'C2.text-dropped' && f.el === 's02.sub'));
      assert.ok(result.dupFindings.some(f => f.rule === 'C2.text-duplicated'));
      assert.ok(!result.findings.some(f => f.rule.startsWith('VA')));
      assert.ok(!result.text.some(f => f.slide === 's02' && /^(VA|D8\.)/.test(f.rule)), JSON.stringify(result.text));
      assert.ok(!result.text.some(f => f.slide === 's02' && f.rule === 'C2.figure-repeat'));
    });
    await t.test('same free render produces identical DOM and PNG bytes twice', async () => {
      const result = await page.evaluate(async () => {
        const out = [];
        for (let i = 0; i < 2; i++) {
          const r = await CS.core.render.slide(__freeSpec, __freeBrand, 1, { mode: 'export', useFrozen: false });
          const canvas = await CS.paint.toCanvas(r.el, { painter: 'svg', scale: .5 });
          out.push({ html: r.el.outerHTML, png: canvas.toDataURL('image/png') }); r.el.remove();
        }
        return { html: out[0].html === out[1].html, png: out[0].png === out[1].png };
      });
      assert.deepEqual(result, { html: true, png: true });
    });
    await t.test('Studio edits fields and literal source; Slide tab resets to automatic', async () => {
      await page.evaluate(() => { CS.ui.current.select('s02'); });
      const selector = '.ui-frame-in > .cs-slide[data-cs-slide="s02"] .cs-free';
      await page.locator(selector + ' [data-field="headline"][contenteditable="true"]').waitFor();
      const edit = page.locator(selector + ' [data-free-edit="0"][contenteditable="true"]');
      await edit.fill('نص جديد للتجربة'); await edit.blur();
      await page.waitForFunction(() => CS.ui.current.getSpec().slides[1].free.html.includes('نص جديد للتجربة'));
      const field = page.locator(selector + ' [data-field="headline"][contenteditable="true"]');
      await field.fill('عنوان جديد للتجربة'); await field.blur();
      await page.waitForFunction(() => CS.ui.current.getSpec().slides[1].headline === 'عنوان جديد للتجربة');
      await page.evaluate(() => CS.ui.current._ctx.setTab('slide'));
      await page.locator('[data-free-reset]').click();
      await page.waitForFunction(() => !CS.ui.current.getSpec().slides[1].free);
      assert.equal(await page.evaluate(() => CS.ui.current.getSpec().slides[1].headline), 'عنوان جديد للتجربة');
    });
    assert.deepEqual(errors, []);
  });
});

test('Presence writes a source line only under a sourced figure and never in the creator name', {timeout: 120000}, async () => {
  await withFreeStudio(async ({page}) => {
    const r = await page.evaluate(async () => {
      const brand = JSON.parse(document.getElementById('cs-brand').textContent);
      const spec = JSON.parse(document.getElementById('cs-spec').textContent);
      spec.style = {presetId:'presence@1.0'}; spec.cover = {}; delete spec.frozen; spec.locale.dialect = 'en';
      spec.sources = [{id:'study',kind:'url',ref:'https://example.org/report',accessed:'2026-10-15'}];
      spec.slides = [
        {id:'s01',n:1,type:'stat',title:'Growth',number:{value:'8',sourceId:'study'}},
        {id:'s02',n:2,type:'stat',title:'Growth',number:{value:'8'}},
        {id:'s03',n:3,type:'checklist',title:'3 commands',bullets:['Open 1 file','Save 2 copies'],attribution:'By the creator'}
      ];
      const out = [];
      for (let i = 0; i < 3; i++) { const s = await CS.core.render.slide(spec, brand, i, {mode:'export', useFrozen:false}); out.push(s.el.querySelector('.cs-source')?.textContent ?? null); s.el.remove(); }
      spec.slides[0].attribution = 'Survey · 15 October 2026';
      const s = await CS.core.render.slide(spec, brand, 0, {mode:'export', useFrozen:false}); out.push(s.el.querySelector('.cs-source')?.textContent ?? null); s.el.remove();
      return out;
    });
    assert.deepEqual(r, ['example.org · 2026-10-15', null, null, 'Survey · 15 October 2026']);
  });
});
