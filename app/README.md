# Stem app (release 1)

One local page for the whole pipeline, built from the track view mockup (docs/mockups/track-view.dc.html) and
ADR 0067-0070.

Run it on the M1:

    cd ~/Documents/Stem\ Extractor/one-app
    nohup ~/Documents/Stem\ Extractor/warp/.venv/bin/python app/server.py > ~/Documents/Stem\ Extractor/state/app.log 2>&1 &
    open http://localhost:8770

## What it does

1. **Library.** Folder tree, path bar and file list for `/Volumes/Andy 4TB/Music Stems`.
   - Click a song to see its waveform.
   - Shift-click or ⌘-click to pick several songs.
   - Drag songs, or a whole folder with its subfolders, into the prep tray.
2. **Start extracting.** Asks the batch questions one at a time:
   - where drum clips start;
   - where vocal and tonal clips start;
   - pickups;
   - felt tempo.

   Then it runs every waiting song without stopping:
   - **Check:** the file must be readable and have a Mixed In Key key in its name.
   - **Grid:** Beat This.
   - **Split:** Modal, whole song, FLAC, only songs with no stems yet.
   - **Drop:** suggested by the density finder.
   - **Full-song warp:** written only if the song has none (ADR 0069).
   - **Clips:** every stem gets a copy of the full song's warp, plus its own clip start.
   - **Flags:** marks songs the run was unsure about.
3. **Review.** ⚑ Unsure lists the flagged songs. In the track view you can:
   - drag the Drop (snaps to beats), or click the flag row to add an Intro or Pickup;
   - drag warp markers (yellow dots), add one with a double-click, remove one with Delete;
   - use ÷2/×2 for the felt tempo;
   - set the start level and "From" for each stem.

   **Save song** rewrites that song's full warp and gives its stems the new copy. **Confirm & next** jumps to the
   next flagged song.
4. **Export batch.** Asks first:
   - whether to write Live tags;
   - whether to hold back songs that are still flagged.

   Then it renames the stems (with their .asd) using the ⚙ Name settings, and writes Live tags with Live closed:
   `Key|A#m` and `Stem|Drums`/`Vocals`/`Tonal`. **Undo export** puts the names back.

App state (tray, settings, export undo logs) is kept in `~/Documents/Stem Extractor/state/app`. Marks and the beat
cache use the same per-folder state as the review page. Nothing is written into the music folders except the stems
and their .asd files.

Also in the track view:
- **● Click** (or K) turns the metronome on. It clicks on every beat of the warp grid, with a higher click on each
  bar's 1, in time with the song (it follows warp edits and ÷2/×2, and loops with a Fill). The slider sets its volume.
- **Hover** the upper half of the waveform near a transient: a ghost marker appears; drag it to make a warp marker and
  move it (snaps to the grid; Shift = free). **Right-click** a warp marker: Set 1.1.1 Here, Warp From Here (Straight),
  Warp N BPM From Here, Delete, plus Snap (⌘4) and grid size (adaptive or fixed; ⌘1 narrower, ⌘2 wider).
- **Click-drag** in the waveform selects a section (whole beats); **⌘L** loops it (loop brace + loop on), ⌘L again turns
  the loop off. With the loop on, playback loops the brace, as Live does.
- **Cmd-click** removes a marker (warp dot, Intro/Pickup, Fill; on Start/End it puts them back where the rules place them).
  **Double-click** an Intro/Pickup flag to cycle Pickup → Intro → 1.1.1 (the Drop moves there; the grid re-anchors on Save).
- **Start and End markers** (the row under the loop brace) are Live's own clip markers. Click a stem on the right
  to pick its clip, then drag its Start or End (whole beats). The From menu places Start; dragging overrides it.
- The **Intro** flag is also a warp marker (as in Live): on Save its hit is pinned to its whole beat before the Drop,
  so a looser intro sits on the grid. The stems get it like every other marker.
- **+ Fill** adds a Fill box one bar before the Drop. Drag the box or its edges (they snap to 16ths). Save song cuts
  `Song (fill).flac` from the drum stem, starting on its first hit, with the full song's warp cut to the piece.
  Fills launch in Gate mode.
- **Loop brace:** the strip under the ruler, 8 bars from the Drop by default. Click it to turn the loop on or off,
  drag it to move it, or drag an end to resize it.
- **Launch ▾** sets the full song's mode, plus quantize and velocity for every clip of the song. Each stem's mode is
  in the stem column. Folder defaults for all of these are under ⚙ Clips.

These settings are written to every .asd. The asdtool helper must be rebuilt for them (see tools/asdtool/README.md). Legato isn't written, because AbleKit doesn't expose it.

## Not built yet

- Warped playback at a set tempo. Playback is the original audio, with the grid drawn from the warp.
- Vocal type, era and other classifier tags.
- Renaming the full songs.

## Key check (Keysh)

The app's Python needs Keysh: `../warp/.venv/bin/pip install keysh` (model weights CC BY-NC-SA, private use).
Without it the key check is skipped and MIK's key is used. See app/keys.py for the rules.
