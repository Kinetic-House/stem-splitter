# 0061 Beat-offset tag in vocal and tonal stem names

Date: 2026-12-10. Decided by Andy.

A vocal or tonal stem whose first sound is not on a downbeat (ADR 0059) carries how far it sits from the nearest
downbeat, in beats and signed, just before the type tag:

- `100_Am Artist - Song -1 (vox)`: one beat before the 1 (pickup on beat 4).
- `+1 (vox)`: beat 2. `+2`: beat 3. Half beats are `-0.5` / `+0.5` / `+1.5` / `-1.5`.
- No number when the stem starts on the 1. Beat 3 counts forward (`+2`).

The first sound snaps to the nearest 8th note (any beat or the "and" between), counted back from the drop.
So in Ableton the offset tells Andy where to drop the clip without opening it.

Clash tags (Andy, same day): "Alt 2", "Alt 3" become **"V2", "V3"** in new names, and the beat number goes after
it: `Song V2 +1 (vox)`. The first copy stays plain (no V1); the second is V2, then V3. Renaming the existing library's Alt tags waits
for Andy.
