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
