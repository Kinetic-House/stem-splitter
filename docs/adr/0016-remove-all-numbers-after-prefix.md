# 16. Remove every number after the Key - Tempo prefix

Date: 2026-12-03
Status: Accepted. Extends ADR 0012 and 0015.

## Context

Input files start with Mixed In Key's `Key - Tempo` prefix, for example `Bm - 120`. Andy wants every other number gone from the name: track numbers, years, disc numbers, version numbers.

## Decision

After the prefix, Rename removes every digit from the artist and title, along with unbracketed version words (Remaster, Remastered, Radio Edit, Extended Mix, Original Mix and similar). The prefix is never changed.

## Consequences

- `Bm - 120 - 07 Sade - Sweetest Taboo 2011 Remaster.mp3` becomes `Bm - 120 - Sade - Sweetest Taboo.mp3`.
- Names that legitimately contain numbers lose them (`Blink-182` becomes `Blink`, `50 Cent` becomes `Cent`). Every row where numbers were removed is noted in the rename plan so Andy can correct it before approving.
- A title or artist that is only numbers (for example Prince's `1999`) is kept as is and flagged low confidence, rather than becoming empty.
