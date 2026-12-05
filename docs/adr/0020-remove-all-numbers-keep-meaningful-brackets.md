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
