# 0074 After a batch, the app asks a few questions per song type to tune itself

Date: 2026-12-12 · Decided by: Andy (19:08-19:18 UTC, grilling on cards)

Builds on: the 3-finder vote and Easy/Check/Hard piles, the answer key (songs Andy touched), tuning rounds with
Use it / Keep old (memory notes tuning-loop, difficulty-piles), ADR 0072 (folder presets).

## Why

Tuning by marking a long list of songs is slow and doesn't tell the app *which kind* of song it gets wrong.
Andy wants the app to ask him questions, but not hundreds: a few per type of song, then apply the answer to
the rest of that type.

## Decision

1. **When.** Questions come only after the batch has run. Nothing is asked before or during it.

2. **Song types.** After the batch, every unsure song (Check or Hard) gets a type made of two parts:
   - how it opens: cold start, drum intro, grooving intro, quiet intro, pickup start, no drums;
   - what the app is unsure about: e.g. "singer and band point to different bars", "no clear groove",
     "Section unclear", "70 or 140?", "major or minor?".
   Example: "drum-intro songs where the singer and band disagree". Only these combinations are asked about.

3. **Topics, in order.** Everything the app is unsure of is asked, one topic at a time: all Drop questions
   first, then Section, then tempo feel, then key. A Drop answer re-judges the song, so it can clear later
   questions before they are shown.

4. **What one question is.** The app plays 4 bars from guess A and from guess B (the two finders that
   disagree): "Which one is the Drop?" **A / B / Neither**. For the other topics the same shape:
   - Section: "Which one is where the singer comes in / the band changes?" A / B / Neither;
   - Tempo feel: the click at both speeds, "70 or 140?";
   - Key: "Happy or moody?" (major vs minor), or the multiple-choice key list when the clash is wider.
   **Neither** plays the third finder's guess C; if that's wrong too, Andy drags the marker in the waveform.
   That still counts as an answer.

5. **Five per type.** Each type is asked on 5 songs (all of them if the type has fewer than 5). The app picks
   the 5 most typical songs of the type. Every answer goes into the answer key as a touched song.

6. **Where.** The question sits in a bar on top of the song's own view, so Andy can click around the
   waveform and listen for context. A **Questions (N)** filter in the library lists the songs still to ask.
   Answering A/B saves that marker and stays on the song; **Next question ›** moves to the next one.
   Answering doesn't confirm the song; Confirm stays separate.

7. **Applying.** After the 5th answer of a type the app shows the result for that type straight away, e.g.
   "Drum-intro songs: 34 would move, your 5 now right 2 → 5", with listen links for songs that get worse.
   **Use it / Keep old**. Never automatic. Use it re-places markers and rewrites the .asd of unconfirmed songs
   of that type (with undo); confirmed songs never change.

8. **One more round.** After Use it, songs are re-sorted into Easy/Check/Hard. If 10 or more songs of that
   type are still unsure, the app offers one more round of 5 for it, then stops asking about that type.
   What's left stays in Check/Hard to fix by hand.

9. **Carries over.** The answers are saved in the folder's preset. A new folder that starts from that preset
   (e.g. R&B from Motown) only asks about types the preset hasn't learned yet.

10. **Replaces** the 🎯 To mark tab (becomes the Questions filter) and the Find better tuning button (becomes
    the per-type Use it / Keep old). Cut mode and the Teach tray for fills and tonA/tonB stay as they are.

## Not decided here

- Exact thresholds for "most typical" song and the opening-type detector reuse the existing group code
  (tuning groups, ADR 0071) unless the build shows they don't separate types well.
