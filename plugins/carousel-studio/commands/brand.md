---
description: إعداد البراند وتغيير شكلك الثابت وطريقة النشر · Set up or edit your brand
---

Work on the brand profile with the `brand-setup` skill. Arguments: $ARGUMENTS

Load that skill first with the Skill tool (`carousel-studio:brand-setup`), also when the Skill tool brought you here: this page has none of its files. Never search the computer for them, a search may find an older version. The creator's own message is the request, word for word; the arguments may be a shortened copy of it.

- Read the arguments as words: «جديد» or `new`; «عدّل» or `edit`; «بدّل» or `switch`; «استورد», a file, or `import`.
- `new` starts the six-section setup, dialect first, at most two questions per message. Every section saves as it goes, so «كمّل الإعداد» resumes it.
- `edit` changes one section or value of the current brand; `switch` picks another brand; `import` reads a `brand.json` exported from Brand Home, or a hook bank (Markdown or CSV).
- With no argument: if a brand exists show its capsule and ask what to change; if none exists, start `new`.
- After the six sections ask only the missing standing choices, at most two per message. «عدّي» saves defaults. Finish with Brand Book approval and the three-line close.
- «اعمل هويتي», «غيّر هويتي», «ده شكل بوستاتي», «الشكل ده شكلي» or «ثبّت الشكل ده» go straight to `brand-setup/references/identity.md`. Reuse the existing logo, photos and colours.
- «غيّر طريقة النشر» changes just the route in Claude Code on a computer. Use `carousel-design/references/publish-flow.md`. In the app or Cowork the creator posts by hand and keeps their saved choice.
- Digits default to Western 123; Arabic-Indic is offered only as an opt-in.

Same thing in plain words: «ابدأ» · «براند جديد» · «عدّل البراند» · «ضيف بنك الهوكات» · "set up my brand".
