# 0033. Warp marker rules: drift markers when the beats are trusted, section markers when not

Date: 2026-12-09

## Status

Accepted.

## Context

Andy wants each stem on Live's grid with as few warp markers as possible. Live drummers drift, so a single tempo is
not enough, but a marker on every beat mangles the audio and is hard to edit. The beat detector is sometimes wrong:
its tempo may not fit the filename BPM even at half, double or dotted time, or the drums would need a marker on most bars.

## Decision

- Every stem: the first marker is 1.1.1 on its first downbeat. Markers only ever sit on a bar's downbeat.
- **Trusted** stems get drift markers: the fewest extra markers, on bar downbeats, so every detected beat sits within
  30 ms of the grid.
- **Shaky** stems (detector untrusted) get section markers instead: one on the downbeat at the start of each song
  section (verse, chorus, pre/post-chorus, bridge, outro), found by a song-structure model on the full mix, with a
  straight grid at the filename BPM in between. Every shaky stem also goes on a "check by ear" list.
- Stems with no downbeat found get no `.asd` and go on the same list.
- Drums warp in Beats mode, everything else in Complex Pro, at the BPM in the filename.

## Consequences

- The structure model must be tested on a handful of songs before it is relied on.
- The warp log marks shaky and no-downbeat stems so they are not retried until their name, BPM or trim changes.
- Rejected: section markers on every stem (more markers than needed where beats are trusted), section markers alone
  (drift inside long sections), and Live's own auto-warp (many markers, wrong 1.1.1).
