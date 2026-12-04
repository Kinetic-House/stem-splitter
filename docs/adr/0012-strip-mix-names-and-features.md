# 12. Cleaned names strip mix names and featured artists

Date: 2026-12-03
Status: Accepted

## Context

Source names often include featured artists (`feat. X`, `ft. X`, `(with X)`) and version info (`(Extended Mix)`, `[Radio Edit]`, `(Original Mix)`). Keeping them distinguishes versions; stripping them gives the cleanest `Artist - Song` names.

## Decision

Rename strips featured-artist credits and all bracketed or parenthesised version/mix text. Output is strictly `Artist - Song`, using the primary artist only.

## Consequences

- An original and a remix of the same song can produce the same name. Collisions get a ` (2)`, ` (3)` suffix in the before/after list and are highlighted so Andy can see them before approving.
- Version information is lost from the filename (it may still be in the tags, which Rename does not modify).
- If Andy later wants versions kept, this ADR is superseded; the rename log allows re-running from original names.
