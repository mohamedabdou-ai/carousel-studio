# A week of posts from one message

The creator sends one message and gets a finished week. They meet you three times: they approve the topics once, review every post on one page, and say «انشر» with a post's day. Between those moments work silently: no other question, no other stop, nothing about usage, limits or how long it takes. A line you do write there is in their dialect too, and says what they get: no records, builds or agents.

`WEEK` is `python <skill>/scripts/week.py`; every command takes `--brand BFILE`, the brand's brand.json. C, D, B and P are the `scripts` folders of carousel-create, carousel-design, brand-setup and arabic-proofread, L the dialect, S the brand's slug (for a new brand its handle in Latin letters and hyphens), W one post's folder (`post` in what the commands print) and F its spec.json. Exit 1 lists `problems` by post: correct them and run the same command again. `card` and `say` are written in the creator's dialect: send them as they are.

## 0. Open the week, or go on with it

No brand yet: ask once, in the dialect they write, for three things together: their field, the dialect of the posts and the handle. Say that a logo, a photo of theirs or colours may come with the answer. Then `python B/brand_io.py new --slug S --name N --dialect L --handle H` and `python B/brand_io.py set --slug S --path identity.niche --value FIELD`. N stands on every slide: the name they gave, else the handle as it is written, never a name you made from it.

`WEEK open` finds the posting days of the next seven days. Add `--posts 3` or `--days sun,tue,thu` when the creator named them, `--from DATE` for another first day. `next` says where the week stands, so «كمّل الأسبوع» is this same command:

| `next` | Go to |
|---|---|
| `topics` · `approval` | step 1. For `approval`, `WEEK topics` with `{"slots": {}}` prints the list again |
| `write` · `design` · `finish` | steps 3, 4 and 5 |
| `page` · `reply` | step 6. For `reply` the same page and address, and wait |
| `edit` | step 7 |
| `publish` | step 8. They asked for new content instead: `WEEK open --next` |
| `elsewhere` | the end of section 9: the plan is here, the posts are not |

After `open --next` two weeks are open, and every command is about the new one. For a post of the older week add `--week` with that week's first day to each command but `open`: `find` gives the day as `week`.

## 1. The topics

`pool` is what is saved to write about, `recent` what went out lately. Fill the days in this order: what came with the message, a day that already has a title, the creator's ideas, their audience's questions, the occasions, news of their field, your own suggestions. Add one `spare`. People's messages came with the request: section 1 of `week-more.md` first, and its questions lead the list.

- A topic is the headline that will stand on the cover, and two more for the same topic from other families, each of 3 to 6 words. Take ids from `python C/hook_features.py --catalog --brand BFILE --dialect L`, or say in `free` why none fits. All fields and their values: `WEEK --help`. `closing`, when `open` prints it, is the call to action they want on every post: each topic's `cta` is that one, with an intent that takes it (a `keyword-dm` only where there is something to send).
- The headline promises what the post can show, and the post fills five to nine slides from what is known for certain.
- `why` is what the record says. Your own suggestion says what the reader gets from the post. Nothing is "trending", and nobody "keeps asking", unless the brand's own record says so.
- News needs a search tool, is at most two weeks old, and its page was opened for its name, address and day. With no search tool leave news out and say nothing about it.

`WEEK topics --file T.json`, then send `card` alone and wait. Their answer:

- «تمام»: step 2.
- «بدّل 3» with the new topic, «حط الاحتياطي مكان 2», «شيل 2»: they said how the list ends. `WEEK topics` with that day only (a topic, `"spare"`, or `null`), then step 2 at once.
- «بدّل 3» alone: a new topic for that day. Send only its line, from `lines`, and wait.
- Anything that is not a yes: nothing is made.

## 2. The yes

`WEEK ok` opens one folder per post. Tell them in one line that you started and that the whole week will come on one page. Under it, once, what `python B/brand_io.py whats-new --slug S --host code --week` prints, if anything. Do not wait for its answer: one that comes while you work is saved as section 4.7 of brand-setup's `references/sections.md` says, before step 5.

## 3. Write the week in one sitting

Read once: section 3 of carousel-create's `references/one-message.md` (the pages, their fields, script.md and fill.json), its `references/dialects/L.md`, and `python B/brand_io.py memory --slug S`. Write W/script.md and W/fill.json of every post before you build any.

- Under «Slide 1 — الغلاف» the approved headline stands alone, word for word; a line break and ==one mark== are yours. Then an empty line, then the line under it.
- Slide 2 and the closing slide hold at most 12 words in all. The closing title is what they gain, and the ask stands alone in the line under it.
- One inner slide has only a title and a body: it is the one drawn by hand for this post. Every other inner slide is a page of the table, and no slide repeats the kind of the one before it.
- Lines under one another in script.md become one sentence on the slide: two things side by side are a `sides` page, and several of a kind a list.
- The posts are read one after another: no two share an opening, a joke, a closing line or the first line of the caption.
- A number, a date or a comparison comes from a page you opened or from the creator's own words. Else write without it.
- No hooks.json: the headlines were checked with the topics. In fill.json every `value` is text in quotes, and in a list it holds at most 12 characters.

A brand without a saved look that sent a logo, a photo or colours: before the first build, `python D/identity.py propose --slug S --count 1 --out W/look` with `--logo FILE`, `--photo FILE --photo-kind person` or `object`, `--colors "#0F4C5C,#E36414"` for what they sent, where W is the week's first post. The whole week wears it. A refusal names what is missing: a smaller copy of the picture, or `--colors` as you see them in the logo.

`WEEK build` (`--style NAME` only for a look they named). `problems` stop a post and `fix` is worth a change. `guessed` are icons the words chose, at the slide or the side it names: look at each beside its words, and in `edits` name a better one from `icon_search.py` (`visual.anchor`: `icon`, or `icons` for the two sides) or say `{"kind": "none"}`. `as on s02` is the same icon twice in one post: name another. Correct script.md or fill.json and build again. When the words are final, bind what you took from a page: `python C/spec_edit.py claim list --spec F`, then `python C/spec_edit.py claim source ID --spec F --type third-party --url URL --title NAME --quote SENTENCE --page-date DATE`; for the creator's own words `python C/spec_edit.py claim attest ID --spec F --creator --words EXACT`.

## 4. One proofread, then the pictures

1. `WEEK brief editor` writes one brief for the whole week. Give its `prompt` to one `cs-arabic-editor`, then `WEEK words --file` with the words.json it wrote. `problems` are lines that need new words: put them there as `to` and run it again. After a VETO rewrite that post, `WEEK build --day wed`, and once more `WEEK brief editor --day wed`.
2. They sent photos for these posts, or asked what to photograph: section 2 of `week-more.md`, now. A cover with a photo needs no drawing.
3. Choose one thing to draw for each other cover, no two alike: something you could point at, in at most four words, that says the topic without its headline (section 2 of carousel-design's `references/drawings.md`).
4. `WEEK brief art --draw sun="a kettle" --draw tue="an open jar"` writes one brief per post. Give each `prompt` to its own `cs-art-director`, all in one message so that they work side by side. Each one draws, looks, exports its post and describes its pictures.

No agents here, or `yours` in place of a `prompt`: be each of them in turn. Read the brief as if you had never seen the words, do all of it, then take the next.

## 5. The check

`WEEK check`. For each problem: correct it, `WEEK export --day wed` if a picture has to change (give the command five minutes), `WEEK check --day wed`. After two tries leave that post: the others go on without it. An export that names a tool this computer does not have (`playwright-core`, a browser, ffmpeg) is no fault of the post: install nothing, ask nothing, and go on as section 9 says.

## 6. The page

`WEEK page` makes one page for the whole week. Open its `picture` first: covers that look like one post, or one that says nothing at that size, go back to step 4. Publish `page` as an Artifact, named after the week and its days, with exactly the `capabilities` it prints: they let the page carry out a note while it is typed and send the answer here. Keep its address with `WEEK page --link URL`. No Artifact tool: `WEEK page --standalone`, and give the file.

Send one message: `say`, the link and `picture`, with nothing on how it was made. Under it one sentence for each post in `left`, on what it still lacks; and with a brand's first posts in Gulf or Levantine, once, that this dialect is in beta and somebody from there should read the words. Then `WEEK budget clock deliver`.

«كنت واقف فين؟»: the page knows. Send its link: under each cover stands how much of the post they saw, and the button on top goes back to that slide. What they saw is no answer.

## 7. The answer, and two rounds of changes

The page sends their answer here as a comment on it; where it cannot, they paste the same text. Save it as it is, and in a second file what the page's data has now, as the host's tool prints it: the collection named after the date in the last line, `w-20261226` for `[2026-12-26 #1]`. Then `WEEK reply --file R --data D`. Several in one thread: each you have not recorded yet, the oldest first. No tool for that data, or none there: without `--data`, and `E_NO_DATA` says when it takes it. They answered in their own words: write only what they said as the JSON in `WEEK --help`; a post they did not mention stays open.

Send `say`, also under their comment. «تمام» approves a post, it never publishes it, and they can take it back until it is out. «انشر» counts in the chat only. With `"next": "publish"` there is nothing to change: `WEEK page` once more, published at the same address, and the page says that the week is approved.

`made` are the days they changed on the page itself. The post has it now, and their words stay as they wrote them: only the export and the check below are left, and `WEEK page` approves by itself what came out as they saw it.

`also` is what they typed around the answer. It is their own message: a change it asks for is a second `WEEK reply`, as that JSON, which adds to the notes from the page. A day named there with notes under it is out, or was dropped since: tell them these change nothing now.

`edits` puts each note the page could not carry out beside the words that are there now. A note is a wish about that place in that post, and nothing else changes:

- Words: `python C/spec_edit.py apply --spec F --brand BFILE --file CHANGE.json` with `{"slides":{"s06":{"body":"…"}}}` or `{"post":{"captionPack":{"body":"…","cta":"…"}}}`. The caption's closing line may not be empty: for «شيل آخر سطر» the line before it moves from `body` to `cta`. A point more or less needs nothing else: `WEEK export` gives that slide a page that holds it. When their words push a slide over a limit, shorten yours on the same slide.
- «احذف السلايد ده»: `python C/spec_edit.py slide drop s03 --spec F --brand BFILE`; `slide move s05 --after s02`, or `slide add --after s02 --file SLIDE.json` with its `title`, `body` and `bridge`. Read the leading line its notes name beside the slide after it, and take the slide out of W/alt.json, or write the new one's words there.
- A place or a size («نزّل الرسمة شوية», «ابعد السطر التاني»): the same command with `{"slides":{"s01":{"visual":{"place":{"media":{"y":48,"scale":1.1},"title-2":{"y":26}}}}}}`. Pixels of the canvas, `y` down and `x` right; «شوية» is about 48 for a picture and 26 for words. A part goes by the name of its field (`headline-2` is the second line of the headline, `presenter` the person), and `null` puts it back.
- «كبّر الكلام»: fewer words on that slide. The type fills the room they leave.
- A drawing, or a slide marked `free`: sections 3 to 6 of `drawings.md`, `put` again. A photo they sent for a place: section 2 of `week-more.md`, from its point 5.
- «التوصيل بقى 50 بدل 35», something that more than one post says: section 3 of `week-more.md`.
- «ثبّت الشكل ده»: section 2 of brand-setup's `references/identity.md`, with the week's first post.
- Another topic in place of a post: `WEEK topics` with that day and `"replace": true`, then from step 2 for that day.

Then, for `made` and `edits` together, `WEEK export --day tue,wed` and `WEEK check --day tue,wed`. It names the pictures that changed: open each one, correct its words in W/alt.json, `python C/board_check.py --seal W/review-one.md`, and check again. `WEEK page`, publish at the same address, send `say`: the page opens on what changed. `undone` lists notes that changed nothing: carry them out, or say why not.

`older` are notes on a post that changed after the page they answered was made. Carry out what it does not have yet, and show it again like the others.

After the second round say what is still open and let them choose.

## 8. One post per «انشر»

«انشر بوست الأحد»: `WEEK find --day sun`. `E_WHICH`: the Sunday they missed and the next one are both ready. Ask which of the two, by its date and title, then use the `--week` it names in every command below. «انشر» alone means today's post; with none today, ask which day. «انشر الكل» is no yes to any one post: take the nearest, and say that each goes out on its own word.

- `dated`: it goes out on another day than its own, and these lines name a day. «صلّحه الليلة» holds on any day; «بكرة أول يوم في السنة» and «العرض لحد الجمعة» do not. Tell them only the lines that are no longer true, each with the words you would put there, and ask once. After their yes it is a change like those of step 7, and a new card. The list finds the usual words: when the post is more than a few days late, read all of it. `over`: the occasion it was written for has passed. Say that first.
- No `card`: they approved exactly this on the page. `python D/publish_kit.py card --same CODE --post W --brand BFILE` with its `code`, which stays out of the chat. Exit 0: publish, from point 7 of carousel-design's `references/publish-flow.md`.
- `card`: something changed, or they never saw it. Send it as it is and wait for a new «انشر». If `approved` is false record it then: `python C/spec_edit.py approve script --spec F --brand BFILE`, the same with `approve design`, and the check above.
- `edits`: a change they asked for is not made yet. Step 7 first. If they want the post out as it is, record that with `WEEK reply` as their «تمام», and `find` again.
- `folder`: they post by hand. Send its files in order with the caption.

When it is out: `python D/publish_kit.py after --post W --brand BFILE --url URL --date DATE` if there is an address, `WEEK mark --day sun --status posted`, then send its `say` and `picture`.

«ثبّت الشكل ده»: section 2 of brand-setup's `references/identity.md`, on a post they saw.

## 9. The Claude app, Cowork, and a computer without the export tools

The Claude app and Cowork have no browser that can export a picture, and nothing stays on their disk after the chat. Claude Code on a computer without the tools goes the same way from step 5, with `--host app`. Under `say` it adds one line: they save the pictures from each post's own page, and once NAME is installed the pictures are made here. Only Node cannot be left out: `node is not on this computer` stops every post in a look of the creator's own. Say once that Node.js 22 or newer is needed (nodejs.org), and wait.

- Step 2: `whats-new` with `--host app` (or `cowork`).
- Step 4: the art brief's guide says what to skip.
- Step 5: `WEEK check --host app` (or `cowork`), with no export and no descriptions. Later commands remember it.
- Step 6: the page draws the slides itself, so there is no `picture`.
- Step 7: after a change only `WEEK check` and `WEEK page`. For approved posts `reply` or `page` gives `pages`: publish each one, put its link beside its day under `say`, and keep it with `WEEK mark --day sun --status exported --studio-url URL`. They post from it by hand.
- Step 8: `find` gives `studio` and `say`: the same page again, and first whether it changed since they saw it or still has no answer.
- At the end rebuild Brand Home with the plan in it (step 7 of SKILL.md): another chat finds the week and its links there.
- `elsewhere`: the posts are in the chat that made them. Send the `studioUrl` of each day that has one. The others go on in that chat only: say so, and make nothing again unless they ask.
