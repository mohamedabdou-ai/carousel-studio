# Route: manual posting in the Instagram app

The creator posts in Instagram on their own phone. Use the files from the latest export of the approved design.

## Before the steps
- **Claude Code.** Start after the creator replies «انشر» to the card from `publish_kit.py card`. The files, in order, are in `publish/3x4/` (the video first when there is one, never the still cover beside it) and the words are `publish/caption.txt`, `publish/alt-text.txt` (one description per line, in posting order, nothing to delete before pasting) and `publish/alt-text-post.txt` (one for the whole post). They are the same bytes the card described.
  Transfer that checked `publish/` folder to the phone, including the caption and alt text. Use those files for this post.
- **Claude app or Cowork.** On the phone, tap «احفظ في الصور» to save the slides to Photos, or save and unzip the Studio kit ZIP and use its `3x4/` files. Select the slides in order. The kit includes `caption.txt` and the per-slide descriptions in `alt-text.txt`. Read each description against its slide. The creator posts directly, with no card.
- The creator signs in to Instagram themself.

## The steps, one message each, in the creator's dialect
1. Start a new post and choose multiple files. Tap the cover first (video or still, only once), then the remaining slides in order. For a Claude Code handoff, follow the order on the card. Keep 3:4 if the app offers a crop control or another ratio: Instagram crops every item to the first one's ratio.
2. Paste the caption from `caption.txt` (the first line shows before «المزيد»; at most five hashtags, already at the end).
3. In the advanced settings write the alt text of each picture from `alt-text.txt`; if the destination takes one description, a checked Claude Code kit also includes `alt-text-post.txt`.
4. If any picture is AI-generated (the posting guide flags it), switch on Instagram's AI label in the advanced settings.
5. If the creator chose a time, schedule the post for that time and time zone. For a checked handoff use the time on the card. Otherwise share.
6. If the creator chose a first comment, paste it after posting. For a checked handoff, use the first comment and keyword shown on the card.

## After
For a Claude Code handoff, ask for the post's address and run `publish_kit.py after`. Give `--live` only what the creator actually showed you: with no live details the line says it could not compare.

## Never
On this manual route, the creator signs in and presses Share. Never request a password, code or key, operate their account, change the saved route or send a second copy. If they choose their connected browser later, follow `browser.md` in Claude Code after «انشر» on a fresh card. If taking over from a stopped browser draft, resume at the unfinished step and check the profile first if a send may have happened.
