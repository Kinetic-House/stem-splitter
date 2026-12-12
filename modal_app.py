"""Cloud runner on Modal (ADR 0005, 0008).

One-time setup on the Mac:
    pip install -e .        (or: uv pip install -e .)
    modal token new         (opens the browser to log in)

Run (files go straight from the Mac to Modal, stems come back to <folder>/Stems):
    modal run modal_app.py --folder "/path/to/music" --dry-run   # cost check only
    modal run modal_app.py --folder "/path/to/music" --limit 7

Settings (GPU, how many, stems, format, trim, monthly cap) come from stemsplit.toml (ADR 0024).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import modal

from stemsplit import config

SETTINGS = config.load()
GPU = SETTINGS.cost.gpu  # ADR 0018: L4 is cheapest per track
MAX_GPUS = SETTINGS.cost.max_gpus

app = modal.App("stem-splitter")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install("torch", "BS-RoFormer==0.4.1", "numpy", "soundfile>=0.12")
    .add_local_python_source("stemsplit")
)
if config.REPO_CONFIG.exists():
    image = image.add_local_file(config.REPO_CONFIG, "/root/stemsplit.toml")

weights_volume = modal.Volume.from_name("stem-splitter-weights", create_if_missing=True)
WEIGHTS_DIR = "/weights"
# Warp-first order (ADR 0039): full tracks are uploaded here first, then split on a burst of GPUs.
inbox = modal.Volume.from_name("stem-splitter-inbox", create_if_missing=True)
INBOX_DIR = "/inbox"


@app.cls(
    image=image,
    gpu=GPU,
    volumes={WEIGHTS_DIR: weights_volume, INBOX_DIR: inbox},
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
    def split_indexed(
        self, index: int, audio_bytes: bytes, threshold_db: float = -20.0, fmt: str = "mp3", suffix: str = "",
        recipes: dict | None = None, fade_ms: float = 5.0, keep_silent: bool = True,
    ):
        """Like ``split`` but never raises and tags the result with its index, so results can
        come back in any order and one slow or broken track cannot hold up the rest (ADR 0021)."""
        from stemsplit.process import process_track

        try:
            return index, process_track(self.separator, audio_bytes, threshold_db, fmt, suffix, recipes, fade_ms, keep_silent)
        except Exception as e:  # report, don't crash the container
            return index, f"{type(e).__name__}: {e}"

    @modal.method()
    def split_inbox(
        self, index: int, key: str, fmt: str, suffix: str, recipes: dict | None, threshold_db: float, fade_ms: float,
    ):
        """Warp-first (ADR 0035, 0039): split a full track already uploaded to the inbox Volume, untrimmed."""
        from stemsplit.process import process_track

        try:
            inbox.reload()
            audio = (Path(INBOX_DIR) / key).read_bytes()
            return index, process_track(self.separator, audio, threshold_db, fmt, suffix, recipes, fade_ms, True, trim=False)
        except Exception as e:
            return index, f"{type(e).__name__}: {e}"


def inbox_key(track: Path) -> str:
    """Name on the inbox Volume: the file's own name plus its size, so a changed file is uploaded again."""
    return f"{track.stat().st_size}-{track.name}"


@app.local_entrypoint()
def main(
    folder: str, out: str = "", limit: int = 0, fmt: str = "", dry_run: bool = False, cap: float = 0.0,
    warp_first: bool = False, gpus: int = 0,
):
    from stemsplit import batch, cost

    src = Path(folder).expanduser()
    settings = config.load(src)
    fmt = fmt or settings.stems.format
    threshold_db, fade_ms, recipes = settings.trim.threshold_db, settings.trim.fade_ms, settings.stems.recipes
    # Warp-first stems sit beside their full track, untrimmed, under its MIK name (ADR 0035, 0041).
    out_dir = src if warp_first else (Path(out).expanduser() if out else src / "Stems")
    tracks = batch.pending_tracks(src, out_dir, limit or None, require_bpm=not warp_first)
    if not tracks:
        print("nothing to do")
        return
    # Cost guard (ADR 0024): never send more songs than fit under this month's cap.
    rules = settings.cost if not cap else dataclasses.replace(settings.cost, monthly_cap=cap)
    b = cost.budget(len(tracks), rules, cost.month_to_date())
    print("cost check:", b.summary(rules.monthly_cap))
    if dry_run:
        return
    if b.allowed <= 0:
        print("stopped: no room left under the monthly cap. Raise [cost] monthly_cap or pass --cap to go over.")
        return
    tracks = tracks[: b.allowed]
    print(f"checking {len(tracks)} files can be decoded...")
    tracks, unreadable = batch.split_unreadable(tracks)
    splitter = Splitter.with_options(max_containers=gpus)() if gpus else Splitter()
    if warp_first:
        upload(tracks)

    def results_inbox(ts):
        inputs = ((i, inbox_key(t), fmt, t.suffix.lower(), recipes, threshold_db, fade_ms) for i, t in enumerate(ts))
        for out in splitter.split_inbox.starmap(inputs, order_outputs=False, return_exceptions=True):
            if isinstance(out, BaseException):
                continue
            i, result = out
            if not isinstance(result, str):
                try:
                    inbox.remove_file(inbox_key(ts[i]))  # stems are back: free the Volume
                except Exception:
                    pass
            yield ts[i], RuntimeError(result) if isinstance(result, str) else result

    def results(ts):
        # Read lazily so 20 GB never sits in memory; results arrive as they finish, not in order.
        inputs = ((i, t.read_bytes(), threshold_db, fmt, t.suffix.lower(), recipes, fade_ms, True) for i, t in enumerate(ts))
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
    allowed = {t.name for t in tracks}
    for attempt in range(1, 6):
        if not tracks:
            break
        print(f"pass {attempt}: {len(tracks)} tracks -> {out_dir} on up to {gpus or MAX_GPUS} x {GPU}")
        summary = batch.run(tracks, out_dir, results_inbox if warp_first else results, settings=settings, warp_first=warp_first)
        ok += summary["ok"]
        for f in summary["failed"]:
            name, _, why = f.partition(": ")
            failed[name] = why
        remaining = [t for t in batch.pending_tracks(src, out_dir, require_bpm=not warp_first) if t.name in allowed and t.name not in failed and t not in unreadable]
        if len(remaining) == len(tracks):
            break  # no progress
        tracks = remaining
    leftover = [t for t in batch.pending_tracks(src, out_dir) if t.name not in failed and t not in unreadable]
    missing = [t for t in leftover if t.name in allowed]
    waiting = len(leftover) - len(missing)
    print(f"done: {ok} ok, {len(failed)} failed, {len(unreadable)} skipped as unreadable, {len(missing)} still missing, {waiting} not sent this run (limit or monthly cap)")
    for name, why in failed.items():
        print("  failed:", name, "-", why[:200])
    for t in unreadable:
        print("  unreadable:", t.name)
    for t in missing:
        print("  missing (re-run to retry):", t.name)


def upload(tracks: list[Path]) -> None:
    """Upload every full track not already on the inbox Volume (resumes after a stop). ADR 0039."""
    have = {e.path.rsplit("/", 1)[-1] for e in inbox.listdir("/")}
    todo = [t for t in tracks if inbox_key(t) not in have]
    print(f"upload: {len(todo)} of {len(tracks)} files to send ({sum(t.stat().st_size for t in todo) / 1e9:.2f} GB)")
    for i, t in enumerate(todo, 1):
        with inbox.batch_upload() as b:  # one file per batch, so a stop loses at most one file
            b.put_file(str(t), "/" + inbox_key(t))
        print(f"  uploaded {i}/{len(todo)} {t.name}", flush=True)
