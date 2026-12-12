# 0068 Four-step pipeline, Trim off

Date: 2026-12-11. Decided by Andy (decision card), after the track view mockup.

## Decision

The pipeline has four steps the user configures:

1. **Grid**: beat finder, drift markers, drift tolerance, snap to hits. These build one warp map (old "grid" and "warp full" merged).
2. **Split**: a model for each stem, the backing-vocal stem, the silent-stem check and the output format.
3. **Clips**: for each stem, the first-sound start level, warp mode and launch mode; plus loop length, loop on/off and the gain warning.
4. **Name**: renamed last, with .asd files moved alongside the audio.

The health check always runs first and has no settings.

In practice the steps run in this order: Check, Grid, Split, Andy confirms the Drops, Clips, Name. Each song's warp is written once, after its Drop is confirmed.

**Trim is off by default** and lives in Settings. Clips start on 1.1.1 and stems are never cut, so leading silence is never heard. Trim was also the only step that changed the originals and shifted warp maps.

Felt tempo (half or double) and kick markers (for swung songs) are set per song in the track view, not in the pipeline.

Supersedes the trim-first order in ADR 0064 and the relative trim in Preset 1, except as an option.
