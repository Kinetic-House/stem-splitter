# 0095: Warped playback, like Live

Date: 2026-12-16 (Andy 07:21 UTC, with a screen recording of Live 12: "make sure the song waveform and the grid visual
represent each other, if a song is warped speed or slow the playback")

## Decision

- **The song plays at one steady tempo**, the song's own (first to last warp marker), the way Live plays a warped clip
  at the set tempo. Each stretch between two warp markers is sped up or slowed down to fit its beats. Pitch stays the
  same (WSOLA time-stretch, `app/ui/warp.js`). The metronome clicks at that steady tempo and the playhead moves at an
  even speed.
- **The waveform already draws on the beat ruler** (x = beats, audio placed by the warp map), so dragging a warp marker
  squeezes the audio on one side and stretches it on the other, with the grid still, as in the video. Now what you
  hear matches what you see.
- The warped copy is made in a background worker (about half a second for a 4-minute song), once per stem and warp
  map, and made ahead when the map settles, so Play starts at once. A song whose grid is perfectly straight plays the
  original file as it is.
- Moving a marker while playing: the old copy keeps playing until the new one is ready, then playback carries on from
  the same beat.
- A **Warp** button next to the metronome turns it off (plays the original recording, clicks on the warp grid, as
  before). Remembered between sessions.
- The drum take's count-in never waits for a copy: if one isn't ready yet, that take plays the original.

Not changed: the library list preview (plays the original), exports, the .asd files.

## Added 2026-12-17 (Andy picked 1-3 from the Live 12 manual comparison, section 9.2)

1. **⌘-click picks several warp markers** (Live). Dragging one of them, or the arrow keys, moves them all by the same
   amount; the Groove stays put. Delete removes them all. ⌘-click no longer deletes a marker (double-click or Delete does).
2. **The drum stem warps like Live's Beats mode** (Preserve: Transients, Loop Forward): the audio is cut at each hit and
   every hit plays untouched where the grid puts it. Sped up = cut short with a 4 ms fade; slowed = the piece's second
   half repeats, crossfaded, until the next hit. Full song, tonal and vocal stems keep the smooth stretch.
3. **⌘ while grabbing a grey hit marker** also pins the hits just before and after it, so only that hit moves (Live).

Also fixed: plain orange warp tabs weren't drawn since bbc291d (an `else` had slipped into a comment).
