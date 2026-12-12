# 0071: Fewer flags: run on defaults, learn from review, re-fix similar songs

Date: 2026-12-12. Decided by Andy (decision cards in the app thread).

## Context

The Motown batch ran with no teaching: 2 lessons in total and no groups. It flagged 174 songs on the Drop
(no clear Drop 123, finders disagree 51), 97 on tempo (38 folds, 37 mismatches with the name's BPM, 21
Drop tempo, 1 drift), 12 on stems, and 67 damaged files. Of the 37 mismatches, none is x2 or /2;
28 are about 2/3 or 3/2 of the name's BPM (swing/triplet confusion).

## Decision

1. **Run on defaults, then teach from review.** Nothing pauses before a batch to wait for teaching.
   The songs Andy fixes while reviewing the flags are the lessons. Folders whose stems already exist skip
   Split, as now. This replaces the "teach first" pause (batch question `teach`) as the default.
2. **Confirming an unmoved Drop also teaches the finder** (a "finder was right" lesson), not only a moved Drop.
3. **Similar songs are re-fixed automatically.** After each Save or Confirm, the app re-finds Drops in
   the background on *unconfirmed* songs with a very similar error (same flag, same group or close bar-density
   profile). The app then shows "N songs re-fixed" so Andy can look at or undo them. No re-split.
4. **Tempo folds aren't flagged.** Half/double is settled by feel detection (70 vs 140); a fold whose grid
   sits on the drums passes quietly.
5. **A 2/3 or 3/2 mismatch is re-tracked near the name's BPM**, and feel detection (swing vs straight)
   picks the tempo. It's flagged only if the feel still can't tell.
6. **Damaged files aren't flags.** The health check sets them aside before the batch in their own
   "Replace these files" list (with the download list). They stay refused until replaced.
7. **Review shows the most look-alikes first.** Confirm & next starts with the flagged song that has the most
   similar unconfirmed songs, so each fix re-fixes the biggest cluster.

8. **Presets per folder.** Every folder's learned numbers are a preset any folder can start from. The batch asks
   "Start from", pre-selecting the closest folder by song behaviour. A folder that starts from another's preset
   gets its own copy; its fixes don't change the original.
9. **Re-fixed songs clear their flag** when the new Drop is clear, keeping a small "auto" mark that review can visit.
10. **Drift isn't a flag.** The warp markers already follow drift. Tempo moving at the Drop gets an automatic warp
    marker on the Drop's hit. A song is flagged only when its markers miss the drum hits. Both thresholds are
    Grid settings in ms: drift tolerance (default 30 ms) and "flag if off the drums by" (default 20 ms).
11. **A silent vox means Instrumental.** The stem goes to _Silent stems to check as before, the song is tagged
    Instrumental, and it isn't flagged.

## Consequences

Expected flags on a Motown-like folder drop from about 350 to the Drop cases left after a few fixes, plus
real tempo disagreements and stem warnings. A wrong lesson can move other songs' Drops, which is why each
automatic re-fix shows what changed and can be undone. Confirmed songs are never touched.

## Update 2026-12-12 01:27 UTC (Andy): Teach is its own button

Replaces points 2 and 3 above. Save and Confirm change only that song; they no longer teach or re-fix anything.
Teaching happens only when Andy taps **Teach** in the waveform header (shown on a saved song with a Drop). The song
becomes a lesson (and counts as confirmed), and the folder's numbers are re-fitted. The app then counts the
unconfirmed songs with the same Drop problem whose Drop the new numbers would move, and asks "Fix N similar?"
Yes re-fixes them (Undo on the job line); No keeps the lesson and changes no other song.
