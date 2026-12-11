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

## Not built yet

- Fill files.
- The loop brace in the .asd.
- Launch settings per stem.
- Warped playback at a set tempo. Playback is the original audio, with the grid drawn from the warp.
- Vocal type, era and other classifier tags.
- Renaming the full songs.
