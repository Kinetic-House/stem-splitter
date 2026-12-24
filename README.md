# stem-splitter

Personal batch pipeline for a DJ library already scanned by Mixed In Key:

1. **Rename** `Bm - 120 - 01_Sade-Sweetest Taboo (Remaster).mp3` to `Bm - 120 - Sade - Sweetest Taboo.mp3` (you approve a CSV first; undoable).
2. **Stem split** with BS-RoFormer on Modal GPUs into vocals, tonal (no vocals, no drums) and drums.
3. **Silence strip**: each stem's start and end below -20 dBFS are trimmed.

Stems land in `<folder>/Stems/` as `vocals [Bm - 120] Sade - Sweetest Taboo.mp3` (MP3 320 kbps by default, or 24-bit FLAC with `--fmt flac`).
See `CONTEXT.md` and `docs/adr/` for the reasoning.

## Setup (Mac)

```bash
brew install ffmpeg chromaprint      # chromaprint gives fpcalc for audio lookups
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
modal token new                       # one-time Modal login
export ACOUSTID_API_KEY=...           # optional, free from acoustid.org, for unidentifiable files
```

## Use

**Follow [docs/RUNBOOK.md](docs/RUNBOOK.md)** for a new folder: health check, duplicates,
rename, stems on Modal with a cost check, trim. Settings live in [stemsplit.toml](stemsplit.toml).

```bash
stemsplit check        "/path/to/music"     # blank/broken files -> check-report.csv
stemsplit dupes-plan   "/path/to/music"     # duplicates -> duplicates-plan.csv, changes nothing
stemsplit dupes-apply  "/path/to/music"     # move extras to Duplicates (dupes-undo reverses)
stemsplit rename-plan  "/path/to/music"     # writes rename-plan.csv, changes nothing
stemsplit rename-apply "/path/to/music"     # after reviewing/editing the CSV (rename-undo reverses)

modal run modal_app.py::main --folder "/path/to/music" --dry-run   # cost check only
modal run modal_app.py::main --folder "/path/to/music"             # cloud GPUs
stemsplit stems "/path/to/music" --limit 1                   # local test on the Mac (MPS/CPU, slow)

stemsplit trim-preview "/path/to/stems"     # for stems made elsewhere
stemsplit trim-apply   "/path/to/stems"
```

Runs are resumable: re-running skips tracks whose stems already exist.

## Tests

```bash
pytest
```
