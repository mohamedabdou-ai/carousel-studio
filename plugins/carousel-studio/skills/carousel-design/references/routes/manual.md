# Route: manual posting in the Instagram app

For a creator who posts by hand. The plugin never touches the account: you walk the creator through it on the phone, from the `publish/` folder of the post, after the card and the creator's «انشر».

## Before the steps
- `publish_kit.py card` has been shown and answered. The files, in order, are in `publish/3x4/` (the video first when there is one, never the still cover beside it) and the words are `publish/caption.txt`, `publish/alt-text.txt` (one line per file, in posting order) and `publish/alt-text-post.txt` (one for the whole post). They are the same bytes the card described.
- On a phone: say that the files must be saved to the phone first (the Studio's «احفظ في الصور» or the ZIP). Do not ask for a password, a code or a key; the creator signs in to Instagram themself.
- **Which alt text:** the one in `publish/` (`alt-text.txt`, `alt-text-post.txt`), written from the final render. The kit's own `alt-text.txt` and the alt step of the kit's `posting-guide.md` still carry the caption pack's earlier draft: do not send the creator to them, and say so if they ask why the guide inside the kit points there.

## The steps, one message each, in the creator's dialect
1. New post, then select several files; tap them in the order of the list on the card (cover first). Keep 3:4 if the app offers a crop control or another ratio: Instagram crops every item to the first one's ratio.
2. Paste the caption from `caption.txt` (the first line shows before «المزيد»; at most five hashtags, already at the end).
3. In the advanced settings write the alt text of each picture from `alt-text.txt`; if the creator prefers one, use `alt-text-post.txt`.
4. If any picture is AI-generated (`aiLabel: true` in the handoff), switch on Instagram's AI label in the advanced settings.
5. A scheduled time: Instagram's own scheduling in the same screen, with the time and time zone from the card. Otherwise share.
6. First comment and the comment keyword, if the card has them, go in as the first comment right after posting.

## After
Ask for the post's address (or the creator's screenshot of the posted carousel) and run `publish_kit.py after`. Give `--live` only what the creator actually showed you: with no live details the line says it could not compare.

## Never
Offer to post for the creator, drive the app with computer control, or open a login screen. If something is unclear on the screen, say what you see and let the creator decide.
