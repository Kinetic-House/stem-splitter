# 0048. Rules live in a settings page as genre presets; folders remember their rules

Date: 2026-12-10

## Status

Accepted. Builds on `stemsplit.toml` (ADR 0024).

## Decision

- Naming, halftime range, warp modes and Live browser tags (ADR 0050) are edited in a settings page and saved as
  genre presets (for example Motown, Jungle).
- Each folder records the rule set it ran with. After a rule change the page lists the folders it affects with a
  preview, and Andy clicks Update on the ones he wants. Nothing updates on its own.
- The existing Music Stems library is catalogued once, read-only: each folder's current names and warps are recorded
  as its "old rules", so Update can be offered there too. The catalogue changes nothing.

## Consequences

- A rename-only update is cheap; a warp update rewrites `.asd` files (no Live needed, ADR 0046).
