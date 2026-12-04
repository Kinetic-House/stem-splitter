# 9. Stems are saved as FLAC

Date: 2026-12-03
Status: Accepted

## Context

Three stems for ~2,000 tracks is large: about 280 GB as WAV, 140 GB as FLAC, 60 GB as MP3 320. Most of that is download time from Modal to the Mac. Rekordbox, Serato and Traktor all read FLAC.

## Decision

Write stems as lossless FLAC, 24-bit, at 44.1 kHz (the separation model's native rate; sources at other rates are resampled on decode).

## Consequences

- Full quality at about half the size of WAV.
- Tags from the source (artist, title, and whatever Mixed In Key wrote, such as key and energy) are copied onto each stem.
- Encoding happens on Modal before download, so only FLAC crosses the network.
