# Pictures on slides

Use one path: choose picture slides -> measure frames -> prompts -> the creator's approved image tool makes originals -> inspect -> manifest -> apply -> check -> render. Decide this before designing a picture slide in the free lane. Image-tool calls still require the creator's consent.

## What can hold a picture

Current engine templates have media slots on cover, rehook, item, step, stat, compare, myth-fact, quote, story-beat, checklist, summary, setup, proof, share, CTA, offer, testimonial, poster, grid and timeline. Size depends on the resolved variant, style and actual text. `slots` is authoritative about visible area; a template slot alone does not guarantee room.

- `proof`, variant `screenshot` or `base`, slot `screenshot`: contains the whole illustration inside the preset's mat (dark on poster). An illustration never stands in for documentary proof or a real result.
- Cover/poster `split` with `photo`: a cropped strip when the preset supports split. Photo variants and slot `plate` use a full-canvas background. Use the resolved variant printed by slots when a preset falls back. Apply and restyle retain that normal engine fallback, report requested/resolved variants and print the change; they recrop for the frame that will actually render.
- `step`, `checklist`, `summary`, `cta` and `offer`, variant `media`, slot `photo` or `screenshot`: a picture-led frame in every style, at least 360–400 px high depending on canvas height before fitting. The picture is the largest element with short copy. Keep the step ordinal and label and the closing CTA. `slots` also reports the measured `media` alternative for these types. Other types keep their native frame; measure with the actual copy.
- Any slide with `free`: `slide.media` is bypassed, but an empty `<div data-picture="asset-id" data-fit="contain"></div>` shows an asset inside the authored layout (`free-design.md`). `slots` reports these placeholders separately. Only the engine creates the image; authored `img`, `src`, `url()` and `background-image` remain forbidden. `apply`/`embed` still target the engine media slot; do not remove a free layout unless an engine conversion is intended.

## Commands

`<skill>` is this skill folder; `POST` has spec.json. Requirements match render: Node 22+, existing Playwright, Python 3.11 to build the page, Chrome/Edge. Set PYTHONIOENCODING=utf-8 on Windows. `--chromium PATH` and `CS_CHROMIUM` select an installed browser for every lane; `CS_CHROME` is also read by plates.mjs only. Nothing is downloaded. Browser requests stay on the command's loopback server; canvas does the image work.

```text
node <skill>/scripts/plates.mjs slots --dir POST --brand brand.json --format json
node <skill>/scripts/plates.mjs fit --dir POST --slide s03 --source original-s03.png --gravity top --format text
node <skill>/scripts/plates.mjs apply --dir POST --brand brand.json --format text
node <skill>/scripts/plates.mjs check --dir POST --brand brand.json --format text
node <skill>/scripts/plates.mjs restyle --dir POST --brand brand.json --format text
node <skill>/scripts/render.mjs --spec POST/spec.json --brand brand.json --out POST/kit --format text
```

Slots writes nothing: it composes with current text and fonts, inserts a private prospective picture when needed, fits the text, then measures the image content box excluding the mat's border and padding. It reports slide CSS pixels, ratio, resolved variant, object-fit, a central 55% subject band with 8% side margins, and suggestions for unsupported layouts. Put that ratio in the prompt, never the slide canvas ratio or another post's old crop.

Fit writes a PNG under `plates/fitted/`, leaving the spec and manifest untouched. Sources are relative to plates/. Auto crops only if the subject box survives; without focus it assumes the prompt's central band, not detected subject bounds. `--focus x,y,w,h` uses normalized coordinates of the unflipped original. `--gravity center|top|bottom` positions a crop without focus. `--crop` or `--pad` forces a choice. Pad extends edge colours with seeded grain (sideways for a wider frame, vertically for a narrower one). `--flip` reverses the fitted image. Optional `--out` must stay inside plates/fitted/; originals cannot be overwritten. Fitted previews have a maximum side of 1600 px.

Embed fits and embeds one slide and creates or updates its durable manifest row. Reuse a row or supply provenance and the actual inspection time:

```text
node <skill>/scripts/plates.mjs embed --dir POST --slide s03 --source original-s03.png --prompt-id p3 --tool connected-image-tool --text-checked-at 2026-11-11T08:00:00Z --format text
```

Apply measures, fits and embeds all manifest rows in one spec write. Restyle is the same operation after changing style or text. Both use originals, never an earlier reduced JPEG. Run apply after a script-to-spec rebuild; the manifest is independent of any copy-edit file.

Check reports stale ratios (FIX), refs exceeding the schema cap, missing asset metadata or no-text checks, unresolved local refs and ignored pictures (BLOCK). An invalid spec is reported before rendering; framesMeasured=false means it needs schema repair first. This complements ordinary QA and the final rendered review.

All commands accept `--spec FILE` in the post folder, `--format text|json`, `--timeout MS`, `--chromium PATH` and `--headed`. JSON is a single stdout object; Arabic progress and cs-error go to stderr. Exits match render: 0 pass, 1 FIX, 2 BLOCK/schema, 64 usage, 65 malformed data, 66 missing file, 70 internal/tool, 73 write error, 75 conflict.

## Manifest and one inspection record

Keep originals and `plates/plates.json` together:

```json
{
  "version": 1,
  "plates": [{
    "slideId": "s03",
    "source": "original-s03.png",
    "mode": "auto",
    "gravity": "center",
    "flip": false,
    "tool": "connected-image-tool",
    "promptId": "p3",
    "textCheck": { "textChecked": true, "at": "2026-11-11T08:00:00Z" }
  }]
}
```

Use the actual UTC inspection time. View each original: no letters, digits, pseudo-writing, logos or watermark, including generator marks. Never confirm from the prompt alone. Reject and regenerate dirty originals; never crop marks away. The manifest confirmation writes spec.ext.assetChecks[assetId] for A1.text-check. Apply adds textCheck.sha256, binding the check to those original bytes. If the file changes, inspect again and replace the complete textCheck object; keep the saved hash for an unchanged original.

Optional focus: `{ "x": 0.1, "y": 0.15, "w": 0.8, "h": 0.7 }`. Mode is auto/crop/pad; pad:true|false is accepted instead of mode. Optional `layout: { "type": "proof", "variant": "screenshot", "slot": "screenshot" }` explicitly chooses an engine layout and removes free on replay; normal copy fields stay intact. Select that layout in the spec before slots and prompts, then mirror it in the manifest for future rebuilds. Do not change a counted step or CTA into proof merely to add a picture. A creator-owned image untouched by AI may set aiGenerated:false; generated or AI-edited pictures keep true.

Assets are plate-s03, kind image, embedded JPEG ref (PNG when the source has transparency), MIME, actual encoded width/height/bytes, aiGenerated, tool and promptId. The ref cap is read from the spec schema and checked after encoding including base64 overhead. Media gets legal calmZone:bottom. Keep prompt cards in spec.ext.visualPrompts keyed by prompt id. The tool does not invent prompt wording or certify creative quality.

Apply/restyle/embed preserve the media frame and backdrop; zoom is cleared only when the asset id changes. A changed picture clears the frozen design, design approval and resolved style hash, and updates the script approval revision. Transparent sources keep their alpha as PNG within the same ref cap. Only manifest-managed stills receive a stale-ratio FIX; creator pictures keep their chosen framing and video refs use their own lane.

Writes are UTF-8/LF and atomic per file; conflicts refuse the save. The manifest is saved first so a failed spec save can be replayed. Unchanged inputs preserve spec bytes and rev. A changed result bumps rev, clears frozen layout and returns ready/exported posts to design for review. Final rendering and all QA gates remain required.

## Cover logo and asset references
`cover.logo = {"assetId":"product-mark","ground":"light"}` adds a creator-supplied product or partner mark independently of the cover picture. Use `dark` for light artwork. It is contained, never cropped or mirrored, in a 176 x 80 px box including 12 px padding and a clear solid ground (maximum 192 x 88). Positions: start in swiss, creator and poster; end in notebook and interface; center in heritage. It occupies its own row before the kicker inside the body area, away from the platform overlays. Still and video use this same slot. Supply the file and confirm the right to use it; nothing is bundled. Generated plates must still have no logos.

The schema's `asset.ref.maxLength` is the single cap: 2,000,000 characters including the data-URI header and base64 padding (about 1.5 MB of binary). The earlier 90,000-character limit kept portable pages small, but forced real pictures below about 66 KB. The larger finite limit bounds per-asset page memory while retaining useful picture detail. `plates` reads it from the schema and encodes to that actual limit; no cap is repeated in the encoder.

An asset record id and its upload id are separate: `media.assetId`, `data-picture` and `cover.logo.assetId` name a record in `spec.assets`; that record's `ref: "asset:<id>"` names an opaque uploaded file. Both render lanes use `/_blob/<id>`, exactly like the Studio. The host must supply those bytes. For an offline local post, embed image data or serve a prebuilt Studio with its `_blob/<id>` files (`render.mjs --studio POST/studio.html --spec POST/spec.json`). A fresh `--spec` render builds in a temporary folder and cannot recover bytes held only in a remote Studio. File paths, remote URLs and traversal are not accepted as upload ids. `slots --format json` includes separate `slots` for cover logos and authored free pictures, plus measured `pictureVariants` for picture-led engine alternatives.

Picture-led variants use the normal `h2` heading role and its floors. Summary and offer bullets use two columns, leaving room for a closing CTA without reducing type floors. The picture floor is 400 px on the 1440 px canvas and 360 px on the shorter canvas, above the proof mat's 352 px floor; actual frames grow with available room.

AI imagery in free picture and cover logo slots keeps the A1 inspection gate. Record the creator's no-text inspection in `ext.assetChecks[assetId]`, using the spec asset record id. An upload id never supplies another record's confirmation. Reinspect a replaced image. The engine supplies standard bottom calm-zone metadata for these inline frames.


## Screenshots (how-to posts, 2.0)

A screenshot is a real picture of a tool, with text inside by nature. It reaches a post in one of two ways only: the creator supplies the file, or Claude takes it with a browser tool the creator connected, on a page the creator named. Claude only looks. Never press a control that saves, sends, deletes or changes a setting in the creator’s account. If a before/after pair requires such an action, use screenshots supplied by the creator. No script opens a web page or fetches a URL (`PRIVACY.md`); everything after that is local work on a local file, in the same offline browser the other plates commands use. A screenshot is not an AI picture: it carries no `aiGenerated` flag and no no-text check. That exemption is one decision (`CS.core.approval.isScreenshot`, twin `is_screenshot` in `_cs/approval.py`): a complete `shot` record on an image asset that is not flagged AI-made **and whose bytes are the ones the record fingerprints** (`shot.output.hash`), so a hand-written record on another picture exempts nothing. Where files can be read (`shots.mjs`, `spec_edit.py approve design`) the original kept in `shots/original/` must also match its recorded SHA-256. The exemption is from the no-text check only: every other A1 rule still runs. Nothing else is exempt.

```text
node <skill>/scripts/plates.mjs shot list     --dir POST
node <skill>/scripts/plates.mjs shot register --dir POST --file IMG --step 1 --source creator|captured [--page URL] [--text-px N] [--id shot-1] [--alt TEXT]
node <skill>/scripts/plates.mjs shot crop     --dir POST --asset shot-1 [--rect x,y,w,h | --region x,y,w,h | --ratio W:H | --reset] [--text-px N]
node <skill>/scripts/plates.mjs shot remove   shot-1 --dir POST
node <skill>/scripts/plates.mjs shot cover    --dir POST --asset shot-1 (--rect x,y,w,h | --clear)
node <skill>/scripts/plates.mjs shot scale    --dir POST --asset shot-1 --width PX [--max-upscale 1]
node <skill>/scripts/plates.mjs shot callout  --dir POST --asset shot-1 add|move|remove --id c1 [--kind box|arrow|zoom] --rect x,y,w,h [--n 1] [--label "اقرأ تاريخ التعديل"]
node <skill>/scripts/plates.mjs shot place    --dir POST --slide s03 --asset shot-1 [--with shot-2 --recipe pair] [--replace] [--fit]
node <skill>/scripts/plates.mjs shot replace  --dir POST
node <skill>/scripts/plates.mjs shot check    --dir POST
```
Rectangles are pixels of the original file (`--region` is 0..1 of it). Every command that changes the post rewrites `spec.json` through the shared approval path, so a changed crop or a moved callout clears the design approval and nothing else; exit codes are those of the other plates commands (1 when a crop left a callout out or the text is too small for a phone).

**The shot list.** The art director writes `POST/shots/shot-list.json` at the brief: `{"version":1,"shots":[{"step":1,"page":"<the address the creator named>","screen":"قائمة الملفات","control":"عمود تاريخ التعديل","show":"اسم العمود وتاريخ الملف","hide":["اسم الحساب"]}]}`. `shot list` prints it with what is registered. `register --step N` copies the row into the record (`listed`); when the page the creator named differs from the listed one the output says so and the gate `SS1.page-differs` NOTEs it.

**Register.** Keeps the original byte for byte in `shots/original/<id>.<ext>` (never overwritten; a changed file is refused) and records the shot on the asset: `kind: "screenshot"`, the original's SHA-256 and pixel size, `source` (`creator`, or `captured` with the page the creator named; a captured shot without `--page` is refused), the step number and the smallest text of the picture (`textPx`, in pixels of the original): measured from the pixels of the prepared picture (a row projection: runs of rows that carry ink, the low percentile of the lines), or the art director's own number with `--text-px` (the record says which: `textPxFrom` measured, stated or assumed). It also keeps `output.hash`, the fingerprint of the prepared bytes. The asset is `aiGenerated: false`, `mirror: "never"`.

**Prepare.** `crop`, `cover` and `scale` never touch the original: the prepared picture is made again from it, and the record keeps the steps that made it, in original pixels, in one order (every cover, one crop, one scale): `"steps":[{"op":"cover","rect":{...},"color":"#2B2B2B"},{"op":"crop","rect":{...}},{"op":"scale","width":1100,"limit":1}]`. `cover` paints a flat block (the look's own ink, read from a rendered slide, never a free colour) over private data and says in its output that the creator must confirm nothing private remains (an email, a name, a key, a number); zoom pictures cut from the same original carry the same blocks. `scale` never goes past `--max-upscale` times what the crop shows (default 1: no upsampling) and says when it held back. A picture over the asset cap is scaled down once and the scale step records the width reached.

**Callouts are real elements, not pixels.** Each callout is `{id, kind, at, n, label}` with `at` as a rectangle of 0..1 of the ORIGINAL; `place` turns it into a box, a numbered pin, an arrow or a zoom inset over the picture in the free-design lane, in the brand's colours, with its label as real text in the legend band above the frame (`free-design.md`, section 11). A re-crop keeps every callout on the pixels it points at, and flags (exit 1, and gate `SS1.callout-outside`) any that the new crop leaves out. A zoom callout (`--kind zoom`) cuts a second picture from the original at full resolution (`<id>-z1`, linked by `zoom.asset`); `place --asset <id>-z1` lays out the zoom recipe with the whole screen as a locator. After any change to a picture the slides that show it are laid out again in the same command. A label edited in the Studio is read back from the layout and kept.

**Gate `SS1`** (rules in `data/qa-rules.json`, implemented in `src/qa-visual/shot-gates.js`, with a Python twin of the spec-level rules in `_cs/qa.py`: `callout-outside`, `too-many`, `unreadable` (from the width `layout.fit` records for the post's look), `page-differs`; the layout rules `callout-headline` and `wide-uncropped` and the displayed size of insets are measured on the rendered slide, JavaScript only): BLOCK `callout-outside`, `callout-headline`, and `unreadable` only when no text in the picture can be read (under 12 px on the slide); FIX `unreadable` under 22 px (the remedy: crop tighter or add a zoom inset), `too-many` (more than three pins drawn on a slide that carries a screenshot) and `wide-uncropped`; NOTE `page-differs`. The measure is the smallest text's height in original pixels, times the picture's displayed width over the width of the part of the original it shows, which is its height on the 1080 px slide (the rationale is in `qa-gates.md`).

**Sizing.** The frame is fluid: the legend band takes the lines it needs, the box under it takes the room that is left, and the frame inside is as wide as that box's height allows for the picture's ratio, so in every look the picture is as large as that look's room allows, whole, and a restyle needs no command (the callouts are percentages of the picture, laid out at the smallest frame any look gives). `place` measures the room in every look installed in the build (a hidden look is installed once it ships, with no setting), draws the finished layout in each, keeps the width each gave the picture in `shot.layout.fit`, and prints the share of the slide the picture takes per look. A pair goes side by side or stacked, decided against the tightest look. `shot replace` is for a new image or a text edit that changes the room.

**Correct a measurement.** Use `shot crop --asset ID --text-px N` to set the height of the smallest text in the original (1–400 pixels). On its own this keeps the current crop and picture bytes. You can also give it with a crop. The value is recorded as `stated` and survives later preparation. Check the estimate on small text, especially detached dots and descenders.

**Remove an unused registration.** `shot remove ID --dir POST` leaves the original file on disk. Detach the picture from any slide, cover, style or linked zoom first. Placing a different picture on a slide releases its previous placement.

**Shape the crop like the room.** Specify a rectangle in original pixels (`--rect`) or fractions of the original (`--region`). Each edge rounds to the nearest pixel and stays there, even over text. An explicit rectangle takes precedence if you also pass `--ratio`. Re-cropping updates the slides that show the picture. `place` reports how much room is empty and suggests a ratio. With `crop --asset ID --ratio W:H` alone, the tool proposes a crop around the current centre. `place --fit` picks a ratio that fills the current look while keeping text readable in tighter looks where possible. Only automatic proposals (ratio alone, fit, zoom close-ups) can snap to gaps between lines or controls. The output names each moved edge, direction and distance in original pixels. For a ratio-only crop, `--exact` skips snapping. In the crop JSON, `edgeMoves` gives signed changes from the proposal, positive towards the right or bottom.

**What an edit keeps.** The asset, its record and the layout with its callouts and labels are ordinary post fields, so a caption edit, a rebuild from the script (`script_to_spec.py` keeps them through its recorded edits, like every picture that is not refitted by `plates apply`), a restyle (the frame is fluid, so nothing is measured again) and a freeze keep them. The design fingerprint covers the crop, the steps and the callouts (`data/approval-inputs.json`, `assetShot`); the label words are part of the script fingerprint through the layout's literal text.
