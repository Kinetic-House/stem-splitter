# 0030. Tempo first for every stem: 118_A#m Artist - Song (ton)

Date: 2026-12-10

## Status

Accepted. Extends ADR 0029, where only drums started with the tempo.

## Context

Andy (2026-12-10): "for all files in 'Music Stems' rename them to the filename format like
'118_A#m artist name - song name (ton)' make sure the ableton analysis file gets renamed too".

## Decision

- Every type starts with the tempo: `<BPM>_<Key> <Artist> - <Title> (drm|vox|ton|ful).<ext>`.
- `[naming] tempo_first` lists all four tags by default; remove one to put its key first again.
- Sources named in this form (`122_Am Artist - Song (ful)`) are read as full songs.
- BPMs are whole numbers (Mixed In Key decimals such as 125.20 round to 125).

## Consequences

The drive was renamed to this form on 2026-12-10, with each Ableton .asd renamed with its audio.
Undo: `_undo-bpm-first.py` on the drive.
