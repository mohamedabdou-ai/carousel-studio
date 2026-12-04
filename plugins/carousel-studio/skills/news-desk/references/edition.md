# Preparing an issue

Use the host's current date for the audience, including when the workspace clock is in another timezone. Search in the niche and its pillars, in Arabic or in the publisher's language. Give the official changelog, announcement or release note first look. Follow a search result to the dated entry. On rolling pages use the date of that particular announcement. A new footer year, a new article about an old release, a roadmap entry or a mention in a list cannot date a launch.

Check the verb and scope against the source. A preview, a waitlist and general availability mean different things. Keep country restrictions, units, comparison bases and eligibility with the claim. Read the underlying source before treating a secondary report as confirmation. A third-party page can support what it actually reports. If availability or the claim remains uncertain, attribute it in the headline, both relevance lines and hook as appropriate. A pasted dated passage with its URL can support an explicitly unverified lead if the host cannot inspect the original. Discard a snippet or undated paste.

## Editor's file

The workspace issue lives at `brands/<slug>/news/YYYY-MM-DD/`; a host with temporary storage uses a session folder. Keep the source notes here. An issue is an object with an `items` array in strongest-first editorial order. Keep the most direct source when several outlets describe one change.

| Key per item | What to put there |
|---|---|
| `storyId`, `headline` | A kebab-case key for the underlying event across outlets, and a short headline written for this audience. |
| `why` | Exactly two strings. Say whose work changes, then the decision or action this affects. |
| `source` | `url` of the opened entry, exact `title`, page `date` as YYYY-MM-DD, `kind` of `official` or `third-party`, and a short verbatim `excerpt` supporting the change and figures. Keep this excerpt for the writer. |
| `verification`, `verificationNote` | `verified` after checking the original, or `unverified` with a specific Arabic note naming the unresolved point. Official authorship alone establishes no claim. |
| `hook` | `text` in the post dialect, Studio `family` code and readable Arabic `familyLabel`. For example, P6 is a specific question. Use the brand's evidenced family priorities and rotate recent hooks. |

Rank first by how directly the change affects the audience and its countries, then by the strength of the source and the new action a reader could take. Use the most recent publication to break a tie. The builder features the first three **verified** items in that order and puts unverified leads in their own section. If 1–7 eligible stories remain after checking, supply the top-level Arabic `shortfall` explaining the smaller issue. With none, give the reason and request dated sources. Leave `shortfall` out of a full issue.

## Build and deliver

```text
python <news-desk>/scripts/validate_items.py ISSUE/items.json
python <news-desk>/scripts/build_news.py --items ISSUE/items.json --brand brand.json --out ISSUE/news.html
```

Both commands accept `--today YYYY-MM-DD` for the audience's issue day and `--format json`. The schema is `data/items.schema.json`. Validation checks shape, distinct stories, usable links and the calendar window (age 0–3 days inclusive). The editor is responsible for the evidence. Without a saved profile omit `--brand` for the neutral palette. Use workspace files or return the temporary HTML as a downloadable file when the host has no durable workspace.

Publish the built HTML through the host's Artifact tool when present. Give the actual link after success. If publication is unavailable or fails, give the file path. The page embeds its display text and colours. It loads no fonts, images or scripts from the web. When clipboard access is blocked, «نص الطلب» exposes selectable text.

The copied request works in a new conversation: `اعملي كاروسيل عن: <headline> (المصدر: <url>)`. An unverified card also carries its caveat and an instruction to check the page. The selected URL is the input to the normal fast lane's `brief.md`. Use the checked excerpt as source material; refresh the evidence if the user returns later. The hook is a candidate for checkpoint A. No item from the rest of the issue is carried into the post.
