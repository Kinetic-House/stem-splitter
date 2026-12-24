# One Modal trip (replaces the Lightning plan)

Andy, 23:29 UTC Dec 23 (pipeline grill Q8): the song goes up to Modal ONCE. On that upload the Splitter makes the
stems, the `Listener` runs md_beat_this (full song) and lv-chordia (the new Tonal stem, written to the same inbox
Volume, so nothing is uploaded twice), and `parts` runs SongFormer (its own torch 2.4 stack and the "songformer"
Volume from the Dec 22 run) in batches of 16. Only raw outputs come back, to `<run folder>/.listen/<file>.json`;
the app keeps them after the stems are moved home (`cloud.take_split`), so Scan reads them instead of running the
models on the Mac.

- Off until checked: setting `oneTrip` (the app passes `--listen` to `modal_app.py::main`).
- Check: `mac.py pick --test 6 OUT`, `modal run modal_app.py::listen --manifest OUT/manifest.json`, `mac.py compare OUT`.
- Catch-up for songs split before (overnight): `mac.py pick --no-parts 4000 OUT`, the same `listen` run, `mac.py apply OUT`.
- `worker.py` and `lightning_send.py` below are the Lightning plan's (Dec 23), kept for `compare`.

# Cloud listener on Lightning AI

Andy, Dec 23 2026: "lets try lightning.ai". Scan's two slow model steps run on a Lightning GPU. Everything else
still runs on the Mac: md_beat_this's beats on the full song, and lv-chordia's chords on the Tonal stem.

The cloud returns only the raw model outputs. `app/cloud.py` keeps them per file, matched by size and modified
time. `format_proof.song_beats` and `chords.lv_segments` use a kept result instead of running the model. All rules
after the model run on the Mac (feel, half-speed fill, hits, Bar 1, flags), so cloud-heard and Mac-heard songs go
through the same code. A file that changed after it was sent has no result, and the Mac hears it itself.
`STEMAPP_CLOUD=off` ignores the cloud results.

## Files
- `mac.py` runs in the app's Python. `pick` makes the manifest and the 24-bit 22 kHz mono copies. `apply` stores
  the results for Scan. `compare` runs the same models on the Mac and diffs.
- `lightning_send.py` runs in its own Python with `lightning-sdk`. It uploads, switches the Studio to a GPU, runs
  the worker, downloads the results, then deletes the audio in the cloud and the local copies.
- `worker.py` runs on the GPU. It uses the app's own `format_proof.py`, `chords.py` and the Mac's installed
  `md_beat_this`, so the code is the same.

## Upload size
Each model reads mono 22,050 Hz audio. `pick` saves exactly what the model would decode, as 24-bit FLAC. On Jefferson
Airplane "3", that took the upload from 117 MB to 22 MB, and the beats, downbeats and chords came out identical to
the full-size file. 16-bit copies changed the chords, so they are not used.

## Run (on the Mac)
```
cd ~/Documents/Stem\ Extractor/one-app
PY=../warp/.venv/bin/python
$PY tools/cloud_scan/mac.py pick ../cloud-scan/test6 --test 6
uv pip freeze --python $PY | grep -iE '^(torch|torchaudio|numpy|scipy|soxr|librosa|lv-chordia|beat-this|rotary-embedding-torch|einops|soundfile|tqdm)==' > ../cloud-scan/reqs.txt
../cloud-scan/.venv/bin/python tools/cloud_scan/lightning_send.py ../cloud-scan/test6 --reqs ../cloud-scan/reqs.txt \
    --md-pkg ../warp/.venv/lib/python3.12/site-packages/md_beat_this --stop
$PY tools/cloud_scan/mac.py compare ../cloud-scan/test6
$PY tools/cloud_scan/mac.py apply ../cloud-scan/test6     # only once the comparison is clean
```
Sign in once with `lightning login` (stored in `~/.lightning`). Never put a key in this repo.
