# Build plan: the stem pipeline as one app

Design: ADR 0043 to 0056 (2026-12-10). Review: docs/PLAN-REVIEW.md. Steps run in this order, and each one ends with
something Andy can try. Not touched by this work: the Motown warp run in progress on the M1.

## Step 1: format proof (ADR 0046, 0055)

On 5 songs (full tracks and stems, drums in Beats mode, at least one MP3 source), using the pinned AbleKit build
packaged as an osx-arm64 helper on the Mac:

- Write each `.asd` from our warp plan and our onset-detected transients, with no Live save.
- Trim a stem, then re-trim it. Each time, rewrite its `.asd` from the full song's markers shifted by the cut.
- Compare our transients with Live's own analysis of copies of the same stems, and A/B a hard drum loop at ±20%.
- Measure and correct the MP3 encoder delay.
- Write browser tags with Live closed, then confirm Live shows them.
- Hash every file, open and close them in Live, and check that nothing changed.

If this fails, fall back to Live saving (with the 16" as an optional second worker) and revisit.

## Step 2: model bake-off (ADR 0056)

On the same songs, run BS-RoFormer SW alone against per-stem chains: a vocal specialist (Mel-RoFormer) first,
a drum specialist on the remainder, tonal = what's left, plus SubRoformer. Andy compares them by ear. Cost per song
is reported for each, and the winner becomes the default chain.

## Release 1

1. **Engine.** Resumable per-folder job with SQLite state on the internal disk, atomic writes and an `.asd` hash
   ledger. It runs these steps:
   - Health check, holding back songs with no MIK key.
   - True duplicates via Chromaprint plus duration.
   - Downbeats with Beat This, one 60-180 tempo range, and the preset's feel with an octave-mismatch flag.
   - Full-track warp plan and `.asd` write, keeping hand-saved warps.
   - Resumable upload, then the Modal split.
   - Stem warps and silence trim.
   - Silence checks (bars with sound, loudness; bleed advisory).
   - Wave-1 tags, written with Live closed and merged with existing keywords.
   - Rename.
   - Whole-folder Undo, keep-awake, and pause/resume when the drive drops.
2. **Minimal page.** Pick folder and preset. Test-song suggestions with swap. Test review with a player (results,
   duplicates, cost estimate, OK). Run progress, listen list with drag-the-1 and tempo nudge, macOS notifications,
   $75 monthly cap.
3. **First real run** on a new, not-yet-split folder.

## Release 2

Preset editor and tag choice, Update previews per folder, queue, self-correcting time estimate, spectrogram toggle,
drift-marker editing, read-only library catalogue, snare-based feel detector, wave-2 tags (each after an accuracy
check), optional break finder, Modal storage view and retention setting.

## Release 3

Full Live-style warp editor, then drop the Live check from the test run.
