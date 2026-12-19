# 0088: Export lives in its own module, behind its guard

Date: 2026-12-14. Andy picked idea 3 of the code review (split engine.py by job, Export first), 08:16 UTC.

## Decision
- `app/export.py` holds everything that renames files at export: the names (`format_name`, `_parse_full`, Camelot),
  `export_plan`, `start_export` / `_run_export`, Live tags, the full song's " (ful)" ending (`rename_full`,
  `_move_song`) and `undo_export` / `undo_last_export`. engine.py no longer has them (4,927 -> 4,608 lines); the
  server calls `export.*`.
- The guard lives in `export.start_export`: it refuses an export without a song list ("nothing was renamed"). Before,
  the server checked and the engine function itself still fell back to "every finished song on the drive", the path of
  the Dec 13 accident.
- Behaviour is otherwise identical: the same scenario run on the old engine and the new module (4 songs, stems,
  plan with and without the full song, export of 3, undo) gives the same plans, files, tray, renamed.json, logs and
  undo result (tests/test_export.py keeps a smaller version of it).
- Remove songs (`remove_songs`, `undo_remove`) stays in engine for now: it moves files to Stem App, not export.
