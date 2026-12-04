# 10. Stem naming: one flat folder, stem label prefixed to the Mixed In Key filename

Date: 2026-12-03
Status: Accepted

## Context

After Rename (stage 1), files look like `Artist - Song`. Mixed In Key (stage 2) then renames each file by prefixing key and tempo, for example `Bm - 120 - Sade - Sweetest Taboo`. Stems should carry that full name so they sort and read well in DJ software.

## Decision

All stems go into one flat `Stems` folder. Each stem's filename is the stem label, a space, then the track's filename exactly as Mixed In Key left it:

    Stems/vocals Bm - 120 - Sade - Sweetest Taboo.flac
    Stems/drums Bm - 120 - Sade - Sweetest Taboo.flac
    Stems/tonal Bm - 120 - Sade - Sweetest Taboo.flac

## Consequences

- Stem split runs on the cleaned, Mixed In Key-prefixed filenames (ADR 0015), so the key and tempo are in the stem names.
- The app never parses or rewrites the Mixed In Key part of the name; it is treated as opaque text. This keeps working if Andy changes Mixed In Key's naming template (for example to Camelot keys).
- Filename labels are lowercase: `vocals` (Acapella stem), `tonal` (Tonal stem), `drums` (Drums stem).
- Name collisions (two tracks with the same Mixed In Key name) get a ` (2)` suffix rather than overwriting.
