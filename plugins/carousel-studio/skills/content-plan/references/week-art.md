# The pictures of one post

One post of a week, from final words to finished pictures. The brief holds the words, what to draw and with which colours, and the letters used here: W the post's folder, F its spec, BFILE the brand, C and D two scripts folders. `.py` runs with `python`, `.mjs` with `node`.

Never change a word. Never edit F, and do not open it: it is long, and its words are in the brief. The commands below write it. Write only inside W. No other posts, scripts or guides.

## 1. The cover

`Cover: draw THING`: draw that thing as W/cover.svg, with the values in `Cover brief`, by sections 2 and 3 of the drawings guide. Set it with the command of section 4. `Cover: nothing to draw`: go on.

## 2. The slide by hand

For each slide named `By hand`: section 6 of the drawings guide, from its point 2. `sNN brief` is what its first command would print. An icon alone in an empty page is not a design, and neither is the layout of the slide before or after.

Only when the claim is a number or a diagram with words on its parts, and no drawing can carry it: read sections 3, 4, 5, 7 and 8 of the free design guide and write `W/free/sNN.html` and `W/free/sNN.css` yourself. Every field the brief lists for the slide appears once, through `data-field` on an empty tag. One thing is at least twice the size of the rest and takes the room that is left (`flex:1`). Body 42 px or more, nothing under 34 px, 40 px of padding inside a panel, logical sides, colours from the tokens. The CSS properties it accepts are `css.properties` in `D/../data/free-design.json`. Then `node D/merge-free.mjs --spec F --slides sNN`; it names what to correct.

## 3. Look, and correct until it is right

`node D/render.mjs --spec F --brand BFILE --out W/look --formats png --variants 3x4 --video none --format json` draws the whole post in seconds. `node D/render.mjs --covers now --spec F --brand BFILE --out W/look` adds W/look/covers.png, the cover beside its small tile.

Open every picture of W/look/3x4 at full size. Look for:

- the cover at the small size: is it the thing?
- the slide by hand with its words covered: does it still say its sentence?
- words cut, touching an edge or on top of something
- an empty area taller than an eighth of the slide
- two neighbours with the same layout
- a title whose line ends inside a phrase: «اعمل» alone, then «له خرم الأول»
- an icon that has nothing to do with the words beside it.

No browser, or no `playwright-core` (the Claude app, Cowork, or `render.mjs` says so): do not install anything. Look at a drawing alone, large and at 130 px, with any program here that turns an SVG into a picture (`rsvg-convert`, `magick`, `cairosvg`). None: draw one simple thing with few parts, and read its shapes once more against its sentence. Then only point 2 of section 5 is left, for a slide you are not sure of: the creator sees every slide on the week's page.

Correct it here, and look again after each change:

- A drawing: change the SVG and run `put` again.
- A page of the look that does not hold its words: `python D/identity.py compile --spec F LOOK --refit --not s05=PAGE --format json`. LOOK and the pages are in the brief, PAGE is the page to refuse. No other slide changes.
- A title that ends its line in the wrong place: the same words with `\n` where the line should end, by `python C/spec_edit.py apply --spec F --brand BFILE --file W/change.json` with `{"slides":{"s03":{"title":"اعمل له\nخرم الأول"}}}`.
- An icon: `python C/icon_search.py --query TITLE --body BODY`, then `python C/spec_edit.py apply --spec F --brand BFILE --file W/change.json` with `{"slides":{"s02":{"visual":{"anchor":{"kind":"icon","icon":"NAME"}}}}}`, then the same command with `--refit s02`.
- A slide by hand whose idea still does not read after three tries: the same command with `--refit --not sNN=hand`. A plain page of the look is better than a broken idea.

## 4. Export

`python D/publish_kit.py export --post W --brand BFILE --contact-sheet --timeout 240 --format json`. Give the command five minutes: other posts may be ahead of it. Exit 1 with `needsAlt` is the normal end. It names a tool this computer does not have: there is nothing to repair. Leave out the rest of this section and point 1 of the next one, and say which tool in your answer.

Open every `.png` of W/kit/3x4 at full size, then W/kit/contact-sheet.png, and read W/kit/qa-report.md. A BLOCK row never stays. A FIX row counts when you see in the picture what it says. NOTE rows need nothing.

Something to repair: `python C/team_budget.py --post W --lane one round fix` first. `rounds 2 of 2` means go on, and that this is the last one. Repair everything, look as in step 3, export once more.

## 5. Hand it over

1. `W/review-one.md`: one line, `فتحت: 01-cover.png، 02.png، …`, with every `.png` of W/kit/3x4 that you opened after the last export. Then `python C/board_check.py --seal W/review-one.md`.
2. A FIX row that stays: one plain sentence for each slide and rule, in the order of the report, at most three, in the language of the post, with the slide's number and what a reader would see. No rule names. Save them with `spec_edit.py apply` as `{"post":{"ext":{"openNotes":["…"]}}}`. No row left: `{"post":{"ext":{"openNotes":[]}}}` only if the list is there already.
3. `W/alt.json`: `{"slides":{"s01":"…","s02":"…"},"whole":"…"}`, written from the final pictures: what is seen and the words on it, one or two sentences a slide, in the language of the post. Nothing else to run: the week's check takes it from there.

Answer with four short lines: finished or not; what the slide by hand shows; what you repaired; what is still open. Nothing else.
