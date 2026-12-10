# Plan review (2026-12-10)

An independent read of ADR 0043-0054 and APP-PLAN.md, done before any code was written. Nothing here changes a
decision yet. Suggested changes are at the end, for Andy to accept or reject.

## Risks, ranked

| # | Risk | Mitigation |
|---|---|---|
| 1 | **AbleKit is thin.** MIT, pre-1.0, one author, tested on Windows with Live 12.3-12.4 only; its README says macOS is untested and Live updates may break it. | Pin and vendor the source. Wrap it as a small osx-arm64 command-line helper (JSON in/out). Compare app-written .asd files field by field with Live-saved ones (golden files). Log Live's version on every run, and re-run the proof after each Live update. The warp plan JSON is the source of truth, so every .asd can be rebuilt. |
| 2 | **Beats mode needs good transients.** AbleKit doesn't detect them; wrong ones cause flams on drums. | In the proof, compare our onset list with Live's own analysis of the same stems, and A/B a hard drum loop at ±20% tempo. |
| 3 | **Live may re-analyse and drop the warp.** | Hash each .asd before and after Live opens and closes it. Keep a ledger of hashes for app-written .asd files; a file not in the ledger counts as hand-saved (ADR 0051). |
| 4 | **Browser tags while Live is open.** AbleKit replaces a folder's XMP keywords, and Live auto-tags short samples. | Write tags only when Live isn't running. Merge with existing keywords (including Andy's own) instead of replacing them. Back up each XMP for Undo. |
| 5 | **Drive drop-outs corrupt state.** A state file on the 4TB can be cut mid-write. | Keep state in SQLite on the internal disk, keyed by volume UUID + path. Use atomic temp-then-rename writes. Mark a step done only after its output is verified. |
| 6 | **MP3 sources and stems sit ~25 ms late** (encoder delay), which shifts copied markers. | FLAC/WAV sources already give FLAC/WAV stems. For MP3, measure the offset in the proof and correct for it. |
| 7 | **Detector accuracy varies.** | See below. Tags that are weak get an accuracy check on ~50 labelled stems before they go on by default. |
| 8 | **Upload is the real time cost.** At ~15 Mbps, ~240 GB of FLAC takes about 35 hours. GPU cost is small (L4 about $0.74/hour; ~6k songs ≈ $40-80). | Uploads that resume, and estimates that show days rather than hours. |
| 9 | **Release 1 is several releases' worth.** | See the suggested changes. |

Detector accuracy, from realistic to weak:
- **Duplicates** (good): Chromaprint fingerprints. Also compare duration, because remasters and edits match too.
- **Swing** (good): offset of off-beat onsets against the Beat This grid.
- **Loopable** (fine): only as a signal test, meaning the ends match at a bar line.
- **Feel** (moderate): needs kick and snare told apart inside the drum stem. Expect a fair number of "unsure" songs, which fall back to the preset and go on the listen list.
- **Instruments** (better than planned): the separation model already outputs bass, guitar and piano before they are summed into tonal. Tag from those, and run a classifier only on the "other" part.
- **Vocal type** (weak): male/female is fine, but there is no good ready-made model for group or rap, so expect many Other tags.
- **Bleed %** (weakest): there's no reliable measure. Make it advisory only, not a silence check.
- **Era** (weak from file tags): compilations carry the wrong year. Use AcoustID + MusicBrainz first-release date instead.

## Software needed

| Piece | Does | Licence / cost |
|---|---|---|
| AbleKit + .NET 10 runtime | writes .asd and Live tags | MIT; free |
| Beat This | beats and downbeats | MIT code and weights; free |
| BS-RoFormer 0.4.1 (lucidrains) | separation model code | MIT |
| BS-RoFormer SW checkpoint | separation weights | **no licence stated**; OK as a private personal tool, at own risk |
| Modal | cloud GPUs | paid; $30/month free credit |
| PyTorch | ML runtime | BSD; free |
| ffmpeg | decode/encode | LGPL/GPL; free |
| Chromaprint (fpcalc) + pyacoustid | duplicate fingerprints | LGPL/GPL + MIT; free |
| AcoustID + MusicBrainz | era lookup | free non-commercial (API key); ~1 request/s |
| mutagen | reads file tags | GPL-2.0+; free |
| librosa, soundfile | onsets, swing, loops, tone, width | ISC, BSD; free |
| pyloudnorm | LUFS | MIT; free |
| PANNs | instrument tags on "other" | MIT code, CC BY 4.0 weights; free |
| Essentia + MTG models | male/female voice, timbre | AGPL + CC BY-NC-SA (personal use only); free |
| FastAPI + uvicorn | backend and local server | MIT, BSD; free |
| wavesurfer.js | waveform, spectrogram, regions in the page | BSD-3; free |
| desktop-notifier (or osascript) | Mac notifications | MIT; free |
| caffeinate | keep the M1 awake | built into macOS |
| SQLite | run state | public domain |
| Mixed In Key, Ableton Live 12 | key scan; test-run check only | already owned |

## Suggested changes (for Andy to decide)

1. **Widen step 1 into a full format proof.** Cover .asd loading, Beats-mode transients against Live's own, MP3 offset, tag display with Live open and closed, and file hashes before and after Live. Run it on the Mac with the packaged helper.
2. **Make release 1 smaller.** Engine plus a minimal page: pick folder, test review, OK, progress, listen list with drag-the-1/tempo, notifications. Move presets editor, Update previews, queue, self-correcting time estimate, spectrogram and catalogue to release 2.
3. **Add feel detection later.** Start with the preset fallback plus a listen-list flag when Beat This and MIK disagree by an octave. Add the snare-based detector once it's measured on test songs.
4. **Tags in two waves.** Wave 1 is the cheap, reliable ones: width, tone, fidelity, swing, era via MusicBrainz, and instruments from the model's own outputs. Wave 2 (vocal type, loopable, the "other" classifier) each needs an accuracy check first.
5. **Drop bleed from the silence checks**, or keep it advisory only.
6. **State on the internal disk** plus an .asd hash ledger.
7. Update CONTEXT.md, which still describes older rules.
