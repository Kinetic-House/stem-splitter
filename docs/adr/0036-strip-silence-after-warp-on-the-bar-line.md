# 0036. Silence is stripped after warping, cut back to the bar line

Date: 2026-12-10

## Status

Accepted. Replaces ADR 0006 (independent per-stem trim straight after the split) for new songs.

## Context

With stems sharing the full track's markers (ADR 0035), cutting audio from the start of a stem moves every marker.
Cutting at the first sound above -20 dBFS would usually start the file mid-bar, breaking the rule that every clip
starts on 1.1.1 on a downbeat.

## Decision

- Silence is stripped last, after each stem has the full track's warp (Andy: "cut stem after the stem is warped using
  the full warp map, maintain the warping from the full").
- The start is cut at the last full-track bar downbeat before the stem's first sound above the trim level. That
  downbeat becomes the stem's 1.1.1, and every marker is moved back by exactly the cut.
- The end is cut after the stem's last sound above the trim level, with the usual short fade.

## Consequences

- Up to one bar of quiet can remain before the first sound.
- Every stem of a song lands on a bar line in step with the full track, so no per-stem beat finding is needed.
- The cut is known exactly, so the stem's markers never need to be found again.
