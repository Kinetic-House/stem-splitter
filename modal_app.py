"""Cloud runner on Modal (ADR 0005, 0008).

One-time setup on the Mac:
    pip install -e .        (or: uv pip install -e .)
    modal token new         (opens the browser to log in)

Run (files go straight from the Mac to Modal, stems come back to <folder>/Stems):
    modal run modal_app.py --folder "/path/to/music" --limit 7
"""

from __future__ import annotations

import os
from pathlib import Path

import modal

GPU = os.environ.get("STEMSPLIT_GPU", "L4")  # ADR 0018: cheapest per track
MAX_GPUS = int(os.environ.get("STEMSPLIT_MAX_GPUS", "10"))

app = modal.App("stem-splitter")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install("torch", "BS-RoFormer==0.4.1", "numpy", "soundfile>=0.12")
    .add_local_python_source("stemsplit")
)

weights_volume = modal.Volume.from_name("stem-splitter-weights", create_if_missing=True)
WEIGHTS_DIR = "/weights"


@app.cls(
    image=image,
    gpu=GPU,
    volumes={WEIGHTS_DIR: weights_volume},
    timeout=15 * 60,
    max_containers=MAX_GPUS,
    scaledown_window=60,
)
class Splitter:
    @modal.enter()
    def load(self):
        from stemsplit.separate import Separator

        had_weights = any(Path(WEIGHTS_DIR).glob("*.ckpt"))
        self.separator = Separator(weights_dir=WEIGHTS_DIR, device="cuda")
        if not had_weights:
            weights_volume.commit()

    @modal.method()
    def split(self, audio_bytes: bytes, threshold_db: float = -20.0, fmt: str = "mp3"):
        from stemsplit.process import process_track

        return process_track(self.separator, audio_bytes, threshold_db, fmt)

    @modal.method()
    def split_indexed(self, index: int, audio_bytes: bytes, threshold_db: float = -20.0, fmt: str = "mp3"):
        """Like ``split`` but never raises and tags the result with its index, so results can
        come back in any order and one slow or broken track cannot hold up the rest (ADR 0021)."""
        from stemsplit.process import process_track

        try:
            return index, process_track(self.separator, audio_bytes, threshold_db, fmt)
        except Exception as e:  # report, don't crash the container
            return index, f"{type(e).__name__}: {e}"


@app.local_entrypoint()
def main(folder: str, out: str = "", limit: int = 0, threshold_db: float = -20.0, fmt: str = "mp3"):
    from stemsplit import batch

    src = Path(folder).expanduser()
    out_dir = Path(out).expanduser() if out else src / "Stems"
    tracks = batch.pending_tracks(src, out_dir, limit or None)
    if not tracks:
        print("nothing to do")
        return
    print(f"checking {len(tracks)} files can be decoded...")
    tracks, unreadable = batch.split_unreadable(tracks)
    print(f"{len(tracks)} tracks -> {out_dir} on up to {MAX_GPUS} x {GPU}")
    splitter = Splitter()

    def results(ts):
        # Read lazily so 20 GB never sits in memory; results arrive as they finish, not in order.
        inputs = ((i, t.read_bytes()) for i, t in enumerate(ts))
        outputs = splitter.split_indexed.starmap(
            inputs, kwargs={"threshold_db": threshold_db, "fmt": fmt}, order_outputs=False, return_exceptions=True
        )
        for out in outputs:
            if isinstance(out, BaseException):  # infrastructure error with no index attached
                print(f"WARNING: a track failed on Modal: {out}")
                continue
            i, result = out
            yield ts[i], RuntimeError(result) if isinstance(result, str) else result

    summary = batch.run(tracks, out_dir, results)
    print(f"done: {summary['ok']} ok, {len(summary['failed'])} failed, {len(unreadable)} skipped as unreadable")
    for f in summary["failed"]:
        print("  failed:", f)
    for t in unreadable:
        print("  unreadable:", t.name)
