# 0047. Listen-list warps are fixed in the page, in two releases

Date: 2026-12-10

## Status

Accepted. Replaces "Andy re-saves the full track in Live" (ADR 0040) for runs in the app.

## Decision

- The page shows each listen-list song's waveform with its grid and plays it with a click.
- Release 1: drag the 1, nudge tempo (decimals), add, move or delete drift markers.
- Release 2: everything Live's warp view does (all markers, warp mode per song).
- Saving writes the full track's `.asd` (ADR 0046) and re-derives its stems' warps.

## Consequences

- Release 1 ships with the pipeline; the full editor does not hold it up (Andy chose to phase it).
