# Chat display

Arabic mixed with English can scramble in some chat clients (the desktop app has an open bug for mixed-direction text). The reliable way to read Arabic copy is the **Studio**, where the text is set by the engine with every Latin run isolated. So: the copy itself is reviewed in the Studio; chat carries short messages, built so they survive a client that gets bidi wrong.

Name things the way `data/glossary.json` does, in chat and in the Studio alike: «كتاب البراند» (the Brand Book), «الستايل», «الكابشن» (never «التعليق»), «شريحة» / «شرائح» in simplified MSA, otherwise «سلايد» as a masculine noun («السلايد الثاني»), and Instagram in Latin letters.

## One message
Use `delivery.py` for topics and supplied material. Keep the single lead for both quoted headlines. Arabic framing or a continuation line may be needed around Latin names. Send the verbatim card, or the caption only with `--no-card`. Attach the sheet and moving cover locally. Only an explicit cover stop shows three rendered options first. Use the brand’s digits throughout.

## What goes where in other lanes
| In chat | In the Studio (except the exact publishing card) |
|---|---|
| the angle list (checkpoint 1), short questions, status lines, the link, the «ليه؟» tip | slide copy, hook text, the caption, per-slide captions, alt text |

Legacy team fast checkpoint A is one message with three **rendered** covers that already fit (one shock cover) and the style sheet; no pasted hook list. Lock hook/style on the creator's choice, or state the choice after «زي ما تشوف», before design/pictures. Checkpoint B/ready Design follow QA's veto check and a fresh Creative Director review. `اللجنة: لم تُشغَّل` when absent; no invented votes. After approval, record memory and hook history and deliver the kit. In Claude Code on a computer use the onboarding route. The one-message delivery includes the exact `publish_kit.py card --for-approval` text before approval. Keep its code private. Only «انشر» on this exact card allows the main conversation to proceed after approvals and `--same CODE`. The app and Cowork use manual files.

If the user asks to see a hook or a slide in chat, give **one** line, formatted by the rules below, and point to the Studio for the rest. Never paste a whole script or repeat the caption outside the publishing card.

## Rules for every chat line
1. **Start with Arabic.** The first strong character decides the direction of the whole line. A line that starts with a Latin letter becomes left-to-right and the Arabic after it falls apart. A leading list number is fine: `1) …`, then Arabic.
2. **At most one Latin run per line**, and **never at either edge of the line.** Put an Arabic word before and after a name: «أداة Claude دي» · «بتفتح Notion وتبدأ». If a line would end on a Latin name, add a closing Arabic word («…مع Canva ده») or move the name inward.
3. **Never two Latin names side by side**, never a Latin run next to a number with a unit. Split them with an Arabic word, or give one of them its own line inside quotes «».
4. **Western digits** (one system per message), and a number sits next to its Arabic noun: «5 ساعات».
5. **Arabic punctuation** (، ؛ ؟) and «…». Never put a comma, question mark or full stop after a Latin run at the end of a line (it jumps to the wrong side): finish the sentence with an Arabic word first.
6. **No tables, no code fences, no markdown headings** for Arabic content in chat. Short numbered lines and plain sentences only. Bold only a few Arabic words, never a Latin name.
7. **No invisible direction marks.** Do not insert U+200E or U+200F to fix a line; rewrite the line instead.
8. **Links go on their own line**, after an Arabic sentence, never inside one.
9. **Short.** Two or three lines per message plus the numbered list when there is one. At most two questions per message.
10. **Speak in the user's `uiDialect`**; the post's dialect can differ. English users get English lines with the same structure.

## The checkpoint-1 list (template)
```
لقيت 5 زوايا للموضوع ده، اختار رقم:

1) أدوات ببلاش بتعمل شغل المدفوعة — حفظ — المقارنة بتتحفظ أكتر من غيرها
2) الغلطة اللي بتضيّع الكابشن — حفظ — كل واحد وقع فيها
…

رأيي: رقم 1، لأنها الأقرب لهدفك وسهل تثبتها.
لهجة تانية للبوست ده؟ قول «خليجي» أو «شامي» أو «فصحى».
ليه؟ بنبدأ بالزاوية لأن…
```
Line shapes: `{n}) {angle title} — {intent tag} — {why}`; intent tags: حفظ، إرسال، وصول، بيع. A title that contains a Latin name keeps it inside (never first or last word), for example «أدوات Canva ببلاش».

## Before you send a line
Read the first and last character. If either is Latin, or a digit that follows Latin text, rewrite the line. Count the Latin runs. If the line has a link, move the link to its own line.
