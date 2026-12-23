# From the creator’s browser

Use Claude Code on a computer with a browser tool the creator connected, such as Claude in Chrome or the app’s own browser. In the Claude app or Cowork use `manual.md` for this post and keep the saved choice. The plugin’s scripts publish nothing.

## Before opening the platform
1. Wait for «انشر» on this exact card. For a delivery card the main conversation must also have recorded approval and checked the same code. Follow the card’s account, limits, files and words in `publish/handoff.json`. One post, one platform. Instagram unless the creator named TikTok. If the card names another destination or a future time, leave posting to the creator. Do not start a timer.
2. Open the platform in the creator’s browser. A sign-in form means stop. Ask the creator to sign in themselves and wait for them to hand back control. Leave any human check to them. A warning, a rate limit or an “unusual activity” page ends the job for the day. Say what appeared and that you stopped.
3. Read the signed-in account from the profile menu (الملف الشخصي / Profile). Compare it with `route.profile` after dropping the leading @. If different, stop and give both names. Never switch accounts yourself. If you cannot verify the account, stop before uploading.

## Instagram
1. Start a new post (إنشاء / Create → منشور / Post). Use the dialog’s file input (تحديد من الكمبيوتر / Select from computer) once for **all** the files in `publish/3x4/`, in card order, at most 10. Put the moving cover first when present. Never add its poster beside it.
2. Set the crop (اقتصاص / Crop) to **أصلي / Original**. Confirm the thumbnails in order. Go forward twice (التالي / Next, then التالي / Next). Switch off every extra destination (مشاركة أيضًا على / Also share to).
3. Click inside the caption box (اكتب شرحًا / Write a caption). Paste `caption.text` exactly, including line breaks and hashtags, once. Click the dialog title to close hashtag suggestions. Never press Escape inside the dialog. It discards the post.
4. Open إمكانية الوصول / Accessibility. Add one نص بديل / Alt text per slide from `altText.perFile`, in order. Turn on the AI label (تصنيف الذكاء الاصطناعي / AI label) only when `aiLabel` is true.
5. Read back the count, first item and its kind, order, account and full caption from the screen. Compare with the handoff. Only on a match, press مشاركة / Share once.

## TikTok only when named
Use the photo upload page in TikTok Studio (تحميل الصور / Upload photos). Choose still pictures only, in card order. The still poster replaces any moving cover. Use the cover hook for العنوان / Title, at most 90 characters, and the exact caption for الوصف / Description. Set مَن يمكنه المشاهدة / Who can watch to الجميع / Everyone. Verify the files, account, title, visibility and description against this post before pressing نشر / Post once.

## Finish or stop
- Wait for the platform’s own success message. As soon as the post is live, get its address and run `publish_kit.py after --post DIR --brand FILE --url URL --date YYYY-MM-DD` before anything else. Open it and check count, order, cover and caption. Repeat `after` for that URL with `--live LIVE` for observed details. Only then add a first comment if its exact text was on the card. Report any difference and give the creator the link. If something cannot be verified, say so and omit the unavailable evidence.
- If the page closed or no success message appeared, **look at the profile first**. Open a matching post and verify it. If still uncertain, report that uncertainty and stop. Never retry the send.
- If a control is missing or looks different, leave the draft open. Tell the creator where you stopped and give the remaining steps from `manual.md` in their dialect, starting at that point. Never guess a control or suggest a second send.

## Never
Never type, request or store a password, code, phone number, key, cookie or session data. Never solve a human check. Never press twice. One post per «انشر». No queue, loop, likes, comments, follows or messages. The sole exception is the first comment printed on the card.
