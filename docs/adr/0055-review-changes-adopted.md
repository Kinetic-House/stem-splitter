# 0055. Changes from the plan review, adopted

Date: 2026-12-10

## Status

Accepted (Andy took all of the review's suggestions; see docs/PLAN-REVIEW.md). Amends ADR 0046, 0047, 0051, 0052, 0053, 0054.

## Decision

- **Wider format proof (step 1)**: before anything else, prove on the Mac with the packaged AbleKit helper that:
  app-written `.asd` files load on the grid; Beats-mode transients match Live's own analysis closely enough (A/B at ±20%);
  MP3 sources' encoder delay is measured and corrected; browser tags show in Live, written with Live closed; and the
  file hashes are unchanged after Live opens and closes them.
- **AbleKit pinned and wrapped**: vendored at a pinned commit, built as an osx-arm64 command-line helper. Golden-file
  tests compare its output with Live-saved files. Live's version is logged per run, and the proof is re-run after Live
  updates. The warp plan JSON is the source of truth.
- **State and safety**: run state in SQLite on the M1's internal disk, keyed by volume UUID and path, with atomic
  writes. A hash ledger of app-written `.asd` files decides what counts as hand-saved (ADR 0051). Tags are written only
  while Live is closed and are merged with existing keywords (Andy's own included). The XMP files are backed up for
  Undo.
- **Smaller release 1**: the engine and a minimal page: pick a folder, test review (results, duplicates, cost), OK,
  progress, listen list with drag-the-1 and tempo nudge, and notifications.
- **Moved to release 2**: preset editor, Update previews, queue, the self-correcting time estimate, the spectrogram,
  the library catalogue, and drift-marker editing. Release 3 is the full Live-style editor. Nothing is dropped.
- **Feel later**: release 1 uses the preset's feel plus a listen-list flag when Beat This and MIK disagree by an
  octave. The snare-based detector (ADR 0053) comes once it has been measured on test songs.
- **Tags in two waves**: wave 1 is width, tone, fidelity, swing, era (AcoustID + MusicBrainz first release, not file
  year), and instruments from the model's own bass, guitar and piano outputs. Wave 2 is vocal type, loopable, and the
  classifier for the "other" part. Each wave-2 tag needs an accuracy check on about 50 labelled stems before it is on by
  default.
- **Bleed is advisory**: it is shown in the review but is no longer one of the silence checks (ADR 0052 keeps two
  checks: bars with sound, overall loudness).
- **Uploads**: resumable, WAV/AIFF converted to FLAC before upload, and estimates shown in days where needed.
