# 0036. Silence is stripped after warping; 1.1.1 is the first downbeat with sound

Date: 2026-12-10

## Status

Accepted. Replaces ADR 0006 (independent per-stem trim straight after the split) for new songs.

## Context

With stems sharing the full track's markers (ADR 0035), cutting audio from the start of a stem moves every marker,
and a stem's own first sound is often later than the full track's first downbeat (silent or under -20 dBFS intros).
Andy (2026-12-10): "each stem gets the full track's warp and the stem's first downbeat (set 1.1.1) is made to where
the first beat appears in the stem".

## Decision

- Silence is stripped last, after each stem has the full track's warp, keeping the full track's markers.
- A stem's 1.1.1 is the first full-track bar downbeat at or after the stem's first sound above the trim level. It is
  always on the full track's grid, never on the raw first sound.
- A pickup before that downbeat stays in the file just ahead of 1.1.1 and does not play from the start marker
  (same as the 2026-12-10 start-marker rule; chosen over putting 1.1.1 on the bar before so the pickup plays).
- The audio start is cut at the first sound above the trim level (short fade), so the pickup is kept. Every marker
  is moved back by exactly the cut.
- The end is cut after the stem's last sound above the trim level, with the usual short fade.

## Consequences

- Every stem of a song lands on a bar line in step with the full track, so no per-stem beat finding is needed.
- The cut is known exactly, so the stem's markers never need to be found again.
