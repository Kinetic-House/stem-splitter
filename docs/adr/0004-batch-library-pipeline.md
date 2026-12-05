# 4. Batch library pipeline in four stages

Date: 2026-12-03
Status: Accepted. Stage order superseded by ADR 0015 (input is already Mixed In Key scanned).

## Context

Andy's real goal is to process a music library of about 20 GB (likely ~2,000 tracks) for DJ use, not just split single songs. Key detection should use Mixed In Key, which is proprietary desktop software Andy runs on his Mac and cannot be run in the cloud.

## Decision

The app's main job is batch processing a library through four stages:

1. **Rename** (app): clean filenames to `Artist name - Song name`, removing track numbers, stray hyphens and other junk. Andy reviews a before/after list before any file changes.
2. **Key detect** (Andy, locally): Andy runs the renamed files through Mixed In Key on his Mac. This is a manual step outside the app.
3. **Stem split** (app, cloud GPU): each track becomes three stems: Acapella, Tonal and Drums.
4. **Silence strip** (app): remove silence under -20 dB from the stems.

Single-song drag and drop stays as a secondary use of the same engine.

## Consequences

- The app needs a library/batch concept with per-track status, so a run can stop and resume.
- Stage 2 is a hand-off: the app must accept files back after Mixed In Key and preserve whatever Mixed In Key wrote (tags and/or filename key prefix).
- Stems are produced from one 4-source model pass (vocals, drums, bass, other) and summed: Tonal = bass + other.
- Originals are never modified in place; outputs go to a separate location.
- Output size is large (three stems per track), which drives the choice of output format and the upload/download design.
