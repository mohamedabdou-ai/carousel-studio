# From the source slides to the Studio

The director passes absolute paths to the active `brand.json`, post folder, `script.md`, `fill.json`, `board.md`, original source and asset files, and the resulting `spec.json` to art and QA. Include the publisher's exact credit line and supplied link when available. The board pairs source page and block with destination slide ID, translated text and asset file or drawing. It records any agreed merges, logo provenance, and the number and wording of the creator's closing tips or prompts. Use the normal one-writer handoff. The following commands belong to the named skills. Replace bracketed paths with the actual locations.

## Ready script and source evidence

The copywriter hands the mapped script to carousel-create. For the agreed one-to-one or merged page map, `--no-split` keeps the sections together. Length findings still need a decision. Check every source block against the parsed fields, including captions and small chart labels. Keep the names, spelling, version, units, decimal precision and qualifiers. A per-post `--dialect` takes `eg`, `gulf`, `levant` or `msa-white`. The brand supplies the digit system. If its glyphs would change a protected version or figure, show the difference and agree one digit system for this post. Use the Studio digit control for an approved override, save and extract the current revision, and recheck the rendered string after a rebuild. Keep the verbatim original in the source map.

```text
python "<create>/scripts/script_to_spec.py" --script "<post>/script.md" --out "<post>" --brand "<brand>" --dialect <dialect> --architecture <architecture> --no-split
python "<create>/scripts/spec_edit.py" --spec "<post>/spec.json" --brand "<brand>" source add --kind file --ref "sources/02.png" --label "<publisher and page>" --excerpt "<exact supporting text>" --slide s02
python "<create>/scripts/script_to_spec.py" --spec "<post>/spec.json" --fill "<post>/fill.json" --brand "<brand>"
```

For a supplied link use `source add --url "<link>" --label "<publisher>" --excerpt "<evidence>" --slide s02 s03`. A shared URL gets one excerpt covering the linked figures. Each source lives in `spec.sources`, with `sourceIds` on the slides it supports. Keep the visible credit in `captionPack.body` through export. Reserve `--verified` for a checked reference. A source post reporting a number is evidence of what its publisher said. Preserve that attribution.

## Editable artwork

For a readable link, use the host's captures of the original slides in order. If the host cannot recover a picture the translation needs, request that slide's screenshot by number.

Art works after hook/style lock. On official source slides, mirror the composition and hierarchy, and apply the source palette through slide-level token overrides. On another creator's slides and on «لمستك», use the user's palette, Arabic type, identity and handle. Keep brand customisation scoped to this post. The source cover uses the normal engine cover, with an editable hero of at most 6 words and 12 words total across at most 3 lines. Use the supplied official logo as separate artwork with its confirmed usage rights. If the mark cannot be isolated cleanly, ask for its file. Set `cover.logo.assetId` and a contrasting `ground` of `light` or `dark`. Choose supported Arabic fonts for the source's relative weights and sizes. RTL shaping, bidi isolation, size floors, contrast, system chrome and the two safe crops govern the result.

On inner and closing slides use free design. Bind each real copy field once with `data-field`. Additional short, claim-free labels can use `data-edit`. Choose fields that fit the source, such as `items.0.value` for a chart value and `demo.lines.0.text` for a screen label. Read each rendered label back against the original. Use a local crop tool on a copy of a supplied screenshot to isolate a text-free photo, chart body or UI region. Save the original and the crop coordinates on the board. A labelled chart can be rebuilt from its supplied values with native bars and editable labels. A full screenshot flattened behind translated text would leave the original writing in the image. Use zero image-generation prompts for supplied crops.

### Stage a local crop

1. Use a separate staging folder for picture preparation. Save a snapshot of the locked engine-layout `spec.json` there before free markup is added. Put the isolated image in `<stage>/plates/`. Measure an engine frame on the staging copy with `node "<design>/scripts/plates.mjs" slots --dir "<stage>" --brand "<brand>" --format json`. Choose a supported frame close to the intended picture ratio. The `--focus` option protects a subject during fitting. It cannot extract a rectangular region of the source screenshot.
2. In `<stage>/plates/plates.json` use `version: 1` and a `plates` array. A row has the measured `slideId`, `source` relative to `plates/`, `mode: "pad"` to keep the whole crop, the actual crop `tool`, a provenance `promptId` such as `crop-s02` and `aiGenerated: false` for a supplied non-AI crop. If the engine slide lacks room, the staging row can request `"layout":{"type":"proof","variant":"screenshot","slot":"screenshot"}`. Inspect the separated crop before recording `textCheck.textChecked: true` and `textCheck.at` with the actual UTC time. The official logo is a separate source asset. For several crops for one slide use separate staging runs, one row per slide ID per manifest.
3. Run the staging commands below. From the staged spec take **only** the matching asset record (for example `plate-s02`) and its `ext.assetChecks` entry. Keep the encoded `ref`, MIME, width, height, bytes, tool, prompt ID, AI flag and inspection hash. Give the copy a durable ID such as `source-s02-chart` and rekey the check to that ID. Put both under `post.assets` and `post.ext.assetChecks` in the real post's `approved-design.json`. The same patch can register the separate logo and set `post.cover.logo`. The edit system reserves `plate-*` for its managed engine media. Keep staged `media`, layout and full-spec snapshots on the staging side.

```text
node "<design>/scripts/plates.mjs" apply --dir "<stage>" --brand "<brand>" --format json
node "<design>/scripts/plates.mjs" check --dir "<stage>" --brand "<brand>" --format json
python "<create>/scripts/spec_edit.py" --spec "<post>/spec.json" --brand "<brand>" apply --file "<post>/approved-design.json"
```

4. Place the durable asset in an empty, sized `div` on the actual free slide. An example for a slide holding title, body and bridge follows.

```html
<div class="f-root">
  <h2 class="f-title" data-field="title"></h2>
  <div class="f-picture" data-picture="source-s02-chart" data-fit="contain"></div>
  <p class="f-body" data-field="body"></p>
  <p class="f-bridge" data-field="bridge"></p>
</div>
```

Give the picture a real height in its scoped CSS, for example `.f-picture{width:100%;height:360px}`. Its only attributes are `class`, `data-picture` (a record ID in `spec.assets`) and optional `data-fit`. `contain` keeps the whole picture and `cover` fills the box. Place captions in a sibling. Free slides bypass `slide.media`. Running `plates.mjs apply` or `embed` on them refuses the write or converts them to engine layout when an explicit layout type is supplied. Keep those operations in staging. Use a fresh staging snapshot and change only affected assets when a crop changes.

5. With the art director holding the pen, save both `free/s02.html` and `free/s02.css` and merge the actual slide IDs. Record the approved free blocks through the normal ready-script edit handoff for rebuilds. Inspect the final picture boxes with `slots`, then validate, render and review them. A successful staging check alone cannot verify their placement on the free slides.

```text
node "<design>/scripts/merge-free.mjs" --spec "<post>/spec.json" --free-dir "<post>/free" --slides s02
node "<design>/scripts/plates.mjs" slots --dir "<post>" --brand "<brand>" --format json
python "<design>/scripts/validate.py" spec "<post>/spec.json" --checkpoint design --lint --brand "<brand>"
```

## Review and delivery

QA uses the actual brand and stable spec for the normal full export and veto. Check the source map, both crops, readable labels at full size, the cover at 130 px, the real handle and single action on «لمستك», and the named source in the exported `caption.txt`. A fresh Creative Director reviews the rendered ready-script result. Record the compact verdicts and run `python "<create>/scripts/board_check.py" --stage ready --spec "<post>/spec.json"` before the creator sees the editable Studio. After design approval deliver the usual posting kit, including slide images, cover video, captions, alt text, PDF and QA reports. Report any skipped output.

Without a local cropper or browser, use the host's supplied-asset workflow if it can resolve the uploaded bytes. For offline export use embedded image data. Otherwise use editable type and shapes for source-backed diagrams, or ask for an isolated original when the picture itself carries evidence. Without image inspection, mark visual fidelity pending. Without agents use separate role passes. A host that can build `studio.html` can hand off rendering and export to the Studio in the user's browser. If no rendering surface is available, provide the script and source map as a draft and state which visual checks and exports remain.
