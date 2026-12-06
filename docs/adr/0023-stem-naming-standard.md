# 23. Stem naming standard

Date: 2026-12-06
Status: Accepted. Supersedes the naming part of ADR 0010.

## Context

Andy set one naming standard for every stem file, old and new, e.g. `tonal [Am - 113] Artist - Song Name`. A separate job renames the existing ~17k stems in /Volumes/Andy 4TB/Music Stems to the same rules, so the app must produce identical names.

## Decision

- `<label> [<Key> - <BPM>] <Artist> - <Title>.<ext>`; without an artist, `<label> [<Key> - <BPM>] <Title>.<ext>`. A source with no Mixed In Key prefix keeps its name and gets no bracket.
- Labels are only `vocals`, `tonal`, `drums` (`minus_drums` etc. map to `tonal`).
- Key as Mixed In Key wrote it. BPM is a whole number folded by halving or doubling into 70-180.
- First artist only, cut at `&`, `,`, `and`, `feat`, `ft`, `x`, `vs`, `with`, `/`. Acts named "X & The Y" and known duos (Earth, Wind & Fire; Sam & Dave; Kool & The Gang; ...) stay whole.
- The BPM is the only number. Duplicate suffixes `(2)` are dropped; clashes become `(Alt)`, `(Alt B)`, ... A title that is only numbers (`634-5789`) stays.
- Trimming is unchanged: start and end below -20 dBFS, each stem on its own.
