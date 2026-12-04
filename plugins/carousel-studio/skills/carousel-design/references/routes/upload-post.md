# Route: Upload-Post

This page adds what a real, live carousel taught us to the generic recipe (`connected-tool.md`, read it first). Upload-Post is a hosted posting service the creator connects in the app or in Claude Code; it is a third party with its own terms and plans. The facts below come from the owner's own published post; the tool's live descriptions win if they differ.

## What was established
- **The profile name comes from the tool.** Ask the tool for its list of profiles, with the platform filter for Instagram, and use the profile the creator named in the route, spelled as the list spells it. Profiles whose Instagram shows as needing reconnecting are not used. Never type a profile name from memory or invent one. A new account may have no profile: send the creator to the tool's connect link and wait.
- **A cover video works as the first item of a carousel.** Stage the MP4 as a video and put it first in the ordered list of media, before the images. Do not assume the service takes images only.
- **One alt text.** The service takes a single alt text for the post: send `altText.whole`. The per-file texts in `altText.perFile` stay with the creator to add in the app afterwards; say so before the yes (the card already shows the whole-post alt).
- **The service is hosted, so it cannot read local files.** Each file goes through the tool's own media upload step (ask for an upload address, send the file's bytes to it with the same content type, then mark the upload complete), and the carousel is then created from the returned media addresses in posting order. If one upload step fails for a moment, retrying that step alone is fine; do not start the post over.
- **Posting is asynchronous.** The create call returns a request identifier. Ask for the status about every ten seconds, for up to roughly fifteen minutes, until it says completed or failed (or waits for approval, which is a person's step: stop). A carousel took about two minutes.
- **Plan limits.** Free plans cap uploads per month. If the tool refuses with an upgrade message, relay its next step and link and do not retry as is.

## Steps
1. The card has been answered with «انشر».
2. Profile from the tool's list (above); confirm the Instagram platform is connected.
3. Upload the files of `handoff.files` in order (the video first), each through the media upload step.
4. Create the carousel with the returned addresses in the same order, the caption from the card as it is, the alt text (whole), the AI label if `aiLabel` is true, and the schedule if the card has one (time with its offset and time zone). If `route.staging` is true, use the tool's draft or scheduled option and ask the creator before it goes live.
5. Poll the status; when completed, take the post's address and run `publish_kit.py after` (`live.json` from what the tool reports: count, kinds, caption).
6. Offer the per-file alt texts for the creator to add in the app.

## Never
Call the tool before the yes, including to list profiles «to prepare»; send a key through chat; add a platform the creator did not name; reuse an old upload for a new kit.
