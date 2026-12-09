# 0029. Tag-at-end stem names: 120_A Artist - Song (drm)

Date: 2026-12-09

## Status

Accepted. Replaces the name layout of ADR 0028. Key spelling (short, sharps) from ADR 0027 stays.

## Context

Andy (2026-12-09) wanted the stem type at the end of the name and drum stems to start with the tempo,
and asked for plain artist and song names (no brackets, no special characters) with "Alt 2", "Alt 3" for clashes.

## Decision

- Drums: `<BPM>_<Key> <Artist> - <Title> (drm).<ext>`, e.g. `82_A#m Sade - Feel No Pain (drm).flac`.
- Vocals, tonal and full songs: `<Key>_<BPM> <Artist> - <Title> (vox|ton|ful).<ext>`.
- No Mixed In Key key/BPM: `x_x <name> (drm)`.
- Clashes get ` Alt 2`, ` Alt 3`… before the tag: `Am_120 Sade - Pearls Alt 2 (vox)`.
- Full songs in either the ADR 0028 form (`ful_Am_95 …`) or this form (`Am_95 … (ful)`) are read as sources;
  names ending in `(drm)`, `(vox)` or `(ton)`, or starting with `drm_`/`vox_`/`ton_`, are stems and never sources.
- Set in `stemsplit.toml` `[naming]` (`pattern`, `pattern_no_artist`, `pattern_no_key`, `tempo_first`, `tags`).

## Consequences

The Music Stems drive was cleaned (3,974 files: brackets and symbols removed from artist/song; artist names also lose
apostrophes and accents, titles keep them) and then renamed to this form (16,699 files) on 2026-12-09.
Undo logs: `_plain-names-log-2026-12-09.csv` and `_tags-at-end-log-2026-12-09.csv` on the drive.
The app applies the same plain-name rules to new stems (`plain_part` in naming.py).
