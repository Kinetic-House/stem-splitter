# 13. Pilot on 7 tracks before the full library

Date: 2026-12-03
Status: Accepted

## Context

A full run over ~20 GB means hours of upload/download and a few tens of dollars of GPU time. Settings (rename rules, model checkpoint, silence threshold, naming) are cheaper to fix on a small set.

## Decision

Run every stage end to end on a pilot of 7 tracks that Andy chooses and places in a folder he points Claude to. Andy listens to the stems and checks the names. Settings are tuned, then the full library is run.

## Consequences

- The pilot exercises the full hand-off, including Andy running Mixed In Key between Rename and Stem split.
- The batch runner must work identically for 7 tracks and 2,000, so the pilot is a true test.
- Pilot GPU cost is well under $1.
