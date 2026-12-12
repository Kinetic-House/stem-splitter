# 0076: Drum pickups are also Fills, and fills are named by the beat they start on

Date: 2026-12-12
Status: accepted (Andy's answers, 21:26-22:17 UTC); not built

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

   **Names (Andy's pick, 2026-12-12 22:26 UTC):**
   - `(fill1)` starts on the 1 (a whole-bar fill)
   - `(fill2)` starts on the 2
   - `(fill3)` starts on the 3
   - `(fill4)` starts on the 4
   - `(fill16)` starts off the beat (the and of 3, the and of 4, a 16th)

   Written without a slash because a Mac file name can't hold one. Example:
   `100_Am Artist - Song (fill4)`.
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

## How Fill, tonA and tonB are set in the app (Andy, 22:09-22:16 UTC)

12. **Cut mode is removed** (the scissors button and its row swap). The app's Fill,
    tonA and tonB guesses are always on screen when a song opens.
13. **They are coloured highlighted regions on the waveform itself**, each with its
    name at the bottom of the region. They stay on screen whichever stem's waveform
    is showing (ful, drm, ton, vox).
14. **Dragging a region works however the warp markers work**: the same drag and snap
    behaviour, no separate rule.
15. **Clicking a region plays just that region, cycling.** Fills repeat too; there is
    no run-up bar.
16. **Marking one the app missed**: select a stretch on any stem's waveform,
    right-click, and pick Fill, tonA or tonB from the menu. The new region shows on
    all stems.
17. **Confirm cuts everything showing.** On Enter every Fill, tonA and tonB region on
    the song is cut (after the re-check in item 10). To skip one, click it and press
    Delete first.
18. **The app never asks about fills or loops.** A doubtful fill or loop guess does
    not put a song in To answer and does not keep it out of Easy; To answer stays
    about the count, Drop, Section and key.
19. **Learning works like the questions**: after every 5 regions Andy drags, the app
    stops, says in plain words what it learned, lists the songs it would fix, and he
    taps Fix them or Keep old.
20. **The Teach tray tab is removed**, with its "Learn from all" button.
21. **A region Andy marks by hand replaces the app's guess of the same type** (one of
    each type per song, item 4). Region colours stay as today: Fill in the alternate
    drum red, tonA and tonB in the alternate tonal yellows. (Andy's "yes", 22:17 UTC.)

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
- Naming writes `(fill1)`-`(fill4)` and `(fill16)`. Existing `(fill)` files are left alone.
- Items 12, 19 and 20 replace the cut mode / Teach tray route (2026-12-12 04:07-04:47
  UTC). Item 18 replaces "too alike = flagged" for tonA/tonB as a reason to hold a
  song back; such a song just gets tonA only or no loop regions.
- CONTEXT.md's Fill entry is updated with this ADR.
