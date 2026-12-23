# Occasion packs

An occasion pack is a dated layer a creator can turn on over any shipped look. It is not a preset and adds no layout. Files: `occasions/index.json` (the registry; a registered pack is what makes the Studio's switch appear on the Style tab), `occasions/<id>/pack.json` (schema: `schemas/occasion.schema.json`), an optional `occasions/<id>/decor.css`.

A creator with a fixed look of their own keeps it on an occasion: the greeting goes in the words and the drawings follow the occasion. The pack is for posts in one of the seven looks.

## What a pack carries
- **Dates.** One entry per country and moment (`dates[].moment`): start, end, `rule`, `confidence`. The Hijri dates are looked up with `content-plan/scripts/calendar.py`, never computed. Sighting decides the day, so every entry is `±1d`: say once that the creator confirms the day for their country after the announcement.
- **Palette.** `palette` (night ground, surface, cream ink, muted ink, gold accent, ink on the accent, hairline). The cover and the closing slide take it, through the same custom properties a tone sets (the art kit reads it too, so tiles and icons follow); inner slides keep the look's own grounds. `preset_lint.py --occasion` checks every pair (text 4.5:1, ornament 3:1). `overlay.tokens["roles.accent2"]` is the gold.
- **Treatment, drawn by the engine** (`src/visual/occasion.js`, called from compose only when a pack is on). Cover: a band is reserved under the header and holds one composed ornament (garland, two lanterns, crescent with a star, small stars) in the stroke character of the look (swiss flat, creator outlined with a hard shadow, notebook pen line, interface rounded, poster print rules, heritage line, presence glow). Inner slides and the closing slide: one quiet crescent-and-star mark in the footer row's free gap (the end side, the start side in English; beside the counter when the closing slide has a save pill). Nothing in the header zone. Colours are `var(--cs-accent)`, `--cs-ink-muted` and `--cs-line`, never literals. Every ornament is an element with `data-occasion-box`, measured by `tests/mobile-e2e/occasion-pack.mjs` against every chrome box, text slot and the person. Presence's portrait cover takes the palette and the greeting but no ornament.
- **Greeting.** `copyKit.greetings` (Ramadan) or `copyKit.eidGreetings` (when `style.occasionMoment` is `eid-al-fitr`): the cover's kicker when the creator wrote none, and the closing slide's bridge line. `style.occasionGreeting: false` turns the line off and leaves the pack on. carousel-create sets `occasionMoment` from the slot's occasion id.
- **Copy kit extras.** seed angles, `ctaNotes`, `timing.shift` and the `sensitivities` flags the SEN1 gate reads.

## How it reaches a slide
`spec.style.occasionId` names the pack. `CS.core.resolve` applies the overlay and sets `data-occasion` on every slide; with no id (or an unknown one, or a look the pack does not allow) nothing changes and the slide markup is identical. The ornament is real DOM, so the browser, PNG/PDF export and the cover video all draw it. A pack may still ship an optional `decor.css` (`build_studio.py` embeds it); Ramadan ships none. `style.occasionId` is in `data/approval-inputs.json`, so switching a pack clears a design approval and never a script approval.

## How the plan offers it
`plan.py` puts `pack` on every slot whose date falls inside a moment of the pack (`calendar-2026-28.json` names the pack per instance). `carousel-create` sets `style.occasionId` from `slot.pack`; the creator can switch it off in the Studio. Outside the range nothing is offered.

## Ramadan 1448 (`ramadan-2027`)
Ramadan 2027-02-08 to 2027-03-08 and Eid al-Fitr 2027-03-09 to 2027-03-11, both `±1d`, for EG SA AE KW QA BH OM JO LB MA TN DZ. Plan window 28 days before, teaser 7 days before, 3 days after. The pack is named «رمضان والعيد» / "Ramadan and Eid". A pack is data for one year; the 1449 pack is a new folder with its own dates.
