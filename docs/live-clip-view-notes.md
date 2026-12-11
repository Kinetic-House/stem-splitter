# Live Clip View notes (function, look, feel)

Written 2026-12-11 while Andy was away from the M1. Sources: Andy's 31 s screen
recording of Live's clip view, Ableton's manual (chapters "Audio Clips, Tempo and
Warping" and "Clip View"), and .asd files Live 13 Beta saved on the M1 (ground
truth for the encoding). Items marked **check** still need a hands-on look in Live.

## Function

### Warp markers
| Live | App |
|---|---|
| Double-click in the upper half of the waveform adds a marker | Same (upper half only) |
| Hover near a transient shows a grey pseudo marker; drag or double-click makes it real | Same (ghost within 8 px of a Beat This beat) |
| Drag a marker: the audio stretches to the new beat position | Same, snaps to the grid |
| Shift-drag a marker: the waveform moves under a fixed marker | Same |
| Alt while dragging: no snap | Same |
| Double-click a marker deletes it | Same (also Cmd-click) |
| Arrow keys move a selected marker | Same (one grid step) |
| Cmd+I adds a marker at the insert point | Same (at the cursor) |
| Right-click: Set 1.1.1 Here, Warp From Here, Warp From Here (Straight), Warp N BPM From Here, Delete | Same; "Warp From Here" puts a marker on each bar's 1 from Beat This |
| Right-click empty waveform: same menu, applied at the click | Same (adds a marker there first) |
| Cmd-drag creates markers at neighbouring transients / multi-selects | **Not built — check** |

### Start, End, loop
- Each clip has a Start and End marker. Drag them, or select and use arrow keys; Alt+arrows move both. App: same, per clip (ful/drm/ton/vox), on the start bar.
- Set 1.1.1 Here moves the full song's Start to the new 1.1.1. App: yes for the full song; stem Starts keep their audio. **Check that Live moves only the Start of the clip you're editing.**
- Loop brace: drag it; arrows nudge by the grid; up/down shift by its length; Cmd+left/right resize by the grid; Cmd+up/down double/halve. App: same.
- A clip plays from Start and runs into the loop. App: same.
- ⌘L loops the selection. App: same.

### Navigation
- Ruler: drag vertically to zoom (down = in), horizontally to scroll; click sets the insert point. App: same.
- Z zooms to the selection, X goes back. App: same.
- Clicking the lower half while playing jumps playback (quantised in Live). App: jumps, not quantised.
- Grid: adaptive or fixed, ⌘1 narrower, ⌘2 wider, ⌘4 snap. App: same.
- Follow pauses while editing. **Check.**

## Look (sampled from the recording)
| Part | Colour |
|---|---|
| Ruler background | #767676 / #6b6b6b, text #dfdfdf |
| Start/loop strips | #585858 |
| Warp/transient strip | #484848, transient ticks light grey |
| Waveform background | alternates #767676 / #6b6b6b per bar inside Start–End, darker outside |
| Waveform | #161616, stereo as two halves (L top, R bottom) |
| Playhead | cyan ~#4fc8d6 |
| Selection | blue-grey teal |
| Loop brace | yellow with ◁▷ ends |
| Warp tabs | orange; selected tab has a notch |

All applied in the app (commit 644c0b8).

## .asd mapping (verified in Live 13)
- Loop on: LoopStart/LoopEnd = brace, SampleOffset = Start − loop start, OutMarker = End.
- Loop off: LoopStart/LoopEnd = Start/End, brace in HiddenLoopStart/End, SampleOffset 0.
- LaunchMode 0–3 = Trigger, Gate, Toggle, Repeat. LaunchQuantization 0–14 = Global, None, 8 Bars … 1/32. VelocityAmount 0–1.
- tools/test_asd_logic.py: 30/30 pass on the M1; Live showed every test clip as expected.

## Still to check in Live (when Andy is back)
1. Exact snap distances and the pseudo-marker hover distance.
2. Cursor shapes over markers, braces and the ruler.
3. Follow behaviour during edits.
4. Tab pixel sizes and the selected-tab notch.
5. Transient detection density versus our Beat This ticks.
6. Cmd-drag multi-select of markers.
7. Whether Set 1.1.1 moves the Start of other clips.
8. Whether lower-half click jumps are quantised to global quantisation.

## Hands-on results (Live 13b29, 2026-12-11)
- Pseudo-marker: hovering the marker lane shows a grey pseudo-marker latched to the nearest transient tick; it stays on that tick while the pointer is within ~10–12 px of it, and shows nothing further away. Hover over the waveform body shows no pseudo-marker. App: now the same (strip only, 11 px).
- Ruler zoom: dragging down 100 px on the ruler zoomed from ~32 bars to ~8.5 bars across the same width (~4x).
- Transient density: at ~70 px per bar the transient lane shows 1–4 ticks per beat, much denser than our one-tick-per-beat Beat This grid.
- Right-click on a marker or on empty waveform gives the same menu: Insert Transient(s), Delete, Zoom To Fit (Z), Zoom Out Clip Completely (X), Quantize, Deactivate Loop, Set 1.1.1 Here, Warp From Here (+ Start at BPM / Straight / BPM From Here / 64-Bar Loop), Snap to Grid, Adaptive/Fixed grid. Screenshot on the M1: docs/live-notes/menu-empty-waveform.png.
- Not checked (Live's audio engine is off on the M1, so nothing plays): follow during edits, whether lower-half click jumps are quantised, cursor shapes, Cmd-drag multi-select, and whether Set 1.1.1 moves other clips' Start.
- App check: 4 Motown songs (_App check Motown 2026-12-11) loaded in Live 13 matched the app exactly (markers, 1.1.1, Start/End, loop brace bars 1–9 off, Trigger, stems aligned).
