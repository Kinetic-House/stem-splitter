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
    # L4s get preempted; retry the input instead of losing it (ADR 0022).
    retries=modal.Retries(max_retries=3, initial_delay=1.0, backoff_coefficient=1.0),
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
    def split_indexed(self, index: int, audio_bytes: bytes, threshold_db: float = -20.0, fmt: str = "mp3", suffix: str = ""):
        """Like ``split`` but never raises and tags the result with its index, so results can
        come back in any order and one slow or broken track cannot hold up the rest (ADR 0021)."""
        from stemsplit.process import process_track

        try:
            return index, process_track(self.separator, audio_bytes, threshold_db, fmt, suffix)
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
    splitter = Splitter()

    def results(ts):
        # Read lazily so 20 GB never sits in memory; results arrive as they finish, not in order.
        inputs = ((i, t.read_bytes(), threshold_db, fmt, t.suffix.lower()) for i, t in enumerate(ts))
        outputs = splitter.split_indexed.starmap(
            inputs, order_outputs=False, return_exceptions=True
        )
        for out in outputs:
            if isinstance(out, BaseException):  # cancelled by a preemption: no index, picked up next pass
                continue
            i, result = out
            yield ts[i], RuntimeError(result) if isinstance(result, str) else result

    # Inputs lost to GPU preemption come back with no result; keep passing over what is
    # still missing until a pass makes no progress (ADR 0022).
    failed: dict[str, str] = {}
    ok = 0
    for attempt in range(1, 6):
        if not tracks:
            break
        print(f"pass {attempt}: {len(tracks)} tracks -> {out_dir} on up to {MAX_GPUS} x {GPU}")
        summary = batch.run(tracks, out_dir, results)
        ok += summary["ok"]
        for f in summary["failed"]:
            name, _, why = f.partition(": ")
            failed[name] = why
        remaining = [t for t in batch.pending_tracks(src, out_dir) if t.name not in failed and t not in unreadable]
        if len(remaining) == len(tracks):
            break  # no progress
        tracks = remaining
    missing = [t for t in batch.pending_tracks(src, out_dir) if t.name not in failed and t not in unreadable]
    print(f"done: {ok} ok, {len(failed)} failed, {len(unreadable)} skipped as unreadable, {len(missing)} still missing")
    for name, why in failed.items():
        print("  failed:", name, "-", why[:200])
    for t in unreadable:
        print("  unreadable:", t.name)
    for t in missing:
        print("  missing (re-run to retry):", t.name)
