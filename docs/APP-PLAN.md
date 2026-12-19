# Build plan: the stem pipeline as one app

Design: ADR 0043 to 0066 (2026-12-10). Reviews: docs/PLAN-REVIEW.md and docs/PLAN-REVIEW-2.md, both adopted
(ADR 0055, 0057). Input is FLAC or WAV only, and every stem is FLAC. Steps run in this order, and each one ends with
something Andy can try. Not touched by this work: the Motown warp run in progress on the M1.

## Step 1: format proof (ADR 0046, 0055, 0057)

Write the pass marks down first. Examples: the grid lands within 2 ms of a Live-saved copy, and there are no audible
flams at ±20%.

Test files: 5 songs (full tracks and stems, drums in Beats mode), plus:
- a title with an accent, `#` and `&`;
- a song over 6:20;
- a mono file and a 48 kHz file;
- a low-confidence song (two markers);
- a file Live has already indexed.

Use the pinned AbleKit build, packaged as an osx-arm64 helper on the Mac, to do the following:
- Write each `.asd` from our warp plan and our onset-detected transients, with no Live save.
- Trim a stem, then re-trim it. Each time, rewrite its `.asd` from the full song's markers shifted by the cut.
- Compare our transients with Live's own analysis, and A/B a hard drum loop at ±20%. If it fails, try plan B:
  Beats mode preserving 1/16 notes.
- Tags: write them after rename, in Live's own spellings, with Live closed. Include files Live has already browsed,
  re-tag them once, and tag a folder of a few hundred files. Check through Live's index that the tags landed.
- Hash every file, open and close them in Live, and check nothing changed. Try making the `.asd` files read-only.

If this fails, fall back to Live saving (with the 16" as an optional second worker) and revisit.

## Step 2: model bake-off (ADR 0056)

On the same songs, run BS-RoFormer SW alone against per-stem chains: a vocal specialist first, a drum specialist on
the remainder (tonal = what's left), and SubRoformer. Andy compares them by ear, with the cost per song shown, and the
winner becomes the default.

## Release 1

1. **Engine.** Resumable per-folder job with SQLite state on the internal disk, atomic writes, an `.asd` hash ledger,
   and the warp plans also copied to the drive. It runs these steps:
   - Health check: flag files that aren't FLAC/WAV and hold back songs with no MIK key.
   - True duplicates (Chromaprint plus duration).
   - Downbeats with Beat This, anchored where the drums come in unless the intro grooves (ADR 0058); vocal and tonal stems start on the beat of their first sound, the drop as marker 2 (ADR 0059); a drum fill or kick-less perc intro before the kit's first downbeat is cut into its own (fill) or (perc) file (ADR 0060); vox/ton names carry their first sound's beat offset, e.g. `-1 (vox)` (ADR 0061), one 60-180 tempo
     range, and the preset's feel with an octave-mismatch flag.
   - Drum transients from our detector at the dense setting (Andy preferred it to Live's own in the A/B test).
   - Full-track warp plan and `.asd` write, keeping hand-saved warps.
   - Resumable upload, then the Modal split to FLAC.
   - Line-up check (stems summed against the song).
   - Stem warps and silence trim (audio is never touched after its `.asd` exists).
   - Silence checks (bars with sound, loudness; bleed advisory).
   - Rename, then wave-1 tags (Live closed, merged, Live spellings).
   - Whole-folder Undo, keep-awake, pause/resume when the drive drops, and Check library.
2. **Minimal page.** Intuitive, user-friendly and sleek (Andy, 2026-12-10). It gets a UI design pass (wireframe and spec)
   before it's built. A progress meter shows which step the folder is on, with the estimated time and cost for the folder.
   - Double-click launcher; the page accepts commands only from itself.
   - Pick folder and preset, with test-song suggestions you can swap.
   - Test review with a player, showing results, duplicates, cost, projected size against free space, the
     listen-list share and any new tags, then OK.
   - Progress from measured speed.
   - Listen list with drag-the-1 and tempo nudge. A fix that changes BPM renames the song and its stems with their
     `.asd` files and tags.
   - Plain-word errors and Export report.
   - macOS notifications and the $75 cap, with Modal's own workspace budget as a backstop.
3. **Before the first real run, Andy confirms:**
   - the same Live 12.x is on every Mac;
   - Live's automatic updates are off;
   - the folder is backed up.

   Then run a new folder that hasn't been split yet.

## Release 2

- Files recognised by fingerprint and size, with a re-scan before any Undo or Update.
- Live-set relinking on renames.
- Update previews per folder, the queue and the read-only library catalogue.
- Drift-marker editing.
- Snare-based feel detector.
- Wave-2 tags, each after an accuracy check.
- Per-stem model chains, if the bake-off picked one.
- Modal storage view and retention setting.
- Only if Andy asks after real runs: the preset editor page, the spectrogram and the break finder.

## Release 3 (only if needed)

A full Live-style warp editor, built only if the release 1 fixer proves too slow on a real listen list. After that,
the Live check is dropped from the test run.

Note (Andy, 2026-12-10): all Macs run Live 12.4.16 with auto-update off. When Andy moves to Live 13, re-run the format
proof once before trusting app-written .asd files there.

Release 2 also adds the watch folder (ADR 0063): songs dropped into a watched Places folder are queued automatically.
Before the grid, original full songs are trimmed in place below -40 dB at start and end, once, with Undo (ADR 0064).
Tempo comes from Beat This (MIK picks the octave), key from Mixed In Key (ADR 0065).
