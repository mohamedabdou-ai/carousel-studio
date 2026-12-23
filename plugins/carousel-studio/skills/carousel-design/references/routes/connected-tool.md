# Route: any connected publishing tool

For a service the creator connected in Claude Code on a computer. For first connection read `connect.md`. The Claude app and Cowork use `manual.md`. The plugin knows nothing about the tool. You read the tool's own descriptions and its live limits, and work from `publish/handoff.json`. This recipe is the skeleton; a route that has its own page (`upload-post.md`) adds the facts that were established for it.

## Before anything leaves
1. `publish_kit.py card` has been shown and the creator answered «انشر» **to this exact card**. A saved route, an earlier yes or a standing instruction is not permission. If anything on the card changes, show it again.
2. The tool is the one in the route (`route.tool`). If it is not connected, say so and give the creator the tool's own way to connect it. Never pick another tool. A read-only account list during connection is allowed before the card.
3. No secret: if the tool needs a key, a token or a password and it is not already set up, stop and tell the creator to put it in the tool's own settings or the host's connector screen. Never ask for it or a sign-in code in chat, never write it to a file, never pass it in a request you build.
4. **Profile and account.** Ask the tool for its own list of profiles or accounts and pick the one in `route.profile`, exactly as the tool spells it. Never invent, guess or normalise a name. If the list does not hold it, or the platform is not connected or needs reconnecting, stop and send the creator to the tool's connect screen; wait for them to say they did it, then list again.

## Fit the handoff to the tool (from the tool's descriptions, not from memory)
- Media: images, a video first, mixed carousel, accepted ratios (3:4 in `files`, 4:5 in `alternates`), file size and count (at most 10). Prefer the primary list; if the tool refuses 3:4, stop and prepare the agreed alternative for a fresh card and «انشر».
- Video as the first item: use it when the tool accepts a video inside a carousel; if it does not, say so and ask whether to post the still cover (`01-cover.png`) instead. Show a new card for a changed cover and wait for «انشر». Never send both.
- Alt text: if the tool takes one, send `altText.whole`; if it takes one per file, send `altText.perFile` in order. Say plainly what stays to be done by hand.
- Caption, hashtags, first comment, AI label and the time with its time zone: send exactly what the card showed, no more.
- A tool that needs files at web addresses cannot read the post folder: it has its own upload step; follow its description for it.
- `route.staging` true (set only when the creator said so): after the yes, prepare it the way the tool calls a draft or a scheduled item first, and ask the creator before making it live. Not set: send it as the card says, once. Uploading files to a hosted tool's media store is part of sending, not staging, and happens only after the yes.

## Sending
- Do each step the tool's description says, in order, once. If the result is unclear, check its status or the profile first. Never send twice. On an error, read the error and tell the creator what it says (a limit, a reconnect, a missing plan).
- Most tools answer at once and finish later. Keep the request identifier and ask for the status at the tool's own interval until it says completed or failed; stop on a state that waits for a person.

## After
As soon as the post is live, get its address from the tool or creator and run `publish_kit.py after --post DIR --brand FILE --url URL --date YYYY-MM-DD` before anything else. Read back the item count, order, kinds and caption where available. Record those details in live.json and repeat `after` with the same URL and `--live live.json`. Tell the creator the result.

## Never
Publish for an account the creator did not name; send a file that is not in `handoff.json`; change the caption «to fit»; skip the alt text silently; send a «test» post, a draft or a validation call before the yes.
