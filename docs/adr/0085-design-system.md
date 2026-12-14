# ADR 0085: One design system for the app and the Push

Date: 2026-12-14. Status: accepted (Andy, thread "Unify the stem app's design system").

## Context

The app had grown about 155 different colours. Orange meant five things: selection, Confirm, questions, warp markers and loop1. Several part colours were the same as stem colours: Breakdown matched ton yellow, Groove C matched drm red, Groove A matched vox green and Instrumental was close to ful blue. Fills were light blue, like ful.

Text came in eight sizes. Emoji and plain symbols were mixed. The Push buttons used a separate colour-by-job scheme.

## Decision

Follow `docs/DESIGN.md`. In short:

- Colour only means something: stems, part types, and orange for "needs you". Everything else is grey or white, as in Live 12.
- Picked and on are shown in white and light grey. Warp markers are pale cream ticks. The playhead is white.
- Part colours avoid stem colours, and every one reads with black lettering. Breakdown is lavender.
- There are three text sizes (10, 12 and 14 px) and four button kinds (everyday, on, solid-orange next step, orange-outline ready). Green buttons go.
- There is one thin line-icon set. Stem icons are a waveform, a drum, a keyboard and a mic.
- The song view bands run Parts, Loops, Fills, warp markers, each 22 px tall.
  - Loops and fills are blocks like parts.
  - Each block carries see-through stem icons at its right edge: only the ones that are on, plus dashed ghosts on hover.
- The Push loads the app's exact colours. Pads are dim when set, bright when picked, pulse when playing, and white under a finger. Buttons follow the app rule.
- All colours live in one table that both the app and the Push code read.

## Consequences

- `PARTC`, `COLORS`, `TAGC`, `TXTC`, `LABC` and the inline hex values merge into one table.
- The Push palette upload is needed on User-mode connect, and Live's palette must be restored on hand-back.
- Parts, loops and fills share one drawing and editing path, so they behave the same.
- Loop blocks need a part name. Loops already store `part` in `marks.loops`; the old secA/secB loop1/loop2 can show their part, or "Loop" if they have none.
