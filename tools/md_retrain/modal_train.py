"""Run the md_beat_this retrain trial on Modal (Andy 18:37 UTC Dec 21: "can we use modal for the trial teaching").

The Mac does the reading (retrain.py prep: his hand-checked songs -> songs.json + spectrograms, no audio leaves the Mac);
Modal does the learning on an L4: score today's model on the 12 held-back songs, fine-tune on the rest, score each epoch,
keep the best. Results come back to the same md-retrain folder (base.json, train.json, the best .ckpt).

  python tools/md_retrain/retrain.py prep          # on the Mac, with the app's python
  modal run tools/md_retrain/modal_train.py        # uploads, trains (~20-40 min), downloads
  MDR_EPOCHS=4 modal run tools/md_retrain/modal_train.py   # shorter try
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
LOCAL = Path(os.environ.get("MDR_OUT") or Path.home() / "Documents/Stem Extractor/md-retrain")
MD_ZIP = "https://github.com/fosfrancesco/md_beat_this/archive/refs/heads/main.zip"

app = modal.App("md-retrain")
vol = modal.Volume.from_name("md-retrain", create_if_missing=True)
VOL = "/vol"
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install("torch", "torchaudio", "numpy", "soxr", "einops", "rotary-embedding-torch", "tqdm", MD_ZIP)
    .add_local_file(str(HERE / "retrain.py"), "/root/retrain.py")
)
KNOBS = ("MDR_EPOCHS", "MDR_STEPS", "MDR_LR")


@app.function(image=image, gpu="L4", volumes={VOL: vol}, timeout=3 * 3600)
def run(knobs: dict) -> dict:
    os.environ.update(knobs, MDR_OUT=VOL)
    import sys
    sys.path.insert(0, "/root")
    import retrain as R
    vol.reload()
    R.base()
    vol.commit()
    R.train()
    vol.commit()
    return json.loads((Path(VOL) / "train.json").read_text())


@app.local_entrypoint()
def main():
    songs = LOCAL / "songs.json"
    if not songs.exists() or not (LOCAL / "spects").is_dir():
        raise SystemExit(f"run `retrain.py prep` first ({songs} or spects/ missing)")
    rows = json.loads(songs.read_text())
    print(f"uploading {len(rows)} songs' answers + spectrograms to Modal volume md-retrain")
    with vol.batch_upload(force=True) as up:
        up.put_file(str(songs), "/songs.json")
        up.put_directory(str(LOCAL / "spects"), "/spects")
    res = run.remote({k: os.environ[k] for k in KNOBS if os.environ.get(k)})
    best = res["best"]
    for name in ("base.json", "train.json", Path(best["ckpt"]).name):
        with open(LOCAL / name, "wb") as f:
            for chunk in vol.read_file(name):
                f.write(chunk)
    print("today's model:", json.dumps(res["base"]))
    print(f"best (epoch {best['epoch']}):", json.dumps(best["total"]))
    print("saved to", LOCAL)
