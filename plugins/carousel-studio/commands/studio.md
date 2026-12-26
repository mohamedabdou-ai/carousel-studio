---
description: فتح الاستوديو وتصدير البوست · Open the Studio and export
argument-hint: "[صدّر]"
---

Work with the Studio through the `carousel-design` skill. Arguments: $ARGUMENTS

Load that skill first with the Skill tool (`carousel-studio:carousel-design`), also when the Skill tool brought you here: this page has none of its files. Never search the computer for them, a search may find an older version. The creator's own message is the request, word for word; the arguments may be a shortened copy of it.

- Read the arguments as words: nothing, «افتح» or `open` opens; «صدّر», «جهّز للنشر» or `export` exports; `render` is the local lane.
- `open` (the default) builds the Studio page from the current `spec.json` and brand, validates first, publishes it and gives the user the link. Guided posts open in Script view; fast posts open in Design view.
- `export` guides the user through «جهّز للنشر» in the Studio: quality check, then «حزمة النشر» and «احفظ في الصور». Say what is blocking when a gate fails.
- `render`: `scripts/render.mjs` builds the kit with internal H.264 by default. Check Node 22+, Chrome/Edge and playwright-core; report missing tools. HyperFrames only with `--video hyperframes` (npm and FFmpeg); no download prompt.
- If no spec exists yet, hand over to `carousel-create` instead of building an empty page.

Same thing in plain words: «افتح الاستوديو» · «صمّم» · «صدّر» · «جهّز للنشر» · "open the Studio".

For a new Design handoff in every content lane: locked hook/style → art design/review render → QA producer runs final export with brand and holds the veto → fresh Creative Director review → creator approval. No slide is off limits to art. A saved Studio edit is extracted before the next write; one spec pen at a time. For publishing, follow `carousel-design/references/publish-flow.md`. In the Claude app and Cowork, the creator exports the Studio kit and posts it by hand. In Claude Code on a computer use the saved browser, service or manual route. Prepare the `publish/` handoff and show the exact card. Only «انشر» on this card allows a send to the named account and platform. The plugin's scripts publish nothing.
