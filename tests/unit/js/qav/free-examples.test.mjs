import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { withFreeStudio, SK } from '../../../visual/free-harness.mjs';
import { BASE } from '../../../../plugins/carousel-studio/skills/carousel-design/scripts/merge-free.mjs';

const guide = fs.readFileSync(path.join(SK, 'references/free-design.md'), 'utf8');
const section = guide.split(/^### 7\.6 /m)[1].split(/^## /m)[0];
const fences = [...section.matchAll(/^```(html|css)\r?\n([\s\S]*?)\r?\n```/gm)];
const examples = [
  { preset: 'poster', type: 'stat', number: { value: '20', unit: '' }, title: 'بتحدد يومك كله', body: 'ابدأ بحاجة واحدة', bridge: 'طب تختارها إزاي؟' },
  { preset: 'notebook', type: 'step', ord: 1, title: 'اكتب هدفك في سطر واحد', body: 'حدد حاجة تقدر تخلصها', bullets: ['اختار مهمة', 'ابدأ بـ ==5 دقايق=='], bridge: 'والخطوة اللي بعدها؟' },
  { preset: 'creator', type: 'step', title: 'اطلب منه كده', body: 'حدد المطلوب في جملة', demo: { lines: [{ from: 'me', text: 'رتب يومي' }, { from: 'them', text: 'إيه أهم مهمة؟' }, { from: 'me', text: 'كتابة المقال' }] }, bridge: 'شوف الفرق بنفسك' },
  { preset: 'poster', type: 'compare', title: 'نفس الشغل، مجهود أقل', sides: [{ label: 'قبل', text: 'قائمة طويلة' }, { label: 'بعد', text: 'مهمة واضحة' }], bridge: 'تبدأ بإيه بكرة؟' }
];

test('the four free-design guide examples pass every rendered BLOCK', async t => {
  assert.deepEqual(fences.map(m => m[1]), ['css', 'html', 'css', 'html', 'css', 'html', 'css', 'html', 'css']);
  assert.equal(fences[0][2].replace(/\r?\n/g, ''), BASE, 'the documented base matches merge-free');
  await withFreeStudio(async ({ page }) => {
    await t.test('each closing card shows only its authored ask in all seven looks', async () => {
      const rows = await page.evaluate(() => {
        const asks = { follow: 'تابعني', comment: 'اكتب رأيك', save: 'احفظه', send: 'ابعته لصاحبك', link: 'افتح الرابط' };
        const spec = JSON.parse(document.getElementById('cs-spec').textContent);
        const rows = [];
        for (const { id, version } of CS.core.registry.listPresets()) for (const visualMode of ['auto', 'off']) {
          spec.style = { presetId: id + '@' + version, visualMode };
          for (const [kind, text] of Object.entries(asks)) {
            const s = { id: 's02', n: 2, type: 'cta', title: 'دورك', cta: { kind, text } };
            spec.slides = [spec.slides[0], s];
            const tk = CS.core.resolve.slide(CS.core.resolve.post(spec, null), s);
            const el = CS.core.compose.slide(spec, s, tk, null, { mode: 'export' });
            document.body.append(el);
            const printed = [...el.querySelectorAll('.cs-cta-text,.cs-savepill')].filter(n => n.getClientRects().length).map(n => n.textContent);
            rows.push({ id, kind, text, visualMode, printed });
            el.remove();
          }
        }
        return rows;
      });
      assert.equal(rows.length, 70);
      assert.deepEqual(rows.filter(r => r.printed.length !== 1 || r.printed[0] !== r.text), []);
    });
    await t.test('free marks are drawn on the local ground, including the accent chip', async () => {
      const rows = await page.evaluate(async () => {
        const spec = JSON.parse(document.getElementById('cs-spec').textContent), rows = [];
        for (const { id, version } of CS.core.registry.listPresets()) {
          spec.style = { presetId: id + '@' + version };
          for (const bg of ['var(--cs-accent)', '#141820', '#f9f7f0']) for (const mark of CS.visual.free.contract().art.mark.values) {
            const free = {
              html: '<div class="f-panel"><span class="f-chip" data-field="title" data-mark="' + mark + '"></span></div>',
              css: '.f-panel{display:flex;align-items:center;justify-content:center;height:600px;background:' + bg + '}' +
                '.f-chip{background:' + bg + ';color:var(--cs-on-accent);padding:22px 40px;border-radius:40px;font-size:56px;line-height:1.4}'
            };
            spec.slides = [spec.slides[0], { id: 's02', n: 2, type: 'item', title: 'النتيجة', free }];
            const { el } = await CS.core.render.slide(spec, null, 1, { mode: 'export', useFrozen: false });
            const chip = el.querySelector('.f-chip'), path = el.querySelector('.cs-marks path');
            const paint = path && (path.getAttribute('stroke') || path.getAttribute('fill'));
            const rgb = getComputedStyle(chip).backgroundColor.match(/\d+/g);
            const hex = '#' + rgb.slice(0, 3).map(n => Number(n).toString(16).padStart(2, '0')).join('');
            const ink = el.querySelector('.f-chip .w').getBoundingClientRect(), ring = path?.getBoundingClientRect();
            rows.push({ id, bg, mark, contrast: paint ? CS.core.color.contrast(paint, hex) : 0,
              surrounds: mark !== 'circle' || !!ring && path.getAttribute('fill') === 'none' &&
                ring.left < ink.left && ring.right > ink.right && ring.top < ink.top && ring.bottom > ink.bottom });
            el.remove();
          }
        }
        return rows;
      });
      assert.equal(rows.length, 168);
      assert.deepEqual(rows.filter(r => r.contrast < 3 || !r.surrounds), []);
    });
    await t.test('a ring outside a tight red chip contrasts with the surrounding panel', async () => {
      const rows = await page.evaluate(async () => {
        const spec = JSON.parse(document.getElementById('cs-spec').textContent), rows = [];
        for (const { id, version } of CS.core.registry.listPresets()) {
          spec.style = { presetId: id + '@' + version };
          const free = {
            html: '<div class="f-panel"><span class="f-chip" data-field="title" data-mark="circle"></span></div>',
            css: '.f-panel{display:flex;align-items:center;justify-content:center;height:480px;background:#ffffff}' +
              '.f-chip{background:#d8382c;color:#ffffff;padding:4px 12px;border-radius:20px;font-size:56px}'
          };
          spec.slides = [spec.slides[0], { id: 's02', n: 2, type: 'item', title: 'النتيجة', free }];
          const { el } = await CS.core.render.slide(spec, null, 1, { mode: 'export', useFrozen: false });
          const chip = el.querySelector('.f-chip').getBoundingClientRect(), path = el.querySelector('.cs-marks path');
          const ring = path.getBoundingClientRect();
          rows.push({ id, contrast: CS.core.color.contrast(path.getAttribute('stroke'), '#ffffff'),
            clear: ring.left < chip.left && ring.top < chip.top && ring.right > chip.right && ring.bottom > chip.bottom });
          el.remove();
        }
        return rows;
      });
      assert.deepEqual(rows.filter(r => r.contrast < 3 || !r.clear), []);
    });
    await t.test('a post made before 2.1 keeps the line under its closing card and its hand-made marks', async () => {
      const rows = await page.evaluate(async () => {
        const spec = JSON.parse(document.getElementById('cs-spec').textContent), rows = [];
        const free = {
          html: '<div class="f-panel"><span class="f-chip" data-field="title" data-mark="circle"></span></div>',
          css: '.f-panel{display:flex;align-items:center;justify-content:center;height:480px;background:#ffffff}' +
            '.f-chip{background:#d8382c;color:#ffffff;padding:4px 12px;border-radius:20px;font-size:56px}'
        };
        spec.style = { presetId: 'creator@1.0' };
        spec.slides = [spec.slides[0], { id: 's02', n: 2, type: 'item', title: 'النتيجة', free }, { id: 's03', n: 3, type: 'cta', title: 'دورك', cta: { kind: 'save', text: 'احفظه' } }];
        for (const version of ['1.2.0', '2.0.0', '2.1.0']) {
          spec.meta = { generator: { skill: 'carousel-create', version } };
          const mark = await CS.core.render.slide(spec, null, 1, { mode: 'export', useFrozen: false });
          const path = mark.el.querySelector('.cs-marks path');
          const last = await CS.core.render.slide(spec, null, 2, { mode: 'export', useFrozen: false });
          rows.push({ version, line: last.el.querySelector('.cs-savepill').getClientRects().length > 0,
            ring: path.dataset.mark + (path.getAttribute('fill') === 'none' ? ' pen' : ' brush') });
          mark.el.remove(); last.el.remove();
        }
        return rows;
      });
      assert.deepEqual(rows, [
        { version: '1.2.0', line: true, ring: 'circle-scribble brush' }, { version: '2.0.0', line: true, ring: 'circle-scribble brush' }, { version: '2.1.0', line: false, ring: 'circle-scribble pen' }
      ]);
    });
    async function render({ preset, ...fields }, free) {
      return page.evaluate(async ({ preset, fields, free }) => {
        const spec = JSON.parse(document.getElementById('cs-spec').textContent);
        spec.style = { presetId: preset + '@1.0' };
        spec.slides = [spec.slides[0], { id: 's02', n: 2, ...fields, free }];
        const deck = await CS.core.render.deck(spec, null, { mode: 'export', useFrozen: false, slideIds: ['s02'] });
        try {
          const slide = deck.slides[0].el, main = slide.querySelector('main.cs-free');
          const bounds = el => {
            const r = el.getBoundingClientRect(), origin = slide.getBoundingClientRect();
            return [r.top - origin.top, r.bottom - origin.top];
          };
          const findings = await CS.qa.runRendered({ spec, deck });
          return {
            blocks: findings.filter(f => f.sev === 'BLOCK').map(f => [f.rule, f.el, f.msg.en]),
            main: bounds(main), root: bounds(main.firstElementChild),
            bridge: main.querySelector('.f-bridge') && bounds(main.querySelector('.f-bridge')),
            counter: bounds(slide.querySelector('.cs-counter'))
          };
        } finally { deck.dispose(); }
      }, { preset, fields, free });
    }
    function renderExample(i, delta = '') {
      return render(examples[i], { html: fences[1 + i * 2][2], css: BASE + fences[2 + i * 2][2] + delta });
    }
    for (const [i, example] of examples.entries()) {
      await t.test(example.type + ' in ' + example.preset, async () => {
        const result = await renderExample(i);
        assert.deepEqual(result.blocks, [], JSON.stringify(result));
      });
    }
    await t.test('extra bottom padding stays inside the content zone', async () => {
      // A content-box root adds its padding outside height:100% unless the engine lets it shrink.
      const result = await renderExample(0, '.f-root{box-sizing:content-box;padding-block:96px}');
      assert.deepEqual(result.blocks, [], JSON.stringify(result));
      assert.ok(result.root[1] <= result.main[1] + 1, JSON.stringify(result));
      assert.ok(result.bridge[1] <= result.main[1] - 95, JSON.stringify(result));
    });
    await t.test('a lone card or layout root keeps its authored height', async () => {
      for (const cls of ['f-card', 'f-root']) {
        const result = await render({ preset: 'poster', type: 'step', title: 'أول خطوة' }, {
          html: `<div class="${cls}"><h2 data-field="title"></h2></div>`,
          css: `.${cls}{height:180px}`
        });
        assert.equal(result.root[1] - result.root[0], 180, cls + ' ' + JSON.stringify(result));
        assert.deepEqual(result.blocks, [], JSON.stringify(result));
      }
    });
    await t.test('a creator can set a minimum block size on the free root', async () => {
      const result = await render({ preset: 'poster', type: 'step', title: 'أول خطوة' }, {
        html: '<div class="f-root"><h2 data-field="title"></h2></div>',
        css: '.f-root{height:180px;min-block-size:360px}'
      });
      assert.equal(result.root[1] - result.root[0], 360);
    });
  });
});
