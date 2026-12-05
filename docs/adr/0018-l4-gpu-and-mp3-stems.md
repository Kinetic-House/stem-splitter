# 18. L4 GPU and MP3 320 stems by default

Date: 2026-12-05
Status: Accepted. Supersedes the format in ADR 0009 and the GPU choice in ADR 0005.

## Context

The 7-track pilot ran on an L40S at about 2 cents per track, and its 24-bit FLAC stems were about 11 times the size of the source MP3s. For a ~20 GB library that projected to about $40 to $60 and about 220 GB of stems. Andy asked to cut both.

## Decision

- Default Modal GPU is the L4 (about $0.80/hr vs about $1.95/hr for the L40S). Overridable with `STEMSPLIT_GPU`.
- Keep 2x overlap in inference; quality first.
- Stems are written as MP3, 320 kbps CBR, 44.1 kHz (LAME via ffmpeg). FLAC remains available with `--fmt flac` (Modal) or `--format flac` (local).

## Consequences

- Expected stem size for 20 GB of input: roughly 60 to 70 GB instead of ~220 GB.
- Tiny quality loss from MP3 encoding; acceptable for DJ use.
- Tags (artist, title, Mixed In Key key, comment) are written as ID3 to MP3 stems.
- Cost per track on L4 is to be measured on a short test before each large run.
