# 0057. Second review adopted; FLAC/WAV in, FLAC out

Date: 2026-12-10

## Status

Accepted (Andy took all of docs/PLAN-REVIEW-2.md's suggestions). Amends ADR 0046, 0050, 0051, 0055. Replaces the
2026-12-08 rule "stems keep the source file type".

## Decision

**Formats.** The app takes only FLAC and WAV songs. MP3 and other lossy files are flagged and not processed. Every
stem is written as FLAC, including stems of WAV songs. This removes the MP3 `.asd` and encoder-delay risks.

**Format proof additions (step 1):**
- Pass marks are written before the proof starts. Examples: the grid lands within 2 ms of a Live-saved copy, and there
  are no audible flams at ±20%.
- Extra test files:
  - a title with an accent, `#` and `&`;
  - a song over 6:20;
  - a mono file and a 48 kHz file;
  - a low-confidence song (it still gets two markers, because Live crashes on one);
  - a file Live has already indexed.
- Tag tests:
  - tag files Live has already browsed;
  - change the tags a second time;
  - tag a folder of a few hundred files;
  - check through Live's index that the tags landed.
- Mark app-written `.asd` files read-only and see whether Live copes.
- Plan B for drums: Beats mode preserving fixed 1/16 notes, tried before falling back to Live saving.

**Release 1 additions:**
- **Check library**: compares every `.asd` with the hash ledger, rewrites any that Live replaced, and flags audio whose
  size no longer matches its `.asd`.
- **Never touch audio after its `.asd` exists**: the app never writes into an audio file once it has one. The old trim
  tools are retired for app-run folders.
- **Line-up check**: after each split, the stems are summed and compared with the song.
- **Tags**: written after rename, from one fixed list in Live's own spellings (for example `Key|A♯` plus `Key|Minor`).
  The test review shows any new tags a run would create, for Andy's OK.
- **Listen-list fixes**: a fix that changes BPM or feel renames the song and its stems, carrying their `.asd` files and
  tags, as one undoable step.
- **Space**: the test review shows the folder's projected size against free space.
- **Warp plans**: copied to the drive beside each folder, as well as kept in the database.
- **Listen-list share**: the test review shows the share of songs heading for the listen list.
- **Launcher**: a double-click launcher, errors in plain words, and an Export report button. The page accepts commands
  only from itself.
- **Modal**: the workspace's own monthly budget is set as a backstop, and the month's real spend is checked before the
  first run.
- **AbleKit**: wrapped, not ported. The pin records which upstream fixes it includes.

**Release 2:**
- Files are recognised by fingerprint and size, not only by path. Before any Undo or Update, the app re-scans and
  shows what moved.
- Renames of files used in Live sets relink those sets, with a backup.

**Overbuilt items:** the time estimate uses measured speed only. The preset editor, spectrogram and break finder wait
until Andy asks for them after real runs. Release 3 (the full warp editor) is built only if the release 1 fixer proves
too slow.

**Andy to confirm before the first real run:**
- the same Live 12.x is on every Mac that opens the library;
- Live's automatic updates are off;
- a backup of the folder exists.
