// The creator's identity on real pixels (CONTRACT 6.4b): every page template that ships, with its fewest and its most words at every number of points, in three invented looks.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { ROOT, SK, withFreeStudio } from '../../../visual/free-harness.mjs';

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

    await t.test('a logo in the colour of its page stands on a ground it can be seen on, and no other logo does', async () => {
      const { brand, spec } = looks.find(l => l.spec.style.identity.chrome.arrangement === 'split' && l.spec.style.identity.cover.variant === 'id-band'), { bg, ink, accent } = spec.style.identity.tokens.roles;
      const svg = body => 'data:image/svg+xml;base64,' + Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96" viewBox="0 0 96 96">' + body + '</svg>').toString('base64');
      const logos = { theColourOfTheCover: '<circle cx="48" cy="48" r="44" fill="' + accent + '"/><path d="M30 30l36 36" stroke="#FFD146" stroke-width="6"/>', white: '<circle cx="48" cy="48" r="44" fill="#fff"/>',
        aFullSquare: '<path d="M0 0h96v96H0z" fill="' + accent + '"/><circle cx="48" cy="48" r="24" fill="#fff"/>' };
      const rows = await page.evaluate(async ({ spec, brand, logos }) => {
        const out = {};
        for (const [name, ref] of Object.entries(logos)) for (const arrangement of ['split', 'pill']) {
          const some = structuredClone({ ...spec, slides: spec.slides.slice(0, 2), assets: [...(spec.assets || []).filter(a => a.id !== 'mark'), { id: 'mark', kind: 'image', ref, mime: 'image/svg+xml', width: 96, height: 96, aiGenerated: false }] });
          Object.assign(some.style.identity.chrome, { arrangement, ground: 'surface', own: 'logo+name', logo: 'mark', name: 'مخبز نور' });
          const deck = await CS.core.render.deck(some, brand, { mode: 'export', useFrozen: false });
          out[name + ' ' + arrangement] = deck.slides.map(({ el }) => { const i = el.querySelector('.cs-own > img'); return [i.parentElement.dataset.plate ? i.style.backgroundColor : '', i.offsetHeight, i.naturalWidth]; });
          deck.dispose();
        }
        return out;
      }, { spec, brand, logos: Object.fromEntries(Object.entries(logos).map(([k, v]) => [k, svg(v)])) });
      const rgb = hex => 'rgb(' + [1, 3, 5].map(k => parseInt(hex.slice(k, k + 2), 16)).join(', ') + ')', on = (...c) => c.map(x => [x && rgb(x), 56, 96]);
      assert.deepEqual(rows, {
        'theColourOfTheCover split': on(bg, ''), 'theColourOfTheCover pill': on('', ''), 'white split': on('', ink), 'white pill': on(ink, ink), 'aFullSquare split': on('', ''), 'aFullSquare pill': on('', '')
      });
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

    await t.test('a part the creator moved by hand goes where they asked, what follows it follows, and the approved layout keeps it', async () => {
      const rows = await page.evaluate(async looks => {
        const rows = [], art = 'data:image/svg+xml;base64,' + btoa('<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300" viewBox="0 0 40 30"><rect width="40" height="30" fill="#123456"/></svg>');
        for (const { name, brand, spec } of looks) {
          const cover = { ...spec.slides[0], headline: 'أول رف ليك\n==من لوح واحد==', sub: 'من غير ورشة', media: { slot: 'photo', assetId: 'draw-x', calmZone: 'bottom' } };
          const some = { ...spec, assets: [...(spec.assets || []), { id: 'draw-x', kind: 'svg', ref: art, mime: 'image/svg+xml', width: 400, height: 300, alt: 'رف' }], slides: [cover, spec.slides[1]] };
          const draw = async (place, frozen) => {
            const post = { ...some, slides: [place ? { ...cover, visual: { place } } : cover, spec.slides[1]], ...(frozen ? { frozen } : {}) };
            const r = await CS.core.render.slide(post, brand, 0, { mode: 'export', useFrozen: !!frozen }), top = r.el.getBoundingClientRect();
            const box = q => { const b = r.el.querySelector(q)?.getBoundingClientRect(); return b && [b.left - top.left, b.top - top.top, b.width, b.height].map(Math.round); };
            const head = r.el.querySelector('[data-slot="headline"]'), lines = CS.core.fit.measureLines(head).rects.map(b => Math.round(b.y));
            const out = { lines, sub: box('[data-slot="sub"]'), media: box('[data-slot="media"]'), size: parseFloat(head.style.fontSize), frozen: CS.core.freeze.capture([r], post, CS.core.resolve.post(post, brand)), ok: CS.core.freeze.verify({ ...post, frozen: frozen || {} }, CS.core.resolve.post(post, brand)).reasons };
            r.el.remove();
            return out;
          };
          const place = { media: { y: 40, x: -30, scale: 1.1 }, 'headline-2': { y: 26 } }, was = await draw(), now = await draw(place), again = await draw(place, now.frozen), other = await draw({ media: { y: 90 } }, now.frozen);
          rows.push({ name, was, now, again, other });
        }
        return rows;
      }, looks.slice(0, 3));
      for (const { name, was, now, again, other } of rows) {
        // Where the page has no room left, the title gives some of it.
        assert.ok(now.size >= was.size * 0.9, `${name}: ${was.size} -> ${now.size}`);
        const apart = [(was.lines[1] - was.lines[0]) * now.size / was.size, now.lines[1] - now.lines[0]];
        assert.ok(Math.abs(apart[1] - apart[0] - 26) <= 2, `${name}: second line ${was.lines} -> ${now.lines}`);
        if (now.size === was.size) assert.deepEqual([now.lines[0], now.sub[1]], [was.lines[0], was.sub[1] + 26], name + ': only what stands under it moves');
        const [x, y, w, h] = was.media, [x2, y2, w2, h2] = now.media;
        assert.ok(Math.abs(w2 / w - 1.1) < 0.02, `${name}: ${was.media} -> ${now.media}`);
        assert.ok(Math.abs(x2 + w2 / 2 - (x + w / 2) + 30) <= 1, `${name}: sideways ${was.media} -> ${now.media}`);
        assert.ok(y2 + h2 / 2 > y + h / 2 + 30, `${name}: down ${was.media} -> ${now.media}`);
        assert.deepEqual([again.lines, again.sub, again.media, again.ok], [now.lines, now.sub, now.media, []], name + ': approved');
        assert.deepEqual(other.ok, ['tokens'], name + ': a new place is a new design');
      }
    });

    await t.test('a part moved by hand on a page drawn by hand, and a line that breaks by itself', async () => {
      const rows = await page.evaluate(async looks => {
        const rows = [];
        for (const { name, brand, spec, ids } of looks) {
          const list = spec.slides[ids.indexOf('menu-a:least') + 1], cover = { ...spec.slides[0], headline: 'ليه عجينتك مش بتخمر حتى لما تسيبها يوم كامل', sub: 'والحل في خطوة واحدة' };
          const draw = async (slide, place, lines) => {
            const one = { ...slide, visual: { ...slide.visual, ...(place && { place }) } };
            const r = await CS.core.render.slide({ ...spec, slides: lines ? [one, list] : [cover, one] }, brand, lines ? 0 : 1, { mode: 'export', useFrozen: false }), top = r.el.getBoundingClientRect().top;
            const at = q => Math.round(r.el.querySelector(q)?.getBoundingClientRect().top - top);
            const out = lines ? CS.core.fit.measureLines(r.el.querySelector('[data-slot="headline"]')).rects.map(b => Math.round(b.y)) : [at('[data-slot="title"]'), at('[data-slot^="items.0."]')];
            r.el.remove();
            return [...out, r.fit.ok];
          };
          rows.push({ name, list: [await draw(list), await draw(list, { items: { y: 20 } }), await draw(list, { title: { y: 20 } })], cover: [await draw(cover, null, true), await draw(cover, { 'headline-2': { y: 30 } }, true)] });
        }
        return rows;
      }, looks.slice(0, 5));
      for (const { name, list: [was, items, title], cover: [before, after] } of rows) {
        const down = items[1] - was[1], under = title[1] - was[1];      // the rows of a list share the room that is left, so each gives some of it
        assert.ok(items[0] === was[0] && items[2] && down >= 10 && down <= 20, `${name}: the list alone, ${was} -> ${items}`);
        assert.ok(title[0] === was[0] + 20 && title[2] && under >= 10 && under <= 20, `${name}: the title, and the list under it, ${was} -> ${title}`);
        assert.ok(after.length === before.length && after.at(-1) === before.at(-1) && Math.abs(after[1] - after[0] - (before[1] - before[0]) - 30) <= 2, `${name}: ${before} -> ${after}`);
      }
    });

    await t.test('words go up alone, at their size, and stop at the corners of the page', async () => {
      const rows = await page.evaluate(async looks => {
        const rows = [], up = (name, y) => ({ [name]: { y } });
        for (const { name, brand, spec, ids } of looks) {
          const list = spec.slides[ids.indexOf('menu-a:least') + 1], cover = { ...spec.slides[0], headline: 'ليه عجينتك مش بتخمر حتى لما تسيبها يوم كامل', sub: 'والحل في خطوة واحدة' };
          const draw = async (slide, place, frozen, mode = 'export') => {
            const post = { ...spec, slides: [{ ...slide, visual: { ...slide.visual, ...(place && { place }) } }, slide === cover ? list : cover], ...(frozen ? { frozen } : {}) };
            const r = await CS.core.render.slide(post, brand, 0, { mode, useFrozen: !!frozen }), top = r.el.getBoundingClientRect().top, head = r.el.querySelector('.cs-content :is([data-slot="headline"], [data-slot="title"])');
            const under = r.el.querySelector('.cs-content :is([data-slot="sub"], [data-slot^="items.0."])');
            const out = { lines: CS.core.fit.measureLines(head).rects.map(b => Math.round(b.y)), under: Math.round(under.getBoundingClientRect().top - top), size: r.fit.slots[head.dataset.slotKey].fontPx, box: Math.round(head.getBoundingClientRect().top - top), frozen: mode === 'export' && !frozen && CS.core.freeze.capture([r], post, CS.core.resolve.post(post, brand)) };
            r.el.remove();
            return out;
          };
          for (const [kind, slide, field] of [['cover', cover, 'headline'], ['list', list, 'title']]) {
            const was = await draw(slide), part = await draw(slide, up(field, -20)), far = await draw(slide, up(field, -390)), last = was.lines.length;
            rows.push({ name: name + ' ' + kind, was, part, far, again: await draw(slide, up(field, -20), part.frozen), edit: await draw(slide, up(field, -20), null, 'edit'), plain: await draw(slide, null, null, 'edit'),
              line: last > 1 && await draw(slide, up(field + '-' + last, -20)) });
          }
        }
        return rows;
      }, looks.slice(0, 5));
      for (const { name, was, part, far, again, edit, plain, line } of rows) {
        const same = r => [r.under, r.size], room = Math.max(0, was.box - 156);
        assert.deepEqual([part.lines, ...same(part)], [was.lines.map(y => y - Math.min(20, room)), ...same(was)], name + ': the title alone');
        assert.deepEqual([far.box, ...same(far)], [was.box - room, ...same(was)], name + ': as far as the corners');
        assert.deepEqual([again.lines, ...same(again)], [part.lines, ...same(part)], name + ': approved');
        assert.deepEqual([edit.box, ...same(edit)], [plain.box - Math.min(20, room), ...same(plain)], name + ': while it is edited');
        if (line) assert.deepEqual([line.lines, ...same(line)], [was.lines.map((y, i) => i === was.lines.length - 1 ? y - 20 : y), ...same(was)], name + ': its last line alone');
      }
      assert.ok(rows.filter(r => r.line).length >= 5 && rows.some(r => r.was.box > 176), 'enough to say so');
    });

    await t.test('a creator\'s own look draws the topic on its cover itself, once', async () => {
      const rows = await page.evaluate(async looks => {
        const rows = [], cover = { id: 's01', n: 1, type: 'cover', headline: 'ليه عجينتك\nمش بتخمر؟', visual: { anchor: { kind: 'icon', icon: 'croissant' } } };
        for (const { name, brand, spec } of looks) {
          const { el } = await CS.core.render.slide({ ...spec, slides: [cover, spec.slides[1]] }, brand, 0, { mode: 'export', useFrozen: false });
          rows.push([name, el.querySelectorAll('.cs-id-subject svg').length, el.querySelectorAll('.cs-anchor-slot').length]);
          el.remove();
        }
        return rows;
      }, looks);
      assert.deepEqual(rows.filter(([, , second]) => second), []);
      assert.equal(rows.filter(([, own]) => own === 1).length, 7, 'two of the looks show their own photo there');
    });

    await t.test('the cover of a ready look draws what its post is about, and only where the page asks for it', async () => {
      const covers = { ar: ['ليه عجينتك\nمش ==بتخمر==؟', 'ليه عجينتك مش بتخمر حتى ==دلوقتي==؟', 'خبز البيت', 'السبب مش في الدقيق'], en: ['Why your dough\n==will not rise==', 'The one reason your dough ==stays flat==', 'Home baking', 'It is not the flour'] };
      const rows = await page.evaluate(async covers => {
        const rows = [], visual = { anchor: { kind: 'field', icon: 'croissant' } };
        for (const look of ['creator', 'heritage', 'interface', 'notebook', 'poster', 'presence', 'swiss']) for (const [lang, [short, long, kicker, sub]] of Object.entries(covers)) for (const words of [{ headline: short }, { headline: long, kicker, sub }]) {
          const spec = { specVersion: 1, id: 'post-20261223-0009', rev: 1, format: 'carousel', locale: { dialect: lang === 'en' ? 'en' : 'eg', digits: 'western' }, canvas: { preset: 'ig-3x4', w: 1080, h: 1440 }, style: { presetId: look + '@1.0' },
            slides: [{ id: 's01', n: 1, type: 'cover', ...words, visual }, { id: 's02', n: 2, type: 'cta', title: 'x', cta: { kind: 'save', text: 'x' } }] };
          const tokens = CS.core.resolve.post(spec, null), row = { name: [look, lang, words.sub ? 'full' : 'short'].join(' ') };
          const draw = async (key, opts) => {
            const deck = await CS.core.render.deck(spec, null, { mode: 'export', ...opts });
            try {
              const root = deck.slides[0].el, slot = root.querySelector('.cs-anchor-slot'), hero = root.querySelector('[data-slot="headline"]');
              row[key] = { counter: getComputedStyle(root.querySelector('.cs-counter') || root).color, box: slot && [slot.offsetWidth, slot.offsetHeight], art: !!slot?.querySelector('svg'), size: parseFloat(getComputedStyle(hero).fontSize), lines: CS.core.fit.measureLines(hero).text.map(t => t.trim()) };
              if (!words.sub && (key === 'fresh' || key === 'none')) row[key + 'Bad'] = Array.from(await CS.qa.runRendered({ spec, deck }, {})).filter(f => f.slide === 's01' && f.sev !== 'NOTE').map(f => [f.sev, f.rule, f.el, f.msg.en].join(' '));
              if (key === 'fresh') spec.frozen = CS.core.freeze.capture(deck.slides, spec, tokens);
            } finally { deck.dispose(); }
          };
          await draw('fresh', { useFrozen: false });
          await draw('again', {});
          const held = JSON.stringify(spec.frozen);
          for (const v of Object.values(spec.frozen.visual || {})) if (v && typeof v === 'object') delete v.s01;
          for (const k of Object.keys(spec.frozen.sizes)) if (k.startsWith('s01.art.')) delete spec.frozen.sizes[k];
          spec.frozen.engine = 'cs-2.0.0';
          await draw('before', {});          // approved by a version that drew nothing on a cover
          spec.frozen = JSON.parse(held); delete spec.slides[0].visual;
          await draw('none', { useFrozen: false });
          rows.push(row);
        }
        return rows;
      }, covers);
      assert.equal(rows.length, 28);
      const rules = list => list.map(x => x.split(' ').slice(0, 3).join(' ')).filter(x => x !== 'FIX T1.hero-small s01.headline'), pass = 14 * 1080 / 130;
      for (const { name, fresh, again, before, none, freshBad = [], noneBad = [] } of rows) {
        assert.deepEqual(again, fresh, name + ': an approved cover is the cover that was approved');
        assert.deepEqual([before.box, before.counter], [null, none.counter], name + ': approved before covers carried drawings');
        assert.equal(none.box, null, name + ': nothing is drawn that the page did not ask for');
        assert.deepEqual(rules(freshBad).filter(x => !rules(noneBad).includes(x)), [], name + ': the drawing brings no fault of its own');
        if (none.size >= pass) assert.ok(fresh.size >= pass, name + ': the headline still reads on a thumbnail ' + fresh.size);
        if (name.endsWith('short')) assert.ok(fresh.art && fresh.box[0] >= 800 && fresh.box[1] >= 260, name + ' ' + fresh.box);
      }
    });

    await t.test('a drawing wears the colours of its season, and takes the place of the faint number behind it', async () => {
      const pack = JSON.parse(fs.readFileSync(path.join(SK, 'occasions/ramadan-2027/pack.json'), 'utf8'));
      const rows = await page.evaluate(async pack => {
        CS.core.registry.registerOccasion(pack);
        const rows = [], anchor = { kind: 'field', icon: 'croissant' }, words = { title: 'جرّب كوب المية', body: 'حط معلقة خميرة في كوباية مية.' };
        for (const look of ['creator', 'interface', 'notebook', 'presence', 'swiss']) {
          const spec = { specVersion: 1, id: 'post-20261223-0010', rev: 1, format: 'carousel', locale: { dialect: 'eg', digits: 'western' }, canvas: { preset: 'ig-3x4', w: 1080, h: 1440 }, style: { presetId: look + '@1.0', occasionId: pack.id },
            slides: [{ id: 's01', n: 1, type: 'cover', headline: 'ليه عجينتك\nمش ==بتخمر==؟', visual: { anchor } }, { id: 's02', n: 2, type: 'item', variant: 'ghost-number', ...words, visual: { anchor, recipe: 'under', tone: 'base' } },
              { id: 's03', n: 3, type: 'item', variant: 'ghost-number', ...words, visual: { anchor: { kind: 'none' } } }, { id: 's04', n: 4, type: 'cta', title: 'x', cta: { kind: 'save', text: 'x' } }] };
          const look2 = async opts => {
            const deck = await CS.core.render.deck(spec, null, { mode: 'export', ...opts });
            try {
              const bad = opts.useFrozen === false ? Array.from(await CS.qa.runRendered({ spec, deck }, { gates: ['D4', 'D2', 'D9'] })).filter(f => f.sev === 'BLOCK' || f.sev === 'FIX').map(f => [f.slide, f.rule, f.el].join(' ')) : [];
              if (opts.useFrozen === false) spec.frozen = CS.core.freeze.capture(deck.slides, spec, CS.core.resolve.post(spec, null));
              return { ok: deck.frozenOk, variants: deck.slides.slice(1, 3).map(s => s.el.dataset.variant), art: deck.slides[0].el.querySelector('.cs-anchor-slot')?.innerHTML.toLowerCase().includes(pack.palette.accent.toLowerCase()), bad };
            } finally { deck.dispose(); }
          };
          const fresh = await look2({ useFrozen: false }), again = await look2({});
          spec.frozen.engine = 'cs-2.0.0';
          const old = (await look2({})).variants;
          delete spec.frozen; spec.meta = { generator: { skill: 'carousel-create', version: '2.0.0' } };   // approved in a chat, which keeps no layout
          rows.push({ look, fresh, again, old, chat: (await look2({})).variants });
        }
        return rows;
      }, pack);
      for (const { look, fresh, again, old, chat } of rows) {
        assert.deepEqual([fresh.bad, fresh.art, fresh.variants[0], again.ok], [[], true, 'base', true], look);
        assert.deepEqual([again.art, again.variants], [fresh.art, fresh.variants], look);
        assert.deepEqual(old, [fresh.variants[1], fresh.variants[1]], look + ': a page approved in 2.0 stays as it was approved');
        assert.deepEqual(chat, old, look + ': also when it was approved in a chat');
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
