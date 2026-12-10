# 0038. New songs are planned and warped on the M1, next to the 4TB

Date: 2026-12-10

## Status

Accepted. Replaces ADR 0031 and 0032 (plan on M1, warp a 2TB copy on the 16") for new songs.

## Context

The M1 holds the 4TB master, Mixed In Key 11 and Live 12 Suite. Copying folders to the 2TB and back added a
second copy that could drift from the master.

## Decision

Beat This, the plan, Live warping and saving all run on the M1 against the 4TB. No working copy.

## Consequences

- Live holds the M1's screen while it saves (ADR 0030): runs happen when Andy is not using it.
- The warp log stays on the 4TB; the name/BPM/trim check against a copy is no longer needed for new songs.
- Live writes `.asd` files only through Save Default Clip, so stems need their own Live load-and-save pass after
  the split. Because a stem's cut (ADR 0036) and markers are both known from the full track's warp, the audio is
  cut first and Live then writes the already-shifted markers, so a changed file never invalidates a saved `.asd`.
