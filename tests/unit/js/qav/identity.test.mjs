// The creator's identity on real pixels (CONTRACT 6.4b): every page template that ships, with its fewest and its most words at every number of points, in three invented looks.
import assert from 'node:assert/strict';
import path from 'node:path';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { ROOT, withFreeStudio } from '../../../visual/free-harness.mjs';

const made = spawnSync(process.env.PYTHON || 'python', ['-B', '-X', 'utf8', path.join(ROOT, 'tests/fixtures/identity/pages.py')], { encoding: 'utf8', maxBuffer: 1 << 28 });

// Contrast reads every pixel and takes most of a minute for one look, so it runs on the pages with the most words of the look with tinted fills on a dark ground.
const SHAPE = ['D1', 'D2', 'D3', 'D5', 'D6', 'D7', 'D9', 'D10', 'D11', 'T1'];
async function faults({ name, brand, spec, ids }, gates, only = '') {
  const rows = [];
  await withFreeStudio(async ({ page }) => {
    const all = spec.slides.slice(1).map((s, i) => [s, ids[i]]).filter(p => p[1].endsWith(only));
    for (let k = 0; k < all.length; k += 12) {
      const part = all.slice(k, k + 12), found = await page.evaluate(async ({ spec, brand, slides, gates }) => {
        const some = { ...spec, slides: [spec.slides[0], ...slides] };
        const deck = await CS.core.render.deck(some, brand, { mode: 'export', useFrozen: false, slideIds: slides.map(s => s.id) });
        try {
          return Array.from(await CS.qa.runRendered({ spec: some, deck }, { gates })).filter(f => f.sev === 'BLOCK' || f.sev === 'FIX').map(f => [f.slide, f.sev, f.rule, f.el, f.msg.en]);
        } finally { deck.dispose(); }
      }, { spec, brand, slides: part.map(p => p[0]), gates });
      for (const f of found) rows.push([name, part.find(p => p[0].id === f[0])?.[1], ...f].join(' '));
    }
  }, { internal: true });
  return rows;
}

test('the creator\'s identity', { concurrency: 4 }, async t => {
  assert.equal(made.status, 0, made.stderr);
  const looks = JSON.parse(made.stdout);
  assert.equal(looks.length, 9);
  const work = looks.map(look => [look.name + ': every template carries its fewest and its most words, at any number of points', look, SHAPE]);
  work.unshift(['every template can be read on tinted fills', looks[2], ['D4'], ':most']);
  const drawn = Promise.all([1, 2, 3].map(async () => { // three browsers at a time
    for (let job; (job = work.shift());) { const [name, ...rest] = job; await t.test(name, async () => assert.deepEqual(await faults(...rest), [])); }
  }));

  await withFreeStudio(async ({ page }) => {
    await t.test('an approved page keeps its two type steps, whatever would fit here', async () => {
      const { brand, spec } = looks[1], pick = spec.slides.filter(s => /^(menu-a|step-b):(least|most)$/.test(looks[1].ids[Number(s.id.slice(1)) - 20] || ''));
      const rows = await page.evaluate(async ({ spec, brand, pick }) => {
        const some = { ...spec, slides: [spec.slides[0], ...pick] }, at = [0, ...pick.map((_, i) => i + 1)], sizes = r => r.el.querySelector('.cs-free')?.style.cssText || '';
        const draw = async o => { const out = []; for (const i of at) out.push(await CS.core.render.slide(some, brand, i, { mode: 'export', ...o })); return out; };
        const fresh = await draw({ useFrozen: false }), first = fresh.map(sizes);
        some.frozen = CS.core.freeze.capture(fresh, some, CS.core.resolve.post(some, brand));
        const same = await draw({}), second = same.map(sizes), steps = structuredClone(some.frozen.visual.type);
        for (const id of Object.keys(some.frozen.visual.type)) some.frozen.visual.type[id] = [2, 2];
        const other = await draw({}), third = other.map(sizes);
        [...fresh, ...same, ...other].forEach(r => r.el.remove());
        return { first, second, third, steps };
      }, { spec, brand, pick });
      assert.equal(pick.length, 4);
      assert.deepEqual(Object.keys(rows.steps), pick.map(s => s.id));
      assert.deepEqual(rows.second, rows.first);
      assert.equal(new Set(rows.first.slice(1)).size > 1, true, 'pages with few and with many words take different sizes');
      assert.equal(new Set(rows.third.slice(1)).size, 1, 'the approved steps decide the sizes');
    });

    await t.test('a long name stays inside the header, alone and beside a product', async () => {
      const names = ['أكاديمية الشرق الأوسط لتعليم صناعة المحتوى والتسويق الرقمي للمبتدئين والمحترفين', 'محمصة ريحان | قهوة مختصة وأدوات تحضير في القاهرة والإسكندرية', 'The Northern Sourdough and Slow Fermentation Baking School of Leeds', 'نور'];
      const cases = looks.flatMap(({ name, brand, spec, ids }) => names.flatMap(long => [false, true].map(beside => {
        const some = structuredClone({ ...spec, slides: [spec.slides[0], spec.slides[ids.indexOf('step-a:least') + 1]] });
        delete some.style.identity.chrome.name;
        if (!beside) delete some.style.identity.product;
        else if (some.style.identity.product) some.style.identity.product.name = long.slice(0, 40).trim();
        return { look: name, spec: some, brand: { ...brand, name: long } };
      })));
      const rows = await page.evaluate(async cases => {
        const out = [];
        for (const { look, spec, brand } of cases) {
          const deck = await CS.core.render.deck(spec, brand, { mode: 'export', useFrozen: false }), marks = deck.slides[1].el.querySelector('.cs-header');
          const found = Array.from(await CS.qa.runRendered({ spec, deck }, { gates: ['D2'] })).filter(f => f.sev === 'BLOCK' || f.sev === 'FIX').map(f => [f.slide, f.rule, f.el].join(' '));
          out.push({ look, name: brand.name, text: marks.innerText.replace(/\s+/g, ' ').trim(), high: Math.max(...[...marks.querySelectorAll('bdi')].map(b => b.getClientRects().length)), found });
          deck.dispose();
        }
        return out;
      }, cases);
      for (const r of rows) {
        assert.deepEqual(r.found, [], r.look + ': ' + r.text);
        assert.equal(r.high, 1, r.look + ': the name stays on one line, ' + r.text);
        if (r.name === 'نور') assert.match(r.text, /نور/);
        if (/\|/.test(r.name) && !r.text.includes(r.name)) assert.doesNotMatch(r.text, /[|]/); // a name that is cut is cut at its separator
      }
    });

    await t.test('the page count in Arabic-Indic digits is drawn with the Arabic font', async () => {
      const { brand, spec } = looks[0], rows = await page.evaluate(async ({ spec, brand }) => {
        const some = structuredClone({ ...spec, locale: { ...spec.locale, digits: 'arabic-indic' }, slides: spec.slides.slice(0, 2) });
        some.style.identity.chrome.counter = 'fraction';
        const deck = await CS.core.render.deck(some, brand, { mode: 'export', useFrozen: false });
        try { return Array.from(await CS.qa.runRendered({ spec: some, deck }, { gates: ['D5', 'D6'] })).filter(f => /glyph-missing|families/.test(f.rule)).map(f => f.rule + ' ' + f.msg.en); } finally { deck.dispose(); }
      }, { spec, brand });
      assert.deepEqual(rows, []);
    });

    await t.test('the lines of a cover open where their letters would touch, once', async () => {
      const rows = await page.evaluate(async looks => {
        const rows = [];
        for (const { name, brand, spec } of looks) {
          const { el } = await CS.core.render.slide(spec, brand, 0, { mode: 'export', useFrozen: false }), h = el.querySelector('[data-slot="headline"]');
          const settled = !CS.identity.open(el), drawn = parseFloat(getComputedStyle(h).lineHeight) / parseFloat(getComputedStyle(h).fontSize);
          h.style.lineHeight = '0.8'; h.style.marginBlockEnd = '0px';
          const opened = CS.identity.open(el);
          rows.push({ name, settled, opened, needs: parseFloat(h.style.lineHeight), drawn });
          el.remove();
        }
        return rows;
      }, looks);
      for (const r of rows) assert.ok(r.settled && r.opened && r.needs > 0.8 && r.drawn >= r.needs - 0.02, JSON.stringify(r));
    });

    await t.test('a cover keeps the lines its writer chose, and is broken for the reader when there are none', async () => {
      const rows = await page.evaluate(async looks => {
        const rows = [];
        for (const { name, brand, spec } of looks) for (const headline of ['ليه عجينتك\nمش بتخمر؟', 'ليه عجينتك مش بتخمر؟']) {
          const some = { ...spec, slides: [{ ...spec.slides[0], headline }, ...spec.slides.slice(1, 2)] };
          const { el, report } = await CS.core.render.slide(some, brand, 0, { mode: 'export', useFrozen: false });
          const lines = CS.core.fit.measureLines(el.querySelector('[data-slot="headline"]')).text.map(t => t.replace(/\s+/g, ' ').trim());
          rows.push([name, headline.includes('\n'), lines, report?.slots?.headline?.status]);
          el.remove();
        }
        return rows;
      }, looks);
      assert.equal(rows.length, 18);
      for (const [name, chosen, lines, status] of rows) {
        if (chosen) assert.deepEqual(lines, ['ليه عجينتك', 'مش بتخمر؟'], name);
        else assert.ok(lines.length > 1 && lines.join(' ') === 'ليه عجينتك مش بتخمر؟', name + ' ' + lines);
        assert.notEqual(status, 'overflow', name);
      }
    });

    await t.test('a cut-out stands whole in the framed cover, a filled picture fills it', async () => {
      const { brand, spec } = looks[2];
      const rows = await page.evaluate(async ({ spec, brand }) => {
        const rows = {};
        for (const photo of ['cut', 'scene']) {
          spec.style.identity.cover.photo = photo;
          const { el } = await CS.core.render.slide(spec, brand, 0, { mode: 'export', useFrozen: false }), box = el.querySelector('.cs-id-photo');
          rows[photo] = [box.dataset.cut || '', getComputedStyle(box.querySelector('img')).objectFit];
          el.remove();
        }
        return rows;
      }, { spec, brand });
      assert.deepEqual(rows, { cut: ['1', 'contain'], scene: ['', 'cover'] });
    });
  }, { internal: true });
  await drawn;
});
