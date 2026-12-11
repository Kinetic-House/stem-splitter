# 0069 The full song's warp map is never changed by the pipeline

Date: 2026-12-11 · Decided by: Andy

## Decision

Once the full song's warp map exists, no step of the pipeline changes it.
This covers a map the app wrote and one Andy saved by hand in Live.

- Split, Clips, Name, the silent check, tags and Undo read the full song's map. They never write it.
- Stems are never warped on their own (Andy, 03:46): no per-stem warp markers or warp-mode menu in the app. A stem's .asd holds a straight copy of the full song's map.
- Stems get a **copy** of the map. Per-stem clip starts, start levels, warp modes and launch settings go only in the stem's own .asd.
- Trim stays off (ADR 0068). If it is ever turned on, it skips any song that already has a warp map, because cutting audio would shift every marker.
- Every stem must match the full song's length to within 1 ms, measured in seconds; a stem at another sample rate is fine. The silent check flags any stem that doesn't.
- When Andy edits the map, every stem gets the new copy.
- Rename moves the .asd with the audio, byte for byte.
- Only Andy changes the map: by dragging markers, the Drop or the tempo in the track view, or in Live. Re-running a step never rebuilds an existing map. A full-song .asd that is newer than the app's own is treated as Andy's and kept.

## Why

The full song's grid is the master that every stem lines up to. Silent changes to it break the stems and Andy's hand fixes.
