# 0075 Get the count right first; the markers hang off it

Date: 2026-12-12 · Decided by: Andy (20:40-21:07 UTC, grilling on cards and in the thread
"Improve Drop, Section, Intro and Pickup detection")

Builds on: ADR 0066 (the Drop), 0071 (fewer flags), 0074 (questions per song type), the 3-finder vote and
Easy/Check/Hard piles (memory notes tuning-loop, difficulty-piles, unify-reason-questions), the slow 12/8 blues
rule (grid at the felt beat, triplets on Live's 1/4T).

Code read at 739ca00. Nothing in the app was changed by this ADR; the build goes to the app thread.

## Why

Andy wants the Drop, Section, Intro and Pickup as right as possible on the first batch run, and asked how the
finders could help each other. Tested offline on the saved listening for Motown (869 songs with stems heard,
1,259 with beats) and his 24 marked songs (19 with a Drop). The scripts are in `tools/marker_lab/`.

What the tests showed:

| Finding | Numbers |
|---|---|
| Every finder assumes 4 beats to a bar, but the beat finder (Beat This) does not count every song in 4 | bars of 4: 960 songs; of 2: 105; of 3: 81; of 8: 80; of 6: 25 (24% not in 4) |
| Wrong Drops sit in the songs not counted in 4 | in 4: 10 of 12 Drops right; not in 4: 1 of 7 |
| A healthy count predicts a right Drop better than the finders agreeing | healthy count: 5 of 5 right, otherwise 6 of 14; groove and band-entry finders agree: 5 of 7, disagree: 6 of 12 |
| The 1 wanders (Beat This's 1 sits on one beat for under 85% of bars) | 376 of the 960 songs in 4 |
| Beat This's 1 is good when the count is healthy | right on 12 of 13 marked songs in 4 |
| Bass loudness alone as the 1 | right on 9 of 13; as a tie-break it fixed Every Day I Have the Blues and broke Sho' You Right |
| Section distance from the Drop (647 songs) | 8 bars 41%; 7 or 9 bars 11%; odd counts 29% |
| A stem-based bar counter works | "threes" on 6 marked 12/8 songs, "fours" on all 14 in-4 songs, Lucille likely wrong; 68 of 869 Motown songs in threes, 16 of them counted in 4 by Beat This; 19 s for the folder |

"Healthy count" here means: Beat This counts in 4, puts the 1 on the same beat for 85%+ of bars, 95%+ of beat
gaps are within 12% of the median, and the tempo note is "tempo ok". 431 of 1,259 Motown songs pass. Today 205
of them sit in Check or Hard and 82 songs that fail sit in Easy.

The samples are small. Every change below is scored on Andy's marked songs before he uses it (the existing
"Use it / Keep old" rule).

## The dependency chain

Stems → beats and tempo → tempo feel (70 vs 140, 2/3 errors) → **bar count and the 1** → Drop (3 finders vote)
→ grid tidy-up → Intro and Pickup (measured back from the Drop) → Section (counted forward from the Drop) →
piles → fills and tonA/tonB after Confirm. Chords feed the Section vote and tonA/tonB; key stands alone.

The step in bold does not exist today. A mistake there carries into all four markers.

## Decision

1. **Count first.** Before any more Drop tuning, the app works out each song's bar count and where the 1 is,
   and every finder uses that instead of a fixed 4. (Andy, 20:40)

2. **Bar-count finder.** A new step after tempo feel decides "fours", "threes" or "unclear" from two sources:
   - Beat This's own bar length (the app has it and ignores it);
   - how the drum stem repeats: kick, snare and drum levels per beat repeating every 3 and 6 beats (threes)
     against every 2 and 4 (fours). Prototype: `tools/marker_lab/count.py`.
   Swing (hits on the thirds of the beat) is a label only; a shuffle stays in 4.
   No new library for now. madmom or BeatNet can be added later as one more vote if the question below comes up
   too often; both answer "3" for a 12/8 and are awkward to install on a current Python.

3. **Songs heard in threes: ask first.** The batch does not re-count them silently. Each gets the question
   "in 4 or slow 12/8?" with a click to hear, in the To answer list, before that song's Drop question. Andy's
   answers then offer to fix the other threes songs the same way (Fix them / Keep old), like the other question
   types. A song he answers "12/8" is re-gridded at the felt beat with triplets (the existing rule) and its
   markers are found again. (Andy, 20:57)

4. **Where the 1 is: several voices.** When Beat This's 1 wanders, the 1 is voted on by Beat This, the bass
   (strongest low note), chord changes, and where parts come in. The bass is one voice, not the decider.
   (Recommendation taken at 20:48 when Andy said "continue" without tapping; he had said he likes the bass
   idea, so revisit if he asks.)

5. **The count may restart.** Songs in 4/4 sometimes add or drop beats or have an extra bar around a section.
   The app must not force one count through the whole song: where the music clearly restarts on a new 1, the
   count restarts there. (Andy, 20:43-20:45)

6. **Bar spacing is a hint, never a rule.** A Section 7 or 9 bars after the Drop only triggers a second look
   one bar either side for a clearer change (singer in, band change, new chords). Nothing is forced to 8.
   Intros have no preferred length; Intro and Drop only need to be whole bars apart. (Andy, 20:43)

7. **Count health sorts the piles.** A song with a healthy count where the groove finder found a Drop goes to
   Easy even when the Drop finders disagree. A song without a healthy count cannot be Easy on agreement alone.
   The Easy score ("Easy was right on N of M") checks this on his marked songs. This replaces agreement-only
   Easy. (Andy, 20:55)

8. **Drop and Intro rules** (Andy, 20:56, project chat):
   - The Drop is a band groove (with or without the singer).
   - A chord progression where the singer starts singing, with no drums, is an Intro when a full band comes
     in later. It is the Drop only in a song where the full band never comes in. (Andy, 21:13)
   - An Intro is drums and vocal only, harmonic content only with no singer, or drums only.
   - A song that starts on a pickup straight into drums, bass and tonal has no Intro: the Drop is the 1 after
     the pickup.
   - A tonal pickup leading into a part with no drums is an Intro: count back from the Drop and put the Intro's
     1 on the closest bar line after the pickup.
   - Intro grid: laid straight back from the Drop only if the intro has a sense of tempo or repetition. If it
     is abstract, the Intro marker goes where the first sound comes in, the tonal stem's first sound first.

9. **Time-stamped lyrics as a check on the singer.** The first line's time from LRCLIB (free, no key, matched
   by artist, title and length within about a second) is a yes/no check on the vocal finder: agreeing within a
   bar means the singer's entry is trusted; disagreeing gives the song a Section question. It never places a
   marker. Test on 21 marked songs: 20 had synced lyrics, 17 matched length; lyrics and the vocal finder agreed
   on 6; lyrics caught 2 the app missed (Breaking Up Somebody's Home, It's Ecstasy); lyrics were wrong on
   spoken intros (Barry White, Al Green) and Ask the Lonely. (Andy, 21:07)

10. **Online tempo sites: not used.** GetSongBPM, Tunebat and SongBPM repeat the triplet count on 12/8 songs
    (133 for A Change Is Gonna Come). GetSongBPM's time signature said 3/4 on the two threes songs checked, so
    it could later be one vote for item 2; only 6 songs were checked, so it stays out for now. (Andy, 20:58:
    try on marked songs first)

11. **What Andy marks next.** The next 25 songs to mark are a mix: about 12 with a shaky count (threes or a
    wandering 1) and about 12 where the app thinks there is an Intro or Pickup. Today there are only 5 marked
    Pickups and 7 marked Intros, too few to score those finders. (Andy, 20:59)

12. **Do Right Woman's Drop is 9.0 s.** The lone kick at 8.5 s is a pickup; the Drop is the 1 where the kick and
    bass land together (8.98 s). The answer key's 8.5 is corrected, and the general rule follows item 8: a lone
    kick before the band lands is a pickup, not the Drop. (Andy, 21:10)

13. **Our Theme, Part I** is Drop 35.95 s, Section 83.32 s (1:23.32). The earlier answer-key entry (Drop
    142.554 s, Section 102.567 s) is replaced. The lab's felt-beat groove finder and the vocal finder had both
    said 35.94 s for this song. (Andy, 21:18)

## Build order suggested to the app thread

1. Count health per song (cheap, from the beat cache) and the pile rule in item 7, scored with the Easy score.
2. Bar-count finder (item 2) and the "in 4 or slow 12/8?" question (item 3).
3. Finders read the song's bar length instead of 4: `_drop_parts`, `_groove_drop`, `_pick_drop`,
   `_refine_drop`, `section_clues`, `_auto_pickup`, `_intro_full_kit`, `song_opening`, `_later_one`.
4. The 1 by several voices, allowed to restart (items 4 and 5). Needs the marked shaky-count songs from item 11.
5. The second look on odd Drop-to-Section spacing (item 6).
6. Drop and Intro rules in item 8 that differ from today: a drums-and-vocal opening is an Intro; an abstract
   intro gets a marker on the first tonal sound.
7. Lyrics check (item 9).

## Open

- The lab reads the Motown copies of the marked songs (their saved listening), so its baseline is 11 of 19
  where the app thread measured 13 of 19 on the test-folder copies.
- The full-mix Intro finder could not be run in the lab (no audio decoding there), so Intro and Pickup changes
  are untested.

## Speed

All of this reads the saved listening and the beat cache, so it adds seconds per folder, not per song. The
lyrics check is one small web request per song and must not block the batch when offline.
