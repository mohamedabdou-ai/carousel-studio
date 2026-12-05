# Cover motion

Slide 1 ships as a silent MP4 (1080×1440, 30 fps) beside its PNG. Engine loops last 5–6 seconds; local clip covers last 6–15 seconds (section 5a). Motion is **on by default**; "calm" is an option. The cover's finished design is frame 0 and the last frame, so the loop has no visible seam and Instagram, which has no cover picker for carousel videos, shows the finished cover first. The loop in the approved prototype (counter roll, word wipe, word drops, heartbeat to flatline, hold, cue nudge) is the quality floor: every recipe must feel at least that deliberate.

## 1. The poster-first engine timeline
For every element, the state at time `t` is a pure function of the timeline:

| Time (defaults) | State |
|---|---|
| `0 → holdIn` (0.4 s) | rest: the finished poster |
| `holdIn → resetEnd` (0.75 s) | the poster breaks apart (≤ 0.35 s, all elements together; anything that jumps must be at opacity 0) |
| `resetEnd → each element's window` | hold the starting state |
| window `t0 → t1` (staggered) | build toward rest with the recipe's easing |
| `→ settleBy` (5.6 s) and to the end | rest again, held to 6.0 s |

Counters write formatted text in the brand's digits and reserve their final width, so layout never shifts. Frame 0 equals the exported PNG of slide 1, and the last frame equals frame 0 (gate V1: SSIM ≥ 0.995 and PSNR ≥ 45 dB; no blank frames between 0.4 and 5.6 s; at most 3 flashes a second). In the HyperFrames lane frame 0 is compared with a screenshot of the composition at t = 0 taken in the same browser engine that draws the frames, not with the Studio painter's PNG: the two rasterisers differ at glyph and texture edges, and on the textured presets (notebook, heritage) that alone put frame 0 at SSIM 0.988 and blocked a correct video.

## 2. Recipes in v1
| Id | Feel | Pick it for | What it does |
|---|---|---|---|
| `calm` | calm | only when the user asks for it («من غير حركة»، «هادي»): never the default | words fade up by word (24 px rise, 80 ms stagger); the highlight bar draws; the number pops (0.92 → 1); the content settles from scale 1.03; chrome last |
| `counter` | calm | big numbers, number-led lists | the other headline words land first; the number counts up and lands with a 1.00 → 1.06 → 1.00 tick. Values above 9 start at about one third, never zero |
| `highlight-sweep` | calm | **the default**: opinions, reframes («مش X… ده Y») and every topic with no stronger story (the word-cascade) | words drop in one by one; the emphasis highlight sweeps along the reading direction, then the word pulses once |
| `stamp` | story | decisions, myth vs fact, verdicts | the emphasis word drops in (scale 1.55 → 1.0, fast ease-out, then one 3% squash on impact) and a ring is drawn around its ink; the ring keeps at least 12 px from every other word and from the header rules, stays through the story and the first part of the final hold, and is gone (0.4 s) before the poster rests. The ring is a motion overlay and is **not in the poster**: if the post's bold move is the ring, make the poster carry it (a `number` cover, a `bar` or `underline` emphasis) |
| `reorder` | story | chaos to order, frameworks, steps | words start displaced and glide into place, line by line |
| `story` | story | news, stories, cases, and «mistakes / kills / loses» topics (the heartbeat that races and flatlines) | a short built-in metaphor (heartbeat, rising bars, coin stack, check stamp, spark burst). In a free band it accompanies the title; in center mode it hands over to words starting at 1.15 s and is gone by 1.63 s |
| `drop-clock` | story | urgency: deadlines, «آخر فرصة»، hours and minutes | a clock hand races while the poster is apart, then the title lands |
| `map-dots` | story | spread: countries, cities, branches, «حول العالم» | dots light up across a band one after another, then the title builds |
| `curtain` | story | launches: دخلت، أطلقت، نزلت، رسميًا، جديد/جديدة، launch, new | accent bars close over real headline lines during reset, then retract toward the reading end 0.18 s apart; each line is pulled out exactly behind its bar. Sub and media have their own bars |
| `zoom` | story | a short marked phrase, a verdict or reframe | the whole content camera frames the marked words (else number, else first word), pushes 4% for 0.8 s and pulls back for 1 s; the context words return in the last third of the pull-back, once the camera is within 2% of home. A fixed content viewport protects header/footer throughout reset and motion |
| `notify` | story | product news with a Latin product name, or a direct question to the reader | a contrast-safe bubble pops from its reading-start tail, three dots type for about 0.6 s, then whole words arrive 0.11 s apart; the bubble dissolves and leaves the poster's own words in place |
| `split` | story | change, rename, comparison: بقى، بقت، بدل، مقابل، ضد، vs, →, now | words on either side of the first change marker travel from opposite sides together, meet with one 3% impact, and erase a drawn divider. Without a marker use line 1 against the rest, or two halves of one line |
| `tally` | story | the cover's own number is the news: a headline that opens on a figure, a stat | the figure grows to fill the middle of the body, counts from zero to the exact value the poster states (slowing into it, never above it, in the cover's own digits) and lands with one 5% tick; it travels to its place while the rest of the sentence, a ghost around it until then (a word the figure covers is not drawn at all), lights up from the figure outward. A figure inside the marked phrase: while it counts, its highlight is held back (it fades with its words in the break-apart, is not drawn during the count, and draws in behind the figure as it lands); on a look whose figure would not read on the slide without it (its type under 3 to 1 against the slide) the highlight travels with the figure instead. Measured on the shipped looks (figure type against the slide): held back on creator (16.9 to 1), poster (4.6), notebook (11.9), heritage (7.0) and Presence (19.8); travels with the figure on interface (1.18) and swiss (1.10). No number on the cover: the word cascade |
| `read-along` | calm | a long sentence read in order (nine words or more): explanations, confessions, quotes | the whole sentence stays on screen, dimmed to 32% (opacity only), and each word is lit in reading order at about 0.25 s a word; nothing moves or turns; the marked phrase is underlined last. Under five words it is not offered |
| `arrive` | story | a Presence cover with the person | the person rises 36 px into place and fades in (opacity and travel inside its own box, no overlay), then the words follow in reading order; a word that would pass in front of the face fades where it stands; the marked words arrive last with their highlight. Offered on Presence only, and only with a person on the cover |
| `none` | – | fallback when the browser has no H.264 encoder | static cover, PNG only |

Sparse covers (headline only, including a neutral swipe cue) stretch their own story rather than add idle drift: curtain opens through 4.0 s with a broader cubic wipe, zoom uses a 1.2 s push and 1.7 s pull, and notify gives its outlined bubble a longer arrival/exit and larger typing dots. Words and chrome stay in their poster positions. Where the words are already visible, the emphasis wipe retraces an underline overlay instead of clipping their ink away. Curtain moves Notebook's real lines as units, preserving its connected inline word layout.

Coming in 1.1 (do not offer): `morph`, `cash-wipe`, `scale`. A spec that names an unshipped recipe falls back to `calm` with a NOTE.

### The three recipes of 2.0: storyboards (6-second loop; a 5-second cover keeps the same shape, compressed)
Every recipe starts and ends on the finished poster, and each is a small story about the cover's own content.

**`tally`: the number is the hook.** Why it earns its place: `counter` lands the other words first and counts last, so the figure is an afterthought. When the figure *is* the claim («٣ طرق»، «88%»), the story is the figure itself, then what it counts.
```
0.0s   the finished cover (the figure is in its place in the headline)
0.4s   the poster breaks apart; the sentence fades to a ghost (20%), the figure goes; the words under the figure's stage and its way home are not drawn
0.75s  the figure fades in large in the middle of the body and starts counting from 0
1.5s   the count is slowing: it never shows a value above the stated one
2.25s  it lands exactly on the stated value, one 5% tick
2.9s   it travels to its place in the headline; the ghost words light up from the figure outward
4.0s   the marked phrase is drawn, sub, picture; the swipe cue nudges
5.9s   the finished cover, the same frame as the first
```
Checks (tests/unit/js/motion/story-recipes.test.mjs): from zero, monotone, never above the stated value, ends on the poster's own text in its own digits (Arabic-Indic or western), the enlarged figure stays inside the safe box (24 px from every edge), the words start after the landing, and while the figure counts and travels its box overlaps no visible word and the figure itself is never clipped away (Arabic and English, one and three lines, with and without a picture, inside the marked phrase or not).

**`read-along`: the sentence stays, a light reads it.** Why: every other recipe makes words appear from nothing; a long hook (nine words or more) then spends two seconds half-built. The reader gets the whole sentence at once, and the light sets the pace of reading.
```
0.0s   the finished cover
0.4s   the sentence dims to 32%; nothing leaves the screen
0.9s   the first word lights up; one word every 0.25 s in reading order (RTL or LTR)
~3.5s  the last word is lit; the marked phrase is underlined, the sub arrives
4.0s   the swipe cue nudges
5.9s   the finished cover
```
**`arrive`: the person, then the words (Presence).** Why: on a photographed cover the person is the hook; words arriving first would sit on an empty background, and the other story recipes move overlays across the face (`presenterExcluded`). Nothing here is drawn over the person.
```
0.0s   the finished cover
0.4s   the person fades out and drops 36 px, the words fade
0.75s  the person rises into place (0.9 s)
1.55s  the words follow in reading order, 0.12 s apart; a word near the face fades in place instead of rising
2.6s   the marked words arrive with their highlight, then the sub and the picture
4.0s   the swipe cue nudges
5.9s   the finished cover
```
Checks: no overlay in the timeline, the person is the first track and moves only by opacity and y, no visible word is ever inside the protected face box (default `[0.25, 0.1, 0.5, 0.45]` or the pose's own), frame 0, the hold and the last frame equal the poster.

### The gallery (the Studio's Motion screen)
The creator sees **his own cover playing every recipe it can use** at once, as the real motion (never a stand-in): one tile per recipe with its name and one line saying when it fits. The designer's proposal (`cover.motion.proposal = { recipe, why }`, written by the director from the motion designer's one pick; without one the engine's own suggestion for the cover) comes first, marked with its reason, and stays marked after the creator picks another. One tap picks (the large player shows it; undo is in the toast and the top bar). A recipe the cover cannot use comes last, quiet, with its reason: the look does not support it (`motion.allowed`), the person's face would be covered (`presenterExcluded`), the cover has no number (`counter`, `tally`), no person (`arrive`) or too short a sentence (`read-along`). A tile builds its loop when it takes a turn and gives it back when it stops or scrolls out of view; at rest it shows the poster (the finished cover). Tiles play only while on screen, at most 2 loops at once on a phone (measured in the real Studio at 390 by 844 with a 4x CPU throttle, three alternating rounds each, while another test suite was running on the same machine: with the sheet pulled up the page ran at 36.5 to 58 frames a second with 3 tile loops (median 38; under 40 in two of three rounds) and at 45.5 to 52 with 2 (median 49); with the sheet closed both ran at 54 to 58; 3 did not hold 40 in every round, so the cap stays 2) and 6 on a computer, a finished loop hands its turn on; with reduced motion each tile shows the poster with a play control. On a phone with the sheet closed the suggestion is one line (Suggested, its name, why) above one row of tiles, each with its fit line. A recipe the cover cannot use is `aria-disabled`, on the keyboard's path, and its name is read with the reason. This is why the motion designer proposes **one** recipe and no trial exports are run.

### The safe-box check (every recipe)
`tests/unit/js/motion/safe-box.test.mjs` plays every recipe on real covers of every look (Arabic and English, one and three lines, with and without a picture, 5 and 6 seconds; Presence with its person, `arrive` included) and judges every text node the browser draws (the headline words, tally's figure, the kicker, the sub-line; no overlay carries text today, so the drawn pieces below are judged as boxes, not as text) at every frame. A readable element (0.9 opacity or more) must never be cut by the slide edge, by the 4:5 crop (the frames of `4x5/01-cover.mp4`) or by the recipe's own camera clip: 1 px of rounding, no exemption for a travelling element. On frame 0, on the hold and on the last frame every text element must lie inside the engine's `safeBox` (x 34, y 45, 1012 by 1350). It found the real defect that `zoom` enlarged the content up to 2.9 times while the words were still on screen (the camera now starts 0.1 s into the break-apart and the context words return only in the last third of the pull-back, when the camera is within 2% of home). Today only `split` fails the strict rule: its two halves slide in from beyond the slide edge at full opacity, so between 0.87 s and 1.67 s a word is cut (pinned at 428, 404, 270, 417, 354 and 274 px on creator, poster, notebook, heritage, interface and swiss, 308 px on Presence, the same on the 4:5 crop; measured 427.45, 403.34, 269.71, 416.40, 353.80 and 273.65 px, and 307.11 px on Presence); the test pins each number per look, the window (0.8 s to 1.7 s) and the elements (the two halves, the headline words, nothing else), and fails on a bigger cut, an earlier start, a later end, another element or any other recipe that cuts; the motion is unchanged. The drawn pieces (bubble, symbols, ring, panels: every `[data-m-ov]` box) are judged by the same rule and none is cut; no overlay carries a text node, so the words are judged through their text.

## 3. Choosing (`CS.motion.recommend`, in this order)
Motion is on and the engine picks a story from the cover's own words; the first match wins. `recommend` reads the hook, the angle, the cover text and the caption's first line, so write `cover.motion` with the same order (a Python sandbox has no `recommend`):
1. two or more urgency words (آخر فرصة، فورًا، ساعات، دقايق، الحين، هلق) → `drop-clock`
2. two or more spread words (دول العالم، مدن، انتشار، فروع) → `map-dots`
3. architecture `myth-fact`, hook family P4, or two or more decision words (قرار، الحقيقة، خرافة، vs) → `stamp`
4. a «mistakes / kills / loses» word (أخطاء، غلط، تموّت، خسارة) → `story` with the heartbeat symbol
5. a change marker in the cover (بقى/بقت/بقوا، اتغيّر، بدل، مقابل، ضد، قبل … بعد، vs, →, now; never «ولا» alone) → `split`
6. a numeral in the cover hook (a year is not one) or a `stat`/`number` slide → `counter`
7. architecture `steps` or `framework`, or how-to words (إزاي، خطوات، شلون) → `reorder`
8. news naming a Latin product (Claude, ChatGPT, Gemini, Higgsfield, Instagram…), or a question addressed to the reader (عندك…؟ إنت…؟ Are you…?) → `notify`
9. launch words (دخلت، أطلقت، نزلت، رسميًا، جديد/جديدة، launch, new) → `curtain`
10. architecture `news`, `story` or `case-study`, or news and story words → `story` with a spark or the topic's symbol
11. a marked phrase (`==…==`) of one or two words → `zoom`
12. **anything else → `highlight-sweep`** (the words drop in one by one and the key phrase is highlighted). `calm` is chosen only when the user asks for it, or as a preset-allowed variety fallback.

`tally`, `read-along` and `arrive` are not in this order: the motion designer chooses them by meaning (see its role), and the creator can pick any recipe the cover allows in the gallery. The script-to-spec picker uses the same order. In a `post-*` folder it reads the newest earlier sibling's `spec.json`; if that post used the same recipe, it takes the next matching allowed rule, else the first different allowed recipe. It prints `motion: <new> (the last post used <old>)`. Missing/unreadable siblings are ignored. Preset defaults stay unchanged.

The user can switch recipe, feel (`calm` or `story`) and external plate in the Motion tab. In the spec: `cover.motion = { "recipe": "counter", "feel": "calm", "seconds": 6, "fps": 30, "source": "internal" }`. Engine-loop seconds are 5–6; a local clip cover is 6–15 seconds (section 5a). Fps is 30. The preset lists the recipes it allows (`motion.allowed`).

## 3b. The motion designer's checks (from the encoded frames)
The storyboard written before the encode is a plan from the recipe's code. After the first encode, pull the six frames from the MP4 itself (use `render.mjs --contact-sheet` for posters; inspect saved encoded frames at the six storyboard times if available, else mark that check unverified and use kit metrics) and check, with measured numbers:
- **Clearance:** an annotation keeps at least 12 px from other words and from the header and footer rules.
- **Motion share:** the loop moves for at least 40% of its length. Target `stillShare` ≤60%; `V1.still-hold` notes >60%. Keep the final hold near two seconds and give the rebuild a closing beat.
- **No empty stretch:** gate `V1.thin-frames` (NOTE) flags a run over 0.6 s in which only the header and footer are on screen; start the rebuild earlier or keep one element of the story visible while the cover is apart.
- **The bold move in frame 0:** what the story stamps, counts or underlines is already in the poster, which is also the grid thumbnail.
- **The cue:** with an arrow cue the swipe word nudges toward the next slide twice and settles. With the neutral cue there is nothing to nudge: the counter carries the pull.

## 4. Arabic motion rules
- Animate by **word** (`.w`) or **line** (`.cs-ln`) only; never by letter (it breaks joins).
- Opacity only on a wrapper around whole words, lines, slots or decoration; never on a text node.
- Animatable properties: opacity, 2D transform, `clip-path: inset()`, SVG stroke offset. No filter, blur, blend mode, mask, letter-spacing or font-size animation, and never a change of `direction`.
- Transforms are logical: "from the start" means from the right in Arabic and from the left in English.
- `prefers-reduced-motion` affects only the live preview (opacity-only); exports are always full motion.

## 5. External motion (optional, Q19)
With a video tool connected and the user's agreement, AI animates **only a text-free background plate**: first frame equals last frame (or ping-pong), subtle motion, locked camera. The type layer builds on top with `calm`; the loop gate still applies. In Claude Code the plate is a `<video>` layer inside the HyperFrames composition; in the Studio it is decoded frame by frame under the page. If the Studio path is not ready, say «الحركة الخارجية متاحة في Claude Code» and offer the internal motion instead. Prompts and checks: the `visual-prompts` skill (`visual-prompts/references/motion-plates.md`).

## 5a. A real clip inside the cover
Offer a clip cover when the topic has useful real footage and the creator has a clip. Ask for the local file, the in/out points, a total length of 6–15 seconds, fit (`cover` or `contain`) and focus, and the source to credit in the caption. Use only the creator's own or licensed footage. The plugin never finds or downloads a clip. Output is silent.

Keep the clip in the post folder and reference it by its relative path; never embed its bytes in the spec. Example:

```json
"cover": {
  "motion": {
    "recipe": "calm", "source": "internal", "seconds": 12, "fps": 30,
    "clip": {
      "file": "assets/product-demo.mp4", "in": 1, "out": 9,
      "fit": "cover", "focus": { "x": 0.5, "y": 0.5 }, "ending": "auto"
    }
  }
}
```

`in` and `out` are source seconds (`out > in`, inside the clip). The selected segment plays once, retimed to fill the cover between its 0.4-second poster holds. The last 0.6 seconds of playback return to the poster. `auto` uses a dissolve only when endpoint SSIM is at least 0.985; otherwise it wipes from the reading start, avoiding doubled objects in one-way footage. `wipe` always wipes; a requested `dissolve` also falls back to a wipe when the endpoints differ.

With `cover.motion.clip`, every style automatically uses a footage-led cover: a 16:9 window at the content width (about 852 x 479 px), followed by a fitted headline and optional sub-line. Keep the hook short, usually two lines, and review both crops. Change the style and re-export: the window is measured again and both ratios are recomposed. Every frame must preserve the calm-zone text contrast; a failure names the frame, time and text slot. Move the media away from text or use an opaque text panel when it fails. There is no automatic text fade. The kit still comes from the decoded MP4 first frame; the standalone checker matches the browser's chroma reconstruction without changing the loop or poster thresholds. `V1.still-hold` is engine-loop advice and does not run on clip footage, where a dark but playing window can disappear in a whole-frame average.

The CLI prints composing progress at each 10% step, including the completed and total frame counts, on stderr; JSON results remain on stdout. Both crops share one composition pass when exported together. A 12-second clip cover with its nine stills exports in about 35 seconds on a recent laptop.

The browser decodes with its own codecs and the existing pinned MP4 library, and encodes with the usual H.264 path. No ffmpeg or Python imaging is needed for clip composition. An unsupported codec error names the codec and asks for an H.264 MP4, 8-bit SDR. Reattach the local file when reopening a standalone Studio; it is not stored in the HTML or JSON. The Design screen says a video is attached and shows its decoded poster.

## 6. How it is rendered
The cover is generated as one HTML file in HyperFrames composition format (`cover.hf.html`) from slide 1's own DOM and CSS plus the timeline. Studio: the page seeks it frame by frame at 30 fps, paints each frame, converts it to BT.709 limited-range I420 itself, encodes H.264 (level 4.0) in the browser and writes the MP4 with `faststart` and BT.709 limited range stated in the SPS and the container, the same facts the HyperFrames lane writes. `cover.hf.html` is only built on request (the source files). The first frame is the poster the feed shows, so the Studio paints frame 0 like the kit's poster PNG (2x, reduced once) and, before the real encode, measures how each encoder available writes it (software, software after a repeated opening, a hardware encoder in quantizer mode with a low QP on frame 0): the first that reaches the target is used, else the best measured. After the export the Studio decodes the file's own first and last frames and compares them as `check_video.mjs` does (same formula; a guard for the difference in ffmpeg's colour conversion), so the loop verdict on the Motion and Export screens is about the file, never about the canvas it was drawn from. Claude Code defaults to the internal encoder. HyperFrames runs only with `--video hyperframes`; no download prompt. `check_video.mjs` verifies it (`lanes.md`). If a browser has no H.264 encoder the kit keeps the static cover and says «صدّر الفيديو من الكمبيوتر». A device whose only encoder is a hardware one (a phone) draws its first keyframe coarsely whatever the bitrate says (frame 0 against the poster SSIM 0.987 to 0.989, bar 0.99); the exporter measures the first frame on the poster alone and takes the fewest steps that reach the target: a quantizer-mode encoder with a low QP on frame 0 (18, 14, 12, then 10, the floor of the hardware encoders measured: a lower request is written at QP 10), else an opening of 0, 12, 20, 30 or 45 repeated poster frames, cut from the file again (`openingFrames: "auto"`). A software encoder needs none for a plain cover. A photographic Presence cover cannot go below QP 10, so its first frame sits at SSIM 0.991 against the poster, about 0.001 above the bar.

## 7. When the user asks for something else
| Request | Answer |
|---|---|
| «من غير حركة» | `recipe: "none"` or `calm`; a NOTE (V1 static) appears, not an error |
| «أبطأ / أسرع» | engine loops 5–6 s (clip covers 6–15 s); stagger and easing belong to the recipe |
| «حرّك كل كلمة حرف حرف» | no: letter animation breaks Arabic joins; offer word-by-word |
| «حركة تانية للموضوع ده» | show the three nearest recipes by the order above and let the Motion tab preview them |
| a longer cover with real footage | offer a local clip cover, 6–15 seconds, silent (section 5a) |
| audio on the cover | covers are silent; put the spoken explanation in the caption |
