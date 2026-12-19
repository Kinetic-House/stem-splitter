# 0064 Trim full songs in place before the grid

Date: 2026-12-10. Decided by Andy ("Yes, trim the originals").

Before Beat This and the grid step, the app strips silence below -40 dBFS (Andy, 20:49; stems keep -20 dB) from the start and end of each original
full-song file, in place, once. The grid, the drop and every stem's warp map are then built on the trimmed song.

Safeguards:
- Done once per song: the cut is recorded in the file's STEMSPLIT_TRIM_SAMPLES tag, so a re-run never trims again.
- All tags (Mixed In Key key/BPM, artist, title, art) are kept; FLAC stays FLAC, WAV stays WAV, same bit depth.
- The cut head and tail are saved under the folder's app state, so the folder's Undo (ADR 0051) can put them back.
- A full song with a hand-saved Live .asd (ADR 0051) has its markers shifted by the cut and rewritten, so the warp
  Andy saved still lands on the same music.
- Only after Andy has confirmed the folder is backed up (pre-run check).

Thresholds (Andy, 20:50): full songs -40 dB; vocal and tonal stems -40 dB (trim, and their first-sound marker in
ADR 0059); drum, fill and perc stems -20 dB.
