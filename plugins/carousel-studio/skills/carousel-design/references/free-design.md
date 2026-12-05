# Free design: how the team designs each inner slide

Art Director designs inner slides inside preset chrome; planner is the fallback (7.1). Read: CD §§2–5; AD all; QA §§3,5,9. Contract: `data/free-design.json`.

## 1. The job
Every slide earns the next swipe: one thing for the reader (a number, a verdict, the thing itself) and a reason to turn the page. The bar: an anchor on every slide, no dead space, a fresh idea per topic, never a template with swapped words. The planner failed by crowding (a two-line title over four icon rows with subtitles, text overlapping) and by emptiness (one icon floating in white); hand-built slides scored 7-8.5 out of 10, the planner 5-6.

Design from the claim outward: **claim** (one sentence a 14-year-old gets; two claims, two slides) → **picture** (show it, don't say it) → **words** (final, short, labelling the picture) → **bridge** (the loop that pulls the next swipe).

## 2. Retention arc
Plan the open-loop chain before drawing.

| Where | Job |
|---|---|
| Cover (engine design) | a question or gap it does not answer; hero at most 6 words |
| Slide 2 | pays off the cover at once (first answer, strongest item, proof), opens a bigger loop, works alone (Instagram re-serves from it) |
| Each slide but the last | ends on a bridge of at most 8 words: an unfinished sentence, «بس…»، «لكن…»، a count («باقي 2»), predict-then-reveal; never a recap |
| Middle (40-60%) | a pause or a turn: one giant word or a flip; one pause per 5 inner slides at most, never adjacent, never right before the ask |
| Last two | the payoff closes every loop; then one ask: save (tied to a future moment) or send (to a named person), designed into the slide (on a free CTA the footer save pill steps aside so the counter keeps its place) |

**Length follows the story:** 6-7 slides for a news item, 8-10 for a list or how-to; never above 10 including the cover; no padding (the gates only NOTE below 6, FIX below 4). A short carousel of 4 to 6 is complete. A cover that promises N delivers N.

**News drill** (a launch like «Claude Duet»; facts only from the source): what changed, shown in use (slide 2) → who it changes things for → the detail that matters → the turn («لكن…» the catch) → what to do Monday (a notes card) → the ask.

## 3. One slide = one idea = one hero

Use logical edges in `free.css`: `border-inline-start` / `border-inline-end`, `padding-inline-start`, `margin-block-end`, and `inset-inline-start` / `inset-inline-end` / `inset-block-start` / `inset-block-end`. Physical edges such as `border-left` and `left` are refused. `inset-block` and `inset-inline` shorthands are not accepted: spell their start and end separately. Width and height remain accepted. Errors name the supported spelling.

`data-tone` paints a panel and supplies its local ink. It may sit on a panel with text, a `data-field`, an icon or an object, and equally on a drawn scene, a chart bar or a symbol. A large toned panel that is meant to hold content and holds almost nothing is reported by the dead-space check. Give body-panel text and painted sibling panels at least 2 baseline-grid units of air (compact badges and adjoining cells inside one shared frame have their own typography); the actual preset `--cs-unit` sets the distance. Overflow must leave rings and strokes visible. Painted free panels are measured as containers by `D9.container-fill`, so four empty coloured bars cannot count as content.
- **Words:** title ≤6; body ≤18 with a card or field, ≤25 only in text-led D. Art labels ≤3 words each, 24 total. Over length: return to the copywriter; never change words.
- **Groups:** at most 4; lists/timelines ≤4 one-line rows, no subtitles.

A — title / anchor / body.
B — anchor first, title inside the field.
C — giant word or number plus one line.
D — body as hero at 64 px or more.
E — two panels side by side.
F — tilted card bleeding off an edge.

Neighbours use different skeletons; A ≤3 of 7 inner slides. The plan names the clause that becomes the hero.
- **One primary visual,** at least twice the size of anything else.
- **Breathing room:** 32 px or more between groups, 24 px or more from the frame; a container's content fills 65% or more of it.

**Counter-example, the planner's timeline:** a two-line title, four rows each with icon, title and subtitle (about 45 words, 13 elements), text overlapping. Fix: three numbered chips, one verb each, no subtitles, the current one twice as big; or the one step that matters as a giant numeral. More than that is two slides.

## 4. The anchor menu
Prefer type-built anchors: number, word, stamp, mock, CSS diagram. An icon in a container appears ≤1/post, only when the icon is the noun; icons are never bare.

| Anchor | Use when the slide says | Build and limits |
|---|---|---|
| Big number | a count, price, time, sourced figure | `number` at 300-440 px on a `field` tone, unit beside it; source id or «رسم توضيحي» |
| Giant word | a pause; the word the idea turns on («كمل»، «احفظ»), a word that means something alone: a noun, a verb or the outcome, never a negation, pronoun or particle («مش»، «لا»، «إنت») | 300-450 px on `field` or `invert`; one per 5 slides |
| CSS diagram | a real relationship | divs, borders, bars and labels; name the exact structure |
| Stamp | a verdict, myth and fact | rotated (-8deg) bordered word over a struck line; one, off body text |
| Ticket or receipt | a price, a plan, a total | dashed border, 3-4 rows, total on a field |
| Chat mock | a prompt, an answer | `.f-chat`, `data-from`; 3 bubbles, about 12 words |
| Notes or checklist card | steps, a keepsake | tape on `::before`, tilted card, `bullets.N`; 4 one-line rows |
| Comparison | X against Y | two `sides.N` panels, the winner bigger on a field |
| Before and after | a change, a result | before muted and struck, `arrow-down`, after loud |
| Short timeline | a sequence | 3-4 numbered chips, one word each, no subtitles |
| Hero object | the thing itself | `data-object` hero on a field; one, not a trio |
| Icon in a container | a named tool or noun | `data-icon` as tile, ring, sticker, badge or giant, lg and up; never bare |
| Quote card | someone's line | quote mark on `::before`, card, attribution; 25 words |
| Simple chart | 2-4 values compared | divs as bars, heights from classes, `items.N.value`; one lit; sourced or «رسم توضيحي» |

**No stock symbols:** hourglass for time, coins for money, lightbulb for ideas, rocket for growth. Name an exact pack icon id or a CSS diagram the lane can build; otherwise use type. No repeated tile-heading stacks, nested cards, glow, glass or emoji.

## 5. Filling space without clutter
- **Limits:** empty-band design limits: cover <15%, working slide <12% (D9.* stage-0 NOTE is not a design pass); the anchor about 30-45% of the canvas (peaks 40-60%); all text about 16-25%; at most 2 of 12 grid cells empty.
- **Grow the anchor before adding anything.** Structure fills space; texture, ruled lines, gradients, ghost numerals and sparkles do not (removal test: if nobody would miss it, delete it).
- **Moves:** a flex column (title on top, anchor `flex:1`, bridge at the bottom); a field bleeding to the edges or an object off one edge; a hero 3 times the body size; ≥2 of 7 inner slides on `invert`/`s1`/`s2`; accent blocks ≤4 of 7; never 3 neighbours in one non-base tone. A pause slide's type fills 28% or more of the canvas.

## 6. Preset DNA cheat sheet
One hand per preset: icons, objects, stickers, mocks and containers match. Seven looks ship; the table below has one row for each. Tokens carry the colours; `field` = the accent as ground, `invert` = dark ground (the engine paints the ground the tone moves: in `creator`, `field` is the yellow card colour, so a `field` container comes out yellow).

| Preset | Palette roles | Containers, marks | Signature; avoid |
|---|---|---|---|
| `creator` صانع المحتوى | paper, white card, yellow accent, pink and blue support | 4 px ink outline, 36-44 px radius, hard shadow to the end side, tilt up to 6deg; marker, circle, strike, stamp, word sticker | giant word or numeral on yellow, stamp over a struck myth; no dark brands or icon clusters |
| `notebook` دفتر ملاحظات | ruled paper, navy ink, red pen | sticky notes with tape, torn paper, hand-drawn radii; circled words, hand arrows, double underline | the circled hook on a notes page, one giant word on torn paper; no formal topics |
| `poster` بوستر | cream, deep green ink, rust accent | square, hairline frame, label tab «شكل 3», ticket, ledger; stamp, crop marks, leader lines | numbered plate, price ticket, worked ledger; no rounded cards or shadows |
| `swiss` سويس | light grey ground, black ink, one red accent | square, no radius, no shadow, strict hairlines; a flat red block behind the key word, a pill number | one heavy word or numeral and one red block; no rounded cards, tilt or texture |
| `interface` واجهة | light desktop ground, white window, indigo accent | app window and app tiles, 16-24 px radius, soft shadow, dotted ground; cursor, scallop badge | a mock of the real tool inside the window, the handle in the title bar; no hand-drawn marks |
| `heritage` تراثي | deep green gradient, cream ink, gold accent | square panels with a gold outline, arch panels, a fading lattice; stars, ornament, gold underline | one gold keyword (kashida only there), calm centred type; no hard shadows or loud stickers |
| `presence` حضور | near-black ground, white ink, one brand-coloured light | glass cards with a soft shadow, grain, 30 px radius; the creator's portrait beside the copy on the cover | the portrait and live copy side by side, one glow in the brand colour; no light backgrounds or busy decor |

## 7. The free-lane syntax
### 7.1 Where it goes
`slide.free = {"html": "...", "css": "..."}` on any slide except the cover; html at most 12,000 bytes, css 6,000. The slide keeps its `type` and fields: they are the copy. The engine draws the preset's header, footer, counter and swipe cue around your html (inside `main.cs-content.cs-free`); never draw those, never set `free.locked`. Write `free/<slide-id>.html` and `.css` (both, beside `spec.json`), then merge and validate (`<skill>` = the carousel-design folder):
```
node <skill>/scripts/merge-free.mjs --spec spec.json --free-dir free --slides s02 s03
python <skill>/scripts/validate.py spec spec.json --checkpoint design --lint --brand brand.json
```
Name only the slides this pass owns. The command prepends the shared free CSS base, takes the shared `spec.json.lock`, reads the latest spec at write time, changes only named `free` blocks and replaces the file atomically. It never reads an old spec snapshot or replays a cover; missing files, unknown/duplicate ids, cover ids and oversize blocks fail without a write. Exit 75 means another pen/conflict: wait for the handoff and re-read. Only one role writes spec at a time; the director queues changes and, after the handoff card, records only approved changed fields through `spec_edit.py apply --file approved-design.json`. Before a write following a creator checkpoint, pull Studio edits with `extract_spec.py` first.
**Fallback:** a slide without `free` goes to the planner (`plan.mjs`), only when the creator asks for the automatic layout or a slide still fails after two rounds; say so. Fast mode («بسرعة») still designs every inner slide by hand, with one render/review-sheet check. At the design checkpoint `validate.py` notes each inner slide left to the planner (`FREE.planner`).

### 7.2 HTML
Tags: `div span p h2 h3 ul ol li strong b em mark small br figure figcaption bdi`. Attributes: `class dir data-field data-icon data-object data-mark data-size data-treatment data-tone data-from data-edit data-role data-picture data-fit`. Classes match `f-*` or `cs-*` (use `f-`). Removed: `style`, `id`, `on*`, `href`, `src`, script, img, svg, iframe, style elements, comments. Build rows from `div` and `p` (list markers cannot be styled: there is no `list-style`).

### 7.3 Fields
`data-field="path"` on an empty element: the engine fills it from the slide through the text pipeline (words, bidi, digits), so the Studio and the copy gates keep working. Paths (N from 0): `title body headline sub kicker bridge ord number attribution bullets.N sides.N.label sides.N.text items.N.title items.N.text items.N.value cta.text demo.lines.N.text`. The validator refuses a path the slide does not hold; every field the slide holds appears once (C2.text-dropped, C2.text-duplicated). `number` prints the value and the unit together («1 دولة»); to size the unit apart, set `number.unit` to "" and write the unit as literal text with `data-edit="unit"`. `demo.caption` is not a field: write it as literal text and drop it from the spec, or the copy gates count it twice. `==word==` inside a field is the preset's emphasis device.
Literal text goes through the same pipeline and copy gates: use it only for labels that claim nothing (a unit, «قبل», a stamp word). `data-edit="name"` (a short name) marks a literal the creator may edit in the Studio; an editable literal cannot hold a `data-field`.

`data-role` tells the rendered checks which text-size floor to apply, so use `data-role="small"` on a bridge, chip or caption styled with `--cs-fs-small` and keep ordinary body copy at 42 px or larger.

### 7.4 Art
- **Icon** `<div data-icon="clock" data-size="xl" data-treatment="tile">`: a name from `data/icons/pack.json` (find one: `python <skill>/scripts/icon_search.py --query "<title>" --body "<body>"`). Sizes `xs sm md lg xl hero`; treatments `bare chip tile ring duo sticker badge giant`.
- **Object** `<div data-object="phone" data-size="hero">`: `coin-stack phone megaphone lightbulb trophy calendar hourglass key shopping-bag book chat-bubble bar-chart`; sizes `md lg xl hero`.
- Never put `data-mark` on a word already highlighted with `==…==`.
- **Mark** `data-mark="circle | underline | strike | arrow-down | arrow-hook | sparkle | tick | scribble"` on the element it belongs to, drawn around or under it after the text fits, in the preset's hand. At most two a slide; leave room (arrow-down: about 90 px below).
- **Tone** `data-tone="base | field | invert | s1 | s2"` on a container paints its ground and ink from the resolved tokens (a preset without that tone keeps the surrounding colours; the `var(--cs-*)` tokens inside the container take the tone's values).
- **Chat** a container with class `f-chat`; its `p` or `div` children carry `data-from="me"` (end side) or `"them"` (start side). The engine draws the bubbles (me on the accent, them on the surface with a 3 px ink outline), so give the container a different ground such as `var(--cs-bg)`, and you place and size it.

### 7.5 CSS
Write bare selectors (`.f-card`, `.f-row:nth-child(2)`, `.f-card::before`): the engine adds the slide scope and refuses a written-out one. Allowed: `f-`/`cs-` classes, the allowed tags, attribute selectors on the allowed attributes, `:first-child :last-child :nth-child()`, `::before ::after` with `content:""`. No at-rules (one canvas, 1080 px wide: no `@media`), nesting or `!important`.
Properties: the allow-list `css.properties` of the contract (flex and grid layout, `position` but never fixed or sticky, sizes, spacing, border, `background`, `color`, type, `transform`, `box-shadow`, `z-index`, `overflow`, `content`). `background` is one colour or `linear-gradient(135deg, a, b)`; `transform` rotate, scale, translate; `font-family` only `var(--cs-font-display)`, `-heading`, `-body`, `-latin`. Absent: opacity, letter-spacing, font-style, filter, outline, float, background-image, list-style, `grid-auto-*`, `url()`.
Tokens: `--cs-bg --cs-surface --cs-ink --cs-ink-muted --cs-accent --cs-on-accent --cs-line --cs-art-s1 --cs-art-s2`; `--cs-fs-hero --cs-fs-title --cs-fs-h --cs-fs-body --cs-fs-small --cs-fs-micro`; `--cs-gap --cs-unit`. Start every text box with `margin:0`; `.cs-free` is a flex column that fills the content zone and lets a single `.f-root` shrink to fit its padding. Use one `<div class="f-root">`: the merged base sets its height to 100% and makes it a flex column, and `flex:1` on the anchor fills the remaining space. Latin runs inside a field inherit the weight of their line. Use logical properties so English mirrors; hard shadows fall to the end side, so in Arabic the x offset is negative.

### 7.6 Four examples
The merge command in 7.1 adds this base once per free block. Each slide's `.css` writes **only deltas**, never the base again.
```css
.f-root{height:100%;display:flex;flex-direction:column;gap:32px;padding-block-end:32px}
.f-title{margin:0;font-family:var(--cs-font-display);font-size:var(--cs-fs-title)}
.f-body{margin:0;font-size:var(--cs-fs-body);line-height:1.5}
.f-bridge{margin:0;line-height:1.5;font-size:var(--cs-fs-small);font-weight:700;color:var(--cs-ink)}
```
**Stat** (`poster`): `number` 20, `title` «بتحدد يومك كله», `body`, `bridge`.
```html
<div class="f-root">
 <div class="f-band" data-tone="field">
  <div class="f-num" data-field="number"></div>
  <div class="f-unit" data-mark="underline" data-edit="unit">دقيقة</div>
 </div>
 <h2 class="f-title" data-field="title"></h2>
 <p class="f-body" data-field="body"></p>
 <p class="f-bridge" data-field="bridge" data-role="small"></p>
</div>
```
```css
.f-band{flex:1;display:flex;align-items:center;justify-content:center;gap:32px}
.f-num{font-family:var(--cs-font-latin);font-size:400px;line-height:1}
.f-unit{font-family:var(--cs-font-display);font-size:100px}
```
**Step with a notes card** (`notebook`): `ord`, `title` «اكتب هدفك في سطر واحد», `body`, 2 `bullets` (one holds `==5 دقايق==`), `bridge`.
```html
<div class="f-root">
 <div class="f-head">
  <div class="f-ord" data-field="ord" data-mark="circle"></div>
  <h2 class="f-title" data-field="title"></h2>
 </div>
 <p class="f-body" data-field="body"></p>
 <div class="f-note">
  <p class="f-body" data-field="bullets.0"></p>
  <p class="f-title" data-field="bullets.1"></p>
 </div>
 <p class="f-bridge" data-field="bridge" data-role="small"></p>
</div>
```
```css
.f-head{display:flex;align-items:center;gap:28px}
.f-ord{flex:none;inline-size:104px;block-size:104px;display:grid;place-items:center;font-size:64px}
.f-note{flex:1;position:relative;display:flex;flex-direction:column;justify-content:center;gap:28px;padding:56px 48px;background:var(--cs-surface);border:3px solid var(--cs-ink);border-radius:10px;box-shadow:-10px 12px 0 var(--cs-line);transform:rotate(-1.5deg)}
.f-note::before{content:"";position:absolute;inset-block-start:-30px;inset-inline-start:56px;inline-size:190px;block-size:56px;background:var(--cs-accent);transform:rotate(-4deg)}
```
**Chat** (`creator`): `title` «اطلب منه كده», `body`, 3 `demo.lines` (me, them, me), `bridge`.
```html
<div class="f-root">
 <h2 class="f-title" data-field="title"></h2>
 <p class="f-body" data-field="body"></p>
 <div class="f-stage">
  <div class="f-chat">
   <p data-from="me" data-field="demo.lines.0.text"></p>
   <p data-from="them" data-field="demo.lines.1.text"></p>
   <p data-from="me" data-field="demo.lines.2.text"></p>
  </div>
 </div>
 <p class="f-bridge" data-field="bridge" data-role="small"></p>
</div>
```
```css
.f-stage{flex:1;display:flex;align-items:center;padding:44px 36px;background:var(--cs-bg);border:4px solid var(--cs-ink);border-radius:36px;box-shadow:-8px 8px 0 var(--cs-ink)}
.f-chat{inline-size:100%;display:flex;flex-direction:column;gap:32px;font-size:var(--cs-fs-body)}
```
**Comparison, before and after** (`poster`): `title` «نفس الشغل، مجهود أقل», 2 `sides` (label, text), `bridge`.
```html
<div class="f-root">
 <h2 class="f-title" data-field="title"></h2>
 <div class="f-pair">
  <div class="f-before" data-mark="arrow-down">
   <p class="f-tab" data-field="sides.0.label" data-role="small"></p>
   <p class="f-old f-body" data-field="sides.0.text" data-mark="strike"></p>
  </div>
  <div class="f-after" data-tone="field">
   <p class="f-tab" data-field="sides.1.label" data-role="small"></p>
   <div data-icon="circle-check" data-size="lg" data-treatment="badge"></div>
   <p class="f-title" data-field="sides.1.text"></p>
  </div>
 </div>
 <p class="f-bridge" data-field="bridge" data-role="small"></p>
</div>
```
```css
.f-pair{flex:1;display:flex;flex-direction:column;gap:96px}
.f-before{position:relative;padding:48px 40px 36px;border:3px solid var(--cs-ink-muted)}
.f-after{flex:1;position:relative;display:flex;align-items:center;gap:32px;padding:56px 40px 40px}
.f-tab{position:absolute;inset-block-start:-24px;inset-inline-start:32px;margin:0;padding:6px 20px;background:var(--cs-accent);color:var(--cs-on-accent);font-size:var(--cs-fs-small)}
.f-old{color:var(--cs-ink-muted)}
```

## 8. Arabic and painter rules
- **Arabic** (full rules: `arabic-type.md`): never letter-spacing, word-spacing, italic, justify or opacity on text; no decorative kashida in shipped presets; `بـ/لـ/الـ` joined to Latin is allowed. Latin names, numbers with units and handles are isolated: fields get it from the pipeline, literal text needs `<bdi dir="ltr">`. A number and its Latin unit in two elements of one row (`<span>3.5</span><span>GB</span>`) show as «GB 3.5»: put `dir="ltr"` on the element that holds both (`validate.py` notes it as `FREE.bidi`; fix it before you render). Western digits unless the brand opted into Arabic-Indic.
- **Sizes:** body at least 42 px; chips, labels, captions at least 34 px; nothing under 30 px (D3). Muted ink fails contrast on an accent fill (D4): use `--cs-on-accent`.
- **Painter-safe** (the replay painter draws a subset): `linear-gradient(<angle>deg, ...)` only, never `to right`; no `url()`, filter, blur, mask, clip-path, outline, inset shadow or conic gradient; no opacity, use solid tokens; rotate and scale only blocks (`div`, `p`, flex or grid items), not inline spans. Prefer non-directional icons or `arrow-down` (check a directional icon in the render).

## 9. The self-check before handing off
Render (`node <skill>/scripts/render.mjs --spec spec.json --brand brand.json --out out/ --formats png,qa --variants 3x4 --video none`), open every slide with Read:
1. **Squint test:** name the one winner, then the second, then at most two groups. Two winners: shrink one.
2. **130 px:** render with `--contact-sheet`; Read `out/contact-sheet.png`. Anchor and hero readable. Read every PNG's bottom 330 px for bridge, rule, counter and footer clearance.
3. **No overlap:** no text over text or an icon, nothing cut by the footer, marks clear of neighbours.
4. **Frame and space:** nothing within 24 px of the frame; the empty band and the anchor inside the section 5 limits.
5. **Crowding:** at most 4 groups, about 40 words, rows at most 4; the removal test passes.
6. **The text is all there:** every field once, no stray literal claim, `validate.py` and the QA report clean.
7. **Rhythm:** neighbouring skeletons differ; A ≤3/7; invert/s1/s2 ≥2/7; accent blocks ≤4/7; no pause before CTA. Final slide: one ask.
Fix and render again, at most two rounds a slide; then hand that slide to the planner and say so.

## 10. A picture inside a free slide

### Presence person slide (2.0)

The creator may choose the pose, or no person, for a person slide (`slide.visual.person`, see `presets.md`); the reserved picture name resolves to the chosen pose. Its side is fixed by the layout you wrote, so a side choice is refused on a free slide.

Use the brand’s frequency and choose the pose by the slide’s job. The cover uses `presenting` or `arms-crossed`, a list uses `pointing`, a question or choice uses `thinking`, a figure or opinion uses `arms-crossed`, and the closing slide uses `talking`. Keep steps, tables and dense slides full width. Take the nearest pose when the exact one is missing (a list uses `pointing`, then `talking`, `presenting`, `arms-crossed`), preferring a cut-out to a framed portrait; never the same pose on two slides in a row. A closing that asks a question uses `thinking`; a plain call to action uses `talking`. Drop the person as soon as the copy needs a smaller type size. Group the slide into at most four elements including the person. Under a slide that carries a sourced figure put the source and its date in live type, using the existing `attribution` field when present. A count of items needs no line, and nothing is written in the creator’s name that the creator did not write. The footer slide counter is chrome.

For a short question slide with `title` and `body`, the reserved picture name resolves to the pose in the brand. A text column with a flexible width gives the copy back its space when the pose is omitted.

```html
<div class="f-root f-person-row">
  <div class="f-copy">
    <h2 data-field="title"></h2>
    <p data-field="body"></p>
  </div>
  <div class="f-person cs-presence-pose" data-picture="presenter" data-fit="contain"></div>
</div>
```

```css
.f-person-row { display:flex; align-items:center; gap:32px; }
.f-copy { flex:1; min-width:0; }
.f-person { flex:0 0 35%; height:440px; }
```

For a person slide with cards, use one card per command: a small label chip on its own line, then the card text. The chip is a literal that claims nothing (an app name) at the `small` role; the card text is the bound field, so the label is not repeated inside it.

```html
<div class="f-root f-person-cards">
  <h2 data-field="title"></h2>
  <div class="f-cards">
    <div class="f-card cs-presence-glass">
      <span class="f-label cs-presence-chip" data-role="small">Docs</span>
      <p class="f-prompt" data-field="bullets.0"></p>
    </div>
    <!-- one card for each of bullets.1 and bullets.2 -->
    <p class="f-bridge" data-field="bridge" data-role="small"></p>
  </div>
  <div class="f-person cs-presence-pose" data-picture="presenter" data-fit="contain"></div>
</div>
```

```css
.f-cards { display:flex; flex-direction:column; gap:14px; width:548px; }
.f-card { display:flex; flex-direction:column; align-items:flex-start; gap:4px; padding:14px 24px 16px; }
.f-label { padding:0 20px 2px; font-size:32px; font-weight:700; }
.f-prompt { margin:0; font-size:42px; line-height:1.25; }
.f-person { position:absolute; inset-inline-end:-80px; inset-block-start:380px; width:569px; height:687px; }
```

Bind any other approved fields once. Keep the face clear in both reading directions. Rendered QA reports a face overlap as a BLOCK and a repeated pose on adjacent slides as a NOTE.

### Other picture slots
Use exactly one form for each picture (several independent placeholders are allowed):
```html
<div class="f-picture" data-picture="scene-asset" data-fit="contain"></div>
```
`data-picture` is an id in `spec.assets`, not a URL or an `asset:` reference. Only an empty `div` is accepted. Its only attributes are `class`, `data-picture` and optional `data-fit` (`cover` by default, or `contain`). No children, caption, text binding, icon, mark, edit target or source attribute belongs on that element. Put a caption in a separate sibling using the normal text pipeline.

Size and place it with the allowed CSS, for example `.f-picture{width:100%;height:520px;flex-shrink:0;border-radius:24px}`. Give it a real height; the engine creates, resolves and fits the image without changing its position. The free lane still bypasses `slide.media`, so use the placeholder for every free picture. Keep `img`, `src`, `srcset`, `url()` and `background-image` out of authored HTML/CSS. Use creator-supplied or approved text-free artwork, with the same usage rights and AI inspection record as every other image. `plates.mjs slots` reports authored picture boxes; it does not rewrite your free HTML.

AI imagery in free picture and cover logo slots keeps the A1 inspection gate. Record the creator's no-text inspection in `ext.assetChecks[assetId]`, using the spec asset record id; reinspect a replaced image. The engine supplies the standard bottom calm-zone metadata for these inline frames.

## 11. Screenshots in a how-to post (2.0)

A screenshot is a real picture of a tool, supplied by the creator or taken by Claude with a browser tool he connected, on a page he named. It is an asset with a `shot` record (`plates.md`, Screenshots) and goes on a slide through the same empty `data-picture` placeholder as every other picture. `node <skill>/scripts/plates.mjs shot place --dir POST --slide s03 --asset shot-3` writes exactly the layouts below into `slide.free` through the shared approval path, after measuring the room with the slide's real text and the real width of each label; write one by hand only when you design without it. The three recipes use logical edges and tokens only, so they hold in every shipped look and in both directions: the frame is `dir="ltr"` (a picture of a tool is never mirrored, and pins and boxes sit on the pixels they point at), and each label carries its own direction.

**What a callout is.** A *box* (the accent outline over the control), a numbered *pin* on it, an *arrow* (axis-aligned, its pin at the tail) and a *zoom inset* (a second picture cut from the same original at full resolution, in the quietest corner). The labels are never over the picture: they sit in a *legend band* above it, outside the frame, a numbered pin and a label for each callout (and, on a pair, the tab word; on a zoom slide, the locator), so a label cannot hide part of the screenshot. Boxes, pins and insets stay inside the picture and the headline stays clear. Coordinates are stored on the picture's record as rectangles of the original file, so a re-crop moves them with the pixels or flags the ones it leaves out.

**The frame takes the room, in every look.** The legend band is as high as its lines need; the box under it (`f-fit`) takes all the room that is left and its width follows from the picture's ratio; the frame inside it (`f-shot`) is exactly that wide, with the same ratio. Both ratios are written, nothing about a room is measured into the layout, so a restyle needs no command: a roomy look shows the picture larger than a tight one, always whole (contain, never cut) and with its callouts on the pixels they point at (they are percentages of the picture). `place` measures the finished layout in every look installed in the build and keeps the width each look gives the picture in the record (`shot.layout.fit`, in slide px), which is what the readability gate reads for the look the post is in.

**Rules.** At most three callouts on a slide. Labels are real text (a short action in the brand's voice, for example «اختار Notifications»), at least 34 px, editable in the Studio (`data-edit="label-c1"`). The smallest text of the picture (measured from its pixels) should be drawn at 22 px or more on the slide in every look (gate `SS1.unreadable`, a FIX that names the remedy; a BLOCK under 12 px): crop to the part that matters, or add a zoom inset on a small control. **Shape the crop like the room.** A picture whose ratio differs from its room's leaves the difference empty; `place` says how much and which ratio would fill it (`crop --ratio W:H`), and `place --fit` makes that crop. A crop edge never runs through a line of text or a control: `crop` moves it to the nearest gap and says so (`--exact` keeps the rectangle as given).

**Shared rules**, once per slide after the base of section 7.6 (about 4 KB, so a slide's own rules stay under 1 KB):
```css
.f-root{gap:24px}
.f-head{display:flex;align-items:center;gap:28px}
.f-ord{flex:none;margin:0;display:grid;place-items:center;inline-size:96px;block-size:96px;box-sizing:border-box;border:4px solid var(--cs-ink);border-radius:50%;background:var(--cs-accent);color:var(--cs-on-accent);font-family:var(--cs-font-latin);font-size:52px;font-weight:800;line-height:1}
.f-stage{flex:1;min-block-size:0;display:flex;flex-direction:column;align-items:center;gap:16px}
.f-stack{flex:1;min-block-size:0;display:flex;flex-direction:column;gap:32px}
.f-stack.f-side{flex-direction:row;gap:24px}
.f-slot{flex:1 1 0;min-block-size:0;min-inline-size:0;display:flex;flex-direction:column;align-items:center;gap:16px}
.f-fit{flex:1 1 0;min-block-size:0;max-inline-size:100%;display:flex;align-items:center;justify-content:center}
.f-shot{flex:none;inline-size:100%;box-sizing:border-box;background:var(--cs-ink);border-radius:14px;box-shadow:0 0 0 4px var(--cs-ink)}
.f-band{flex:none;inline-size:100%;display:flex;flex-wrap:wrap;align-items:center;justify-content:center;gap:16px}
.f-leg{display:flex;align-items:center;gap:12px}
.f-area{position:relative;inline-size:100%;block-size:100%;background:var(--cs-surface);border-radius:14px;overflow:hidden}
.f-pic,.f-zpic{border:0;border-radius:0;box-shadow:none}
.f-pic{position:absolute;inset-inline-start:0;inset-block-start:0;inline-size:100%;block-size:100%}
.f-bx,.f-ar,.f-zm,.f-pin{position:absolute}
.f-bx{box-sizing:border-box;border:6px solid var(--cs-accent);border-radius:12px;box-shadow:0 0 0 3px var(--cs-on-accent)}
.f-mk{flex:none;display:grid;place-items:center;inline-size:64px;block-size:64px;box-sizing:border-box;border:4px solid var(--cs-ink);border-radius:50%;background:var(--cs-accent);color:var(--cs-on-accent);font-family:var(--cs-font-latin);font-size:38px;font-weight:800;line-height:1}
.f-pin{z-index:3;box-shadow:0 0 0 3px var(--cs-bg)}
.f-chip,.f-tab{margin:0;box-sizing:border-box;block-size:64px;display:flex;align-items:center;padding-inline:26px;border-radius:32px;font-size:var(--cs-fs-small);font-weight:700;line-height:1;white-space:nowrap}
.f-chip{background:var(--cs-accent);color:var(--cs-on-accent)}
.f-tab{flex:none;background:var(--cs-ink);color:var(--cs-bg)}
.f-ar{background:var(--cs-accent);box-shadow:0 0 0 3px var(--cs-on-accent);z-index:2}
.f-ar-down,.f-ar-up{inline-size:12px}
.f-ar-inline-end,.f-ar-inline-start{block-size:12px}
.f-ar::after{content:"";position:absolute;inline-size:30px;block-size:30px;box-sizing:border-box;transform:rotate(45deg)}
.f-ar-down::after{inset-block-end:-4px;inset-inline-start:50%;margin-inline-start:-15px;border-block-end:12px solid var(--cs-accent);border-inline-end:12px solid var(--cs-accent)}
.f-ar-up::after{inset-block-start:-4px;inset-inline-start:50%;margin-inline-start:-15px;border-block-start:12px solid var(--cs-accent);border-inline-start:12px solid var(--cs-accent)}
.f-ar-inline-end::after{inset-inline-end:-4px;inset-block-start:50%;margin-block-start:-15px;border-block-start:12px solid var(--cs-accent);border-inline-end:12px solid var(--cs-accent)}
.f-ar-inline-start::after{inset-inline-start:-4px;inset-block-start:50%;margin-block-start:-15px;border-block-end:12px solid var(--cs-accent);border-inline-start:12px solid var(--cs-accent)}
.f-zm{box-sizing:border-box;border:6px solid var(--cs-accent);border-radius:12px;box-shadow:0 0 0 3px var(--cs-on-accent);background:var(--cs-surface);z-index:2;overflow:hidden}
.f-zpic{position:absolute;inset-inline-start:0;inset-block-start:0;inline-size:100%;block-size:100%}
.f-loc{flex:none;position:relative;box-sizing:border-box;border:6px solid var(--cs-ink);border-radius:12px;background:var(--cs-surface);overflow:hidden}
.f-lbx{position:absolute;box-sizing:border-box;border:4px solid var(--cs-accent);box-shadow:0 0 0 2px var(--cs-on-accent)}
```

**Step slide: a framed screenshot with its callouts.** Slide fields `title`, `body`, `bridge` (an `ord` field becomes the number chip in front of the title). The two aspect ratios come from the picture; the pin and the box are percentages of it.
```html
<div class="f-root">
 <h2 class="f-title" data-field="title"></h2>
 <div class="f-stage">
  <div class="f-band">
   <div class="f-leg">
    <div class="f-mk" data-role="small">1</div>
    <p class="f-chip" data-role="small" dir="rtl" data-edit="label-c1">من امتى</p>
   </div>
  </div>
  <div class="f-fit">
   <div class="f-shot" dir="ltr">
    <div class="f-area">
     <div class="f-pic" data-picture="shot-3" data-fit="contain"></div>
     <div class="f-bx f-c1"></div>
     <div class="f-mk f-pin f-c1p" data-role="small">1</div>
    </div>
   </div>
  </div>
 </div>
 <p class="f-body" data-field="body"></p>
 <p class="f-bridge" data-field="bridge" data-role="small"></p>
</div>
```
```css
.f-fit{aspect-ratio:1.88333}
.f-shot{aspect-ratio:1.88333}
.f-shot .f-c1{inset-inline-start:8.8%;inset-block-start:54%;inline-size:31%;block-size:13%}
.f-shot .f-c1p{inset-inline-start:37.92%;inset-block-start:44.27%}
```
An arrow replaces the box and moves the pin to its tail: `<div class="f-ar f-ar-inline-end f-c1a"></div>` with `inset-inline-start`, `inset-block-start` and `inline-size` in percentages (`block-size` for a vertical one); the pin follows it. A zoom inset adds `<div class="f-zm f-c1z"><div class="f-zpic" data-picture="shot-3-z1" data-fit="contain"></div></div>` inside `f-area` (the close-up is its own asset, `callout --kind zoom` cuts it from the original) with the rectangle of the quietest free corner.

**Zoom slide: a close-up with a locator.** The close-up (`shot-3-z1`, cut from `shot-3` at full resolution) fills the frame and carries the callouts; a small copy of the whole screen sits in the legend band, outside the close-up, with a box on the place the close-up came from, so the viewer is never lost. Only the lines below differ from the step slide:
```html
<div class="f-band">
 ... the legend entries ...
 <div class="f-loc f-wh"><div class="f-zpic" data-picture="shot-3" data-fit="contain"></div><div class="f-lbx f-hb"></div></div>
</div>
```
```css
.f-wh{inline-size:129px;block-size:112px}
.f-wh .f-hb{inset-inline-start:6.94%;inset-block-start:44.39%;inline-size:56.94%;block-size:44.07%}
```

**Before and after: a pair.** Two slots, in a column or side by side (`f-stack f-side`; `place` decides against the tightest look: it stacks when side by side would make a picture's text unreadable or give the pictures less room), each with its own legend band that starts with the tab word («قبل», «بعد»; "Before", "After" in English) and a frame under it. Each frame is the step recipe with its classes prefixed (`f-ashot`, `f-bshot`, `f-afit`, `f-ac1`, `f-bc1`):
```html
<div class="f-stack">
 <div class="f-slot">
  <div class="f-band">
   <p class="f-tab" data-role="small" dir="rtl" data-edit="tab-a">قبل</p>
   ... the legend entries, labels as label-ac1 ...
  </div>
  <div class="f-fit f-afit"> <div class="f-shot f-ashot" dir="ltr"> ... the frame, as in the step recipe ... </div> </div>
 </div>
 <div class="f-slot"> ... the same with f-b ... </div>
</div>
```
In every look the accent is the callout colour and the ink is its outline, so the same markup reads on a yellow, a rust and a red-pen palette. A recap slide after the steps is an ordinary free layout (section 7.6): the three steps as a checklist, each row a tick and the step in words.
