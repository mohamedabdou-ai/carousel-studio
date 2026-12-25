# The pictures of one post

One post of a week, from final words to finished pictures. The brief gives the letters used here (W the post's folder, F its spec, BFILE the brand, C and D two scripts folders), the slides to design by hand, and two more guides. `.py` runs with `python`, `.mjs` with `node`.

Never change a word. Never edit F yourself: the commands below write it. Write only inside W. Do not open scripts, other posts or other guides.

## 1. The cover

`Cover: draw THING` in the brief: follow the drawings guide from step 1 to step 5 and draw that thing. Its scripts are in D. `Cover: nothing to draw`: go on.

## 2. The slides by hand

Read sections 3, 4, 5, 7 and 8 of the free design guide. Read the fields of each slide named `By hand` in F, and of the slides before and after it.

Say to yourself in one sentence what the slide claims, then show that: the thing itself, a number, a small diagram, a label, a before and after. What a reader learns from the picture with the words covered is the test. An icon alone in an empty page fails it, and so does the layout of the slide before or after.

Write `W/free/sNN.html` and `W/free/sNN.css`:

- every field the slide holds once, through `data-field` on an empty tag (`title`, `body`, `items.0.title`, `bridge` and so on), but `ord` only when the post counts two steps or more
- one thing at least twice the size of everything else, and it takes the room that is left (`flex:1`)
- body 42 px or more, nothing under 34 px, 40 px of padding inside a panel, logical sides only
- colours from the tokens only.

`node D/merge-free.mjs --spec F --slides sNN` puts it in (more than one: `--slides s03 s05`). It names what to correct.

## 3. Export and look

`python D/publish_kit.py export --post W --brand BFILE --contact-sheet --timeout 240 --format json`. Allow the command five minutes: other posts may be ahead of it. Exit 1 with `needsAlt` is the normal end.

Open every file of W/kit/3x4 at full size, then W/kit/contact-sheet.png. Read the BLOCK and FIX rows of W/kit/qa-report.json (`results`). Look for:

- words cut, touching an edge or on top of something
- an empty area taller than an eighth of the slide
- two neighbours with the same layout
- an icon or a picture that has nothing to do with the words beside it
- the drawing on the cover: at the small size, is it the thing?

## 4. One round of repairs

Nothing wrong: go to 5. Otherwise run `python C/team_budget.py --post W --lane one round fix`, repair everything, and do step 3 once more.

- A slide made by hand: change its two files and merge again.
- A page of the look that does not hold its words: `python D/identity.py compile --spec F LOOK --signature sNN --not s05=PAGE --format json`. LOOK and the pages are in the brief, sNN is the first slide by hand. Another page takes its place and your slides stay.
- An icon: `python C/icon_search.py --query TITLE --body BODY`, then `python C/spec_edit.py apply --spec F --brand BFILE --file W/change.json` with `{"slides":{"s02":{"visual":{"anchor":{"kind":"icon","icon":"NAME"}}}}}`, then the compile command above without `--not`.
- A slide made by hand that is still wrong after this round: the compile command with `--not sNN=hand`. A plain page of the look is better than a broken idea. Export again.

A BLOCK row never stays.

## 5. Hand it over

1. `W/review-one.md`: one line, `فتحت: 01-cover.png، 02.png، …`, with every file of W/kit/3x4 that you opened after the last export. Then `python C/board_check.py --seal W/review-one.md`.
2. A FIX row that stays: one plain sentence for each slide and rule, in the order of the report, at most three, in the language of the post, with the slide's number and what a reader would see. No rule names. Save them with `spec_edit.py apply` as `{"post":{"ext":{"openNotes":["…"]}}}`. No row left: `{"post":{"ext":{"openNotes":[]}}}` only if the list is there already.
3. `W/alt.json`: `{"slides":{"s01":"…","s02":"…"},"whole":"…"}`, written from the final pictures: what is seen and the words on it, one or two sentences a slide, in the language of the post.

Answer with four short lines: finished or not; what the slide by hand shows; what you repaired; what is still open. Nothing else.
