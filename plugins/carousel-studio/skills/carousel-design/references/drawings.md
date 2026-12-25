# A drawing for the cover

A creator with a saved look has one cover picture or none. In a week of posts that makes every cover the same. So a post whose creator sent no picture for it gets its own drawing: one SVG, plain shapes, the creator's colours. You write it; no image tool, no network. A person on the cover stays, and the drawing is the small object beside them.

Scripts are in the `scripts` folder of this skill; W is the post's folder.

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

Still not clear: `python scripts/draw.py drop --spec W/spec.json`. The cover goes back to the creator's own picture, or to an icon of the subject. A plain cover beats a strange drawing.
