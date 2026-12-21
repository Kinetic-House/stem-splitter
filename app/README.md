# Stem app

One local page for the whole pipeline. The design decisions are in docs/adr (the screens: ADR 0067 onward; song
notebooks 0086, scoreboard 0087, export 0088, one learner 0089, page split 0090, honest scoring 0091-0092).

Run it on the MacBook Pro (the Mac with the 4TB drive):

    cd ~/Documents/Stem\ Extractor/one-app
    nohup ~/Documents/Stem\ Extractor/warp/.venv/bin/python app/server.py > ~/Documents/Stem\ Extractor/state/app.log 2>&1 &
    open http://localhost:8770

The page is `app/index.html` (a shell) plus `app/ui/*.js` and `app/ui/app.css`; a UI change needs a server restart.

## What it does

## What it does

The left edge has two icons, like Live's browser: the **folder** (pick a folder in `/Volumes/Andy 4TB/Music Stems`) and
the **lightbulb** (Process). The library always shows the whole open folder; click a song to see its waveform, with the
stem column (ful, drm, ton, vox; right-click a stem for its settings) to the right of it.

Process holds the steps for the open folder. Clicking a step sorts its songs to the top of the library and opens the first.

1. **Listen.** **Start scan** asks a few setup questions, then runs every waiting song in the open folder:
   - **Check:** the file must decode and have a Mixed In Key key in its name.
   - **Grid:** Beat This gives beats, bars and tempo.
   - **Split:** Modal, whole song, FLAC, only for songs with no stems yet.
   - **Markers:** the Groove (where the main groove sets in; was "The One"), the Intro and the song's parts are suggested.
   - **Warp:** written for the full song only if it has none (ADR 0069); every stem gets a copy of it.
2. **Learn.** The training checklist for the open song (Start, Parts, Fills, Drums), each line with how sure the app is,
   plus Confirm all for the songs the app is sure of. **Confirm** (the padlock, or Cmd+Enter) saves exactly what you see.
   The one learner refits on your confirmed songs and only switches when the scoreboard goes up on songs it did not
   learn from (ADR 0089, 0091). Learning and the Scoreboard sit at the bottom of the panel.
   **On rails (ADR 0093):** while Learn is open only the current song opens, one question at a time, each looping 2 bars
   either side of its spot. Enter = yes, Shift+Enter = back, Esc leaves (the lightbulb comes back to the same question).
   Start asks the Groove, tempo + feel (1 Straight, 2 Shuffle, 3 Triplet, T taps), the Intro (` taps it) and the key when
   unsure. Parts is one play-through from the Groove: 2-8 tap parts, F a fill, D where the click drifts, → skips ahead,
   Enter ends it; then each tap loops for a check (a number renames). Skip asks why (Not now, Bad file, No beat).
3. **Export.** All the Live settings (clip starts, launch, quantize, levels, fills, name preview), saved per folder.
   Export renames the finished songs' stems (with their .asd) using the Names settings, adds `(ful)` to the full song,
   and writes Live tags with Live closed. The export guard in `app/export.py` refuses an empty or whole-drive list on
   purpose (ADR 0088).
- **Problems** (shown only when there are any): damaged files, failed songs and songs with no beat.

The Pickup marker and loop1/loop2 were removed on Dec 15; saved ones stay in the notebooks as training data. The Pads
panel is hidden for now (its code is kept).

Each song's markers, history and the app's first guess live in its notebook under `/Volumes/Andy 4TB/Stem App/Notebooks`
(found by audio fingerprint, so Finder renames keep them). Code reads them only through `engine.mark_of`, `save_mark`
and `beats_for`. Other app state (tray, settings, learner, undo logs) is in `~/Documents/Stem Extractor/state/app`.
Nothing is written into the music folders except the stems, cut fills and loops, and their .asd files.

Also in the waveform:
- **● Click** (or K) turns the metronome on. It clicks on every beat of the warp grid, with a higher click on each
  bar's 1, in time with the song (it follows warp edits and the tempo + feel choice, and loops with a Fill). The slider sets its volume.
- **Keys:** Space plays/stops, ` sets the Intro and 1 the Groove at the play line, 2-8 add parts, K the metronome,
  Cmd+L loops the selection, Cmd+3 triplet grid, Cmd+4 snap, Cmd+Z / Shift+Cmd+Z undo/redo.
- **Hover** the upper half of the waveform near a transient: a ghost marker appears; drag it to make a warp marker and
  move it (snaps to the grid; Shift = free). **Right-click** a warp marker: Set 1.1.1 Here, Warp From Here (Straight),
  Warp N BPM From Here, Delete, plus Snap (⌘4).
- **Click-drag** in the waveform selects a section (whole beats); **⌘L** loops it (loop brace + loop on), ⌘L again turns
  the loop off. With the loop on, playback loops the brace, as Live does.
- **Cmd-click** removes a marker (warp dot, Intro, Fill; on Start/End it puts them back where the rules place them).
  **Double-click** a warp marker removes it; right-click it and pick Groove to move the Groove there.
- **Start and End markers** (the row under the loop brace) are Live's own clip markers. Click a stem on the right
  to pick its clip, then drag its Start or End (whole beats). The From menu places Start; dragging overrides it.
- The **Intro** flag is also a warp marker (as in Live): on Confirm its hit is pinned to its whole beat before The One,
  so a looser intro sits on the grid. The stems get it like every other marker.
- **+ Fill** adds a Fill box one bar before The One. Drag the box or its edges (they snap to 16ths). After Confirm, Cut all cuts
  `Song (fill).flac` from the drum stem, starting on its first hit, with the full song's warp cut to the piece.
  Fills launch in Gate mode.
- **Loop brace:** the strip under the ruler; it follows the selected stem's Start to End. Click it to turn the loop on or off,
  drag it to move it, or drag an end to resize it.
- **Launch ▾** sets the full song's mode, plus quantize and velocity for every clip of the song. Each stem's mode is
  in the stem column. Folder defaults for all of these are under ⚙ Clips.

These settings are written to every .asd. The asdtool helper must be rebuilt for them (see tools/asdtool/README.md). Legato isn't written, because AbleKit doesn't expose it.

## Not built yet

- Vocal type, era and other classifier tags.

## Key check (Keysh)

The app's Python needs Keysh: `../warp/.venv/bin/pip install keysh` (model weights CC BY-NC-SA, private use).
Beats come from md_beat_this (masked-diffusion successor to Beat This, CC BY-NC 4.0, research/non-commercial use): `../warp/.venv/bin/python -m pip install https://github.com/fosfrancesco/md_beat_this/archive/main.zip`. Without it the app falls back to Beat This; `STEMAPP_BEATS=beat_this` forces the old one, it uses one model of the run1 ensemble (12 s a song on Andy's Mac, scored as well as all 3); `STEMAPP_MD_MODELS=3` uses all 3 (31 s).
Without it the key check is skipped and MIK's key is used. See app/keys.py for the rules.
