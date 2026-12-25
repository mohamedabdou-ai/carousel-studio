# Onboarding screens: welcome, the six sections, the close

This is the chat script of the onboarding. `question-bank.md` and `brand_io.py questions` supply the questions in five
dialects, `reference-analysis.md` and `voice-fingerprint.md` hold the analysis, `brand-book.md` the
close. Strings below are the exact text to send in the user's dialect (`eg`, `gulf`, `levant`,
`msa-white`, `en`); `{...}` are slots. Digits in plugin text are Western. Gulf and Levantine
wording is beta until a native reviewer has passed it.

## 1. Message rules (every surface, phone first)
- **At most 2 questions per message**, as numbered choices where there are choices. Replies like «1،3», «١،٣» (accept both digit systems), «الأول والتالت», «تخطّي» and «بعدين» are all understood.
- **A progress line opens every section message** (strings in section 2) and the draft `brand.json` is saved after every section, so «كمّل الإعداد» resumes at `brand_io.py resume`.
- **«عندي حاجة جاهزة»** anywhere: accept pasted text, captions or screenshots, analyse them, pre-fill the section's answers and ask one confirmation question («صح كده؟ 1 أيوه 2 عدّل»).
- **Visual choices appear on a page** (Brand Home choice board), never as a long chat list. In plain chat give at most 4 numbered options with a name and hex codes.
- **Short messages.** No more than 6 lines. Arabic lines never start or end with a Latin word: wrap handles and tool names inside Arabic words or parentheses.
- **Skipped sections come back when needed.** Voice before the first caption. For a deferred look use the creator’s colours and field without another interview. The Brand Book marks any gap «ناقص».
- **Stay in the dialect** the user picked at the start. After a dialect change (`brand_io.py set --path locale.dialect`), re-run the fingerprint check on the next captions; digits and the swipe cue do not change with it.

## 2. Progress line and common replies
| Slot | eg | gulf | levant | msa-white | en |
|---|---|---|---|---|---|
| progress | القسم {i} من 6: {name} | القسم {i} من 6: {name} | القسم {i} من 6: {name} | القسم {i} من 6: {name} | Section {i} of 6: {name} |
| saved, paused | ماشي، حفظت اللي خلصناه. قول «كمّل الإعداد» وقت ما تحب ونكمّل من {name}. | تمام، حفظت اللي خلصناه. قل «كمّل الإعداد» وقت ما تبي ونكمّل من {name}. | تمام، حفظت اللي خلّصناه. قول «كمّل الإعداد» وقت ما بدك ونكمّل من {name}. | تم حفظ ما أنجزناه. قل «كمّل الإعداد» متى شئت لنتابع من {name}. | Saved. Say "continue setup" whenever you like and we pick up at {name}. |
| section skipped | هنسيب {name} لوقت ما نحتاجه، والدليل هيعلّمه «ناقص». | نخلّي {name} لين نحتاجه، والدليل يعلّمه «ناقص». | منخلّي {name} لحتى نحتاجه، والدليل رح يعلّمه «ناقص». | نؤجّل {name} حتى الحاجة إليه، وسيُعلَّم في الدليل «ناقص». | We will leave {name} until it is needed; the Brand Book marks it "missing". |

Section names (all dialects): الهوية · الجمهور · الصوت · الهوية البصرية · الاستراتيجية · الأدوات.
`brand_io.py resume --format json` returns `next`, `index`, `progress` and `gaps` for the line.

## 3. Welcome and dialect (step 0)
Send it as the first message of an onboarding. It is the only place besides the Studio's About
screen where the maker's line appears, set as the last, quiet line. Before the user has chosen,
use the variant that matches how they wrote the request (Egyptian words such as «عايز» or
«أظبط» → eg; «ابغى» or «أبي» → gulf; «بدي» or «بدك» → levant; English → en); when nothing
shows, use msa-white. The dialect they pick then replaces it for every later message.

**eg**
> أهلًا بيك في كاروسيل ستوديو. هنظبط البراند بتاعك في 6 أقسام قصيرة (حوالي 15 دقيقة)، وبحفظ بعد كل قسم، فتقدر تقول «بعدين» وتكمّل وقت ما تحب.
> أول حاجة: هتكتب بأنهي لهجة؟
> 1. مصري  2. خليجي  3. شامي  4. فصحى مبسّطة  5. إنجليزي

**gulf**
> حياك الله في كاروسيل ستوديو. نضبط البراند حقك في 6 أقسام قصيرة (حوالي 15 دقيقة)، ونحفظ بعد كل قسم، فتقدر تقول «بعدين» وتكمّل وقت ما تبي.
> أول شي: بأي لهجة تكتب؟
> 1. مصري  2. خليجي  3. شامي  4. فصحى مبسّطة  5. إنجليزي

**levant**
> أهلين فيك بكاروسيل ستوديو. رح نضبّط البراند تبعك ضمن 6 أقسام قصيرة (حوالي 15 دقيقة)، وبنحفظ بعد كل قسم، فيك تقول «بعدين» وتكمّل وقت ما بدك.
> أول شي: بأي لهجة بتكتب؟
> 1. مصري  2. خليجي  3. شامي  4. فصحى مبسّطة  5. إنجليزي

**msa-white**
> مرحبًا بك في كاروسيل ستوديو. سنُعدّ ملف علامتك في 6 أقسام قصيرة (نحو 15 دقيقة) ونحفظ بعد كل قسم، فيمكنك أن تقول «لاحقًا» وتكمل متى شئت.
> أولًا: بأي لهجة تكتب؟
> 1. مصري  2. خليجي  3. شامي  4. فصحى مبسّطة  5. إنجليزي

**en**
> Welcome to Carousel Studio. We will set up your brand in 6 short sections (about 15 minutes) and save after each one, so you can say "later" and pick up whenever you like.
> First: which dialect will you write in?
> 1. Egyptian  2. Gulf  3. Levantine  4. Simplified MSA  5. English

**Credit line** (last line of the welcome, nothing else follows it):
- Arabic dialects: من صنع محمد عبده، وحسابه ⁦@mohamed.abdou90⁩ على Instagram لو حبيت تتابعه.
- en: Made by Mohamed Abdou — Instagram: @mohamed.abdou90

After the answer, confirm in the new dialect and ask `W-2` (sub-variety, only for gulf and levant)
together with `W-3` (brand name). Then run:
```
python brand_io.py new [--slug <latin-slug>] --name "<name>" --dialect <code> [--sub-variety najdi|hijazi|emirati|lebanese|syrian] [--handle @h]
```
Omit `--slug` unless a slug was supplied. Use the unique slug returned by `new`, including for Arabic names. The profile now exists with defaults (Western digits, register from the dialect, swipe
cue from the app language) and `onboarding.current = identity`.

## 4. The six sections
Each recipe: goal, message pairs (IDs from `question-bank.md`), what can be pre-filled, the save
file, and what the confirmation says. Always finish with the progress line of the next section.

### 4.1 Identity (section 1)
- **Goal:** who, niche, offer, content goal. The goal sets the default intent mix (4.5).
- **Messages:** `ID-01` + `ID-02` · `ID-03` + `ID-04` · `ID-05` + `ID-06` · `ID-07` (optional, alone).
- **Pre-fill from:** a bio, an about page text or a pasted caption the user shares.
- **Proof points** are claims the user can back (a client count, a result, a number of years). Save them as `{ "claim": "..." }`; the number needs a source later (SRC1), so never invent or round one.
- **The handle** prints in the header of every slide, the MP4 and the PDF, so it is the user's real one or nothing: never an example, never a guess from the brand name. No handle yet (`لسه`): leave `handle` out of the file; the engine then leaves the slot out of every slide, and `brand_io.py approve` says so. A stock value (`@yourbrand`, `@handle`, a bracketed token) is refused by `brand_io.py`, and a post that carries one is a BLOCK (gate B2) that nothing else would have caught.
- **Save file** (the angle brackets mark where the user's own value goes; they are not valid in a handle):
```json
{ "kind": "creator", "handle": "@<their real handle>",
  "identity": { "who": "...", "niche": "...", "offer": "...", "goal": "followers",
                "proofPoints": [ { "claim": "..." } ] } }
```
`python brand_io.py save-section --slug S --section identity --file identity.json`

### 4.2 Audience (section 2)
- **Goal:** the person they write for, their countries and Instagram app language.
- **Messages:** `AU-01` + `AU-02` · `AU-03` + `AU-04` · `AU-05` + `AU-06` · then, only when they apply: `AU-07` (app language, when the countries do not settle it), `AU-08` (confirm the awareness stage you inferred), `AU-09` (digits offer), `AU-10` (register suggestion).
- **Countries decide three things** (from `locale-defaults.json`): the dialect suggestion (confirm it against the dialect chosen at the start; never override it), the app language (`ar`, `en`, or `mixed` when the countries differ, for example UAE with Egypt) and therefore the swipe cue («اسحب ←» for an Arabic-UI audience, neutral counter with a quiet progress rail for mixed, «اسحب →» for English). `brand_io.py save-section` re-derives the cue when `appLanguage` changes; say the result and the reason in one line.
- **Digits.** Western stays. Only when the register is MSA, the topic is government, finance, health or legal, or the countries are EG, SA, IQ, SD or YE, add one line: offer Arabic-Indic (`AU-09`), show the user's own hook both ways beside the evidence line (every numeral on the 16 winning Arabic covers was Western), and save `digits: "arabic-indic"` with a `digitsReason` only on an explicit yes.
- **Register.** If the niche is government, finance, health or legal, suggest `msa` or `white` once (`AU-10`).
- **Save file:**
```json
{ "audience": { "persona": "...", "pains": ["..."], "desires": ["..."], "objections": ["..."], "faq": ["..."], "awareness": "problem" },
  "locale": { "countries": ["EG", "AE"], "appLanguage": "mixed" } }
```

### 4.3 Voice (section 3)
- **Goal:** how the brand sounds, measured rather than guessed.
- **Dialect strength:** for Egyptian, ask `VO-09` once before the voice questions when `voice.dialectStrength` is absent. Save the chosen `light` or `full` in the voice section; show its two-line example. A skip or an older profile keeps the existing voice unchanged. Never infer strength from nationality, the interface dialect or a single caption.
- **Messages:** `VO-01` + `VO-02` · `VO-03` + `VO-05` · `VO-04` (3 to 10 captions) + `VO-06` · and, after the fingerprint, `VO-07` + `VO-08`.
- **With captions:** follow `voice-fingerprint.md` (clean, fingerprint, show findings, confirm signatures, three sample lines). **Without captions:** keep the tone chips and word lists, set no fingerprint, and mark `voice` done with the note «من غير عيّنات»; the first posts then use the dialect file's defaults and the fingerprint is computed from the first approved captions.
- **Save file:**
```json
{ "voice": { "tone": { "formalFriendly": 4, "seriousPlayful": 3, "calmEnergetic": 4 },
             "use": ["..."], "avoid": ["..."], "ctaStyle": "...", "samples": ["..."],
             "fingerprint": { } },
  "locale": { "latinTerms": ["ChatGPT", "Claude"] } }
```
The `fingerprint` object is exactly the output of `fingerprint.py --format json`.

### 4.4 Visual identity (section 4)

When the active catalog includes `presence` (every 2.0 build does), offer creator photos once using `VI-12`, `VI-13` and `VI-14` of the question bank in their dialect. Combine the instructions, with no more than two questions per message. Skip anything already supplied. Skip this offer on a 1.2 catalog, which has no `presence`. The creator can skip the whole offer or send what they already have. The two ways to a clean cut-out are a transparent picture they already own or a connected tool that can remove a background (with their permission); without either, the photo appears in a frame. Never require a tool.

**Use what they have.** Keep their logo, photos and colours for step 7. Their own past posts belong in `identity.md`. Only use `VI-17` and `personal-look.md` for inspiration from someone else’s work when the creator asks. Never require another look decision here.

Map each supplied gesture to `arms-crossed`, `presenting`, `pointing`, `thinking` or `talking`. Use `avatar` for the small footer portrait. Save each local file with `brand_io.py pose-add` and the choice with `pose-frequency`. Check `pose-list` before asking again. Use the framed original if a cutout tool is absent or the creator prefers the original.

**A missing pose can be made, never required.** After the photos are saved, if a pose the creator would want is missing (`pose-list` against the five meanings) and an image tool is connected, ask `VI-15` once per missing pose, naming that pose in the creator's words. If no tool is connected say `VI-16` and go on. On a yes, hand the visual artist the prompt card (`visual-prompts/references/pose-prompts.md`); show the creator each result and keep it only when the creator says it is them; save it with `pose-add --pose NAME --file RESULT --generated --creator-confirmed` (the second flag only after the creator said it is them) and the same `--face` rectangle logic as an uploaded photo. Each generation needs its own yes, nothing is made in the background, and the brand records the pose as `generated` so the Studio and the posting guide ask for Instagram's AI label. The art director offers each missing pose once per post when QA reports `D6.presenter-missing` or `D6.presenter-choice`.
- **Goal:** colours, fonts, logo, photos, and the references the look is learned from.
- **Messages:** `VI-01` + `VI-02`, then `VI-03` + `VI-04` if they have colours and type, otherwise `VI-09`. Next `VI-05`, `VI-06` + `VI-07`, `VI-08` + `VI-11` only as needed. Skip `VI-10` unless they explicitly ask to browse the seven looks. A supplied or declined asset is settled.
- **Logo:** the user adds it in Brand Home; the page stores the asset and builds the data URI of at most 60 KB. In plain chat ask the user to attach it and record `visual.logo.mirror: "never"`.
- **Fonts:** registry ids only (`visual.fonts.display|body|latin`). A font the user uploads is recorded under `visual.fonts.userFonts` as an asset id and stays local; say once that it will not travel inside the exported kit.
- **Save file:**
```json
{ "visual": { "logo": { "mirror": "never" },
              "palette": { "bg": "#F4F4F2", "ink": "#111111", "inkMuted": "#5A5A5A", "accent": "#E3262B" },
              "fonts": { "display": "ibm-plex-sans-arabic", "body": "readex-pro", "latin": "inter" },
              "presetId": "creator", "presetAlternates": ["poster", "notebook"], "locks": [] },
  "references": [ { "id": "r1", "kind": "own", "analysis": { }, "nearestPreset": "creator", "confidence": 0.7 } ] }
```

### 4.5 Strategy (section 5)
- **Goal:** what to post and how often.
- **Messages:** `ST-01` (you propose, they edit) · `ST-02` + `ST-03` · `ST-04` + `ST-05`.
- **Pillars:** propose 3 to 5 from the identity, audience and voice answers. Each has a name in the user's dialect, a `share` (the shares add up to about 1), and the intents it serves; at least one pillar is a save-intent list or framework pillar.
- **Default intent mix by goal:** followers save 0.40 · send 0.25 · reach 0.25 · sell 0.10; clients 0.35 · 0.25 · 0.20 · 0.20; sales 0.30 · 0.20 · 0.20 · 0.30. The user may change it.
- **Posts per week:** default 4 (3 to 5). **Best hours:** as the user states them; default 20:00 to 23:00 in the time zone of their first country (`locale-defaults.json → countries.<code>.tz`); ask when the countries disagree.
- **Save file:**
```json
{ "strategy": { "pillars": [ { "id": "tools", "name": "...", "share": 0.5, "intents": ["save"] } ],
                "roleModels": ["..."], "postsPerWeek": 4,
                "intentMix": { "save": 0.4, "send": 0.25, "reach": 0.25, "sell": 0.1 },
                "bestHours": { "tz": "Asia/Dubai", "slots": [ { "day": "any", "from": "20:00", "to": "23:00" } ] } } }
```

### 4.6 Tools (section 6)

When `ext.commentAutoReply` is absent, ask once whether a comment keyword triggers automatic delivery. Save their boolean answer with `brand_io.py set`, including a no. This also applies to brands without a hook pack.

- **Goal:** note what could add images or motion; the plugin is complete without any of it.
- **No question for detection.** Look at the tools connected in this session and group them by capability (`image.generate`, `image.edit`, `image.upscale`, `image.cutout`, `image.relight`, `video.i2v`, `video.i2v.loop`, `source.transcribe`, `insights.ownData`, `design.canva`, `publish.scheduler`) by the shape of their inputs, never by their name. Store opaque references.
- **Messages:** `TL-02` (consent mode) · `TL-03` only when `insights.ownData` exists.
- **Tips** are neutral and by capability («لو وصّلت أداة صور تقدر أعمل خلفيات من غير حروف»), never a product recommendation, affiliate link or sign-up prompt. Never push to connect anything.
- **Save file:**
```json
{ "tools": { "detectedAt": "2026-10-22T10:00:00Z", "caps": { "image.generate": ["server:tool"] }, "consent": "ask-each-post" } }
```

### 4.7 Standing answers (step 7)

Make this one short group after the six sections. Read `brand_io.py questions --slug S --format json`, adding `--host app` in the Claude app or `--host cowork` in Cowork. Send only the `ask` text of each still unknown entry, in order, at most two questions per message. Use the answers already in their message first. A numbered reply follows the order shown. «عدّي» skips the rest. «بعدين» on the first question means later for the look.

- **First pair.** Ask about «شكلك الثابت» and, only in Claude Code on a computer, the publishing route. The route entry is the exact `publish_kit.py route-question --dialect D` text. Show it once here. Never repeat the notice on cards, at delivery or on later posts. Save with `brand_io.py answer --slug S --id fixed-look --value V` using `kit`, `posts` or `later`. Use `identity.md` for the first two. Later means the first post gets a proposal from their colours and field. «ثبّت الشكل ده» keeps it. Respect a look they already fixed. «عايز ستايل بوستر» still works.
- For browser reuse the confirmed platform handle or ask for the displayed account name only. Run `publish_kit.py route --brand FILE --set --kind browser --profile NAME`. For service follow carousel-design’s `routes/connect.md`. For manual use `publish_kit.py route --brand FILE --set --kind manual`. The scripts publish nothing. No password, code or key passes through the assistant. No post leaves without «انشر» on its exact card.
- **Remaining pairs.** Cover and logo visibility, then ending and first comment, only when unanswered. With no saved logo, the script leaves the logo question out. It reuses an exact VO-05 answer for the ending. A logo question concerns visibility only. Never ask for the logo, photos or colours again. Use the saved dialect and digits. Save each answer with `brand_io.py answer --slug S --id ID --value V`. A single sentence changes one preference at any time.
- **Finish or skip.** Run `brand_io.py questions --defaults --slug S --format json` with the same host. It leaves existing answers intact. Keep its `closing` for after approval. Defaults are later, by hand, moving cover, Western digits, show an available logo, choose the ending by topic and no automatic first comment. A standing request to write a comment still applies. Only the exact comment shown on the card may be posted.

## 5. Just-in-time returns
| When | eg | gulf | levant | msa-white | en |
|---|---|---|---|---|---|
| a caption is requested but voice was skipped | عشان أكتب بصوتك محتاج 3 كابشنات قديمة ليك. تبعتهم؟ ولا أكمّل بصوت عام وأرجعله بعدين؟ | عشان أكتب بصوتك أحتاج 3 كابشنات قديمة لك. ترسلها؟ ولا أكمل بصوت عام وأرجع له بعدين؟ | كرمال أكتب بصوتك بحتاج 3 كابشنات قديمة إلك. بتبعتهم؟ ولا بكمّل بصوت عام وبرجع له بعدين؟ | لأكتب بصوتك أحتاج إلى 3 كابشنات قديمة لك. هل ترسلها؟ أم أتابع بصوت عام وأعود إليه لاحقًا؟ | To write in your voice I need 3 of your past captions. Send them, or shall I use a neutral voice for now? |

For a skipped visual section, use the field and available colours. Show the result in the first carousel without another question. The creator can say «ثبّت الشكل ده».

## 6. Close (after step 7, including a skip)
1. **Brand Book ready** (page link; contents in `brand-book.md`):

| eg | gulf | levant | msa-white | en |
|---|---|---|---|---|
| كتاب البراند جاهز. افتحه وراجعه وقول لي لو في حاجة تتعدّل، ولما يعجبك دوس «اعتمد». | كتاب البراند جاهز. افتحه وراجعه وقل لي وش تبي يتعدّل، وإذا عجبك اضغط «اعتمد». | كتاب البراند جاهز. افتحه وراجعه وخبرني شو بدك يتعدّل، ولما يعجبك اضغط «اعتمد». | كتاب البراند جاهز. افتحه وراجعه وأخبرني بما تريد تعديله، وحين يناسبك اضغط «اعتمد». | Your Brand Book is ready. Open it, tell me what to change, and tap "Approve" when it is right. |

2. **Approval.** On «اعتمد» run `brand_io.py approve --slug S` and update Brand Home at the same link. Keep the capsule with the handoff, available through `brand_io.py capsule --slug S`. The Studio’s About area carries the thank-you. If they pause, send only the paused line in section 2.
3. **Last message.** Send exactly `closing` from step 7, three lines at most. No extra offer or pitch. Egyptian example on all hosts:

> دلوقتي الكاروسيل بيطلع من رسالة واحدة، والأسبوع كله كمان: «اعمل محتوى الأسبوع».
> لخيارات أكتر، «وريني أغلفة» أو «بالفريق كله».
> للتغيير، «غيّر طريقة النشر» أو «غيّر هويتي». النشر بأمر منك محتاج Claude Code على الكمبيوتر.

## 7. After onboarding
- **Older brand.** Run `brand_io.py whats-new --slug S` with the same host. Relay only its nonempty message, which asks at most two missing choices. Never wait for an answer. Continue the current request in this turn with silent defaults. A 2.0 route counts as answered. Update Brand Home so the seen stamp survives.
- **One sentence.** «غيّر طريقة النشر» reopens just the route in Claude Code. «غيّر هويتي» uses `identity.md`. Save only what changed. No new onboarding.
- **Edit one section:** «عدّل الصوت», `/brand edit`: open that section's questions with the saved answers shown, save with `save-section`, and offer to re-approve (`approve` raises `version` once a Brand Book was approved before).
- **New brand or client:** `brand_io.py new` with a new slug; it starts at step 0 but skips the welcome. **Switch:** `brand_io.py use --slug S` (and, in the Claude app, the Project of that brand).
- **Change the dialect of a brand:** `set --path locale.dialect` plus `uiDialect` and `register`; ask whether to keep the existing fingerprint. For one post only, the per-post override (`--dialect`) is used instead and the brand is untouched.

### 7.1 Importing a hook bank («ضيف بنك الهوكات», `/brand import`)
1. Ask for the file: Markdown tables, a CSV, or both (a classification CSV beside the Markdown gives the best result). Rows under a client heading are left out automatically; pass `--exclude-ids` for client ranges the file does not mark.
2. Run `import_hooks.py --in bank.md --in bank.csv --brand brand.json --pack my-hooks`, omitting a missing input. The importer writes `hooks/my-hooks.json` beside the brand and adds the slug to its existing pack list. Use `--exclude-ids` or `--exclude-sections` to identify additional client material.
3. Review unclassified rows and heuristic matches with the creator. Reimport the same slug with their `--family-map` decisions.
4. If the creator provides account results, `brand_io.py learn-hooks --slug S --file posts.csv` reads the local snapshot.
5. Keep the pack private to this brand. Its library files stay beside the profile. Only the approved cover choices belong in the post and repost note.
