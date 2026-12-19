# 0050. Stems subfolder, true duplicates only, customisable Live browser tags

Date: 2026-12-10

## Status

Accepted.

## Decision

- **Output**: stems go in a `Stems` subfolder inside the full songs' folder.
- **Duplicates**: only true duplicates count: the same recording, found by its audio, not by a matching name. The app
  keeps the highest-quality copy and moves the rest to `_Duplicates` (never deleted). The list shows in the test review.
  Same-named songs that are different recordings are both kept and get `Alt 2`, `Alt 3` (ADR 0029).
- **Live browser tags**: the app also writes Live's own browser tags (by default key, stem type, genre). Andy chooses
  which tags in Settings.
- **First real run**: a new folder Andy has not split yet, after MIK.
