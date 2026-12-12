# 0076: Drum pickups are also Fills, and fills are named by the beat they start on

Date: 2026-12-12
Status: accepted (Andy's answers, 21:26-22:01 UTC); not built

## Context

The app marks a Pickup before the Drop and, separately, finds drum fills and cuts them
into `(fill)` files on Confirm. A drum pickup into the Drop is usually a small fill
(two snare 16ths on the and of 4, a roll from beat 3), but it only got a Pickup marker,
so it was never cut as a clip. Every fill file was also named plain `(fill)`, so the
name said nothing about how the fill sits in the bar.

## Decision

1. **A drum pickup with more than one hit is also a Fill**, whatever beat it starts on.
   A single hit (a lone kick before the band lands) stays a Pickup only.
2. **Short ones still get a clip.** There is no minimum length: two quick snare hits on
   the and of 4 get their own fill clip.
3. **Fills are named by where they start in the bar**, everywhere in the song, not
   only before the Drop. Fills that start right on a beat get a numbered name; any
   fill that starts off the beat (an "and" or a 16th, e.g. the and of 3 or the and
   of 4) is the off-beat type, whatever its length.

   **The exact spelling of the names is OPEN** (Andy is still choosing, 2026-12-12
   21:55 UTC). His working answer was `(fill1)` `(fill2)` `(fill3)` `(fill4)` for the
   beat it starts on and `(fill16)` for off-beat starts, written without a slash
   because a Mac file name can't hold one. Do not build the naming until this is
   settled.
4. **At most one fill of each type per song.** A song can have a `(fill4)` and a
   `(fill16)`, but never two `(fill4)` files.
5. **When a song has several fills of one type, keep the cleanest one**: the one where
   the fewest other instruments are playing.

6. **A clear fill is a vote for the 1.** A fill almost always leads into a new 1, so
   the 1 a clear drum fill lands on is one more vote for where the Drop or the Section
   goes, next to the existing voters (ADR 0075 items 4 and 8). It is a vote, not a
   rule.
7. **A fill's first hit is lined up with the grid by warping the full song.** When the
   app finds a fill, its first hit goes on the closest beat, or the closest 16th when
   the fill starts off the beat (a `(fill16)`). The app does this by adding a warp
   marker at that hit on the FULL SONG's warp map, so the waveform shows it and every
   stem inherits it. Fill clips are never warped on their own.
   Only the fills that are extracted as clips get this marker (the one kept fill of
   each type). Other fills the app hears get no warp marker; they can still vote
   (item 6).

8. **The Pickup marker stays.** A drum pickup that is also cut as a fill keeps its
   Pickup marker on the song; the clip-start rule for a Pickup is unchanged.
9. **tonA and tonB loops pin the grid at both ends.** The full song's warp map gets a
   marker on the 1 where each loop starts and on the 1 where it ends, so the loop
   cycles tight.
10. **Found in the batch as guesses, re-checked after Confirm.** The batch looks for
    fills and tonA/tonB from the saved listening, mainly so fills can vote for the
    Drop (item 6); spotting busier drums does not need a correct grid. After Andy
    confirms a song, the app re-checks them against his final grid, and only then
    names, pins and cuts them, because the start beat, the name, the pin and the loop
    start all depend on the grid being right. This replaces "found only after
    Confirm" (2026-12-12 05:42 UTC) for the finding, not for the cutting.
11. **Old plain `(fill)` files are left alone for now.**

## Read by this thread, not asked

- "Cleanest" is measured from the saved listening: lowest vocal + tonal + bass level
  during the fill, relative to the drum level.
- Everything else about fills is unchanged: only what the drum stem itself plays
  counts, clip settings (Gate, quantize None, end 4 beats after the downbeat) stay.

## Consequences

- Item 7 adds warp markers that are not on a bar's 1, which the 2026-12-09 warping
  rule ("markers only on bar downbeats") did not allow; fill hits are now the
  exception (tonA/tonB pins sit on a bar's 1, so they are not). It stays inside the
  2026-12-11 warp rule: only the full song's warp is edited and stems inherit it. The markers are added when a song is confirmed (item
  10), so the song's .asd files are rewritten once at that moment.

- The pickup finder hands multi-hit drum pickups to the fill finder; the fill finder
  drops its shortest-fill floor for these.
- The fill finder groups candidates by start beat, scores each for cleanness, and
  keeps one per type.
- Naming waits for Andy's pick (item 3). Existing `(fill)` files are left alone.
- CONTEXT.md's Fill entry is updated with this ADR.
