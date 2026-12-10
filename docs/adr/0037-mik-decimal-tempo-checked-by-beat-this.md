# 0037. Mixed In Key's decimal tempo sets the warp; Beat This checks it

Date: 2026-12-10

## Status

Accepted. Refines ADR 0033 ("at the BPM in the filename") for new songs.

## Context

Andy now scans folders in Mixed In Key with decimal tempo. The filename BPM is rounded. MIK has an 80 BPM floor, so
slow songs can come out doubled, and research (2026-12-10) found BPM detectors agree on tempo but not on half/double.

## Decision

- The full track's Seg. BPM is MIK's decimal tempo, folded by the halftime rule to match the filename BPM's octave.
- Beat This, run on the full track, only places the 1 and the drift markers.
- If Beat This's tempo differs from MIK's by more than 2% after allowing half, double or dotted time, the song goes
  on the listen list.

## Consequences

- Mixed In Key writes the decimal tempo into the filename (`A - 101.18 - John Gary Williams - Come What May (ful).flac`,
  seen in Motown/Full Mixes on 2026-12-10), so it is read from the name until the final rename (ADR 0041).
