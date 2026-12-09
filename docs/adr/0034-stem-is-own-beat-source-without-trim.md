# 0034. A stem with no recorded trim is its own beat source, locked to the filename BPM

Date: 2026-12-09

## Status

Accepted. Extends the beat source rule (full mix first, drums stem as fallback).

## Context

Many stems were not made by this app (e.g. most of Electronic/Indie Electronic: 948 WAV stems). They were trimmed,
but the trim was never recorded, so beats found in the full mix cannot be moved onto them. Many such songs have no
full mix at all, and some are a tonal stem only.

## Decision

- A stem with no recorded trim is its own beat source: the detector runs on the stem itself.
- The tempo always comes from the BPM in the filename. The detector only places the grid: it picks the beat phase
  and the downbeat that best fit a grid at that BPM (allowing for half, double or dotted time in its own count),
  then drift markers follow the same 30 ms rule.
- Trusted / shaky is judged the same way. Shaky stems with no usable full mix get downbeat only and go on the
  "check by ear" list (no section markers: sections come from the full mix).

## Consequences

- Stems of a song without trims can disagree on where bar 1 is. That is accepted, since each stem has its own 1.1.1.
- Sparse vocal and tonal stems are expected to be shaky more often than drums.
- Rejected: recovering trims by matching stems to the full mix (only covers songs that have one), and piloting a
  different folder first.
