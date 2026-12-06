# 20. Remove every number after the prefix; keep meaningful brackets and mix names on clashes

Date: 2026-12-05
Status: Accepted. Supersedes the artist-number part of ADR 0019.

## Context

Andy reviewed the Motown rename plan and decided that every number goes except the leading `Key - Tempo` prefix, artist names included ("No remove all numbers ... Besides the Key - Tempo"). The same review showed other losses: five Smooth Criminal mixes became `(2)`..`(6)`, brackets such as `La La (Means I Love You)` were stripped, one title was cut short by a 30-character ID3v1 tag, and `Soul Twist / Introduction` got a double space.

## Decision

- Numbers are removed from both artist and title (`Jackson 5` becomes `Jackson`). The `Key - Tempo` prefix is untouched.
- Only brackets holding version words (mix, edit, version, remaster, live, a year, ...) are stripped. Other brackets stay.
- When several files would get the same name, the stripped mix name is put back (`Smooth Criminal (Annie Mix)`). Only clashes without a mix name get `(2)`, `(3)`.
- If the title tag is a cut-off start of the filename's title, the filename's full title is used.
- Illegal filename characters become spaces before spaces are collapsed.

### Follow-up after the second Motown plan

- For `NN - Artist - Album - Title` names, the song is the last part, not the album.
- A number's inch mark goes with it (`7' Version` becomes `Version`). A kept bracket that held a number and is left with one word or less is dropped (`Save Your Love (For #1)` becomes `Save Your Love`).
- A title tag that is only numbers (`634-5789`) no longer counts as messy tags, so the artist is kept.
- "Part 1", "Parts 1 & 2", "Pt. 1" and "Takes 1-4" go as whole phrases, not just their digits.
- Brackets can nest one level ("(Single Version (Stereo))"). Stray closing brackets are dropped, brackets a cut-off name left open are closed, and spaces just inside brackets are removed.
