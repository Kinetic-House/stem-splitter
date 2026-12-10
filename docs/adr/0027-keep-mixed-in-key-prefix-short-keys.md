# 0027. Keep Mixed In Key's Key - BPM in stem names, with short keys

Date: 2026-12-08

## Status

Accepted. Changes the key spelling in ADR 0025.

## Context

Andy (2026-12-08): "when exporting stems and the mixed in key 'Key - Bpm' is already there don't remove it."
For the Loukeman run, a folder override dropped key and BPM from the stem names, and they had to be
renamed afterwards. Separately, ADR 0025 spelled keys out as `Amin` / `C#maj`, but every library rename
done since (Jungle, Pop, Loukeman) used Mixed In Key's own short form, `Am` / `C#`, which is what
Andy's examples use ("tonal Bm - 140 Artist - Song").

## Decision

- When the source name carries a Mixed In Key `Key - BPM` prefix, the stem name always keeps it:
  `C - 84 - Loukeman - Ride.flac` -> `vocals C - 84 Loukeman - Ride.flac`.
- Keys are written short and sharp by default (`[naming] key_style = "short"`): `Am`, `C#`, `A#m`;
  flats become sharps; long forms in sources (`Amin`, `Cmaj`) are shortened.
- `key_style = "long"` keeps the ADR 0025 spelling for anyone who wants it.

## Consequences

Stem names match the full songs and the rest of the renamed library. Folder overrides should not drop
`{key} - {bpm}` from `pattern`.
