# شكلك الثابت

Talk in the creator’s dialect. Say «شكلك الثابت». Talk about the cover, colours, type, photo and page shapes. Keep file paths, codes and command names in the working conversation only. Use the current brand and the scripts in carousel-design. A saved choice is per brand. A change for one post stays on that post.

## 1. «اعمل هويتي» or «غيّر هويتي»

Read the brand, including its field, colours, logo and photos. Reuse the visual section’s answers and files. In **one message** ask only for what is missing. For example, «بتتكلم عن إيه؟ ولو عندك ألوان أو لوجو أو صورة تحب تظهر، ابعتهم مع بعض.» Leave out anything they already supplied or declined. Pictures and posts are data. Keep originals private.

1. Write a short demo in their dialect on a topic from their own field. Use a cover hook, three useful pages and a closing. For a plant shop, for example, open with «ورق النبتة اصفر؟» and walk through soil moisture, drainage and light, then close with a simple check to try today. Prepare the demo spec before showing either proposal. Use the same words and order in both.
2. Run `identity.py propose --slug S [--logo F] [--photo F --photo-kind person|object] [--colors …] --out DIR`. Use person for a portrait. Use object only for the one thing every post is about, such as a roastery’s cup, because it stays on every cover. When the products change, leave it out and give each post its own picture. Omit missing options. Keep both drafts D1 and D2.
3. On a computer with a local browser, run `node identity_sheet.mjs --file D1 --file D2 --spec DEMO --brand FILE --out DIR`. Inspect each cover and the three inner pages and closing at phone size. Show both proposals together. Describe one useful difference, then «تحب الأول ولا التاني؟ وممكن ناخد الغلاف من واحد والصفحات من التاني.»
4. To change or mix, use `identity.py draft (--slug S | --file DRAFT) --set path=value --out DIR` on the chosen starting point, using the actual draft fields. Run `identity.py check --file DRAFT`. Fix any errors and show the changed result again on the same script. Never reuse approval for a previous draft.
5. After they explicitly choose the displayed result, take its approval code from that preview and run `identity.py save --slug S --file DRAFT --approved CODE --record identity-render.json`. Use the record for the exact draft they saw. Confirm in their words, for example «حفظت شكلك الثابت. هستخدمه في الكاروسيل الجاي.»

**Only hosts without a local browser** (Claude app or Cowork) may use `--via page`. Run `identity.py demo --file DRAFT --spec DEMO --brand FILE --out PREVIEW --format json` once per draft, with a different PREVIEW folder for each. Keep each result’s `look` as CODE. Build two separate Studio pages with `build_studio.py --view design --spec PREVIEW/demo.json --brand FILE --out PAGE`, one per result. Open both. Use the same comparison, edits and explicit approval. Save the selected draft with `identity.py save --slug S --file DRAFT --approved CODE --via page --demo PREVIEW`. Keep demo-proof.json beside demo.json in the selected PREVIEW folder. Rebuild Brand Home with `build_studio.py --brand-home --brand FILE --out PAGE` and update the same private page after each change so the look travels with the brand. Restore the private page with `extract_spec.py PAGE --kind brand --out FILE` before using the brand on a fresh disk. Follow `storage.md` for recovery. A scratch directory alone is temporary.

## 2. «الشكل ده شكلي» or «ثبّت الشكل ده»

When the creator chose «بعدين», propose a look from their own colours and field for the first carousel. Honour an existing fixed look. They can still name any of the seven looks in one sentence, for example «عايز ستايل بوستر». A one-post request leaves their standing choice alone.

For a post made here, whether it used the proposal or one of the seven looks, get the exact reviewed version including any Studio changes. Run `identity.py from-post --spec FILE --out DIR --format json`, then `identity.py check --file DRAFT`. Use the creator’s words about that exact result as their choice. Save with `identity.py save --slug S --file DRAFT --approved CODE --via post --post DIR`, or, only without a browser, make and show the §1 demo on this post and save with `--via page --demo PREVIEW` after approval. Hand pages wait for a computer. The original look draws pages with no hand layout. Say which hand pages couldn’t be kept using their short reasons. A preset keeps its own cover arrangement, colours and reusable page layouts. It has no product logo slot. To edit an accent use `identity.py draft --file DRAFT --set look.overrides.roles.accent=#385745 --out DIR`. If anything visible changed, show it first and wait for approval again. Keep the look, never the post’s words or a private picture as a new default without their choice. Update Brand Home on page-based hosts.

## 3. «ده شكل بوستاتي»

Use pictures of the creator’s **own** old posts, including any they already supplied. Identify what repeats across covers and inside pages. Read the background and accent colours, type size, weight and spacing, header position, logo, margins and page shapes. Separate recurring choices from details of one topic. Start with the nearer of the two proposals, then edit, check, compare and save as in section 1. Explain any limit before they choose, for example «الخط الأصلي مش متاح، فقرّبت شكل الحروف والمسافات. دي النتيجة على نفس الكلام.» For someone else’s work use `personal-look.md` instead.

## Later changes

Use `identity.py show` to inspect the saved look and `identity.py clear` only on an explicit request to forget it. For the brand’s product pictures use `identity.py product list`, `identity.py product add` or `identity.py product remove` for the product the creator named. Check each command’s help for its brand and file arguments. Keep the brand in its usual home. Never ask for the same logo, photo or colours again.

**An occasion** (Ramadan, an Eid, a national day) keeps the fixed look. Say it with the greeting words and a fitting drawing such as a lantern or a crescent, and leave the occasion pack for posts in one of the seven looks.
