# 0084 More song starts and feels, built in the order Andy tests them

Date: 2026-12-13 · Decided by: Andy (06:26-06:38 UTC, grilling on cards in the thread "Make the app's pipeline clear while answering")

Builds on ADR 0082 items 12-16 (start type + feel label, check songs cover both, lessons per label). Nothing in the
app was changed by this ADR; the build goes to the app thread.

## Decision

1. **Add all of these starts** (06:28), each with what the app does differently:
   - Pickup / lead-in: Drop on the 1 the lead-in lands on (Pickup marker before it).
   - Count-in (sticks "1 2 3 4"): counted as bar 0, never the Drop.
   - A cappella / vocal intro: the grid comes from the band's entry, not the voice.
   - Spoken / skit intro: skipped like No beat.
   - Free-time intro (rubato piano/guitar): no grid there; Intro per ADR 0083 (where the sound starts if loose).
   - DJ intro (16-32 bars of drums for mixing): a long drum intro; Drop after it.
   - Build and drop (pads/riser/snare roll): Drop where the build lands, usually 16 or 32 bars in.
   - Fade-in / live crowd: beat-finding starts where the music is loud enough.
2. **Add all of these feels** (06:28):
   - Four on the floor: trusted grid (kick every beat).
   - Half-time: settles ÷2/×2 (70 felt vs 140 counted).
   - Double-time breaks (jungle/DnB ~170): grid from the breaks, not the bass.
   - 2-step (UK garage): find the 1 from the snare, the kick often skips it.
   - Breakbeat: snare on 2 and 4 marks the bar.
   - MPC / loose swing: hits behind the beat; looser marker snapping.
   - One-drop (reggae): kick on 3; check the 1 against the snare.
   - Latin / clave / dembow: the clave pattern marks the bar.
   - Tempo change: more warp markers, not one straight line.
3. **Order** (06:28 "busiest first", 06:38 "what I'm testing"): build the ones in the Motown/R&B folders he is
   testing first: Pickup, Count-in, A cappella intro, Loose/MPC swing, Breakbeat, Half-time, Fade-in/live; then
   Garage/Jungle/electronic (2-step, DJ intro, Double-time breaks, Four on the floor, Build and drop); then the rare
   ones (One-drop, Latin, Spoken, Free-time, Tempo change).
4. Each new start/feel finder is tested offline on Andy's marked songs and switched on only when it does not make
   them worse (same rule as 0082 item 4). A song that fits none keeps today's labels and, if unsure, gets the
   "Feel?" question (0082 item 15).

## Evidence: 4TB scan, 2026-12-13 06:31 UTC (songs with stems, by folder)

Garage 1,138 (899 at 130-139 BPM) · Motown 1,220 · Old R&B 756 · Jungle 509 (80-190 BPM) · New R&B 455 ·
Indie Electronic 347 · New Pop 86 · Hip Hop 2000's 71 · Pop 60s/70s/80s empty. Genre-based only: the app can't detect
these feels yet; once the first finders exist, a real count re-ranks the order.
