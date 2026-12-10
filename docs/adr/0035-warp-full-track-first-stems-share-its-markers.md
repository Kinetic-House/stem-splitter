# 0035. Warp the full track first; stems are split from the original and share its markers

Date: 2026-12-10

## Status

Accepted. Changes the order set by ADR 0004 and the beat source rules of ADR 0034 for new songs.

## Context

Stems were trimmed one by one straight after the split (ADR 0006), so each stem sat on its own timeline. Beats had
to be found again per stem, trims had to be recorded to move results across (ADR 0034), and the 1 often landed in a
different place on each stem. Andy proposed a new order: Mixed In Key scan with decimal tempo, downbeat analysis,
warp the full track in Live, upload to Modal, split, give each stem the full track's warp, then strip silence.

## Decision

- A warp is markers in the full track's `.asd`, never re-rendered audio.
- Modal splits the original, unwarped file. Stems come out sample-aligned with it, so the full track's markers fit
  each stem unchanged and are copied into each stem's `.asd`.
- Beats and downbeats are found once per song, on the full track. The full track's warp is the one checked by ear.

## Consequences

- Rejected: rendering the full track to a fixed tempo before splitting (the model hears stretched audio) and
  rendering warped stems (twice the files, stretching baked in).
- Warping the full track and uploading it are independent, so they can run at the same time.
