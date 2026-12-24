# Runbook: turn a new artist folder into stems

This is the process we used for Motown, Sade and the Music Stems library, written so it can be
run again on any folder. Every step that changes files has a **look first** command and an
**apply** command. Nothing is ever deleted: files are moved, renamed with a log, or trimmed after
you have seen the preview.

You can run it yourself in Terminal, or ask Claude: *"Run the stem runbook on <folder>"*.
Claude stops at each ✋ checkpoint and waits for your OK.

## Before you start

- The folder holds full songs that **Mixed In Key has already scanned**, so names start with
  `Key - Tempo - `, e.g. `Am - 113 - Sade - Mr. Wrong.mp3`.
- The 4TB drive is plugged in and the Mac stays awake (`caffeinate` does this during long runs).
- In Terminal:
  ```bash
  cd ~/Documents/"Stem Extractor"/app
  source .venv/bin/activate
  git pull
  F="/Volumes/Andy 4TB/Music Stems/<Artist>"     # the folder to process
  ```

## Your settings

All the choices live in one file: [`stemsplit.toml`](../stemsplit.toml). Open it in any text
editor. The main ones:

| What | Setting | Now |
|---|---|---|
| Stem file name | `[naming] pattern` | `{label} [{key} - {bpm}] {artist} - {title}` |
| BPM range | `[naming] bpm_min`, `bpm_max` | 70 to 180 (halved or doubled to fit) |
| Bands kept whole | `[naming] whole_acts` | built-in list plus any you add |
| Which stems | `[stems]` lines | vocals, drums, tonal (bass + other + guitar + piano) |
| Format | `[stems] format` | mp3 (320 kbps), or flac |
| Trim level | `[trim] threshold_db` | -20 dB, start and end of each stem on its own |
| Silent stems go to | `[trim] silent_folder` | `_Silent stems to check` |
| Duplicates | `[duplicates] keep` | one version per song, original album version first |
| Cost cap | `[cost] monthly_cap` | $30, Modal's free credit |
| GPUs | `[cost] gpu`, `max_gpus` | 4 × L4 (your upload speed can't feed more) |

To change a rule for one folder only, put a small `stemsplit.toml` inside that folder with just
the lines you want different. `stemsplit settings "$F"` shows what will be used.

## The steps

### 1. Health check (read only)

```bash
stemsplit check "$F"
```
Writes `check-report.csv`: which files are **blank** (no audio) or **unreadable** (damaged).
These are skipped automatically later. If you can, re-copy them from the original source.

### 2. Duplicates

```bash
stemsplit dupes-plan "$F"
```
Writes `duplicates-plan.csv`, one row per copy of each song that has more than one, with
`keep` or `move`, bitrate, length and why. It keeps the original album version unless it is
below 192 kbps and a better copy exists.

✋ **Checkpoint.** Look at the list (Claude publishes it as a page). Change any `keep`/`move` you
disagree with, then:
```bash
stemsplit dupes-apply "$F"      # moves the extras to <folder>/Duplicates
stemsplit dupes-undo "$F"       # puts them all back if needed
```

### 3. Rename

```bash
stemsplit rename-plan "$F"
```
Writes `rename-plan.csv`: old name, new name, how sure it is (high, medium, low) and a note.
Keeps the `Key - Tempo` prefix and cleans the rest to `Artist - Song`; numbers, mix names and
featured artists come out.

✋ **Checkpoint.** Check the low ones first; edit `new_name` where it's wrong. Then:
```bash
stemsplit rename-apply "$F"     # logged to rename-log.jsonl
stemsplit rename-undo "$F"      # reverses it
```

### 4. Split stems on Modal

```bash
modal run modal_app.py::main --folder "$F" --dry-run
```
Prints the cost check: songs, estimate (about 1.6 cents a song), this month's Modal spend and
how many fit under the $30 cap.

✋ **Checkpoint.** If the numbers look right:
```bash
caffeinate -dimsu modal run modal_app.py::main --folder "$F" 2>&1 | tee "$F/stem-run.log"
```
- Stems land in `<folder>/Stems`, named like `tonal [Am - 113] Sade - Mr. Wrong.mp3`, already
  trimmed.
- A stem with nothing above -20 dB (an instrumental's vocals, say) goes to
  `Stems/_Silent stems to check` for you to listen to.
- It never sends more songs than fit under the cap; the rest wait. Use `--cap 40` to allow more
  this once, or change `monthly_cap`.
- Safe to stop and re-run: finished songs are skipped. Speed is about 4 songs a minute.
- Afterwards, `modal billing report --for "this month"` shows the real spend.

### 5. Trim stems made elsewhere (only when needed)

New runs trim as they go, so skip this for step 4's output. Use it for stems from other tools or
older runs:
```bash
stemsplit trim-preview "$F"     # _trim-preview.tsv: what would be cut, nothing changes
```
✋ **Checkpoint**, then:
```bash
stemsplit trim-apply "$F"       # trims in place; silent stems move to _Silent stems to check
```
Trimming overwrites the file, so it can't be undone. Each folder's `_trim-log.tsv` lists what
happened to every stem, and a re-run skips stems already done.

### 6. Listen and tidy (you)

- Listen to `_Silent stems to check`. Keep what you want and bin the rest yourself.
- When you're happy with the kept copies, bin the `Duplicates` folder.

## What can go wrong

| You see | It means | Do |
|---|---|---|
| `SKIPPED (cannot be decoded)` | damaged file | re-copy it, then re-run step 4 |
| `missing (re-run to retry)` | a cloud GPU was reclaimed | run step 4 again; only those go |
| `not sent this run (limit or monthly cap)` | over the cap | wait for next month or raise the cap |
| `refusing to overwrite` | a name clash | edit that row in the plan CSV |
| a song has 2 stems, not 3 | one part was silent | normal; it's in `_Silent stems to check` |
| Hugging Face or model load errors | BS-RoFormer was upgraded | keep it at 0.4.1 (ADR 0014) |

## Changing the process later

- **A rule** (names, stems, trim level, cap): edit `stemsplit.toml`. No code change.
- **A new step or a new kind of rule**: ask Claude to change the app. Decisions are recorded in
  `docs/adr/`, and this runbook should be updated with them.

## Warp a folder in Ableton (downbeat to 1.1.1, ADR 0030-0034)

Scripts live in `~/Documents/Stem Extractor/warp` on the M1; the 16" kit is on the 2TB in `Music Stems/_warp-pipeline`.

1. **M1, 4TB and 2TB plugged in:** `warp/.venv/bin/python warp/plan.py "<Genre>/<Subgenre>"` writes `_warp-plan.json`
   (skips files already in `Music Stems/_warp-log.tsv` with the same name, BPM and trim).
2. **M1:** `warp/copy_out.sh "<Genre>/<Subgenre>"` copies the folder and plan to the 2TB, keeping file dates.
3. **16" (once):** copy `_warp-pipeline/WarpBatch2TB` into Live 12's `User Library/Remote Scripts`, pick it as a
   Control Surface in Live's Link/Tempo/MIDI settings, and allow Terminal in System Settings > Privacy & Security >
   Accessibility.
4. **16", Live 12 open on a normal desktop:** `python3 "/Volumes/Andy 2TB/Music Stems/_warp-pipeline/run16.py" "<Genre>/<Subgenre>"`.
   It loads, warps, presses Save Default Clip, reloads and checks each chunk; safe to stop and run again.
5. **M1, 2TB back:** `warp/.venv/bin/python warp/copy_back.py "<Genre>/<Subgenre>"` copies verified `.asd` files to
   the 4TB, logs them, and writes `_check-by-ear.txt` and `_warp-not-back.txt` in the folder.
