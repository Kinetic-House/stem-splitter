# 0045. After the test OK, the folder runs unattended through rename

Date: 2026-12-10

## Status

Accepted. For runs in the app this replaces the rename approval in ADR 0041 and the "stems wait" rule in ADR 0040.

## Context

The test OK (ADR 0044) already covers the rules. Andy approved the Motown run unattended on 2026-12-10 on the same
terms.

## Decision

- After the OK there are no more stops: health check, duplicates, downbeats, full-track warp, upload, split, stem warp
  and silence strip, then rename.
- A song with a low-confidence warp gets 1.1.1 on its first beat, its stems follow that warp, and it goes on the
  listen list in the page for Andy to fix whenever (ADR 0047).
- Every step keeps its undo log, as now.

## Consequences

- A fix from the listen list rewrites the full track's warp and re-derives its stems' warps.
