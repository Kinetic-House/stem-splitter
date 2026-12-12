# Marker lab (read-only experiments, 2026-12-12)

Scratch scripts behind ADR 0075. They run on the app's saved listening (`STATE/hear`) and the Motown beat cache with
numpy only: no audio is decoded and nothing in the app's state is written.

- `lab.py` finder functions copied from `app/engine.py` at 739ca00, with stand-ins for the audio helpers.
  It expects `~/mnt/Stem Extractor/state` (the device sandbox path); change `ST` to run elsewhere.
- `base.py` Drop vote vs Andy's marked songs (lab baseline: 11 of 19).
- `phase.py` which beat is the 1: Beat This vs bass, kick, chords, backbeat.
- `meter.py` Beat This's beats per bar; a naive felt-beat regroup for songs in 3.
- `count.py` the bar-count prototype: drums repeating every 3+6 beats vs 2+4, and swing.
- `diag.py` per-beat levels around a marker.
- `lrc.py` first time-stamped lyric line (LRCLIB search results saved as JSON) vs the vocal finder.

These are prototypes to port, not app code. Truths: `tools/data/marker-lab-truths.json`.
