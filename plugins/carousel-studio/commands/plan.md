---
description: خطة البوستات للأسبوع أو الشهر · Plan your week or month of posts
argument-hint: "[أسبوع | شهر]"
---

Plan content with the `content-plan` skill. Arguments: $ARGUMENTS

Load that skill first with the Skill tool (`carousel-studio:content-plan`), also when the Skill tool brought you here: this page has none of its files. Never search the computer for them, a search may find an older version. The creator's own message is the request, word for word; the arguments may be a shortened copy of it.

- «أسبوع» or `week` plans the next seven days; «شهر» or `month` (the default) plans the coming calendar month. With no brand profile, run `brand-setup` first for the pillars and the posting rhythm.
- Occasions come from `scripts/calendar.py` only; never work out a date or a Hijri date yourself. Hijri dates are flagged ±1 day: tell the user to confirm after the official announcement.
- Build the plan with `scripts/plan.py new`, lint it with `plan.py lint`, then show one Arabic line per slot. The file is `plan-YYYY-MM.json`.
- «اعمله دلوقتي» or «اعمل بوست الخانة 3» starts `carousel-create` on that slot. For the posts of the whole week use `/carousel-studio:week`.

Same thing in plain words: «خطة الأسبوع» · «خطة الشهر» · «إيه المناسبات الجاية؟» · «أفكار محتوى» · "plan my content".
