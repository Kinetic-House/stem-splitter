# 0058. Anchor the grid where the drums come in, unless the intro grooves

Date: 2026-12-10

## Status

Accepted (Andy, after Golden Lady's grid drifted under its long piano intro in the format proof).

## Decision

- The full song's grid is anchored at the first downbeat where the drums come in: 1.1.1 sits there, and the warp
  markers follow the song from that point.
- Exception: if the intro already has a steady groove (a highly rhythmic intro or a bass intro), the grid is anchored
  from the intro instead, as now.
- With a loose intro, the intro stays in the file ahead of 1.1.1, the same way a pickup does (ADR 0036). It isn't
  forced onto the grid. The song is not put on the listen list for that alone.

How the app decides that an intro "grooves", all measured from the start of the song up to where the drums enter:
- **Drums enter**: the first bar where the drum stem has sound above -20 dB in at least 3 of its 4 beats.
- **Steady**: Beat This finds beats through the intro, and the gaps between them vary by under 3% across at least
  4 bars.
- **Rhythmic**: at least half of the intro's beats have a clear onset on them, in the bass part of the model's output
  (bass intro) or in the tonal stem (rhythmic intro).
- If the intro passes both checks, the grid is anchored from the intro. Otherwise it's anchored where the drums enter.
- Songs with no drum stem at all keep today's behaviour and go on the listen list if the grid is uncertain.

## Consequences

- A downbeat where the drums enter that lands off a bar of the old grid is no longer averaged in. The grid is built
  forward from that downbeat.
- Tested first on Golden Lady and the other format-proof songs.
