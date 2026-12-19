# 0079 The waveform's feel: plain pointer, calm scrolling, one click rule, Follow

Date: 2026-12-13 · Decided by: Andy (01:33-01:39 UTC, grilling on cards in the thread
"Improve the waveform's feel")

Reference: Ableton Live 12's Clip View (standing rule). Andy uses a **Magic Mouse**, so every rule here is
judged for one-finger swipe scrolling and clicks on a touch surface.

Code read at 8b646fb (app/index.html). Nothing in the app was changed by this ADR; the build goes to the app thread.

## Where things stood

- `onWaveHover`: over the top strip, near a hit, the mouse turns ↔ (`ew-resize`) or `copy`; Start/End flags
  (`.cm`, `.cmrow .cm`) are `ew-resize` too. The grey ghost marker shows on the nearest hit.
- `onWheel`: any wheel event scrolls the view sideways 1:1, using deltaY when it is bigger than deltaX, so an
  up/down swipe also slides the song, and the mouse's coasting keeps it moving after the finger lifts.
- `onWavePointer`: a warp marker is grabbed in the top strip (y < 24) OR within ±14 px of the middle line, so a
  slightly-off click in the waveform grabs a marker instead of setting the play point.
- A click while playing restarts playback only when it lands in the lower half (`y > r.height / 2`). Andy:
  in practice he stops, then presses Space to play from the new point.
- No Follow: a zoomed-in playhead runs off screen.
- tonA/tonB/fill regions tint the waveform behind them (Let's Get Married: bars 3-10 turn beige).
- Stretch % numbers (`-5.0%`) are drawn in every warp gap wider than 50 px (draw(), ~line 1769).
- Dragging a marker, flag or selection never scrolls the view.

## Decision

1. **Plain pointer everywhere on the waveform** (strip, waveform, ruler, stem rows), also on warp markers,
   Start/End flags and region edges. No `ew-resize`, `copy` or `grab` cursors there. Instead, whatever would move
   if you pressed now **lights up**: a warp marker tab brightens, a flag goes full opacity with a thin white
   outline, a region edge shows a 2 px line. The ghost marker on the nearest hit stays, and can still be grabbed.
   The ⌘-only ◁▷ set-here flags in the stem rows stay as they are. (Andy, Q1 01:33, Q2 01:34)
   - Resize handles outside the waveform (pane splitters, column grips) keep their resize cursors.
2. **Calm scrolling for a Magic Mouse** (Andy 01:34-01:35: "one finger swipe is fine but it just seems too
   sensitive"):
   - Swipes still scroll, at about a third of today's speed by default. New setting ⚙ App-wide › "Scroll speed"
     (slow / medium / fast, default slow).
   - Ignore small wobbles: wheel movement under ~4 px in total within 120 ms does nothing.
   - While a mouse button is down, and for 400 ms after a click or the end of a drag, wheel events are dropped,
     so the song never slides under a marker you're setting (this also swallows the mouse's coasting).
   - ⌘/⌥ + swipe keeps zooming around the mouse.
3. **Warp markers are grabbed only in the top strip.** Below it, a click always sets the play point and a drag
   always selects, even right on a marker line. Drop the ±14 px middle-line hit test in `onWavePointer`,
   `onWaveDbl` and the hover code. (Andy, Q3 01:36)
4. **One click rule while playing: the music jumps there.** A click anywhere in the waveform (or ruler) while
   playing moves the play point (snapped; ⌘ = free) and playback continues from it at once. A drag still
   selects and loops right away, as now. (Andy, Q4 01:37)
5. **Follow, like Live.** A Follow toggle (Live 12's transport-bar Follow icon, lit orange when on; default
   on, remembered app-wide) placed after the zoom control in the player controls, keeping the order Andy chose
   on 2026-12-12. When on and zoomed in, the view turns one page when the playhead reaches the right edge (and
   jumps to it if it's off screen, e.g. after a loop wraps). Follow pauses while anything is being dragged, and
   after a manual scroll until the next Play, as in Live. (Andy, Q5 01:37; he referred to an Ableton transport
   toolbar picture that wasn't in the project files, so match the real Live 12 icon.)
6. **Sections light up only when picked.** tonA, tonB and fill regions don't tint the waveform. Each keeps its
   name bar along the bottom and thin start/end lines. The region tints only when picked: its bar clicked, its
   pad pressed or played, or while it's being dragged. (Andy, Q6 01:38)
7. **Stretch % numbers only around the warp marker you're on.** Hide them by default; while hovering or
   dragging a warp marker, show the % for the gap either side of it. The faint blue/orange shading in the
   bottom 14 px can go with them. (Andy, Q7 01:38)
8. **Edge creep while dragging.** While dragging a warp marker, flag, region or selection, the view stays still
   until the pointer is pushed to within ~12 px of the waveform's left/right edge; then it slides slowly
   (about 1 bar per 1/3 s at the current zoom), faster the further past the edge. (Andy, Q8 01:39)

## Build order (for the app thread)

Items 3 and 4 are small and remove the biggest annoyances; then 2, 1, 6, 7, 8; 5 last (new button + setting).
Test on the Mac with the Magic Mouse: zoom to ~2 bars, drag the Drop, click while playing, and check the view
doesn't move.
