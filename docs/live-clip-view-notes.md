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

## Live 12 reference (Live 12 Suite on the M1, 2026-12-11)
Andy (21:47 UTC): Live 12 is now the reference for the app's look and feel, not Live 13. Studied in a fresh untitled set with copies of Superstition (song + drm) in Music Stems/_Live12 study copies 2026-12-11; nothing saved. Findings and 17 screenshots on the M1 in ~/Documents/Stem Extractor/live12-reference/.

What Live 12 does:
- Clip View: left panel with the Clip box (Start/End/Position/Length in bars.beats.16ths, each with Set; Loop; Signature; Groove; Scale), the Launch box and the Audio box (Warp, mode, BPM with ÷2 ×2, Gain, Pitch, Reverse, Fade/RAM/HiQ). Editor header shows the grid in use ("1/1", "1/16") at the top right.
- Every other bar is shaded. A time selection is a light steel-blue fill.
- Rows from the top: ruler (negative bars before 1.1.1), loop brace / Start-End row, then the warp marker lane. Markers are orange-yellow squares with a thin line; the selected one becomes a pointed tab. Transients are small ticks in the lane.
- Hover in the marker lane shows a grey pseudo-marker on the nearest transient (none in the waveform body). Double-click in the lane adds a marker. Dragging a marker moves it with its audio and snaps to the grid. Dragging in the waveform body makes a grid-snapped selection. Cmd+Z undoes step by step. Cmd+A selects the whole clip.
- Right-click on a marker: Delete, Delete Transient(s), Zoom To Fit Z, Zoom Back X, Fit Content To View Width W, Fit Height H, Quantize ⌘U, Quantize Settings, Extract Groove, Activate Loop ⌘L, Slice/Convert to MIDI, sample items, Set 1.1.1 Here, Warp From Here (+ Start at N BPM / Straight / N BPM From Here / as 128-Bar Loop), Snap to Grid ⌘4, Adaptive Grid Widest/Wide/Medium/Narrow (default)/Narrowest, Fixed Grid 8 Bars to 1/32, Narrow ⌘1, Widen ⌘2, Triplet ⌘3.
- Not tested: Launch box (wouldn't expand at that window height), Shift/Cmd-drag of markers, loop brace drag, ruler drag-zoom.

Applied to the app (this commit):
- Warp markers are added only in the marker lane (double-click, or grab the pseudo-marker); a double-click in the waveform body no longer adds one. Fixed: a double-click on the pseudo-marker used to add and then delete the marker.
- Grid: Adaptive Widest..Narrowest (default Narrow) and Fixed 8 Bars..1/32, Triplet ⌘3, Cmd+1/2 change the density (adaptive) or size (fixed). The grid lines drawn are the grid that snaps, and the grid in use shows at the top right of the ruler.
- Menu: Zoom To Fit Z, Zoom Back X, Fit Content To View Width W (also the W key), Quantize ⌘U (markers in the selection, or all, move onto the grid keeping their audio; 1.1.1 stays).
- Already matched before: separate marker lane with transient ticks, pseudo-marker, pointed selected tab, alternate bar shading, steel-blue selection, negative bars in the ruler, bar.beat labels when zoomed in.
- Left as is: ÷2/×2 re-grid on Save (the app rebuilds the grid from Beat This, Live only rescales); no Delete Transient(s) (our ticks are Beat This beats, not editable transients); no Clip box with Set buttons.
