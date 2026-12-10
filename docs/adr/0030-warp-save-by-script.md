# 0030. Warps are saved by the batch script pressing Live's Save button

Date: 2026-12-09

## Status

Accepted.

## Context

Live's API cannot write a clip's warp into its `.asd` file. Only the "Save Default Clip" button does, and it saves
every selected clip at once. In the 2026-12-07 to 12-09 warp runs Claude pressed it through screen control, which
stopped whenever the screen-control approval lapsed or Live sat behind a full-screen app. An unofficial tool (AbleKit)
can write `.asd` files without Live, but it does not compute transients, which Beats mode on drum stems relies on.

## Decision

After each chunk is loaded, warped and fully analysed, the batch script itself selects all clips, checks that Live
reports every clip selected, and presses "Save Default Clip" through macOS accessibility. Accessibility is granted once
to the app that runs the script. No Claude screen control is involved.

Every save is then proved: the chunk is cleared, reloaded from disk, and each clip's 1.1.1, markers, BPM and warp mode
are compared with the plan. Only matching files have their `.asd` copied back and logged; the rest are retried once,
then listed.

## Consequences

- Live must be open on a normal desktop Space, not behind a full-screen app, while a run saves.
- The script must not clear or reload clips until the save is confirmed (a chunk was lost once that way).
- Runs on Andy's 16" MacBook in Live 12. Live 11 exposes no buttons to macOS accessibility (that came with Live 12's
  screen-reader support), so it cannot be used; Andy installed Live 12 Suite on the 16" (2026-12-09).
- Live's accessibility tree must be walked element by element; AppleScript's "entire contents" returns nothing.
