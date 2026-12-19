# 0046. The app writes the .asd warp files itself

Date: 2026-12-10

## Status

Accepted. For runs in the app this replaces Live saving warps (ADR 0030, 0031, 0038).

## Context

Live opening and saving `.asd` files one at a time was the bottleneck: it froze on batches of 100, ran in batches of
75, and needed Live visible on a normal desktop. Andy's principle (2026-12-10): "use Ableton as little as possible for
this whole pipeline". Warps must still live in `.asd` files, because Andy browses stems in Live's browser.

AbleKit (github.com/Bamo16/AbleKit, .NET, unofficial) now writes a complete Live 12 `.asd` for audio Live has never
opened: from a Live-saved sibling, or from nothing, with the waveform overview drawn as Live draws it and the
transients the caller supplies. It does not detect transients. Its README says Live accepts these files and leaves
them as written, as far as it was tried.

## Decision

- The app writes every `.asd` (full tracks and stems) itself, with transients from our own onset detection. AbleKit
  is a library inside the app (or its writer is ported); no Live save is involved.
- The full song's `.asd` is the grid reference for all its stems. A stem's warp is the full song's markers shifted by
  however much audio was trimmed from the stem's start (ADR 0036). Whenever a stem is trimmed or re-trimmed later, the
  app reads the full song's `.asd` again and rewrites the stem's `.asd` with the new shift, so the stem stays on the
  full song's grid.
- For now Live opens only the test-run songs, as a check that the files load, play on the grid and keep their markers
  (Beats mode on drums included).
- Goal: drop that check and never need Ableton.
- The first build step is a 5-song proof on Andy's files before anything else depends on it.

## Consequences

- No Live batches, restarts, accessibility grants or screen control in a run, so the M1 + 16" Live split (ADR 0031)
  is no longer needed. Andy had chosen the 16" as an optional second Live worker reading the 4TB over Wi-Fi; that stays
  only as a fallback if direct writing fails.
- The format is undocumented, so a Live update could break it. The test-run Live check is what catches that.
- The app needs a .NET helper (or a port of the writer) next to the Python backend.
