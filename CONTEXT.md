# Stem Extractor: Context and Glossary

Shared language for the project. Terms are added as decisions are made in the design interview.
Architecture decisions live in `docs/adr/`.

## Glossary

- **Stem**: One isolated source from a mixed track (for example vocals, drums, bass, other).
- **Mix**: The full input track that stems are extracted from.
- **Separation model**: A neural network that takes a mix and outputs stems (for example SubRoformer, BS-RoFormer, Mel-RoFormer).
- **MSST**: ZFTurbo's Music-Source-Separation-Training repo, the main source of trained RoFormer checkpoints.
- **Checkpoint**: A specific set of trained weights for a separation model. Each has its own license.
- **Ensemble**: Combining the outputs of several checkpoints to improve quality.
- **Backend**: The compute target a model runs on: CUDA (cloud GPU), MPS or Core ML (Apple Silicon), or CPU.

- **Library**: The folder of tracks Andy wants processed (about 20 GB).
- **Batch**: One run of the pipeline over a library, tracked per track so it can resume.
- **Rename**: Stage 1. Keeps the Mixed In Key `Key - Tempo` prefix and cleans the rest to `Artist - Song` (ADR 0015), from tags, then filename, then AcoustID audio lookup (ADR 0011). Strips feat. credits and mix/version text (ADR 0012). Andy approves a before/after list first; every rename is logged and undoable.
- **AcoustID**: Free audio-fingerprint service used to identify tracks whose tags and filename are unusable.
- **Key detect**: Done by Andy in Mixed In Key before the pipeline runs (ADR 0015). Mixed In Key renames files to `Key - Tempo - Artist - Song`, e.g. `Bm - 120 - Sade - Sweetest Taboo`.
- **MIK filename**: The filename Mixed In Key produces (`Key - Tempo - Artist - Song`). Parsed for stem names (ADR 0023).
- **Stem split**: Stage 3. Produces three stems per track on the cloud GPU.
- **Silence strip**: Stage 4. Trims leading and trailing audio below -20 dBFS from each stem independently (ADR 0006). Stems no longer line up with each other.
- **Health check**: Step 1. Lists blank and undecodable files so they are skipped (ADR 0021, 0024).
- **Duplicates**: Step 2. Extra copies of a song are moved to `Duplicates`, after Andy approves the list (ADR 0024).
- **Silent stem**: A stem with nothing above the trim threshold. Kept in `_Silent stems to check` for a listen, never deleted (ADR 0024).
- **Settings file**: `stemsplit.toml`, where every rule Andy may change lives (ADR 0024).
- **Runbook**: `docs/RUNBOOK.md`, the step-by-step process for a new folder.
- **Acapella**: Stem with vocals only.
- **Tonal**: Stem with no vocals and no drums (bass + other instruments).
- **Drums**: Stem with drums only.
- **Type word**: First word of every file name: `full`, `vocals`, `tonal` or `drums` (ADR 0025).
- **Key notation**: Note plus `maj`/`min`, sharps only, e.g. `Cmaj`, `A#min` (ADR 0025).
- **Genre / Subgenre**: The only two folder levels in Music Stems, e.g. `R&B/Old R&B`. Full songs and stems sit mixed inside (ADR 0026).
- **Search-first naming**: Names are designed so typing a type, key or BPM into Ableton's browser finds only those files (ADR 0025).
- **Deployment**: The app running on the cloud GPU host, behind a password.
- **Local run**: The same app running on Andy's Mac for testing.
- **Job**: One request to separate one mix into stems, from upload to downloadable results.
- **Placement** (Dec 24 2026): where a song goes in the catalog, `Era / Genre / Artist / Album (year) / Song /`, decided by one rulebook (`app/placement.py`) for both the overnight catalog job and Downloads filing.
- **Same recording** (Dec 24 2026): two files of one song that only one is kept of (`app/samesong.py`): same artist, title and version words, lengths within 3 s; the better copy stays. A remix, live or acapella is its own song. An Instrumental is not kept when the full version is there (Andy, Dec 24). A take of another length stays.
- **Song name** (Dec 24 2026): a file's name, read and written in one place (`app/songname.py`): today `Artist - Song [Key BPM] (stem)`, and every older style.

### Warping

- **Drop** (Andy 2026-12-11): 1.1.1 of the full song: the first downbeat where the groove is set, with drums and bass playing together. Every other marker is counted back from it in whole bars. Found by the app and confirmed or moved by Andy in the review page.
- **Intro**: The first downbeat of the intro, on the Drop's grid, saved as a labelled warp marker ("Intro" or "Pickup"). An abstract intro with no groove uses its first sound.
- **Pickup**: An intro (or a stem) whose first sound is on the "and" or in a bar's last beat. Its clip starts on the next 1; the pickup stays in the file before it.
- **Fill**: A drum fill, before the Drop or later in the song. A drum pickup with more than one hit is also a Fill. It's cut from where it starts into its own file on the Drop's grid, named by where it starts in the bar (exact names open, see ADR 0076). One of each type per song at most; the cleanest one is kept (ADR 0067, ADR 0076).
- **tonA / tonB**: 8-bar loop files cut from the tonal stem at the song's lower-energy (A, often a verse) and higher-energy (B, often a chorus) sections, found from the full song's busyness at its biggest energy shift (ADR 0073).
- **Drum start**: Where the drum stem's clip starts, chosen per song: the Intro or 1.1.1 (ADR 0067).
- **Review page**: `tools/review/server.py`: one song at a time, suggested Drop, nudge by beat/bar or click, set Intro (none/downbeat/pickup), play from the Drop with a click, confirm; Apply rewrites the warps from the marks.
- **Downbeat**: Beat 1 of a bar.
- **Rhythm (groove name)** (Andy 2026-12-17): what a drum part plays, from one list of 19 drummers' groove names (app/grooves.py). Scan ranks them by comparing the part's kick/snare/hat pattern with example grooves (written patterns, the Groove MIDI Dataset, and his own set parts); exported as the Live tag Groove|<name> on the drum stem and the full song.
- **First downbeat**: The first downbeat of the song's main groove. A fill or pickup before it does not count.
- **1.1.1**: Bar 1, beat 1 in Ableton. For existing stems (ADR 0033/0034) each stem has its own. For new folders, stems follow the full track's grid (see Stem 1.1.1 below).
- **Trusted / shaky stem**: Trusted when the detected tempo fits the filename BPM (allowing half, double or dotted time) and the drums need a marker on at most half the bars; otherwise shaky (ADR 0033).
- **Drift marker**: A warp marker on a bar downbeat, added only where a trusted stem's beats would sit more than 30 ms off the grid (ADR 0033).
- **Section marker**: A warp marker on the downbeat that starts a song section (verse, chorus, bridge, outro). Used only for shaky stems (ADR 0033).
- **Beat source**: The one file per song the beats and downbeats are found in: the full mix, or the drums stem when there is no usable full mix. Results are moved onto each stem using its recorded trim. A stem with no recorded trim is its own beat source, with the tempo locked to the filename BPM (ADR 0034).
- **Plan**: The file the M1 writes for a folder, listing for every stem its 1.1.1 point, warp markers, BPM and warp mode. The 16" warps from it (ADR 0031).
- **Verify**: Reloading a saved chunk in Live and checking every clip against its plan before its `.asd` goes back (ADR 0030).
- **Master copy**: The 4TB drive. The only place a song's audio and name change (ADR 0032).
- **Working copy**: The folders copied to the 2TB for the 16" to warp. Only their `.asd` files come back (ADR 0032).
- **Warp-first order**: For new folders: MIK scan, health check, duplicates, downbeats, full-track warp (with upload in parallel), split, stem warp + silence strip, rename (ADR 0042).
- **Full-track warp**: The warp saved on a song's full track in Live. The only warp that is found or fixed by hand; every stem copies it from the saved `.asd` (ADR 0035, 0040).
- **Listen list**: Songs whose full-track warp is doubtful (Beat This disagrees with MIK's tempo by over 2%, or shaky). In the app they get 1.1.1 on the first beat, their stems follow, and Andy fixes them in the page (ADR 0045, 0047; replaces the wait in ADR 0040).
- **Stem 1.1.1 (warp-first)**: The first full-track downbeat at or after the stem's first sound above -20 dBFS. A pickup before it stays in the file but before 1.1.1; the audio is cut at the first sound (ADR 0036).
- **MIK decimal tempo**: Mixed In Key's unrounded tempo, used as the full track's Seg. BPM after halftime folding (ADR 0037).
- **Modal Volume**: Cloud storage the full tracks are uploaded to before a burst of GPUs splits them (ADR 0039).
- **Warp log**: The record on the 4TB of every file whose warp came back, with the name, BPM and trim it was warped at. A file needs warping when it has no entry or any of the three has changed (ADR 0032).
- **Lesson**: A song whose Drop Andy saved or confirmed in review. Moved and confirmed Drops both count; the finder's numbers are fitted to all lessons (ADR 0071).
- **Re-fix**: After a lesson, the app re-finds Drops on unconfirmed songs with a very similar error and shows "N songs re-fixed" with undo (ADR 0071).
- **Preset**: A folder's whole recipe: Beat finder numbers plus Grid, Stems and Clips settings (not names). Each folder has its own copy; another folder can start from it (ADR 0071, 0072).
- **Replace list**: Damaged files set aside by the health check before a batch. They aren't flags (ADR 0071).
- **Song notebook**: Everything the app knows about one recording (marks, grid, tuning answer, every change with its date), in `Stem App/Notebooks` on the 4TB. Found by the song's sound, so Finder moves and renames keep it; identical copies share one (ADR 0086).

### App words (Andy, 2026-12-16 23:04-23:10 UTC)

One word per idea, used in every label, tooltip and message.

- **Stages**: Import > Split > Scan > Export. Import adds a song to the library (name, Mixed In Key key/BPM, damaged check). Split makes the 4 stems. Scan makes the app's guesses. Export sends set songs to Live.
- **Scan**: Both the stage and the app's own guessing code (the old "finders", "guesses", "tuning"). "Scan guessed the Drop", "Scan right 3 of 4". **Rescan** runs it again on songs that are already split.
- **Check**: Andy going through Scan's guesses song by song (the old "Learn" steps and "Train"). "To check", "Check · 5 songs".
- **Set**: Finishing a checked song (the old "Confirm"/"Confirmed"). The padlock is its icon. Scan never changes a set song.
- **Learn**: Only Scan getting better from set songs (the old "training", "teach", "lessons", "tuning"). A lit bulb means Scan learns from that song. "Scan learned from 12 songs", "Learn now".
- **Refresh folders**: Re-read the drive's folder list (the old "Rescan drive"). Nothing is analysed.

### Screen words vs code words (2026-12-18)

The screen words changed several times; the code kept its first names so saved songs still open. Full glossary for Andy: https://claude.ai/artifact/B8ncsbNxSph8hbg9mfGxmL

| On screen | In the code | Note |
| --- | --- | --- |
| Bar 1 | `drop` (saved marks), `one` (Check step, `place_one`, `music_bar1`) | Was Drop, The One, Groove. Since 2026-12-18: the first bar line where Drums or Tonal plays. |
| Check | `learn` (checking mode, `S.tab === 'learn'`), step `answer`, `train` / `rails` | The code's "learn" is Andy checking, not Scan learning. Check steps: Beats = `start`, Fills = `loops`, Bar 1 = `one`. |
| Learn | `learner.py` (`lessons`, `on_confirm`, `autoLessons`), `tuning`, `earn` | Scan getting better from set songs. |
| Set | `confirmed` or `locked` | Was Confirm, then Lock. |
| Waiting | state `waiting`, step `listen` | |
| To check | piles `easy` / `check` / `hard`, state `answer` | One list on screen. |
| Song list | `tray` | Export tray is `#fixtray`. |
| Drums / Tonal / Vocals bars | `lanes` (`lane_cuts`) | Was "Lane". |
| Shuffle / Triplet / No beat | `swung` / `slow128`, `in3` / `nobeat` | |
| Preferences | `settings` | |
| Refresh folders | `rescanDrive()` | Was "Rescan drive". |
| Non-musical intro | `intro_has_music` is false | Was "loose" / "free-time" intro. |
| Waveform pop-up | `toast()` (`#toast`) | The dark message over the waveform about the open song. App-wide messages go to the status line (`status()`, `#footbar`). |
| Tonal | `ton` | Never "keys": only 4 tracks (Full, Drums, Tonal, Vocals). |

The Warping terms above (Drop, Drum start, Pickup clip starts, tonA/tonB) are history: clips now all start on Bar 1 and run whole; only rack pads loop.

### App screens (ADR 0094)

- **Song status**: Where a song is, from one rule set (`app/ui/status.js`): its step (Waiting, Check, Export or Problems), and whether it is set, exported, or ready to export.
- **View**: The open tab (Home, Check or Export) and how its song list is ordered (`app/ui/view.js`). The tab owns the list.
- **Warp map**: Beats <-> seconds through a song's warp markers (`app/warpmap.py`). Past the first or last marker it carries on at that stretch's tempo, as Live does.
- **Part type**: One of Intro, Verse, Pre, Chorus, Post, Bridge, Instrumental, Break, Outro. Their order, number keys (` Intro, 2-9), short names, numbering (Intro and Outro never numbered) and place (Intro first, Outro last) live in one table, `app/parttypes.py`, which the page reads as `PART_TYPES`.
- **Parts rule**: The one rule for whether Scan got a part right (`app/partscore.py`), read by Results, the rack pads, Scores, test runs and earn. Only parts Andy marked count; same name on the same beat is right; renamed, moved (up to 2 bars) or added is a fix; a part Scan added that he took out is a miss; a Chorus or Instrumental ending set before Outro came back counts neither way.
- **Screen hook**: A named, ordered handler that one screen adds before, around or after another screen's function (`app/ui/hooks.js`). It replaces wrapping the function.

## Scope

- Personal tool for Andy only (ADR 0001).
- v1: Claude runs the pipeline for Andy (rename in place, batch script on the Mac using Modal). Web page deferred (ADR 0008, defers ADR 0002).
- New folders follow the warp-first order (ADR 0042); existing stems keep the per-stem warp rules (ADR 0033, 0034).
- Main job: batch processing a library already scanned by Mixed In Key, through Rename, Stem split and Silence strip (ADR 0004, 0015).
- Cloud GPU: Modal, L4 by default (ADR 0005, 0018).
- Stem format: FLAC or WAV songs in, FLAC stems out; MP3 and other lossy files are flagged, not processed (ADR 0057).
- File names follow ADR 0029 and later naming decisions (tag at the end: `(drm)`, `(vox)`, `(ton)`, `(ful)`). In the app, the BPM is the felt drum tempo within one 60-180 range, with the feel as a Live tag (ADR 0053).
- Library laid out as `Music Stems/<Genre>/<Subgenre>/`, full songs and stems mixed, no artist or stem-type folders (ADR 0026).
- Separation model: BS-RoFormer (lucidrains implementation) pinned at 0.4.1, with the 6-stem BS-RoFormer SW checkpoint; tonal = bass + other + guitar + piano (ADR 0007, 0014).
- One app (ADR 0043-0055, replaces ADR 0003 and 0008): a local browser page on the M1 that Andy drives; GPU work on Modal. The app writes `.asd` files itself; Live only checks the test run (ADR 0046).

## Open questions

Tracked in the design interview; resolved items move into ADRs.
