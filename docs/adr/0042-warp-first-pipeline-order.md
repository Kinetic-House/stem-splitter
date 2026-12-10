# 0042. Warp-first pipeline order for new folders

Date: 2026-12-10

## Status

Accepted. Replaces the step order of ADR 0004 and the runbook (ADR 0024) for new folders only.

## Context

ADRs 0035 to 0041 change where warping, silence strip and rename sit. This records the whole order in one place,
and the scope Andy chose.

## Decision

New folders, all on the M1 against the 4TB (ADR 0038):

1. **Mixed In Key scan** with decimal tempo (Andy).
2. **Health check** and **duplicates**: blank, broken and extra copies set aside. No renaming.
3. **Downbeats**: Beat This on each full track; plan with Seg. BPM from MIK's decimal tempo (ADR 0037).
4. **Full-track warp** in Live 12, saved by script; doubtful ones go on the listen list. In parallel:
   **upload** the full tracks to a Modal Volume (ADR 0039).
5. **Split** on a burst of GPUs; stems keep the source format and download next to their full track.
6. **Stem warp + silence strip**: for each song whose full-track warp passed or was re-saved by Andy (ADR 0040),
   each stem's 1.1.1 is the first full-track downbeat where it has sound; its audio is cut at the first sound (ADR 0036), then Live saves the full track's markers, shifted by the cut.
7. **Rename** full tracks, stems and their `.asd` files to the current standard, after Andy approves (ADR 0041).

Existing stems are left as they are and keep the per-stem rules of ADR 0033/0034. Re-splitting the library the new
way is a separate decision for later.

## Consequences

- The runbook and `stemsplit.toml` need a warp-first section; the old order stays documented for reference.
