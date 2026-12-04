# 6. Silence strip trims start and end only

Date: 2026-12-03
Status: Accepted

## Context

"Strip silence under -20 dB" could mean trimming the start and end, muting quiet passages inside, or cutting quiet passages out. Cutting out or shifting audio would break alignment between the three stems and the original track, which matters for DJ mixing.

## Decision

Silence strip only trims leading and trailing audio that is below -20 dBFS. Nothing inside the track is muted or removed. All three stems of a track are trimmed by the same amount, so they stay sample-aligned with each other.

## Consequences

- The trim points come from the combined signal of the three stems (equivalently, the mix): the cut starts where any stem first rises above -20 dBFS and ends where the last one falls below it.
- A stem that is silent for a long stretch inside the track (for example an acapella during an instrumental break) keeps that silence.
- Stems will not line up with the untrimmed original by sample position; the trim offset is recorded per track so it can be reconstructed if needed.
- The -20 dBFS threshold is a setting, not a hard-coded value.
