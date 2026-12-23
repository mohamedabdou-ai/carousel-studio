# One message

Work silently. Create W. Aim ≤15 min.

## 1 Load
`python C/team_budget.py --post W --lane one clock start`. `clock wait` before asking, `clock resume` on reply. `python C/team_budget.py --post W --lane one round post`.
Attached brand or `python B/brand_io.py list --format json` (named or default). None? Ask missing dialect + handle together. Infer missing name/slug from handle. `python B/brand_io.py new --slug S --name N --dialect L --handle H` (defaults). Read BFILE, identity/identity.json if ext.identity, and `python B/brand_io.py memory --slug S`. Avoid repeat hooks/moves/CTA.

## 2 Source
Only supplied links. Unreadable? Ask for copy. W/brief.md, 5 lines — audience and moment, goal, tension, payoff, evidence and limits. Use relevant product/person photos + screenshots.

## 3 Write once
5–9 slides with cover. IDs via `python C/hook_features.py --catalog --brand BFILE --dialect L`. W/hooks.json — ≥8 distinct {id,family,templateId,cover,slide2} from ≥3 families. Prefer linked packs. Match skeleton exactly. No fit? Swap templateId for freeReason. Score `python C/hook_features.py --batch W/hooks.json --lane one --brand BFILE --dialect L`. Fix until summary.ok.
W/script.md — “Slide 1 — الغلاف” above headline, “Slide 2 — Title” above body (≤12 words total). W/fill.json = {bridges:[one per inner],caption:{firstLine,keywordLine,body,cta,hashtags:["#…"]},perSlide:[],alt:[],edits:{s03:{...}}}. Mirror the action. One caption ≤100 chars and alt per slide. Use edits. Title alone? Type rehook + headline, clear title/body via apply (null). Drawings: `python C/icon_search.py --query TITLE --body BODY`, visual.anchor={kind:"icon",icon:NAME}. Headline 3–6 words, titles 2–6, bridges 2–8.

| Page | type and fields | Words |
|---|---|---|
| Steps | step title, body, ord | 5–18 body |
| Number | stat title, number:{value,unit}, body | 3–16 body |
| List | edit item to type:"step", title, body:null, 2–5 items:{title,text} | 2–8 each |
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
Break headline once at phrase boundary (newline in script, `\n` in JSON). Keep ==emphasis== whole.
`python C/script_to_spec.py --script W/script.md --brand BFILE --out W --team-mode fast --lane one`
`python C/script_to_spec.py --spec F --fill W/fill.json --brand BFILE`
Exit 1/2 may save. Edit: `python C/spec_edit.py apply --spec F --brand BFILE --file W/change.json` shaped {"post":{"ext":{}},"slides":{"s03":{}}}.

First match
1. Named look — `--style NAME` on the first command, then as 3.
2. Saved identity — `python D/identity.py compile --spec F --brand BFILE --signature s03 --format json`.
3. Shipped ext.styleChoice or pre-2.1 onboarding.sections.visual=done — set already, cover drawn. cs-art-director once for inner slides except signature.
4. Else `python D/identity.py propose --slug S --count 1 --out W/look` then `python D/identity.py compile --spec F --file W/look/1.identity.json --signature s03 --format json`. Keep compile’s look.
s03 = signature ID. Fix guessed icons. Saved preset? Keep good native pages in left, design rest by hand.

W/covers.json = [{id,headline}] for all ranked hooks with breaks. Save `node D/render.mjs --covers W/covers.json --spec F --brand BFILE --out W/lab --format json` stdout as W/lab.json. Re-score adding `--lab W/lab.json` and F’s --intent and --awareness. Review. W/checks.json maps IDs to {concrete:true,reader:true,payoff:true,open:true}. Eligible: scored, matching render, no BLOCK/FIX, ≥14 px at 130 px, all checks true. Pick from top 3 eligible by rank, distinct families first (≥2 covers). Only on request, pause for three covers together in their look, one shock (loss/contradiction). Accept «زي ما تشوف» and finish.
`python C/spec_edit.py choose-hook --spec F --brand BFILE --batch W/hooks.json --lab W/lab.json --checks W/checks.json --pick ID`

## 5 Parallel passes
Per call `python C/team_budget.py --post W --lane one dispatch ROLE`. No agents? Play separate passes. Always send copy alone once to cs-arabic-editor. Require PASS after `python P/ortho_lint.py --spec F --brand BFILE` and `python P/bidi_lint.py --spec F` pass. cs-strategist only for claims with search. `python C/spec_edit.py claim list --spec F`, then `python C/spec_edit.py claim source ID --spec F --type TYPE --url URL --title NAME --quote QUOTE` (official or third-party) or `python C/spec_edit.py claim attest ID --spec F --creator --words EXACT` only for creator words. Cut or reword unsupported figures. Never ask. ext.leftOut strings give omissions + reasons.

Hand-design W/free/s03.html and .css. Bind every field once, bridge included, on empty tags (`<h2 class="f-title" data-field="title"></h2>`, cta.text). f-* classes, logical CSS, body ≥42 px, 40px panel padding, data-size="xl" icons. `node D/merge-free.mjs --spec F --slides s03`. Screenshots — `node D/plates.mjs shot register --dir W --file IMG --step 1 --source creator --id shot-1` then `node D/plates.mjs shot place --dir W --slide s04 --asset shot-1`. Queue edits during art.

## 6 Export
ext.teamLog = three {k,t} rows — director, editor (start with PASS), design. `python C/validate.py spec F --lint --brand BFILE`. `python D/publish_kit.py export --post W --brand BFILE --contact-sheet [--video none]` once, all gates and motion (flag only for ext.coverKind still). Exit 1 expected only for missing final picture descriptions. Open all full-size slides + kit/contact-sheet.png. Write `فتحت: 01-cover.png، 02.png …` in W/review-one.md. `python C/board_check.py --seal W/review-one.md`.
One `round fix` max. Recompile with `--not s03=template`, cut overflow, re-export, inspect and reseal. Still BLOCK? Recompile `--not s03=hand` for a template or merge with a neighbour and recheck. Never ship BLOCK. ext.openNotes — one plain sentence with slide number per active FIX (group by slide + rule) in report order, max three (MSA شريحة/شرائح). `python C/board_check.py --stage one --spec F --brand BFILE`. From final pictures write W/alt.json {slides:[descriptions],whole:summary}. `python D/publish_kit.py alt --post W --brand BFILE --file W/alt.json`.

## 7 Deliver
`node D/review_sheet.mjs --dir W/kit/3x4 --out W/slides.png --cols 3`. `python C/spec_edit.py claim present --spec F`. Publish `python D/build_studio.py --spec F --brand BFILE --view design --out W/studio.html` as Studio.
`python D/publish_kit.py handoff --post W --brand BFILE` then `python D/publish_kit.py card --for-approval --post W --brand BFILE --format json` (keep `code`, never show it).
Send message + attachments from `python C/delivery.py --post W --brand BFILE --studio URL --format json [--no-card]` (or W/studio.html). Append `python B/brand_io.py whats-new --slug S` output once. `clock deliver`, privately `python C/team_budget.py --post W --lane one report`.
No browser (app/Cowork)? Apply post.hook with {id,family,cover,alternates:[two such rows]}. Preview + save in Studio. Skip renders, seals, export checks, handoff, card. Pass --no-card and whats-new --host app|cowork.
«تمام» or «انشر» — `python C/spec_edit.py approve script --spec F --brand BFILE` then `python C/spec_edit.py approve design --spec F --brand BFILE` (chat). Only «انشر» allows publishing after `python D/publish_kit.py card --same CODE --post W --brand BFILE` exits 0. Reuse matching export. «ثبّت الشكل ده» — brand-setup/references/identity.md §2 on reviewed post.
