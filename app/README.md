# Stem app

One local page for the whole pipeline. The design decisions are in docs/adr (the screens: ADR 0067 onward; song
notebooks 0086, scoreboard 0087, export 0088, one learner 0089, page split 0090, honest scoring 0091-0092).

Run it on the MacBook Pro (the Mac with the 4TB drive):

    cd ~/Documents/Stem\ Extractor/one-app
    nohup ~/Documents/Stem\ Extractor/warp/.venv/bin/python app/server.py > ~/Documents/Stem\ Extractor/state/app.log 2>&1 &
    open http://localhost:8770

The page is `app/index.html` (a shell) plus `app/ui/*.js` and `app/ui/app.css`; a UI change needs a server restart.

## What it does

The library's tabs are the steps, left to right. Each song sits in one tab: the step it is waiting on.

1. **Pick a folder** in the tree on the left (`/Volumes/Andy 4TB/Music Stems`). Click a song to see its waveform.
2. **Listen.** **Start scan** asks a few setup questions (where drum clips start, where vocal and tonal clips start,
   felt tempo), then runs every waiting song in the open folder without stopping:
   - **Check:** the file must decode and have a Mixed In Key key in its name.
   - **Grid:** Beat This gives beats, bars and tempo.
   - **Split:** Modal, whole song, FLAC, only for songs with no stems yet.
   - **Markers:** The One (where the main groove sets in), Intro, Pickup and the song's parts are suggested.
   - **Warp:** written for the full song only if it has none (ADR 0069); every stem gets a copy of it.

   When it ends, the line at the bottom says how many songs finished and how many failed.
3. **Check types.** One song per kind of song for you to check first.
4. **Quick check.** Songs the app is sure of. Skim them, then Confirm all, or Confirm them one by one.
5. **Answer.** Songs the app was unsure of, each with its question. In the waveform you can:
   - drag The One (snaps to beats), the Intro or the Pickup, and fix the parts band;
   - drag warp markers, add one with a double-click, remove one with Delete;
   - use ÷2/×2 for the felt tempo;
   - set the start level and "From" for each stem.

   **Confirm** saves the song, rebuilds its grid from your markers, locks it (padlock) and opens the next one.
   Every 5 songs you Confirm, the learner refits on your confirmed songs and shows per marker whether that is
   Helping, Neutral or Making it worse; it only switches when the scoreboard goes up on songs it did not learn from.
6. **Fills** and **Loops.** Check the app's drum fills and loops; **Cut all** writes them as files.
7. **Export.** Renames the finished songs' stems (with their .asd) using the ⚙ Names settings, adds `(ful)` to the
   full song, and writes Live tags with Live closed. **Undo rename** puts every name back. The export guard in
   `app/export.py` refuses an empty or whole-drive list on purpose (ADR 0088).
8. **Problems** (shown only when there are any): damaged files, failed songs and songs with no beat.

**Tuning** (top right) shows the scoreboard: how often each finder lands on your own answers.

Each song's markers, history and the app's first guess live in its notebook under `/Volumes/Andy 4TB/Stem App/Notebooks`
(found by audio fingerprint, so Finder renames keep them). Code reads them only through `engine.mark_of`, `save_mark`
and `beats_for`. Other app state (tray, settings, learner, undo logs) is in `~/Documents/Stem Extractor/state/app`.
Nothing is written into the music folders except the stems, cut fills and loops, and their .asd files.

Also in the waveform:
- **● Click** (or K) turns the metronome on. It clicks on every beat of the warp grid, with a higher click on each
  bar's 1, in time with the song (it follows warp edits and ÷2/×2, and loops with a Fill). The slider sets its volume.
- **Hover** the upper half of the waveform near a transient: a ghost marker appears; drag it to make a warp marker and
  move it (snaps to the grid; Shift = free). **Right-click** a warp marker: Set 1.1.1 Here, Warp From Here (Straight),
  Warp N BPM From Here, Delete, plus Snap (⌘4) and grid size (adaptive or fixed; ⌘1 narrower, ⌘2 wider).
- **Click-drag** in the waveform selects a section (whole beats); **⌘L** loops it (loop brace + loop on), ⌘L again turns
  the loop off. With the loop on, playback loops the brace, as Live does.
- **Cmd-click** removes a marker (warp dot, Intro/Pickup, Fill; on Start/End it puts them back where the rules place them).
  **Double-click** an Intro/Pickup flag to cycle Pickup → Intro → 1.1.1 (The One moves there; the grid re-anchors on Confirm).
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
Without it the key check is skipped and MIK's key is used. See app/keys.py for the rules.
