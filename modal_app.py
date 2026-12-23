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
    warp_first: bool = False, gpus: int = 0, stream: bool = False, checked: bool = False,
):
    from stemsplit import batch, cost

    src = Path(folder).expanduser()
    settings = config.load(src)
    fmt = fmt or settings.stems.format
    threshold_db, fade_ms, recipes = settings.trim.threshold_db, settings.trim.fade_ms, settings.stems.recipes
    # Warp-first stems sit beside their full track, untrimmed, under its MIK name (ADR 0035, 0041).
    out_dir = src if warp_first else (Path(out).expanduser() if out else src / "Stems")
    tracks = batch.pending_tracks(src, out_dir, limit or None, require_bpm=not warp_first, any_name=warp_first)
    if stream:  # the app adds songs as they pass its Check; one long run, each song split as it lands
        return _stream(src, out_dir, fmt, recipes, threshold_db, fade_ms, settings, gpus)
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
    if checked:  # the app already decoded every file in full (its Check step)
        unreadable = []
    else:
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
        remaining = [t for t in batch.pending_tracks(src, out_dir, require_bpm=not warp_first, any_name=warp_first) if t.name in allowed and t.name not in failed and t not in unreadable]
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


def _pack(track: Path):
    """Lossless packing (speed review, Andy 2026-12-12 19:36): a 16/24-bit WAV goes up as FLAC (about half the
    bytes, the same samples). Returns (file to upload, suffix the GPU decodes it as, temp file to delete or None)."""
    import tempfile

    if track.suffix.lower() != ".wav":
        return track, track.suffix.lower(), None
    try:
        import soundfile as sf

        info = sf.info(str(track))
        if info.subtype not in ("PCM_16", "PCM_24"):
            return track, ".wav", None
        y, sr = sf.read(str(track), dtype="int32", always_2d=True)
        tmp = Path(tempfile.mkstemp(suffix=".flac")[1])
        sf.write(str(tmp), y, sr, subtype=info.subtype, format="FLAC")
        return tmp, ".flac", tmp
    except Exception as e:  # noqa: BLE001
        print(f"  (sent {track.name} as WAV: {e})")
        return track, ".wav", None


def _stream(src: Path, out_dir: Path, fmt, recipes, threshold_db, fade_ms, settings, gpus):
    """Stream mode (speed review): songs appear in `src` (links the app adds as they pass Check); each is uploaded
    and its split started at once, and its stems are written as soon as they come back. The app moves them out
    as they land, so a song counts as done from the state file, not from its stems still being here. The run ends
    when the app writes `.end` and every song is back."""
    import queue
    import threading
    import time

    from stemsplit import batch

    splitter = Splitter.with_options(max_containers=gpus)() if gpus else Splitter()
    state = batch.BatchState(out_dir)
    have = {e.path.rsplit("/", 1)[-1] for e in inbox.listdir("/")}
    q: queue.Queue = queue.Queue()
    sent: set[str] = set()
    end = src / ".end"

    def feeder():
        while True:
            fresh = [t for t in batch.pending_tracks(src, out_dir, require_bpm=False, any_name=True)
                     if t.name not in sent and not state.data["done"].get(state.key(t))]
            for t in fresh:
                sent.add(t.name)
                t0 = time.time()
                packed = t.suffix.lower() == ".wav" and _pack_ok(t)
                key = inbox_key(t) + (".flac" if packed else "")  # a packed WAV has its own name on the Volume
                suffix = ".flac" if packed else t.suffix.lower()
                if key not in have:
                    f, suffix, tmp = _pack(t) if packed else (t, suffix, None)
                    if suffix != ".flac" and packed:  # packing failed: send the WAV under its plain name
                        key = inbox_key(t)
                    with inbox.batch_upload() as b:
                        b.put_file(str(f), "/" + key)
                    if tmp:
                        tmp.unlink(missing_ok=True)
                print(f"  uploaded {t.name} ({time.time() - t0:.1f} s)", flush=True)
                q.put((t, suffix, key))
            if end.exists() and not fresh:
                q.put(None)
                return
            time.sleep(2)

    threading.Thread(target=feeder, daemon=True).start()
    order: list[Path] = []

    def results(_ts):
        calls, ended, started = {}, False, {}
        while not ended or calls:
            while True:
                try:
                    x = q.get_nowait()
                except queue.Empty:
                    break
                if x is None:
                    ended = True
                    break
                t, suffix, key = x
                order.append(t)
                fc = splitter.split_inbox.spawn(len(order) - 1, key, fmt, suffix, recipes, threshold_db, fade_ms)
                calls[fc.object_id] = (fc, t, key)
                started[t.name] = time.time()
            for k, (fc, t, key) in list(calls.items()):
                try:
                    _, result = fc.get(timeout=0)
                except TimeoutError:
                    continue
                except Exception as e:  # noqa: BLE001
                    result = f"{type(e).__name__}: {e}"
                del calls[k]
                if not isinstance(result, str):
                    try:
                        inbox.remove_file(key)
                    except Exception:  # noqa: BLE001
                        pass
                print(f"  split {t.name} in {time.time() - started[t.name]:.1f} s", flush=True)
                yield t, RuntimeError(result) if isinstance(result, str) else result
            time.sleep(1)

    summary = batch.run(order, out_dir, results, settings=settings, warp_first=True)
    print(f"done: {summary['ok']} ok, {len(summary['failed'])} failed")
    for f in summary["failed"]:
        print("  failed:", f[:200])


def _pack_ok(track: Path) -> bool:
    try:
        import soundfile as sf

        return sf.info(str(track)).subtype in ("PCM_16", "PCM_24")
    except Exception:  # noqa: BLE001
        return False
