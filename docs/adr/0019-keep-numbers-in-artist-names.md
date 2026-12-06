# 19. Keep numbers in artist names; skip blank files

Date: 2026-12-05
Status: Superseded in part by ADR 0020 (artist numbers are removed again). Blank-file skipping still applies.

## Context

Running the rename plan on the Motown folder (1,877 files) showed that removing every number broke band names: 33 Jackson 5 files would become "Michael Jackson & Jackson". The same run found 276 files that are entirely zero bytes (damaged copies), which cannot be decoded or split.

## Decision

- Numbers are removed from the song title only. The artist keeps its numbers (`Jackson 5`, `Blink-182`, `50 Cent`). Track and album numbers are still removed because they sit outside the artist name or are purely numeric parts.
- Files that are all zero bytes are left out of both the rename plan and the stem batch.

## Consequences

- `Ab - 98 - 01.I Want You Back.mp3` with artist tag `Michael Jackson & Jackson 5` becomes `Ab - 98 - Michael Jackson & Jackson 5 - I Want You Back.mp3`.
- Blank files are untouched on disk; if Andy re-copies them from a backup, a re-run picks them up.
