# 26. Genre/Subgenre folders, everything flat inside

Date: 2026-12-08
Status: Accepted. Replaces the per-artist `Stems` folder of ADR 0010 and the runbook.

## Context

Music Stems had at least five layouts: `Genre/Artist/Stems` (Sade, Janet Jackson), `Genre/Subgenre` (Garage New, Electronic/Trap), stem-type folders (`Pop/Vox`, `Jungle/Breaks/Drums`), artists at the root (Aphex Twin, Jet Set Radio) and Motown's single `Stems` folder. Search (ADR 0025) does the finding, so folders are only for browsing.

## Decision

- Two levels: `Music Stems/<Genre>/<Subgenre>/`. Artist lives only in the filename. Exception: Pop has no subgenre, so its files sit directly in `Pop/` (Andy's choice) until it gets subgenres.
- Full songs and their stems sit mixed in the same subgenre folder; the type word tells them apart. No `Stems` subfolders.
- Stem-type folders (`Pop/Vox`, `Pop/Tonal`, `Jungle/Breaks/Drums`, `Jungle/Breaks/Vox`) are flattened.
- Jungle is a subgenre of Electronic, not a genre: `Electronic/Jungle` holds old `Jungle/Jungle`-bound material and all of `Jungle/Breaks`.
- Artist folders under a subgenre (Janet Jackson incl. Interludes, Sade, Mariah, Billie Eilish, Ariana Grande, FKA Twigs, Alina Baraz, Sabrina Claudio) are flattened into it.
- Folders with no genre:
  - Motown -> R&B/Motown
  - Jungle Fall, Aphex Twin, Jet Set Radio, Jungle/Breaks -> Electronic/Jungle
  - Loukeman, A Thousand Faces -> Electronic/Indie Electronic
- Check folders stay inside the subgenre and are never deleted: `Duplicates`, `_Silent stems to check`.

## Consequences

- Flattening can create name clashes (same song from two old folders); clashes get `(Alt)` per ADR 0023 or go to `Duplicates`.
- Every move is logged and undoable, and Andy approves a preview first, like renames.
- Ableton's browser index and any Ableton sets pointing at old paths will need to find the files again ("Collect All and Save" before the move for sets Andy cares about).

## Final tree

```
Music Stems/
  Electronic/  Indie Electronic, Jungle, Trap
  Garage/      2-Step, 4 Floor, Garage New, Garage Old
  Hip Hop/     2000's
  Pop/         (files directly here)
  R&B/         Motown, New R&B, Old R&B
```
