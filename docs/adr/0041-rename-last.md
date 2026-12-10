# 0041. Renaming happens last

Date: 2026-12-10

## Status

Accepted. Moves Rename (ADR 0015, 0024) from before the split to the end of the pipeline.

## Context

Asked whether to rename right after the Mixed In Key scan so warps are saved under the final name, Andy said:
"don't rename til the very end".

## Decision

- Full tracks keep Mixed In Key's names through downbeats, warping, upload, split, stem warping and silence strip.
- Stems come back from Modal under a working name tied to their full track.
- The last step renames full tracks and stems to the current standard (ADR 0029) in one go, after Andy approves the
  list. Each `.asd` is renamed with its audio file so the warp stays attached.

## Consequences

- The warp log and plans key songs by their pre-rename name plus a content check, and the rename updates the log.
- A rename undo must also move `.asd` files back.
