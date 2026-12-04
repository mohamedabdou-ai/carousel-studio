# Route: Meta Business Suite

For a creator who posts or schedules from Meta's own web composer. **You guide; the creator does every step in their own browser.** You never drive the page, press a button, sign in or hold a session. The screens and their labels change, and what is in front of the creator wins over anything written here: if they tell you a button is named differently or is missing, believe them and adapt.

## What the creator needs ready
- The card has been shown and the creator answered «انشر» to it.
- The files saved on the computer or phone they post from: the images in `publish/3x4/` in the order on the card (the video first when there is one); `publish/4x5/` only if the composer refuses the 3:4 images.
- The caption (`publish/caption.txt`), the alt texts (`publish/alt-text.txt` one description per line in posting order, `publish/alt-text-post.txt` for the whole post), and the time with its time zone if the card has one.
- To be signed in already, to the account on the card. Never ask for a password, a code or a token.

## The order of their steps, as a list for them
1. Start a new post and choose the account on the card; read its name aloud to them and ask them to confirm.
2. Add the files in the card's order.
3. Paste the caption.
4. Add the alt text wherever the composer offers it; if it offers none, say so and tell them to add it in the Instagram app after posting.
5. The AI label, if the handoff says `aiLabel: true`.
6. The time: now, or the scheduled time and zone on the card, and ask them to check that the composer shows the same zone.
7. Look at the composer's own preview and decide whether to press its final button. That decision is theirs.

## After
Ask for the address of the post (or a screenshot of it) and run `publish_kit.py after`. Give `--live` only what they actually showed you.

## Never
Choose an account, page or platform they did not name, add a Facebook page «as a bonus», or act on the page in their place.
