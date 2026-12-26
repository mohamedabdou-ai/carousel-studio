# A drawing for the cover, and for a slide made by hand

A creator with a saved look has one cover picture or none. In a week of posts that makes every cover the same. So a post whose creator sent no picture for it gets its own drawing: one SVG, plain shapes, the creator's colours. You write it; no image tool, no network. A person on the cover stays, and the drawing is the small object beside them.

Scripts are in the `scripts` folder of this skill; W is the post's folder. Sections 1 to 5 are the cover, section 6 a slide inside. A photo the creator sent for this post is no drawing: `python scripts/draw.py photo` lists the slides that take one, and with `--file` and `--alt` sets it there.

## 1. Ask what to draw with

`python scripts/draw.py brief --spec W/spec.json --format json`

It gives the headline, the room (`viewBox`), the colours, the `line` width, the corners, the `ground` the drawing stands on, and `drawn`: what the last covers show. `needed: false` means stop: the post has a picture, or the look draws its own cover.

## 2. Choose one thing, before any shape

Finish this sentence: "whoever sees it in the grid, without the headline, says it is ___". One thing you could hold or point at, in at most four words.

- Take it from what the post is about, in this trade: a dentist's cavity post shows a tooth with a hole, not a doctor.
- A choice is two things side by side that differ at a glance. A mistake is the thing with its damage showing. A set is three things in a row. A plan is the tool it is written on.
- Never an idea: no bulb, brain, rocket, target, arrow, question mark, tick or cross, no face, no logo of a company.
- Not what `drawn` already shows.

## 3. Draw it

- Start from the outline of the whole group, then the parts. Ask which single detail makes it that thing and no other (the spout, the cord, the root, the ring of a notebook) and draw that detail big.
- 10 to 40 shapes. The group is wide and low: 1.5 to 2 times as wide as it is tall (a square `viewBox` beside a person: about as wide as tall). A narrow thing gets a companion from the same scene that touches or overlaps it. Everything stands on one base line; nothing floats.
- `main` and `paper` for the big shapes, `mainDark` for the shade side, `mainLight` for the light side, `second` and `secondLight` for the second thing, `touch` for one or two small details: it is also the ground, so never a big shape.
- `line` around every outer shape, at the brief's width, `stroke-linejoin="round"`. Inner lines at the same width or a little less. `line: 0` means no outlines: neighbours differ in colour.
- `corners`: round, soft or straight, as the brief says.
- Only `path`, `rect`, `circle`, `ellipse`, `line`, `polyline`, `polygon`, `g` with `transform`. Colours as the brief's hex values. No text, letters or digits, gradient, opacity, filter, mask, clip, style or image.
- Work in round numbers on a centre line and mirror the two sides. Draw back to front.

## 4. Set it on the cover

`python scripts/draw.py put --spec W/spec.json --file W/cover.svg --alt "what is drawn, a few words in the post's language" --format json`

It crops to what is drawn, checks it and stores it. Exit 1 lists what to fix; fix and run it again.

## 5. Look

With a browser: `node scripts/render.mjs --covers now --spec W/spec.json --brand BFILE --out W/look`, then open W/look/covers.png. It shows the cover at reading size with its 130 px tile. Look at the small one first and say what it is. If it could be something else, or a part looks broken, fix the drawing and run `put` again. Two fixes at most.

With no browser: turn the SVG alone into a picture with whatever is here (`rsvg-convert`, `magick`, `cairosvg`) and look at it the same way. With none of them draw one simple thing with few parts: its creator is the first to see it.

Still not clear: `python scripts/draw.py drop --spec W/spec.json`. The cover goes back to the creator's own picture, or to an icon of the subject. A plain cover beats a strange drawing.

## 6. The slide made by hand

The look gives every slide a page. The one slide designed for this post shows its idea in a drawing, where the look could only put an icon.

1. `python scripts/draw.py brief --spec W/spec.json --slide s03 --format json`: the slide's words, the room and the colours. The drawing stands on the page's own `ground` here, so `touch` may be big too.
2. Say in one sentence what the slide claims, then draw that claim and not its subject. With the words covered a reader still learns it: coffee in an open jar losing its smell beside the same coffee in a closed one, water that boils beside water that went quiet. Two states of one thing side by side are the surest way. Section 3 holds, with two changes: steam, a crack or a drip may be free lines without an outline, and nothing repeats what the cover shows.
3. `python scripts/draw.py put --spec W/spec.json --slide s03 --file W/s03.svg --alt "..." --format json`. The first time it also writes the slide's page in the creator's look, `W/free/s03.html` and `W/free/s03.css`, with every word of the slide on it.
4. `node scripts/render.mjs --spec W/spec.json --brand BFILE --out W/look --formats png --variants 3x4 --video none`, then open W/look/3x4: the slide between its two neighbours. Correct the drawing and run `put` again; the page stays as it is.

A label beside a part, or another order on the page: change the two files, then `node scripts/merge-free.mjs --spec W/spec.json --slides s03`. `python scripts/draw.py drop --spec W/spec.json --slide s03` takes the drawing and its page away.
