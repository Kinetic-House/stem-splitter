# 0092: Andy's answers on songs whose audio is gone are still scored

Date: 2026-12-14 (Andy picked "Honest scoring first" from the app review, 16:06 UTC)

## Why

The test folders were trashed on 2026-12-13. The answer key kept their answers (78 of 127 entries on the Mac, 73
with The One), but `scoreboard.truths()` only took songs whose file exists, so the board and every lesson ran on
49 songs. What the app heard on those stems (`state/app/hear`, by the old stem path) and their grids (the old
`state/undo/<folder>-<hash>/beats-cache.pkl`) are still there, which is all the finders read.

## Decision

- `scoreboard.ghost(song)` reads what is left of a gone song: old grid, old marks, the stems with saved listening.
  It needs a grid and a heard drum stem.
- `scoreboard.ghosts()` is a context manager: inside it `engine.beats_for`, `mark_of` and `stem_path` answer for
  those songs from that; every other song is untouched. `dry()` opens it; a lesson opens it around its fits.
- `hear._load` on a stem that is not on disk returns the saved listening (a band never heard is an error; nothing
  can be listened to again). `engine._saved` (chords, held notes) does the same. The section and parts feature
  caches key a gone stem as "gone".
- `truths()` adds a gone answer when its ghost is complete and the same song (same file name) is not answered on
  disk too or already taken from a newer gone answer: one answer per song.
- A gone answer counts for The One and the next part. It counts for Intro and Pickup only if answered since they
  became separate markers (`OLD_RULES`, 2026-12-13 06:40). It never counts for tempo (its first-tracked grid is
  not kept), parts, fills or loops (those come from notebooks).
- The board lists them under `gone`.

## Limits

- The One per kind of song is fitted only on songs still in the tray (a gone song has no tray row, so no kind).
- A singing check on bars never measured before cannot run on a gone vocal stem. That song is then not scored for
  that marker (a miss would be the missing audio's, not the finder's); the board lists it under `unheard`. On the
  Mac's frozen copy this is 12 gone songs, all on the next part.
- Old grids are what `beats-cache.pkl` held when the folder was trashed.
