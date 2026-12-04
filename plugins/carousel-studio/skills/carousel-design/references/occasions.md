# Occasion packs

An occasion pack is a dated layer a creator can turn on over any shipped look. It is not a preset and adds no layout. Files: `occasions/index.json` (the registry; a registered pack is what makes the Studio's switch appear on the Style tab), `occasions/<id>/pack.json` (schema: `schemas/occasion.schema.json`), `occasions/<id>/decor.css` (the ornament) and `occasions/<id>/motifs/*.svg` (the drawings, as readable source).

## What a pack carries
- **Dates.** One entry per country and moment (`dates[].moment`): start, end, `rule`, `confidence`. The Hijri dates are looked up with `content-plan/scripts/calendar.py`, never computed. Sighting decides the day, so every entry is `±1d`: say once that the creator confirms the day for their country after the announcement.
- **Palette.** `overlay.tokens["roles.accent2"]`. No look paints with accent2 except `notebook`, whose field slide takes it as its ground, so the pack warms that page and the engine's contrast floors still apply.
- **Ornament.** `decor.css` paints a hanging lantern, an arched window holding a crescent and an eight-point star, and a lattice band on the slide root's `::after` (z-index 3), in the margins only. The cover and the single post get larger pieces. Every rule is scoped to `data-occasion="<id>"`; the colours are literals inside the data images (gold; white on the coloured field of swiss, interface, poster and notebook; deep green on the gold field of heritage). Presence and interface leave out the lattice band because their footer or window reaches the bottom margin. No text, verse, building or figure: `sensitivities.md` applies.
- **Copy kit.** `copyKit.greetings` (Ramadan) and `copyKit.eidGreetings` (Eid al-Fitr) in `eg`, `gulf`, `levant`, `msa-white` and `en`: plain greetings the copywriter may use as the cover kicker. Choosing the pack never writes copy.
- **Timing and sensitivities.** `timing.shift` (`after-iftar`) and the `sensitivities` flags the SEN1 gate reads.

## How it reaches a slide
`spec.style.occasionId` names the pack. `CS.core.resolve` applies the overlay and sets `data-occasion` on every slide; with no id (or an unknown one, or a look the pack does not allow) nothing changes and the slide markup is identical. `build_studio.py` embeds each registered pack's `decor.css` as `<style data-cs-decor="occasion-<id>" data-cs-slide-css>`: the saved page keeps it and the painter (PNG, PDF, cover video) reads it. `style.occasionId` is in `data/approval-inputs.json`, so switching a pack clears a design approval and never a script approval.

## How the plan offers it
`plan.py` puts `pack` on every slot whose date falls inside a moment of the pack (`calendar-2026-28.json` names the pack per instance). `carousel-create` sets `style.occasionId` from `slot.pack`; the creator can switch it off in the Studio. Outside the range nothing is offered.

## Ramadan 1448 (`ramadan-2027`)
Ramadan 2027-02-08 to 2027-03-08 and Eid al-Fitr 2027-03-09 to 2027-03-11, both `±1d`, for EG SA AE KW QA BH OM JO LB MA TN DZ. Plan window 28 days before, teaser 7 days before, 3 days after. The pack is named «رمضان والعيد» / "Ramadan and Eid". A pack is data for one year; the 1449 pack is a new folder with its own dates.
