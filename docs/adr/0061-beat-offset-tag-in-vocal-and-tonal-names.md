# 0061 Beat-offset tag in vocal and tonal stem names

Date: 2026-12-10. Decided by Andy.

A vocal or tonal stem whose first sound is not on a downbeat (ADR 0059) carries how far it sits from the nearest
downbeat, in beats and signed, just before the type tag:

- `100_Am Artist - Song -1 (vox)`: one beat before the 1 (pickup on beat 4).
- `+1 (vox)`: beat 2. `+2`: beat 3. Half beats are `-0.5` / `+0.5` / `+1.5` / `-1.5`.
- No number when the stem starts on the 1. Beat 3 counts forward (`+2`).

The first sound snaps to the nearest 8th note (any beat or the "and" between), counted back from the drop.
So in Ableton the offset tells Andy where to drop the clip without opening it.

Open: order with clash tags (proposed `Song Alt 2 +1 (vox)`).
