# 0078 Songs in 3 and a 1 that moves: how they count, show and get asked

Date: 2026-12-13 · Decided by: Andy (01:10-01:16 UTC, grilling on cards in the thread
"Grill the finder for songs in 3")

Builds on: ADR 0075 (count first, then markers; steps 3-5 of its build order), 0077 (one To answer list),
the slow 12/8 rule (grid at the felt beat, triplets on Live's 1/4T), 0069 (the full song's warp map).

Code read at 098f1d1. Nothing in the app was changed by this ADR; the build goes to the app thread.

## Where things stood

ADR 0075 steps 1-2 are built (count health, the threes/fours bar counter, `felt_grid`, the count question).
Part of step 3 is built: a song whose marks say `meter: "3"` makes the finders and warp markers use bars of 3
(`engine.bar_len`). Not built: the waveform still draws bars of 4 for those songs, the saved clip is 4/4, and the
count question offers only two answers, picked by speed (tracked 120+ BPM gets "in 4 or slow 12/8?", slower
gets "in 4 or in 3?").

## Decision

1. **A waltz counts in 3 in the app AND in Live.** A song Andy answers "waltz in 3" shows bars of 3 on the
   waveform (bar numbers, bar lines, the ruler, snapping) and its saved clip is set to 3/4 so Live numbers the
   bars the same way. Beats stay locked to the set's tempo, so it still plays with 4/4 samples: an 8-bar waltz
   loop is 24 beats, exactly 6 bars of 4/4. (Andy, 01:10)
   - Everything measured in bars uses 3 beats for these songs: warp marker every 2 bars = 6 beats, tonA/tonB
     loop length in bars of 3, Section distance in bars of 3, fills (fill1)-(fill3) only (the fill4 pad stays
     grey).
   - Builder to check: whether the .asd can carry the clip's time signature. If it can't, say so before
     building the rest of this item.

2. **One count question, three answers.** Every song heard in threes gets one question, whatever its speed:
   "In 4, slow 12/8, or waltz in 3?" with the click. Keys 1/2/3 play each with its click, as today. This
   replaces the 120 BPM split, so a fast waltz can't be forced into 12/8. Answers still feed the
   "fix the rest like this" box per song type (ADR 0077). (Andy, 01:11)
   - In 4: kept as counted. Slow 12/8: re-gridded at the felt beat (`felt_grid`), bars of 4 felt beats.
     Waltz in 3: kept at the counted beat, bars of 3 (`meter: "3"`).

3. **A slow 12/8 opens with the triplet grid on.** The song view turns the triplet grid on by itself for a
   song answered "slow 12/8" (as if ⌘3 were pressed), so drags snap to the triplet feel. ⌘3 switches back to
   the normal grid. (Andy, 01:13)

4. **When a beat is added or dropped, the tempo stays steady and the count restarts.** No bar is squeezed or
   stretched to keep Live's bar lines on the 1s (that bar would drift against his other samples). The count
   restarts on the new 1, and Drops, Sections, fills and tonA/tonB loops after it sit on the new 1s, even
   though Live's bar numbers after that point are off by the added or dropped beats. Clips cut after the
   restart still start on a real 1. (Andy, 01:14; ADR 0075 item 5)

5. **"1 moved?" is asked, never silent.** When the app hears the 1 move partway through, the song goes in To
   answer with the short question "1 moved?" (details on hover). Andy hears the bar before and after, and taps
   Yes or No. Yes keeps a "Restart" marker on the waveform at the new 1, which he can drag like other markers
   (Live-style); No removes it and the count runs straight through. A song with a restart cannot be Easy until
   answered. In a song's question order it comes after the count question and before the Drop. (Andy, 01:15)
   - It learns like every other question type (ADR 0077): after every 5 "1 moved?" answers the app stops,
     says in plain words what it learned (e.g. "you said No when only the drums shifted"), lists the songs it
     would change, and Andy taps Fix them / Keep old. So he answers a handful, not hundreds. The same holds for
     the three-answer count question in item 2. (Andy asked 01:15: "once I set a few the app gets tuned right?")
   - Not asked of Andy (builder's pick, changeable): the Restart tab colour is pink, distinct from the
     black/white/grey/orange/purple tabs in use.

6. **The Motown full scan waits for this build.** Andy chose to hold the scan until items 1-5 are built, so
   markers come out right the first time rather than being re-placed afterwards. (Andy, 01:16)

## Build order for the app thread

1. Count question with three answers (item 2); the old two-answer topics merge.
2. Waveform and ruler in bars of 3 for `meter: "3"`, and the 3/4 clip signature in the .asd (item 1).
3. Triplet grid on for songs answered 12/8 (item 3).
4. Restart finder: where Beat This's 1 jumps and stays on another beat for 4+ bars, with the voices from
   ADR 0075 item 4 agreeing; "1 moved?" question and the Restart marker (items 4-5). Finders read bars from
   the last restart, not from the song's start.
5. Score on Andy's marked songs before use (Use it / Keep old), as for every finder change.

## Open

- No marked songs with a moving 1 exist yet. ADR 0075 item 11 (the next 25 songs Andy marks, about 12 with a
  shaky count) is what the restart finder is tuned and scored on.
