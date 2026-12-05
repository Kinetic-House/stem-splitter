# 15. Input is a folder already scanned by Mixed In Key

Date: 2026-12-03
Status: Accepted. Changes the stage order in ADR 0004.

## Context

ADR 0004 had Rename first, then Andy running Mixed In Key, then stems. Andy will instead point the pipeline at a folder whose files Mixed In Key has already renamed with a `Key - Tempo - ` prefix (for example `Bm - 120 - 01_Sade-Sweetest Taboo (Remaster).mp3`). Mixed In Key keeps whatever junk the old name had after the prefix.

## Decision

The pipeline is now:

1. **Rename**: keep the Mixed In Key `Key - Tempo` prefix verbatim and clean only the artist/song part after it, giving `Bm - 120 - Sade - Sweetest Taboo.mp3`. Same rules and approval step as ADRs 0011 and 0012.
2. **Stem split** and 3. **Silence strip** on the cleaned files, written per ADR 0010.

There is no hand-off to Andy mid-pipeline.

## Consequences

- The prefix is detected as a musical key (`Bm`, `F#m`, `Ab`) or Camelot key (`8A`, `12B`), optionally followed by a tempo. Files without a recognisable prefix are flagged in the rename plan.
- Tags are read for artist/title only; the key and tempo in the filename always come from Mixed In Key.
- Stem filenames still use the full cleaned filename verbatim: `vocals Bm - 120 - Sade - Sweetest Taboo.flac`.
