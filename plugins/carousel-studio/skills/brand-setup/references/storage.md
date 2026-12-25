# Where the profile lives

`brand.json` is the one source of truth for a brand. Where it is kept depends on the surface,
because the Claude app has no persistent disk. This file also covers multi-brand work, privacy
and migration.

## 1. Lookup order (every skill, at the start of a task)
1. A `brand.json` the user attached to the conversation.
2. The brand capsule in the Project's files (a short text block, section 3). It names the brand, the dialect and the Brand Home address.
3. Read the whole private **Brand Home** page (`Artifact read`). In carousel-design run `extract_spec.py PAGE --kind brand --out brands/<slug>/brand.json`. This restores the profile and, when present, its matching `identity/` files from `cs-identity`.
4. The workspace folder (`brands/<slug>/brand.json`), in Claude Code and in Cowork with a mounted folder.
5. Nothing found: offer the onboarding (`/brand new`). Never write posts for an unknown brand without saying so; the fast mode may use neutral defaults and flag them.

## 2. Canonical copy per surface
| Surface | Canonical `brand.json` | Also keep |
|---|---|---|
| **Claude app** (web, desktop, phone) | private **Brand Home** page (`cs-brand` and `cs-identity`) | one Project per brand holding the capsule; for an agency, one Project per client |
| **Cowork** | private Brand Home page, same address | workspace copy in `brands/<slug>/` |
| **Claude Code** | `${user_config.workspace_dir}/brands/<slug>/brand.json` (default `~/CarouselStudio`; `CS_WORKSPACE` overrides; pass `--dir` to the scripts) | Brand Home page when published |

In the Claude app the working copy lives in a scratch folder for the session
(`brand_io.py --dir <scratch>`); the **published Brand Home is the durable copy**. After any change:
validate, rebuild with carousel-design `build_studio.py --brand-home --brand brand.json`, republish
to the **same address**, and tell the user to replace the capsule in the Project files. If the page
cannot be published on this surface, keep `brand.json` itself as the Project file and say that
large profiles may not fit.

Workspace layout:
```
brands/<slug>/brand.json          the profile
brands/<slug>/identity/           approved look and its pictures
brands/<slug>/assets/             logo, photos, uploaded fonts (user-supplied fonts stay here)
brands/<slug>/assets/presenter/v1/p-<digest>.webp   prepared creator images
brands/<slug>/hooks/<pack>.ar.json   brand-private hook pack(s), plus <pack>.en.json
brands/<slug>/plans/ ideas.json   written by content-plan
brands/<slug>/posts/<spec-id>/    written by carousel-create and carousel-design
.default                          the default brand slug (brand_io.py use)
```

## 3. The capsule
At most 1,500 bytes; produced by `brand_io.py capsule`. Format and use are in `brand-book.md`
section 4. It is regenerated after every change that touches dialect, digits, swipe cue, voice,
palette, fonts, preset or the Brand Home address, and it is the thing the user pastes into a new Project.

The optional `voice.dialectStrength` is stored in this same profile, not in `ext`. `brand_io.py set --slug S --path voice.dialectStrength --value light` (or `full`) saves it; `capsule` repeats an explicit value. An absent value is never migrated or defaulted.

## 4. Multi-brand
- One profile per brand, creator or client (`kind`). The UX is tuned for one brand: with a single brand every command assumes it; with more, ask "أي براند؟" unless a default is set (`brand_io.py use`) or the conversation already names one.
- Switching brands changes the dialect, digits, swipe cue, voice, look and hook pack together; say which brand you are working on at the top of a drafting session.
- Never copy words, hooks, proof points or photos from one client's profile into another's. The hook pack, voice samples and references of a client stay in that client's folder or Project.
- A hook bank that mixes the owner's own lines with client copy is split on import (`import_hooks.py` leaves client sections out unless asked).

## 5. Privacy and safety
- **Data minimisation.** The profile holds a persona (an aggregate description), never the name, phone, e-mail or photo of a real person other than the user. Strip such details from pasted captions and FAQs before saving (data-protection rules in several Arab countries restrict storing personal data, including cross-border).
- **No secrets.** Never store keys, tokens, passwords or card details. If pasted, do not use or echo them: keep keys in the connector's own settings, never in chat.
- **Fonts and assets.** Registry fonts are OFL. A font the user uploads is recorded by asset id with `license: user-supplied`, stays in their workspace or Brand Home, and is never embedded in an exported source file; the logo's data URI is at most 60 KB.
- **Local scripts.** No script here publishes. The only thing that leaves is the plugin's own report, which holds nothing from the profile (`PRIVACY.md`). Analytics connectors are read only after an explicit yes (`TL-03`), and what they return is stored in the user's own profile only.
- **Standing answers.** `ext.identityChoice` records `kit`, `posts` or `later`. `ext.identity` points to the approved look. Only use the identity commands in `identity.md` to change it. Keep `ext.styleChoice` and `ext.savedLook` from older brands. Reuse the existing logo, photos and palette. `locale` keeps dialect and digits. `ext.coverKind`, `ext.logoChoice`, `ext.ctaKind` and `ext.firstComment` keep the remaining choices.
- **Publishing.** `ext.publish` mirrors `ext.publishRoute.kind` exactly, including `browser`. The plain string wins on disagreement. Use `publish_kit.py route` only. Store the displayed browser profile without @ or the service’s listed profile. Keep credentials, cookies and session data out. A stored route grants no permission. Only «انشر» on the exact card allows the assistant to act in Claude Code on a computer.
- **Upgrade.** `brand_io.py whats-new --slug S` says once what the brand has not heard and keeps it in `ext.seen`. Apply missing defaults silently. In the app or Cowork pass `--host app` or `--host cowork` to both questions and upgrade. Keep any saved route unchanged and use manual steps locally. Rebuild the private Brand Home after every change so the look, answers and seen stamp persist there.

## 6. Migration and recovery
- `brand_io.py migrate --slug S` upgrades older files to `schemaVersion` 1 (the pre-contract draft shape: snake_case tone keys, user fonts as objects, underscore metrics). A file from a newer plugin than the one installed is refused.
- `brand_io.py import --file brand.json [--overwrite]` brings in a profile exported from Brand Home or from another machine; without `--overwrite` an existing slug is a conflict (exit 75).
- Every write is atomic (temp file then rename) and is validated first; an invalid change is refused, so a `brand.json` never ends half-written.
- To back up, copy the `brands/<slug>/` folder or export the Brand Home page; to move a brand to a new workspace, copy the folder and run `validate`.

### Reusing presenter photos

The optional `visual.presenter` block has `version: 1`, an optional `avatarAssetId`, a frequency and up to five named poses. Its normal frequency is `every-fitting`. Choose `cover-closing` for the cover and final slide or `cover-only` for the opening.

```sh
python brand_io.py pose-add --dir ROOT --slug S --pose avatar --file avatar.jpg
python brand_io.py pose-add --dir ROOT --slug S --pose presenting --file open-palm.png
python brand_io.py pose-list --dir ROOT --slug S --format json
python brand_io.py pose-frequency --dir ROOT --slug S --frequency cover-closing
python brand_io.py pose-remove --dir ROOT --slug S --pose presenting
```

`pose-add` accepts one local PNG, JPEG or WebP. The local Chromium image helper (the same preparation used by the design skill) fits a pose within 960 px or an avatar within 192 px and strips source metadata. A photo with transparency yields two files under `cutoutByFadeEdge.left` and `.right`, named for the physical edge that fades into the text. A photo with a background yields a `portraitAssetId` for framed layouts. `--framed` explicitly chooses the portrait version. For an off-centre face, the optional `--face x,y,w,h` records its source rectangle as fractions of the image. Set `CS_CHROME` to the installed browser executable when needed.

File IDs contain a digest of the prepared pixels' WebP file. The profile stores IDs, and the source stays with its creator. Re-adding a role replaces that role. Removing a role retires its unshared derivatives after the profile is saved. To move this reusable library, copy `brand.json` **and** `assets/presenter/v1/` together. A new Presence Post Studio embeds the available images in `spec.assets` and carries the brand snapshot. A saved Studio or source kit therefore retains its images when the creator later changes the brand folder. The original post inputs remain authoring files.

## 7. The creative team's memory
`creativeMemory[]` in `brand.json` is what the Creative Director reads at the start of every post and writes at the end of it. It keeps the last 30 approved posts, newest last, and it is outside the brand snapshot hash, so remembering a post never makes the earlier posts look stale.

| Field | Meaning |
|---|---|
| `postId`, `date`, `idea` | required: the post, the day, the big idea in one sentence |
| `hook` | the winning cover text, so the next cover does not echo it |
| `family`, `move`, `pitch` | the hook family, the creative move (ten fixed ids) and which pitch direction won (`safe`, `bold`, `merged`) |
| `preset`, `motion`, `intent`, `cta` | the style, the cover's motion recipe, the goal and the call-to-action kind |
| `panel` | the audience panel's result: `stops` (0 to 3), `depth` and `slides` (a structured gut check, never analytics) |
| `verdict` | `ship`, `revised` or `killed` (a killed angle is kept with its reason in `rejected`, so it is not offered again) |
| `series`, `loved`, `rejected` | the series the post belongs to; what the creator loved; what the creator turned down |

Commands: `brand_io.py remember --slug S --json ENTRY` (or `--file F`) appends one entry, replaces an earlier entry of the same `postId`, fills a missing `date`, validates against the schema and keeps the last 30. `brand_io.py memory --slug S` prints what the director reads: the recent posts, the hook families of the last two posts to avoid, the values to rest (move, recipe, preset and intent used by both of the last two posts), the call-to-action kinds of the last two posts to avoid, the last five covers, the creator's pitch habit (`safe` or `bold` when chosen in 3 of the last 4), the open series, the killed ideas, and what was loved or rejected. Brand Home's team tab shows the same memory to the creator, newest first, with the values the team will rest next time. In the Claude app the memory travels inside the published Brand Home like the rest of the profile.

For `brand_io.py remember --slug S --json ENTRY` (or `--file F`), `move` is exactly `big-number`, `enemy`, `reveal`, `mirror`, `before-after`, `cheat-sheet`, `insider-leak`, `confession`, `free-vs-paid`, `countdown`; `verdict` is `ship`, `revised` or `killed`. These are case-sensitive IDs, not free text. `remember --help` prints the same schema values.
