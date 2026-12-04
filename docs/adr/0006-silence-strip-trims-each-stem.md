# 6. Silence strip trims each stem's start and end on its own

Date: 2026-12-03
Status: Accepted (revised 2026-12-03: per-stem trimming replaces same-cut-on-all-stems)

## Context

"Strip silence under -20 dB" could mean trimming the start and end, muting quiet passages inside, or cutting quiet passages out. Andy chose to trim only the start and end. Asked whether all three stems should share one cut (staying aligned) or each be trimmed independently, Andy chose independent trimming so no stem begins or ends with dead air.

## Decision

After Stem split, each stem (vocals, tonal, drums) is trimmed independently: leading audio before the first moment above -20 dBFS and trailing audio after the last moment above -20 dBFS are removed. Nothing inside the stem is muted or removed.

## Consequences

- Each stem starts on its first sound, with no dead air.
- The three stems of a track no longer line up with each other or with the original by sample position; in DJ software each needs its own beatgrid.
- The trim offsets (start and end, in samples) are recorded per stem in the batch log and written to a tag, so alignment can be reconstructed if ever needed.
- A short fade (a few milliseconds) is applied at each cut to avoid clicks.
- A stem that never rises above -20 dBFS (for example vocals on an instrumental track) is flagged and not written as an empty file.
- The -20 dBFS threshold is a setting, not a hard-coded value.
