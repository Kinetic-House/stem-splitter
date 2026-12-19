# 0053. One tempo range for names, and the feel as a tag

Date: 2026-12-10

## Status

Accepted. Replaces per-genre tempo folding for runs in the app.

## Context

This is a sampling library. Andy does not want double-time jungle to come up when he searches 85, and slow soul stays
at its slow (halftime) tempo, as in his 2026-12-09 rule.

## Decision

- The filename BPM is the tempo the drums feel like, inside one range for every genre: **60 to 180**. Only a reading
  outside that range is halved or doubled.
- The app detects each song's feel (normal, double-time or half-time) from its drum stem and downbeats: where the
  snare lands (on 2 and 4, or on 3) and how dense the kick is. Each genre preset sets the fallback feel. Songs the
  app is unsure about use the fallback and go on the listen list.
- The feel is written as a Live browser tag, so Andy can filter by it.
- The detector is checked on the test songs of each folder.
