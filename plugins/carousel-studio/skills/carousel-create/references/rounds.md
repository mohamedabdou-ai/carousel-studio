# The director's run sheet

The router in `SKILL.md` selects the lane. For a new topic, goal, picture, link or brief go straight to `one-message.md` unless guided or ready won. The steps here apply only to other lanes. Formats: `team/<agent>.md`; guided board and loops: `team/charter.md` sections 5–6. A team-written carousel (guided or fast) has 4 to 10 slides including the cover; 4 to 6 is complete. Ready scripts from the creator may have 2 to 10 slides, the QA hard minimum; never pad or exceed 10.

## 0. Before work starts
1. Find the brand, run `brand_io.py questions --slug S` (what the brand has not answered; the creator is asked only that, at the point the post needs it, never twice: look at the style sheet, cover kind and logo with the covers, call to action and first comment with the script, the publishing route after approval in Claude Code only (skip the host-marked entry elsewhere); a standing answer fills its field silently and the answers are copied into `spec.ext.standing` for every role: a standing `coverKind` of `still` sets a calm cover, `logoChoice` says whether the art director places the brand's mark (`hide` means none), `firstComment` `skip` leaves the handoff's first comment empty, and a CTA of the brand's `ext.ctaKind` is the creator's choice, which `spec_edit.py cta` records itself; his own words for a closing go in with `cta --creator-words`), read `creativeMemory` (`brand_io.py memory --slug S`), recent families/moves/recipes/covers/CTA kinds and loved/rejected choices. Read `brand.ext.styleChoice` and `brand.ext.publish` (`brand-lookup.md`).
2. With `Agent` and the listed `carousel-studio:cs-*` agents, dispatch specialists. Everything judging work gets a fresh context. Without agents, separate role passes see only their permitted inputs; disclose unavailable checks, never claim independent agent review. Without disk, keep notes and name the scripts that could not run.
3. Guided: keep `board.md` beside `spec.json`, charter anchors and counters intact. Run `python <create>/scripts/board_check.py board.md --stage brief|pitch|room|huddle|final --spec spec.json` after each completed round (omit `--spec` before it exists). Compact lanes use the spec-only stages below. Fix errors; never change a gate or counter to pass.

## 0a. What a post may cost: the ceilings
The numbers live in `data/lane-budget.json` and `scripts/team_budget.py` enforces them. Without a ceiling the team keeps adding agents and rounds, and the conversation's own context fills before the post is done. A dispatch is one Agent call, a resume included; a role you play yourself is not one. A round is one pass of the lane's steps; a fix loop is a round.

| Lane | Dispatches | Rounds | Why this many |
|---|---|---|---|
| One message | 3 | 2 | editor, optional fact reader and optional art. Director handles the fix loop. No reserve. |
| Ready script | 5 | 2 | art, QA and reviewer (3), then one fix loop of art and QA (2). No motion agent and no visual artist unless the creator asked for a moving cover or generated pictures; the creator's words need no writers' room |
| Team fast | 8 | 3 | strategist (only when claims need checking) and editor (2), art, QA and reviewer (3), then one fix loop of art, QA and reviewer (3) |
| Guided | 16 | 5 | pitch with the hook duel in one round: strategist, copywriter, panel, reviewer (4); room: copywriter, editor, panel, reviewer (4); design: art, motion (2); review: QA, reviewer (2); one fix loop of art, QA, reviewer (3); one resume for the hybrid vote |
| Redesign only | 5 | 2 | art, QA and reviewer (3), then one fix loop of art and QA (2) |

Where a lane's longest path did not fit, the path was shortened, not the number raised: one panel pass per round, the pitch and the hook duel in one round, one reviewer pass per checkpoint, the editor and QA once each. A fix loop that cannot afford the reviewer's re-check ends at QA: the post ships with the reviewer's open note named to the creator (`board_check.py` accepts a REVISE at the ceiling, never a BLOCK).

- Before every Agent call run `python <create>/scripts/team_budget.py --post <post> --lane <lane> dispatch <role>`; before every pass `... round <name>`. Except in `one`, the last two dispatches are kept for QA and the reviewer, so a lane never spends everything before the delivery checks can run.
- When the creator changes lanes, run `python <create>/scripts/team_budget.py --post <post> --lane <new-lane> change-lane --creator-words "<their exact words>"`. Earlier dispatches and rounds still count, and the work already recorded must fit both lanes’ ceilings.
- Exit 3 is a decision, not an error: stop adding rounds, ship what passes, and tell the creator in one line what was left out and why (`... report --left "…" --why "…"` prints it in their dialect). Open FIX and BLOCK still follow the rules of the veto: a BLOCK is never shipped.
- The audience panel runs once per round and the Creative Director reviews once per checkpoint (one re-check after REVISE, `dispatch cs-creative-director --resume`). The hybrid cover's one vote and the swipe test's one re-read are resumes of that same panel call (`dispatch cs-audience-panel --resume`, once per round, counted as a dispatch). Do not re-read personas who already passed.
- The report to the creator ends with `... report`: dispatches and rounds used against the ceilings. `board_check.py` refuses delivery over a ceiling.

## 0b. The creator's words while the team works
Anything the creator says while agents run (a correction, «كفاية أسئلة», a new constraint) is saved the moment it arrives: `python <create>/scripts/spec_edit.py --spec <post>/spec.json note "<their words>"`. Every dispatch is recorded by `team_budget.py ... dispatch <role>`, which prints the block to paste at the top of the brief: the creator's words so far, newest first and word for word, and the budget line (`... brief` prints it without recording). The record stores how many notes each dispatch carried, and `board_check.py` flags a dispatch recorded after a note it did not carry (T12). Agents cannot hear the conversation, so a correction that is not in the brief is lost.

## 1. Dispatch contract
Resolve every placeholder to an absolute path; a fresh agent starts with nothing:
```text
Agent type: carousel-studio:cs-<name>. Fresh context.
Post: <id>; lane: guided|fast|ready; dialect: <code>; digits: <system>.
Creator's words so far (the block `team_budget.py dispatch` prints, pasted as it is): <block>.
Post folder: <absolute post folder>.
Brand file: <absolute brand.json, passed as --brand>.
Scripts: create=<absolute carousel-create/scripts>;
  proofread=<absolute arabic-proofread/scripts>;
  ortho rules=<absolute arabic-proofread/data/rules/ortho.json>;
  copy rules=<absolute arabic-proofread/data/rules/copy.json>;
  design=<absolute carousel-design/scripts> (render.mjs, review_sheet.mjs, plates.mjs, check_video.mjs).
Read: <absolute brief path>; <allowed board sections or copy alone>; <rule/dialect paths>.
Material: <absolute input paths>.
Pass: design|review|fix.
Pen holder: <one role, or director; exactly one spec.json writer>.
May write: <exact files, including report/card paths>.
Must not: <all other files; words for designers; spec.json for reviewers>.
Task: <one bounded task>.
Return: output, changed files, verdict and handoff card. Never edit board.md.
```

| Role | Input and scripts needed | Output / permission |
|---|---|---|
| strategist | brief, memory summary, sources; source tools if needed | ready source entries/caveats or scored angles; report only |
| copywriter | brief, hook library, memory, approved hook; create scripts | `hooks.json`, `script.md`, `fill.json` (caption fields inside); spec only with explicit pen |
| Arabic editor | copy alone, dialect, `voice.allow`, proofread scripts and both rule files | PASS/VETO and diff; no spec writes |
| audience panel | three persona cards and this call's material only | reactions; no brief, scores, rationale or writes |
| art director | locked hook/style, brand, spec, visual direction; design scripts; the slides split into batches of at most three, named in the brief | `visual-plan.md`, named `free/*.html`/`.css`, review render/sheet/card, and `art-handin.md` appended after each batch; spec pen in design/fix only |
| motion designer | locked cover, huddle, proposed moves, memory; design/check_video.mjs | recipe/storyboard/encoded-frame report; no spec writes |
| visual artist | art's slide types/image needs, brand; design/plates.mjs | prompt cards, `plates/plates.json`, inspected results/card; no spec writes |
| QA producer | stable spec, brand, renders, asset-check manifest; create, proofread, design scripts | final `kit/`, QA report/card; no spec writes |
| Creative Director reviewer | board/work, QA/art verdicts, promise ledger, final images | phase-keyed review/named notes; no spec writes |

**One pen.** Design/fix passes write; review passes only report. No slide is off limits to the art director, including the cover: never dispatch “leave slide N alone”. While a specialist holds the pen the director queues changes, then applies them with `spec_edit.py` after the handoff card returns. Never replay an old whole-spec or cover snapshot. Free blocks use `node <design>/scripts/merge-free.mjs --spec <post>/spec.json --free-dir <post>/free --slides s02 s03`: shared `spec.json.lock`, a fresh read at write time, named `free` blocks only, atomic replacement. After handoff record only approved changed fields through `spec_edit.py apply --file approved-design.json` for rebuild replay; never capture an older cover in that file.

**After any creator checkpoint**, before writing, pull Studio edits first: read the saved page, `python <design>/scripts/extract_spec.py page.html -o spec.json --expect-rev N` (`handoff.md`); preserve overrides. Exit 75 means re-read and merge. Then assign the pen. A review finding goes to a fix pass of the same specialist and back to QA/reviewer on the new stable artifact.

A copy, source or readback BLOCK goes to the copywriter fix pass (then editor re-check for Arabic) and the director applies it with `spec_edit.py`; a layout BLOCK goes to art. Then QA re-exports.

**Order and waiting.** No art-director or visual-artist dispatch before hook/style lock. Before locking, the director may use the art brief for a read-only shortlist role pass: rank the core looks (`creator`, `notebook`, `poster`) by fit/pre-flight; the style sheet also offers the other four; brand default breaks a tie. This is a recommendation, no design. Pictures wait for art's slide types. Background a call only when independent work exists, do that work, resume on its result; never poll with a sleep loop. Never parallelise spec writers.

**The art pass in batches.** The brief splits the slides into batches of at most three, cover first, and art appends a block to `<post>/art-handin.md` after each: `دفعة N — تمّ: s01 s02 s03 — لسه: s04 …`. A dispatch has a turn cap, so a pass that stops at it without a card still leaves its hand-in: read `art-handin.md` first, then dispatch art once more for the batches not done (that dispatch counts). `board_check.py` refuses an art pass whose hand-in does not cover every slide.

**Who renders.** Art runs its review render/sheet in the design pass. QA runs the final export itself with `--brand`, every scope and `--contact-sheet`; the director's own render/report reading never replaces that call. Art owns design judgement; QA objective checks and veto; Creative Director idea/promise judgement; panel stop/scroll reactions.

## 2. Role passes
Read each brief once and only its permitted inputs; produce its named output/card, then move on. The main conversation is the director and, in fast, the copywriter role pass. A dispatched reviewer always gets a fresh context. Keep switches/cards out of chat.

## 3. Guided team lane: five rounds
Only when the creator requests options, pitch directions or the full team.

### Round 1: Brief — director
Twelve-line brief plus `حقائق المنصة:`: idea, enemy, intent/awareness, two directions from different families/moves, bold risk, constraints/facts. `الاتجاه البصري` is a direction, never a chosen preset. Strategist verifies open load-bearing facts when search exists; otherwise disclose and cap Proof at 3. Read memory; `--stage brief`.
Guided also accepts supplied material when the creator requests options or the full team: build the source pack with content-angles `source_pack.py` first, then use it as data for the brief and pitch.

### Round 2: Pitch — strategist → copywriter → panel → Creative Director
1. Strategist reuses content-angles scores. Copywriter opens the brand packs first, drafts the guided batch and builds a provisional two-slide `--team-mode guided` spec. At the pitch run the cover lab with scored IDs, read the three fitting families at 130 px, and show their images with the safe/bold angle directions before design. Keep the lab JSON and choices with the post; one panel call builds three persona cards and reacts without rationale/scores. The hook duel is part of this round: the same panel call gives the stop vote and cold read of the pitch covers and of the family champions, and round 3 does not ask again. The panel never runs twice in one round, and a persona who already passed is not re-read.
2. Fresh Creative Director recommends, including the rejected option. One send-back (`pitch 1/1`), then director rules. Record decisions/mitigations as `- وعد: … — يتأكد على …`.
3. `--stage pitch`. **Checkpoint 1:** two numbered directions, recommendation, open facts first. Wait for the creator; validate the chosen angle stub.

### Round 3: Writers' room — copywriter → editor → panel → Creative Director
1. Copywriter: carry forward the fitted pitch batch. For a new cover repeat the pitch-size read before offering it. Use 12+ hooks, 4 to 6 families, at most 3 per family; `hook_features.py --batch hooks.json --lane guided --brand brand.json --dialect D`. Failed gates stay `fail`. Heats, the panel's cold reads/votes (taken in round 2's one panel call), knockout: clarity → family evidence → stops → gap → fit → freshness → score. Record champions/podium; leader differs from panel favourite: one hybrid, voted once as a resume of the duel's panel call. One re-draft (`duel 1/1`).
2. Write `script.md` and `fill.json` (caption fields inside), 4 to 10 slides including cover. Director builds with `python <create>/scripts/script_to_spec.py --script <post>/script.md --brand brand.json --out <post> --team-mode guided`, then merges with `python <create>/scripts/script_to_spec.py --spec <post>/spec.json --fill <post>/fill.json --brand brand.json`. This preserves the approved angle/hook and keeps guided at checkpoint script without inventing script approval; only the creator at checkpoint 2 approves it. Clean `lint_copy.py --spec … --brand …`, `validate.py spec … --lint --brand …`, `voice_check.py --spec … --brand …`.
3. Arabic editor runs both `ortho_lint.py` and `bidi_lint.py` itself on copy alone with real script/rule paths. VETO returns listed fixes to copywriter, at most two rounds; unresolved VETO stops the post.
4. Panel swipe test: pulls, readers per slide, weakest transition; copywriter fixes its two sides, and the persona who stopped re-reads as a resume of that panel call (`swipe 1/1`). Fresh Creative Director's eight-lens `المرحلة: script` review: at most three named notes/two script loops. Preserve it when adding the final review.
5. `render.mjs --covers covers.json --spec spec.json --brand brand.json --out cover-lab --presets all` on gated hooks; director's art-shortlist role pass ranks styles with `render.mjs --preflight`; `render.mjs --style-sheet --spec spec.json --brand brand.json --out style-lab`. **Checkpoint 2:** Studio Script link, three fitted covers including a shock cover (loss/contradiction/hard number), style sheet and script. Creator locks hook/style, or «زي ما تشوف» delegates and director states the choice. A standing `brand.ext.styleChoice` skips only the style half. Record the picked fitted ID and the other two families with `spec_edit.py choose-hook` as in `hook-engine.md`. Nothing in round 4 starts before locking. `--stage room --spec spec.json`.

### Round 4: Design huddle — art + motion → art → visual artist
0. **The sketch (guided only; ready and fast skip it unless the creator asks).** Right after the creator's script approval, before any dispatch: `node <design>/scripts/render_contact.mjs --sketch --spec spec.json --out sketch.png`. The art director sends that one image with one question in the creator's dialect: go on, or change something. «كمّل» in chat is enough: no approval stamp, no file. A change request goes through the director's pen and the sketch is drawn again. Nothing else in this round starts before the answer.
1. Pull Studio edits. Dispatch art/motion after locking; separate first lines name the same focal element/metaphor. Art records ranked shortlist and creator choice. One convergence, then ruling (`huddle 1/1`). Motion designer decides the recipe; move tables/Studio recommendation only propose. Director writes the decision: `spec_edit.py --spec spec.json --brand brand.json apply --file approved-motion.json`, file shape `{"post":{"cover":{"motion":{"recipe":"stamp","feel":"story","seconds":6,"fps":30,"source":"internal"}}}}`.
2. Motion writes six planned lines at 0.0, 0.4, 1.5, 3.0, 4.5, 5.9 seconds; frame 0 carries the focal element. Director approves before encoding; no encoded-frame check yet.
3. Art writes `visual-plan.md`, sets picture-slide types, designs every slide including engine cover, merges named free blocks under the pen. Review render `out-design/`, `sheet.png`; judge/fix hierarchy, anchor, empty band, crowding, rhythm. Board: `الخطة البصرية` → `التصميم الحر` → `ورقة المراجعة`; `--stage huddle`.
4. Pictures only with agreement and connected image tool: artist runs `plates.mjs slots --dir <post> --brand brand.json --format json`, writes prompts/manifest; director approves/calls tool; artist opens every original, checks no letters/digits/logos/watermarks, records dated `textCheck`, runs `plates.mjs check --dir <post>`. Director runs `plates.mjs apply --dir <post> --brand brand.json`, then check again. No ad-hoc fitting.

### Round 5: Review — QA → motion/art review + panel → Creative Director
1. QA exports with brand, every gate, `--contact-sheet`; opens every full-size slide and 130 px sheet and lists every file it opened on a `فتحت:` line of its card `<post>/qa-card.md`, reads text against spec/brand strings, checks 4:5 crop, AI checks, kit. BLOCK veto stops delivery.
2. Now the MP4 exists: motion checks encoded frames/V1; actual times go under `اللقطات المقاسة من MP4:` after the six planned lines. Art's review pass reports without writing. Panel reacts to the cover tile of `contact-sheet.png` and feed-size cover. Stable artifact for all judges.
3. Fresh Creative Director adds a second `{#review}` keyed `المرحلة: final`, re-checks promises, and lists every slide file it opened on a `فتحت:` line (a SHIP whose list misses a slide is refused). In the compact lanes the verdict files are `qa-card.md` and `review-final.md` in the post folder, and `board_check.py` reads them itself. Open findings cap lenses. REVISE: ≤3 named notes, ≤2 review loops; fix → QA/review again. VETO/BLOCK never waived. `design` log names QA result/director verdict; `--stage final --spec spec.json`.
4. **Checkpoint 3:** reviewed Studio Design, what to inspect, log. After approval: memory → `hooks.history` → kit → in Claude Code, the publishing choice (section 5).

## 4. Team fast lane
Only resume a post already recorded as `fast`. Route new material and speed requests to `one`. Exactly one owner per step; no invented pitch/duel/panel.
1. **Director:** brand/memory; `<post>/brief.md`, five lines: idea, enemy, intent, constraints (4 to 10 including cover), facts the post rests on.
2. **Strategist, one call only if claims/numbers and search exists:** verify, return source entries (label, URL, figure supported) and caveats. Background while step 3 runs. Director registers verified sources after the complete script at step 5, once slide ids are final: `spec_edit.py --spec spec.json --brand brand.json source add --url <url> --label <label> --excerpt <figure> --verified --slide s02`. Without search, state uncertainty; never attest silently.
3. **Copywriter role pass:** draft a provisional two-slide `script.md` (cover candidate + slide 2) and build `spec.json` with `python <create>/scripts/script_to_spec.py --script <post>/script.md --brand brand.json --out <post> --team-mode fast`; the cover lab, style sheet and pre-flight read it. Then `hooks.json`, 8 to 12 hooks from ≥3 families; `hook_features.py --batch hooks.json --lane fast --brand brand.json --dialect D`; `render.mjs --covers covers.json --spec spec.json --brand brand.json --out cover-lab --presets all` on gate-passing hooks. Director's read-only art-shortlist role pass recommends by fit/pre-flight; `render.mjs --style-sheet --spec spec.json --brand brand.json --out style-lab`.
4. **Creator checkpoint A, one message:** three rendered covers that already fit, always one shock cover (loss/contradiction/hard number), and style sheet. Creator chooses or «زي ما تشوف» delegates and director states which. Standing style skips only style question. **Lock here** with `spec_edit.py choose-hook`, the measured rows and four reviewed checks per ID (`hook-engine.md`). Give the one-line hook check. Keep both alternates with the post.
5. **Copywriter role pass:** completes the same spec with `script.md` and `fill.json` (caption fields inside) under director's pen, 4 to 10 slides including cover. Rebuild with `python <create>/scripts/script_to_spec.py --script <post>/script.md --brand brand.json --out <post> --team-mode fast`, then `python <create>/scripts/script_to_spec.py --spec <post>/spec.json --fill <post>/fill.json --brand brand.json`; preserve the locked hook/style. The builder carries cover/style locks from the provisional two-slide draft; edits to its ending require reconciliation instead of being replayed onto the new inner slide 2. Clean `lint_copy.py`, `validate.py spec … --lint --brand …`, `voice_check.py` when fingerprint exists. Register verified sources with `source add`.
6. **Arabic editor, one fresh-context call:** copy alone; proofread folder, dialect and real `data/rules/ortho.json`/`copy.json`; runs both lints, PASS/VETO plus rows. Director applies listed corrections; unresolved VETO stops the post.
7. **Art director, one design pass marked «fast lane», in batches of at most three slides named in the brief (`art-handin.md` after each):** own visual plan, every slide including cover, named free merges, one render/review sheet. Holds spec pen; director queues changes until card returns.
8. **Visual artist, only agreed pictures/connected image tool:** slots/manifest → prompts → director's approved tool call → artist inspects every original (no letters/digits/logos/watermarks) → director's `plates.mjs apply` and `check`. Art has set slide types first.
9. **QA producer, one call:** full export itself with `--brand`, every gate, every full-size slide and 130 px sheet, the opened files on a `فتحت:` line; BLOCK/FIX with slide ids. BLOCK veto stops delivery.
10. **Creative Director, one fresh-context call (once per checkpoint; its re-check after REVISE is a resume):** compact final review from its brief, with a `فتحت:` line naming every slide file it opened; `اللجنة: لم تُشغَّل`. REVISE: ≤3 notes to named roles, one loop (fix → QA → review within the dispatch budget, §0a). An unresolved veto stops delivery. Director stores only `director`, `editor`, `design`; design names `QA: ok|PASS|FIX|BLOCK` and `المدير الإبداعي: SHIP|REVISE|KILL`. `python <create>/scripts/board_check.py --stage fast --spec spec.json` before handoff.
11. **Creator checkpoint B:** Studio Design link, what to inspect, log. After approval: memory (panel fields absent) → `hooks.history` → kit → in Claude Code, the publishing choice. No substitute audience test or guessed panel values.

## 5. What the creator sees and publishing
Decisions/reasons only. `spec.ext.teamLog`: ≤6 `{k,t}` lines, one per actual key, ≤160 characters each. Never show board/cards/raw reactions unless asked. Compact lanes have no `pitch`, `duel`, `swipe` keys. Ready has `director`, `design`, optional `editor` only if one ran; `board_check.py --stage ready --spec spec.json`.

In the post folder, start a line of `qa-card.md` with `QA: PASS` for a pass and a line of `review-final.md` with `الحكم: SHIP` for a ship verdict. In each file, list all the slide filenames the reviewer opened on a single `فتحت:` line, for example `فتحت: 01-cover.png، 02.png، 03.png` for a three-slide post. After inspection run `python <create>/scripts/board_check.py --seal <post>/qa-card.md` and repeat with `<post>/review-final.md` to bind each list to those renders. Reopen changed renders before sealing again.

The compact log’s `design` entry carries both results, for example `QA: PASS` and `director: SHIP`. Use natural Arabic for the visible design result, for example `الجودة: سليم؛ المدير الإبداعي: جاهز — اكتمل الوعد`. The checker also accepts the English labels above: `سليم/تعديل/موقوف` correspond to QA pass/FIX/BLOCK, and `جاهز/تعديل/مرفوض` to SHIP/REVISE/KILL. Fast and ready require both results. A QA BLOCK or a director’s KILL stops delivery. A REVISE needs a re-check while a dispatch remains. At the dispatch ceiling, if QA cleared the veto, deliver with the reviewer’s open note named to the creator (§0a).

In the Claude app and Cowork the creator exports from the Studio and posts by hand. In Claude Code, after design approval and the kit, ask once, in their dialect, how they publish (`publish_kit.py route-question`). A saved route (`brand.ext.publishRoute`, else `ext.publish`) skips only that question. Then follow `carousel-design/references/publish-flow.md`: the alt text from the exported slides, the `publish/` handoff, one card the creator answers «انشر», the route's recipe, the record after. Never infer a platform or treat a route as permission. The plugin's scripts publish nothing; recipes only tell you how to drive the tool the creator connected.

At final hook review, give the one line from `check-hook`; an unticked item returns to its owner. At every design approval, `brand_io.py remember --slug S --file memory.json --spec spec.json` records the approved hook and creative memory together. Add `--approved` when the creator approved the exact design in chat.

Memory: `move` = `big-number`, `enemy`, `reveal`, `mirror`, `before-after`, `cheat-sheet`, `insider-leak`, `confession`, `free-vs-paid`, `countdown`; `verdict` = `ship`, `revised`, `killed`. Write after approval; killed ideas record a reason, abandoned unfinished posts record nothing.

## 6. Wiring map (one page)
For `one`, use the separate one-message recipe. In ready with a saved identity, compile right after parsing and limit art to the signature and `left` slides.
| Lane | Ordered owner → files | QA veto and Creative Director |
|---|---|---|
| Ready script | director → verbatim `script.md`, parsed spec; copywriter role pass → missing `fill.json`; director → commands/`spec.edits.json`, hook/style lock; art → plan/free/review render; optional artist → prompts/manifest, director → plates; QA → kit/reports; reviewer → `review-final.md`; director → log/Studio | QA exports/vetoes before reviewer; reviewer scores team work only, never creator words; `--stage ready`; approval before memory → hooks.history → kit → in Claude Code, the publishing choice |
| Own Reel/post | director → owned material as `script.md`, ready lane from step 2 | Same ready QA veto/review |
| Team fast | director → brand/memory/brief; strategist → sources alongside copywriter role pass → hooks; checkpoint A locks hook/style; copywriter → script/caption/fill/spec; editor → PASS/VETO; art → plan/free/render; optional artist → prompts/manifest; director → plates; QA → kit/reports; reviewer → compact final; director → log/Studio | Editor veto before design; QA veto step 9; fresh Creative Director step 10, one revision loop; `--stage fast`; checkpoint B before memory → hooks.history → kit → in Claude Code, the publishing choice |
| Guided team | R1 director → brief/board; R2 strategist/copywriter/panel/reviewer → pitch/personas, checkpoint 1; R3 copywriter/editor/panel/reviewer → hooks/script/caption/script review, checkpoint 2 locks hook/style; R4 art/motion → plan/free/storyboard, optional artist → prompts/manifest; R5 QA/motion/art/panel/reviewer → kit/frames/final review; director → board/log/Studio | Editor veto R3; QA veto R5; fresh Creative Director at script and final, phase-keyed blocks; `--stage final`; checkpoint 3 before memory → hooks.history → kit → in Claude Code, the publishing choice |
