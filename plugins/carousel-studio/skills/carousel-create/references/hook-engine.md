# Hook engine: from an angle to three covers

A hook is the line that decides whether a stranger swipes. In guided, write at least 12 covers from 4–6 families, at most three per family. In team fast write 8–12 from at least three families. Ready keeps the opening supplied by the creator. For team drafts run the hook gates, score the survivors, then run the cover lab before asking the creator to choose. The creator sees three covers that already fit, as rendered images at feed size and 130 px, never as bare text.

Everything below uses files that ship with this skill: `data/hooks/families.json` (26 families), `library.ar.json` and `library.en.json` (slot skeletons with synthetic examples), `triggers.json`, `lexicon.json`, `scoring.json`, and the two scripts `hook_features.py` and `compress.py`. Nothing here needs the network.

## 1. What goes in
The picked angle, the post's `intent` (save, send, reach, sell), its `awareness` (unaware, problem, solution, product), its dialect, the brand's voice (`use`, `avoid`, `allow`), the brand's `hooks.history` (the last 30 posts, newest last), and the source pack's figures. For a spoken opener the creator wants adapted, use `compression.md`. A ready script keeps its supplied opening.

## 2. Pick the families
1. Read `families.json`. Keep the families whose `intent.primary` or `intent.also` contains the post's intent and whose `awareness` contains the post's stage. Intent leans the list: saves come from lists, comparisons, checklists and re-framings (P1, P2, P11, F17); reach and sends come from flips, scenes, dilemmas and news (P4, P13, F20, P12).
2. Drop any family used in either of the brand's last two posts (the score takes 10 points off a repeat, so it rarely wins anyway) and any family whose `maxUsePer` is already used up.
3. Keep at least 4 families. Three drafts from one family is the most that is useful; the point is range.

## 3. Draft
Start with `python scripts/hook_features.py --catalog --brand brand.json --dialect eg` (use the post’s dialect). Open the linked `hooks/<pack>.json` beside the brand in link order. Read the actual skeleton and its slots. Try the creator’s suitable cover patterns first, then look up additional families in `library.<lang>.json` (Arabic dialects use `library.ar.json`, English uses `library.en.json`). An entry gives a `skeleton` per dialect, typed `slots` with word caps, the `trigger` it works through, a `slide2` payoff and its `lints`.

Give every draft a unique `id`, `family`, `text`, `cover`, `slide2` and the actual `templateId`. For an original opening supply a one-line `freeReason`. When two packs share an ID, include its `pack` slug from the catalog. Write the filled structure into the visible cover. A template for slide 2 or speech cannot qualify a cover.
- `cover` is what goes on slide 1: the first beat (the hero, at most 6 words), a «…» break, and an optional second beat; at most 12 words in all, at most 3 lines.
- `text` is the long version (the caption's first line, or the spoken form). If the cover is the whole idea, `text` equals `cover`.
- `slide2` is one line saying what slide 2 pays off at once.
- Fill slots from the topic, in the post's dialect; write the cover directly in that dialect instead of translating a skeleton.

Craft rules (each one maps to a gate or a score):
- **Meaning word first.** A noun, a numeral or a name in the first two words; no «هل» or «ليه» opener unless the question is the gap.
- **Digits, not words.** «3 أدوات», never «ثلاثة أدوات». One digit system.
- **Outcome, not a teaching promise.** «بتخلي بوستك يتحفظ» beats «هتتعلم إزاي تكتب».
- **One specific gap, never answered on the cover.** The slides close it. If the cover contains its own answer, it fails HG3.
- **Concrete over abstract.** A tool, a place, a time frame or a figure. Words like نجاح، حياتك، سر cost 5 points each.
- **A count equals its payoff slides.** «5 أخطاء» means five mistake slides (gate C6 checks it on the spec).
- **No invented numbers.** A result figure (a percent, money, a multiplier, a count of views) needs a source; a count of your own items and a time frame do not.
- **Latin names stay Latin and stay attached** («بـClaude» only in the one connector form the SKILL.md allows); no emoji on a cover; Arabic punctuation (، ؟ «…»).
- **No bait, no conspiracy, no stacked fear, no promises of results.** Single dramatic adjectives are a NOTE, empty-slot phrases («الحقيقة الصادمة»، «سر خطير») are a fail.
- **Never paste a library example.** Examples are synthetic and flagged `nativeReviewed: false` for Gulf and Levantine; use them to hear the rhythm, then write your own. A draft that is almost an example scores a similarity note.

## 4. Gate and score
Write the drafts to a JSON file and run, from this skill's folder:

```
python scripts/hook_features.py --batch hooks.json --lane guided --dialect eg --brand brand.json --intent save --awareness problem --sourced 90 --format json
```

Use a JSON array or an object with a `candidates` array. Set `--lane fast` at checkpoint A. Read `summary.problems` and missing-pack notes. Fix a short or narrow batch before offering a choice. Read `hook-scoring.md` for what comes back. Discard every hook with a failed gate; for a failure you can fix (an over-long cover, a stray Gulf word) fix it and run once more; after two rounds drop the draft. Then score the survivors as the judge (J, 0 to 40, anchors in `hook-scoring.md`) and run again with `--judge judge.json` to get the final order and `top3`.

## 5. Render, choose and hand over
Make a separate lab JSON array from the survivors: each entry has the scored candidate `id`, `headline` and optional `sub` and `kicker`. These are cover fields, not the hook-scoring batch format. Use literal `\n` in a JSON string for a forced break. From the carousel-design skill's folder run:

```
node scripts/render.mjs --covers covers.json --spec spec.json --brand brand.json --out cover-lab --presets all --format json > lab.json
```

The default tries the post's style; `--presets all` tries every shipped style in one browser launch. Read the physical lines, hero size at 130 px, headline width, empty band and every rendered finding. The lab's ranking measures fit, not the hook's tension or truth. Keep only covers with a hero at least 14 px and no unresolved cover FIX or BLOCK; read the prospective empty-band advice too. If fewer than three fit, rewrite or change the arrangement, gate again and rerun the lab. Never relax a gate or make scratch spec copies.

Show the top three fitting covers as images from `covers.png`, with three different families and different tension. A stronger-hook request always gets one shock cover built on a sourced loss, a contradiction or a hard number; write fresh survivors if needed. Shock still passes truth, register and policy gates. Add a short score/reason and slide-2 payoff beside each image; a line of text cannot replace the image.

Tie-breaks: a family with the brand's own evidence, then the shorter cover, then the id. In the team's duel (`rounds.md` round 3) the knockout is judged clarity first, then **evidence** (the family's tier for the post's intent, the brand's own `hooks.familyPriors` first, else the seed tier in `content-angles/data/priors.json`), then the panel's stop votes. A hybrid is a new draft: gate it and render it before showing it. At the guided pitch, read the three images at 130 px and feed size before design. Use a provisional two-slide team spec in the post folder. If the duel brings a new candidate, repeat that read before offering it. Select a preset from the style sheet and score the actual lab rows with `--lab lab.json --preset PRESET`. Its `top3` is the offer; a changed style or cover needs a new fit. The family failure sentence is in `families.json` under `fails`.

Review each offered ID against the actual copy, the reader and slide 2. Save the four human judgments in `checks.json`, e.g. `{"draft-1":{"concrete":true,"reader":true,"payoff":true,"open":true}}`. The fifth check comes from the measured 14 px floor. Show the check on one line, including in fast lanes. An empty box goes back for a fix.

After the creator chooses, set the chosen style with `spec_edit.py style`, then record the choice:

```
python scripts/spec_edit.py --spec spec.json --brand brand.json choose-hook --batch hooks.json --judge judge.json --lab lab.json --pick draft-1 --checks checks.json
```

Pass the same verified figures with `--sourced`. The editor re-scores in the spec’s lane and dialect. It applies the measured arrangement, writes the exact draft `candidateId`, template ID, pack or library source and both alternates, and emits the hook check. It considers free-written winners only if every templated cover failed its gates. Their `freeReason` travels with the selection.

At final review run `spec_edit.py --spec spec.json --brand brand.json check-hook --lab lab.json --checks final-checks.json` with the final review keyed by the selected `candidateId` or `spec.hook.id`. Check the actual final slide 2 and refresh the lab for the final style/cover. After design approval use `brand_io.py remember --slug S --file memory.json --spec spec.json`. For approval given in chat add `--approved` for that exact design. The export puts both other covers under «أغلفة بديلة» in `slide-captions.txt`.

## 6. When the engine is stuck
- **Fewer than 3 survivors or fewer than 3 families:** replace weak drafts in underrepresented families and run the lane again, keeping fast within 8–12.
- **Every cover is over the limit:** the angle is too wide; ask the content-angles skill for a narrower one rather than cutting words until the meaning goes.
- **A number the user gave without a source:** ask for the source or write the hook without the figure; never promote it to a claim.
- **The user wrote their own hook:** run it through `hook_features.py` like any draft and tell them which gate it fails and the smallest edit that fixes it.
