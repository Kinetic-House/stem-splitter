# 25. Search-first file names for stems and full songs

Date: 2026-12-08
Status: Accepted. Supersedes the name format in ADR 0023 (brackets) and the `Key - BPM - Artist - Song` full-song names used for Electronic/Trap.

## Context

Andy finds material by typing into Ableton's browser search: a stem type, a key or a BPM. Ableton matches words anywhere in the name, so every name should carry those three things in a form that only matches what he means. Full songs now sit in the same folders as their stems (ADR 0026), so they need a type word too.

## Decision

- Pattern: `<type> <key> - <BPM> <Artist> - <Title>.<ext>`, no brackets, no dash between BPM and artist.
  - `tonal Amin - 113 Sade - Mr Wrong.mp3`
  - `full Cmaj - 92 Sade - Smooth Operator.mp3`
- Types: `full`, `vocals`, `tonal`, `drums` (old split stems stay `tonal bass` / `tonal other`, ADR 0023).
- Key: note + `maj` or `min`, all lower case after the note (`Cmaj`, `A#min`). Sharps only: Db/Eb/Gb/Ab/Bb become C#/D#/F#/G#/A#. Mixed In Key's `Am` becomes `Amin`, `C` becomes `Cmaj`. No Camelot codes.
- BPM rules unchanged from ADR 0023: whole number folded into 70-180, the only number in the name.
- Artist and title rules unchanged (first artist only, whole-act exceptions, remix credit kept, clashes `(Alt)`).
- A file Mixed In Key has not scanned is named without key and BPM: `full Drake - Song.mp3`. It stays in its normal folder; key and BPM searches just won't find it until it's scanned and renamed.
- Ableton `.asd` files are renamed with their audio file.

## Consequences

- Every stem already renamed to the ADR 0023 bracket form, and every Trap song renamed on 2026-12-08, needs one more rename. The rename is mechanical (no lookups).
- `Amin`/`Cmaj` don't collide with words the way `Am`, `A`, `D` did ("Amy", "Amen").
- Artists that start with a number (50 Cent, 2Pac) read as part of the BPM; accepted by Andy. They also break "BPM is the only number", so the BPM search for `50` will hit them.
- `stemsplit.toml [naming]` and the rename code still write the ADR 0023 form; they must be updated before the next run.
