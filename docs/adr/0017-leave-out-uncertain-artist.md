# 17. Leave the artist out when it is uncertain

Date: 2026-12-03
Status: Accepted. Refines ADR 0011.

## Context

In the pilot folder, one file's tags looked carelessly filled in (title tag `05 - Breezin'`, artist tag `Grant Jordan`). Andy would rather have no artist than a wrong one.

## Decision

Rename produces `Key - Tempo - Song` with no artist when the artist is uncertain. The artist is kept when:

- tags and filename agree, or
- the tags are clean (the title tag has no track numbers or other digits), or
- the filename itself has a clear `Artist - Song` split, or
- AcoustID identifies the recording with a score of at least 0.8.

It is left out when the tags look unreliable (digits in the title tag) and the filename has no artist, or when nothing names an artist.

## Consequences

- `D - 82 - 05 - Breezin'.mp3` becomes `D - 82 - Breezin'.mp3`.
- Stem names follow the same form, for example `vocals D - 82 - Breezin'.flac`.
- Every row where the artist was left out says so in the rename plan.
