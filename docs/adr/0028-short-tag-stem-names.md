# 0028. Short-tag stem names: drm_A_120 Artist - Song

Date: 2026-12-09

## Status

Accepted. Replaces the name layout of ADR 0025 and 0027. Key spelling (short, sharps) from ADR 0027 stays.

## Context

Andy (2026-12-09): "rename every file in 'Music Stems' to the format 'drm/A/120 artist name - song name'.
drums turns to drm, vocals to vox, tonal to ton." The goal is fast searching in Ableton's browser.
"/" cannot be stored safely in a Mac file name (it becomes ":" underneath), so Andy chose underscores.
Separators on both sides make searches exact: `_A_` finds A major only, `drm_Am_` every A minor drum stem.

## Decision

- Stem names are `<tag>_<Key>_<BPM> <Artist> - <Title>.<ext>`, tags `vox`, `drm`, `ton`, and `ful` for full songs.
  Example: `drm_A#m_82 Sade - Feel No Pain.flac`.
- Sources with no Mixed In Key key/BPM give `<tag>_x_x <name>`.
- Sources may be in any library form: `Am - 113 - Sade - Song`, `full Am - 113 Sade - Song`,
  `full A - 101 - Artist - Song` or `ful_Am_113 Sade - Song`.
- Files whose name starts with a stem tag (`drm_`, `vox_`, `ton_`) are never taken as full songs.
- All of this is set in `stemsplit.toml` `[naming]` (`pattern`, `pattern_no_artist`, `pattern_no_key`, `tags`).

## Consequences

The whole Music Stems drive was renamed to this form on 2026-12-09 (16,669 files, undo script on the drive).
Ableton sets that referenced the old names need their files relocated.
