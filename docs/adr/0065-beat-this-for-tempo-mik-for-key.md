# 0065 Beat This for tempo, Mixed In Key for key

Date: 2026-12-10. Decided by Andy during the step-by-step test.

- **Tempo** comes from Beat This's beats on the full song (decimal BPM, the same beats the warp grid uses).
- **Key** comes from Mixed In Key (initialkey tag / name), which Andy still runs first.
- MIK's BPM is only used to pick the octave: when Beat This tracks 8th notes or half notes (about 2x or 0.5x MIK),
  its grid is folded to MIK's octave. Any other disagreement over 2% puts the song on the listen list with both
  numbers shown.
- The felt-tempo rule (one 60-180 range, feel detection with the preset as fallback, ADR 0053) then decides
  normal/double/half for the name, e.g. jungle at 160 not 80 (MIK said 80 for Phiziks "Nobody").
- MIK now names files `Key - BPM - Artist - Song` (2 decimals); the app reads both that and the older `BPM_Key`.
