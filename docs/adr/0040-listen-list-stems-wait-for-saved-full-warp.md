# 0040. Stems copy the full track's saved warp; listen-list songs wait for Andy's save

Date: 2026-12-10

## Status

Accepted.

## Context

With stems inheriting the full track's warp (ADR 0035), a doubtful full-track warp would spread to every stem, and
fixing it later would mean fixing each stem.

## Decision

- Stem markers are always read from the full track's saved `.asd` (loaded in Live), never from the plan. Whatever
  Andy last saved on the full track is what the stems get.
- Songs whose full-track warp is on the listen list are split, but their stems are not cut or warped yet.
- Andy fixes (or just accepts) the full track in Live and presses Save Default Clip. The next run sees that the full
  track's `.asd` is newer than its plan and copies its markers to the stems, then cuts them (ADR 0036).

## Consequences

- One fix on the full track covers all its stems.
- Re-saving a full track that already passed will also re-warp its stems on the next run; that is intended.
