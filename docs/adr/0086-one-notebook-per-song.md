# 0086 One notebook per song, on the 4TB, found by sound

Date: 2026-12-14 · Decided by: Andy (04:17-04:20 UTC, cards in the thread "Give each song one notebook", after the
codebase review ranked it first)

## Where things stood

A song's facts were spread over many files on the MacBook Pro: `state/undo/<folder name>-<path hash>/marks.json`
(markers, parts, notes, tags, feel, key...), `beats-cache.pkl` and `grid-notes.json` (the grid) in the same folder,
and `state/app/answer-key.json` (answers kept for tuning, keyed by library path). Seven parts of the code opened the
marks file directly, and every rule change (Pre-chorus to Pre, the Pickup's own slot) was patched in as the file was
read. The app carried answers across its own renames, but a folder moved or renamed in Finder (like the planned
decade tree) lost the link to all its answers.

## Decision

1. **One notebook per recording**, holding its marks, grid, tuning answer and history. Every read and save goes
   through `app/notebook.py`; nothing else opens these files.
2. **On the 4TB**, in `Stem App/Notebooks` (one JSON per song, plus an index of where each recording has been seen).
   It travels with the drive to any Mac and keeps Music Stems music-only. (04:18)
3. **Found by sound.** A song's id is a hash of 20 s of its samples from the middle plus its length, so moving,
   renaming or retagging in Finder keeps its answers. Cheapest checks first: same path/size/date, then same size and
   sample count (a Finder move), then listening. (04:18)
4. **Identical recordings share one notebook**: answer once, every copy updates. Different edits sound different and
   stay separate. (04:18)
5. **Every change is kept with its date and who made it** (Andy from the page, or the app). Undo can go back to any
   save; the learning can see where the app's guess was before Andy moved it. (04:18)
6. **A new copy of a song** (a fresh download of a damaged file) takes the old answers only when it lines up: same
   length within half a second and the same loudness outline at the same time (within 20 ms). Otherwise it starts
   fresh. (04:19)
7. **Built on its own branch and tested on a copy of all the answers**; the app thread installs it when Andy is idle.
   The old files are never changed by the move-over and stay as a backup. (04:19)

## Not in this step

Folder-wide state stays where it is: settings and presets, the tray, questions, tuning/learning files, listening
caches (`hear`, outlines), `warp-stems.json`, `levels.json` and the `.asd` backups. Folding the learning systems
together is its own idea (codebase review #4).

## Moving over

`tools/notebook_move.py --home <Notebooks folder>` reads the old files and writes notebooks. Old answer folders are
matched to library folders by name + path hash; folders moved since are rescued song by song when exactly one file in
the library has that name. When two sources disagree, Andy's checked answers win (confirmed, or in the answer key), even
from an old test copy (Andy, 04:54); then the song's own folder, then the one with more answers. The answers not used
stay in the song's history, and each case is in the report CSV. A test run on a copy of all answers (04:28-04:53 UTC,
MacBook Pro): 2,640 songs in 24.5 min, 30/30 spot-checked songs match, 122/122 tuning answers. Answers whose song file is gone (trashed test folders) are kept
under their old path so the learning still uses them.
