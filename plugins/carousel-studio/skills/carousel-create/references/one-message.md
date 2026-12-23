# One message

Work silently. Aim for ≤15 working minutes. Create W.

## 1 Load
Run `python C/team_budget.py --post W --lane one clock start`. Repeat with `clock wait` before a question, `clock resume` on reply. Run `python C/team_budget.py --post W --lane one round post`.
Use attached brand or `python B/brand_io.py list --format json` and the named or default brand. No brand? Ask for missing dialect and handle together. Derive name and slug from handle. Run `python B/brand_io.py new --slug S --name N --dialect L --handle H` with defaults. Load brands/S/brand.json, ext.identity (identity/identity.json) and `python B/brand_io.py memory --slug S`. Avoid repeated hooks, moves and CTA.

## 2 Source
Open only supplied links. Unreadable? Ask for a usable copy. Write W/brief.md in five lines — audience and moment, goal, tension, payoff, evidence and limits. Use relevant product/person photos and screenshots.

## 3 Write once
Write 5–9 slides including cover. Get IDs via `python C/hook_features.py --catalog --brand BFILE --dialect L`. W/hooks.json lists ≥8 distinct {id,family,templateId,cover,slide2} rows from ≥3 families. Prefer linked packs. If none fit use freeReason instead of templateId. Score `python C/hook_features.py --batch W/hooks.json --lane one --brand BFILE --dialect L`. Repair until summary.ok. Pick from top3. Keep the other two.
Start W/script.md with “Slide 1 — الغلاف” on its own line, then headline. Continue “Slide 2 — Title” then body on next line (≤12 words combined for slide 2). W/fill.json = {bridges:[one per inner],caption:{firstLine,keywordLine,body,cta,hashtags:[]},perSlide:[],alt:[],edits:{s03:{...}}}. Mirror the action. One caption ≤100 chars and alt per slide. Use edits. For a title alone set type rehook and headline, then clear title/body with apply (null). Name each drawing via `python C/icon_search.py --query TITLE --body BODY`. Set visual.anchor={kind:"icon",icon:NAME}. Titles 2–6 words, bridges 2–8.

| Page | type and fields | Words |
|---|---|---|
| Steps | step title, body, ord | 5–18 body |
| Number | stat title, number:{value,unit}, body | 3–16 body |
| List | step title, 2–5 items:{title,text} | 2–8 each |
| Versus | compare sides:[{label,text} ×2] | 3–9 each |
| Quote | quote body, attribution | 6–18 |
| Bars | step title, 2–4 items:{title,value} numeric | 1–3 each |
| Price cards | offer title, items:{title,value}, cta | 2–7 each |
| Screenshot | proof title, media:{slot:"screenshot",assetId} | 4–16 body |
| Timeline | timeline title, 3–4 items:{title,text} | 2–6 each |
| Menu | step title, items:{title,value} with units | 2–8 each |
| Statement | rehook headline | 4–12 |
| Closing | cta title, cta:{kind,text} | 3–8 action |

## 4 Build
Break the headline once at a phrase boundary (real newline in script, `\n` in JSON). Keep ==emphasis== whole on one line.
`python C/script_to_spec.py --script W/script.md --brand BFILE --out W --team-mode fast --lane one`
`python C/script_to_spec.py --spec F --fill W/fill.json --brand BFILE`
Exit 1/2 can save a draft. Edit via `python C/spec_edit.py apply --spec F --brand BFILE --file W/change.json` shaped {"post":{"ext":{}},"slides":{"s03":{}}}.

Use the first match
1. Named look, using the matching branch below.
2. Saved identity — `python D/identity.py compile --spec F --brand BFILE --signature s03 --format json`.
3. Shipped ext.styleChoice or pre-2.1 onboarding.sections.visual=done — use visual.presetId if no fixed choice. Dispatch cs-art-director once for inner slides except the signature.
4. Else `python D/identity.py propose --slug S --count 1 --out W/look` then `python D/identity.py compile --spec F --file W/look/1.identity.json --signature s03 --format json`. Keep the printed code.
Replace s03 with the signature ID. Correct guessed icons, check product/logo, hand-design left.

W/covers.json = [{id,headline}] with breaks for eligible hooks. Save stdout of `node D/render.mjs --covers W/covers.json --spec F --brand BFILE --out W/lab --format json` as W/lab.json. Check fits at 130 px. W/checks.json maps IDs to {concrete:true,reader:true,payoff:true,open:true} after review. **Cover stop only if requested** — show three rendered covers in their look together, one shock (loss or contradiction). Accept «زي ما تشوف» and finish.
`python C/spec_edit.py choose-hook --spec F --brand BFILE --batch W/hooks.json --lab W/lab.json --checks W/checks.json --pick ID`

## 5 Work in parallel
Before each call `python C/team_budget.py --post W --lane one dispatch ROLE`. Without agents play separate passes. Send copy alone to cs-arabic-editor once, always. Require PASS after both `python P/ortho_lint.py --spec F --brand BFILE` and `python P/bidi_lint.py --spec F` pass. Send cs-strategist only for claims with search. Use `python C/spec_edit.py claim list --spec F`, then `python C/spec_edit.py claim source ID --spec F --type TYPE --url URL --title NAME --quote QUOTE` (TYPE official or third-party) or `python C/spec_edit.py claim attest ID --spec F --creator --words EXACT` only for actual creator words. Cut or reword unsupported figures. Never ask. Save omissions with reasons as ext.leftOut strings.

Hand-design W/free/s03.html and .css. Bind each field once on empty tags (`<h2 class="f-title" data-field="title"></h2>`, cta.text). Use f-* classes, logical CSS, 40px panel padding and data-size="xl" for icons. Run `node D/merge-free.mjs --spec F --slides s03`. Place screenshots with `node D/plates.mjs shot register --dir W --file IMG --step 1 --source creator --id shot-1` then `node D/plates.mjs shot place --dir W --slide s04 --asset shot-1`. Queue edits while art holds the pen.

## 6 Export
Set ext.teamLog to three {k,t} rows — director, editor (start with PASS), design. Run `python C/validate.py spec F --lint --brand BFILE`. Run `python D/publish_kit.py export --post W --brand BFILE --contact-sheet [--video none]` once with all gates and motion (flag only for ext.coverKind still). Open every full-size slide and phone sheet. In W/review-one.md write `فتحت: 01-cover.png، 02.png …`. Run `python C/board_check.py --seal W/review-one.md`.
At most one `round fix`. Recompile failures with `--not s03=template`, cut overflow, export changes and inspect/seal again. Remaining BLOCK? Use the plainest matching page or merge with a neighbour and recheck. Never ship a BLOCK. For each remaining FIX write one plain sentence with slide number in ext.openNotes in report order, max three. Run `python C/board_check.py --stage one --spec F --brand BFILE`. Write W/alt.json {slides:[descriptions],whole:summary} from final pictures. Run `python D/publish_kit.py alt --post W --brand BFILE --file W/alt.json`.

## 7 Deliver
Make a sheet with `node D/review_sheet.mjs --dir W/kit/3x4 --out W/slides.png --cols 3`. Run `python C/spec_edit.py claim present --spec F`. Publish `python D/build_studio.py --spec F --brand BFILE --view design --out W/studio.html` as Studio. Run `python D/publish_kit.py card --for-approval --post W --brand BFILE`. Send message with attachments from `python C/delivery.py --post W --brand BFILE --studio URL --format json [--no-card]`. Under it add what `python B/brand_io.py whats-new --slug S` prints (once). End with `clock deliver`, read `report` privately.
No local browser (Claude app, Cowork)? Apply post.hook with {id,family,cover,alternates:[two such rows]}. Preview and save in Studio. Skip local renders, seals, export checks and card. Use the no-card flag here.
«تمام» or «انشر» — `python C/spec_edit.py approve script --spec F --brand BFILE` then `python C/spec_edit.py approve design --spec F --brand BFILE` (chat). Only «انشر» authorizes publishing after `python D/publish_kit.py card --same CODE --post W --brand BFILE` exits 0. Reuse matching export. For «ثبّت الشكل ده» run `python D/identity.py save --slug S --file W/look/1.identity.json --approved LOOKCODE --via post --post W`.
