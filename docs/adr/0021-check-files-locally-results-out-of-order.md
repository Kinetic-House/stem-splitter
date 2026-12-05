# 21. Check files can be decoded on the Mac; take Modal results as they finish

Date: 2026-12-05
Status: Accepted

## Context

The first full Motown run stalled after 71 of 1,601 tracks. 13 damaged (not blank) MP3s failed to decode on Modal, and because results were read back in input order, nothing more was written while those inputs were stuck.

## Decision

- Before sending anything, the Mac decodes every pending file with ffmpeg (8 at a time). Files that fail are skipped and listed at the end; re-copying a good version and re-running picks them up.
- Modal calls carry the track's index and never raise; results are taken in the order they finish (`order_outputs=False`), so one slow or broken track cannot hold up the rest.
