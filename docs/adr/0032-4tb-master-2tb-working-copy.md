# 0032. The 4TB drive stays master; the 16" warps a copy on the 2TB

Date: 2026-12-09

## Status

Accepted.

## Context

Andy keeps using the 4TB drive on the M1 while the 16" warps, so the 16" works on a copy on the "Andy 2TB" SSD.
Two copies of the same songs can drift apart: a song may be renamed or re-trimmed on the 4TB while its copy is out.

## Decision

- The 4TB is the only master. The 2TB holds working copies of the folders being warped and is never synced back
  except for `.asd` files.
- Copies keep each file's original dates, so Live does not treat the `.asd` as out of date.
- After a save, each `.asd` is copied back next to its audio on the 4TB only if the 4TB file still has the same name,
  BPM and trim it was warped with. Otherwise the song is flagged for a rewarp and its `.asd` is not copied.

- Each `.asd` copied back adds a line to the warp log on the 4TB (name, BPM, trim). The M1 plans only files with no
  line, or whose name, BPM or trim has changed, which replaces the hand-made rewarp lists.

## Consequences

- The log starts with only the files already saved under the current marker rule (bar downbeats, drift over 30 ms),
  such as Motown Flac chunk 1, less any file on the 2026-12-09 rewarp lists. Every other existing `.asd` is redone.

- Nothing on the 2TB matters once its `.asd` files are back; it can be wiped and refilled per batch.
- Alternatives rejected: making the 2TB master for its folders (splits ownership of the library), and two-way sync
  (too easy to get wrong across 16,000 files).
