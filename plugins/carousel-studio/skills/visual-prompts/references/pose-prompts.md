# Creator pose prompts (Presence)

For a pose of the creator's own pose library (`arms-crossed`, `presenting`, `pointing`, `thinking`, `talking`) that is missing and that the creator said yes to. Everything in `SKILL.md` applies: consent per generation, no keys in chat, only the creator's own photos go to the tool, AI declared.

## What is sent
The creator's own photos only: two or three of the poses already in the library (the clearest face, different angles) as reference images, never a stranger's photo. Say once that the photos and the prompt go to the connected provider and use credits from the creator's account. A tool that takes no reference image cannot keep the person's likeness: say so in one line and stop; do not generate a look-alike from words.

## The prompt card
The creator says yes to each pose separately and every time a pose is generated: a yes to one pose is not a yes to the next, and not to a second try after a rejected result unless the creator said so.

Write it in English for the tool (most image tools follow it best); keep the card in `spec.ext.visualPrompts` and the creator's words for the pose in the chat.

```
Photograph of the same person as in the reference photos. Keep the face, hair, facial hair, glasses, skin tone, age and body exactly as the
reference photos show them: do not change, beautify, slim or age anything. Same clothing family and the same soft front light as the
reference photos. Waist-up, facing the camera, head and hands fully inside the frame, face about 22% of the frame height, eyes looking
<direction>. Pose: <pose by meaning>. Plain uniform light-grey background, no objects, no shadow on the background, clean edges around
the hair and hands so the person can be cut out. No text, no letters, no logo, no watermark.
```
The plugin never describes the person: every feature comes from the reference photos, for any creator. Do not add words such as a gender, a beard or glasses to the card.
Fill `<direction>` and `<pose by meaning>` from this table; never name another person and never write a pose id into the prompt.

| Pose | By meaning |
|---|---|
| `presenting` | one open palm offered to the viewer at chest height, calm friendly face, mid-sentence |
| `pointing` | one index finger pointing to the side of the frame at shoulder height, eyes toward where the finger points |
| `thinking` | one hand at the chin, eyebrows slightly raised, eyes up and to the side |
| `arms-crossed` | arms crossed on the chest, relaxed confident face |
| `talking` | both hands low and loose, mouth slightly open as if speaking, looking at the viewer |

Match the creator's own clothes: describe what the reference photos show, in plain words, not a new outfit. A cut-out looks best on a plain background: ask for the same background colour across the poses of one library.

## The creator decides
1. Open the result yourself first: reject a result with any letter, logo, watermark, a changed face, extra fingers or cut-off hands and regenerate (up to three times, each with the creator's yes already given for this pose).
2. Show the creator the picture. Ask once, in plain words, whether it is them. A «لأ» discards it; only «أيوه، ده أنا» keeps it. Never save a result the creator has not seen.
3. Cut-out: a tool that removes backgrounds may be used with the creator's yes; otherwise the framed original is used.
4. Save with `brand_io.py pose-add --slug S --pose NAME --file RESULT --generated --creator-confirmed` (the second flag only after step 2; add `--face x,y,w,h` when the face rectangle is known). It goes through the same preparation as an uploaded photo; the Studio then runs the same face check (`D2.presenter-face`) on every slide that shows it.
5. The pose is recorded as generated in the brand; its asset is `aiGenerated: true`, so the posting guide asks the creator to switch on Instagram's AI label.
