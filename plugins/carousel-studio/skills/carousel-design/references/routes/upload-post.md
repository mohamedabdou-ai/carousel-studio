# Route: Upload-Post

This page adds only what the owner's own live post established to the generic recipe (`connected-tool.md`, read it first). Upload-Post is a third-party posting service the creator connected; its own descriptions at the time of use are the authority for everything else here, and where they differ from this page they win.

## What was established
- **The profile name comes from the tool's own list of profiles.** It is never invented, guessed or typed from memory. Use the profile the creator named in the route, spelled as the list spells it.
- **A cover MP4 works as the first item of a carousel.** Put the video first in the ordered media of the post, before the images.
- **The tool takes one alt text.** Send `altText.whole`; the per-file texts in `altText.perFile` stay with the creator to add in the app afterwards, and you say so before the yes.
- **Uploads are asynchronous and their status is polled.** Creating the post returns an identifier; ask the tool for its status at the interval its own description gives, until it says it finished or failed.

## Everything else: the tool's own descriptions at the time of use
How files reach the service, what a failed step allows you to retry, plan limits and upgrade messages, how a schedule is expressed, and what a draft or scheduled item is called are read from the tool then, never from this page. Report any refusal to the creator in the tool's own words and its own next step.

## Steps
1. The creator has answered «انشر» to the card for exactly these files.
2. Read the tool's descriptions. Take the profile from its list of profiles.
3. Send the files of `handoff.files` in order (the video first), the caption as it is on the card, the whole-post alt text, the AI label if `aiLabel` is true, and the schedule if the card has one (time with its offset and time zone). Follow `route.staging` as `connected-tool.md` says.
4. Poll the status as described above. When it finished, take the address of the post and run `publish_kit.py after` with what the tool reports.
5. Offer the per-file alt texts for the creator to add in the app.

## Never
Send files, stage a draft or validate a post before «انشر» on its card. Never take a password, code or key, add an unnamed platform or reuse an old upload. Setup may list accounts read-only as described in `connect.md`.
