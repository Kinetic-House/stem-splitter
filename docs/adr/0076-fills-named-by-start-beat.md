# 0076: Drum pickups are also Fills, and fills are named by the beat they start on

Date: 2026-12-12
Status: accepted (Andy's answers, 21:26-21:36 UTC); not built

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
3. **Fills are named by the beat they start on**, everywhere in the song, not only
   before the Drop. Plain `(fill)` is no longer written.
   - `(fill1)` starts on the 1 (a whole-bar fill)
   - `(fill2)` starts on the 2
   - `(fill3)` starts on the 3
   - `(fill4)` starts on the 4
   - `(fill16)` is a half-beat fill (starts on the and of 4)

   Written without a slash because a Mac file name can't hold one. Example:
   `100_Am Artist - Song (fill4)`.
4. **At most one fill of each type per song.** A song can have a `(fill4)` and a
   `(fill16)`, but never two `(fill4)` files.
5. **When a song has several fills of one type, keep the cleanest one**: the one where
   the fewest other instruments are playing.

## Read by this thread, not asked

- A fill that starts on an "and" other than the and of 4 takes the beat it sits in
  (and of 3 = `(fill3)`). Andy tapped this for the and of 3 under the earlier,
  length-based naming; the same rounding is carried over.
- The Pickup marker stays on the song next to the Fill ("also mark the pickup as a
  fill"). The clip-start rule for a Pickup in the bar's last beat is unchanged.
- "Cleanest" is measured from the saved listening: lowest vocal + tonal + bass level
  during the fill, relative to the drum level.
- Everything else about fills is unchanged: only what the drum stem itself plays
  counts, fills are cut on Confirm, clip settings (Gate, quantize None, end 4 beats
  after the downbeat) stay.

## Consequences

- The pickup finder hands multi-hit drum pickups to the fill finder; the fill finder
  drops its shortest-fill floor for these.
- The fill finder groups candidates by start beat, scores each for cleanness, and
  keeps one per type.
- Naming writes `(fillN)` / `(fill16)`. Existing `(fill)` files are left alone unless
  Andy asks for a rename.
- CONTEXT.md's Fill entry is updated with this ADR.
