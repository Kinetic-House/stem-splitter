# 0073: Tonal section loops (tonA / tonB)

Date: 2026-12-12 (Andy, 02:48-02:56 UTC, grilling on cards)

## Decision

Next to the full `(ton)` stem, each song gets two 8-bar loop files cut from the tonal stem, so verse and
chorus can be auditioned separately in Live's browser (which only previews a file from its start):

- `(tonA)`: 8 bars from the song's lower-energy section (usually a verse).
- `(tonB)`: 8 bars from its higher-energy section (usually a chorus). It does NOT need vocals: if the busiest
  part is a solo or break, that wins.

How the sections are found:
- Energy comes from the FULL song, bar by bar on the song's grid (the cut still comes from `(ton)`). A first
  test on 20 Motown songs showed busyness (onset density / spectral flux) plus brightness (centroid) separates
  parts far better than loudness (flux alone 15/20 sure vs RMS 9/20).
- The song is split where the energy shifts most; a section must be an established groove lasting more than
  4 bars. The cut starts on the section's first bar (the shift), not on a fixed 8-bar phrase.
- Fades and outros are left out (last 16 bars, and anything after the level drops for good).
- A section shorter than 8 bars is skipped for the next-best one that lasts 8+.
- Cuts are made automatically. When A and B are too close in energy, no cut is made and the song is flagged.
  Moving a box in the app re-cuts the file.

Clip settings: the same as `(ton)` (warp from the full song's map, launch mode, quantize, velocity), loop on
over the cut. Drums and vocals get no A/B cuts.

Length (Andy 03:07): a setting under Clips › Section loops (4 / 8 / 16 bars, default 8), plus On/Off. Cuts are
whole bars measured on the full song's warp map (not the raw downbeat list), so they loop cleanly. In the track
view the two boxes show as dashed yellow regions with a tonA / tonB tab; dragging a tab moves the box by whole
bars, and Save re-cuts that file (kept as Andy's from then on).

## Why

Andy scrolls Live's browser to find parts. One long tonal file previews only from its start; short loops of
each part preview and drop in like samples, as fills already do (ADR 0067, fill cut files).

## Update 2026-12-12 03:17 UTC: cut only on a confirmed grid

Fills and tonA/tonB depend on the grid, so (Andy) their files are cut only once the song is confirmed (Save or
Confirm). The batch only places the A/B boxes (and flags too-alike parts); a Fill waits the same way.

Update 2026-12-12 03:49 (Andy): the Fill has no separate Approve step any more. Like tonA/tonB, the
(fill) file is cut when the song is confirmed (Save/Confirm); a moved Fill box re-cuts on the next Save. The
"Approve fill" button and the "Fills to approve" tab are gone.
