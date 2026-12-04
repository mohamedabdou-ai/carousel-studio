# Route: Meta Business Suite

For a creator who schedules or posts from Meta's web composer for Instagram and Facebook pages. The plugin does not drive it; you guide the creator in their own browser, from `publish/`, after the card and the creator's «انشر». Screens and labels change, so read what the creator actually sees and trust it over this page; say so when it differs.

## Before
- The card has been shown and answered. The platforms are the ones the creator named, usually Instagram only: do not add a Facebook page to the same post unless the creator asked.
- The creator is already signed in and is looking at the right account. Never ask for a password, a code or an access token, and never offer to sign in for them.

## Steps
1. Start a new post in the suite's composer and choose the Instagram account on the card. Confirm the account name out loud with the creator before anything is attached.
2. Add the files from `publish/3x4/` in the order on the card (the video first when there is one). If the composer offers a crop or a different ratio, keep the original ratio; if it only accepts 4:5, use `publish/4x5/` in the same order and tell the creator the difference in one line.
3. Paste the caption from `publish/caption.txt`. Hashtags are already at the end.
4. Alt text: the composer has a per-picture alt text field in its edit view for each image; fill each one from `publish/alt-text.txt`, or tell the creator that videos get none. If the composer shows no alt text field, say so and put it on the post afterwards in the app.
5. Set the AI label if the handoff says `aiLabel: true`.
6. Timing: now, or the scheduled time and time zone shown on the card. Check that the composer shows the same zone.
7. Show the creator the composer's own preview and let them press the final button themself, or wait for their word and then say what you did. Do not press anything the creator has not asked for.

## After
Get the post's address from the creator (or from the page's list of published posts, shown by the creator) and run `publish_kit.py after`.

## Never
Choose a page, account or platform the creator did not name, post to Facebook «as a bonus», or use a session you were not given.
