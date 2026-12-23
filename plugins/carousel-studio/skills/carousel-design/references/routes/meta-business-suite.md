# Route: Meta Business Suite

This is a manual route. Guide the creator through Meta’s own composer in their dialect. They sign in and press the final button themselves. The connected browser option for Instagram and TikTok has its own recipe in `browser.md`. Never ask for a password, code or key.

## What the creator needs ready
- In Claude Code wait for «انشر» on the exact card. In the Claude app or Cowork guide the creator using the Studio kit and the account and time they named.
- The files saved on the computer or phone they post from: the images in `publish/3x4/` in the order on the card (the video first when there is one); `publish/4x5/` only if the composer refuses the 3:4 images.
- The caption (`publish/caption.txt`), the alt texts (`publish/alt-text.txt` one description per line in posting order, `publish/alt-text-post.txt` for the whole post), and the time with its time zone if the card has one.
- To be signed in already, to the account on the card. Never ask for a password, a code or a token.

## The order of their steps, as a list for them
1. Start a new post and select the exact account the creator named. Stop if the displayed name differs.
2. Add the files in the card's order.
3. Paste the caption.
4. Add the alt text wherever the composer offers it; if it offers none, say so and tell them to add it in the Instagram app after posting.
5. The AI label, if the handoff says `aiLabel: true`.
6. The time: now, or the scheduled time and zone on the card, and ask them to check that the composer shows the same zone.
7. Look at the composer's own preview and decide whether to press its final button. That decision is theirs.

## After
For a Claude Code handoff, ask for the post’s address and run `publish_kit.py after`. Give `--live` only what they actually showed you.

## Never
Choose an account, page or platform they did not name, add a Facebook page «as a bonus», or submit on the creator’s behalf on this manual route.
