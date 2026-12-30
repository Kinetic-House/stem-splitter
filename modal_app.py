"""Cloud runner on Modal (ADR 0005, 0008).

One-time setup on the Mac:
    pip install -e .        (or: uv pip install -e .)
    modal token new         (opens the browser to log in)

Run (files go straight from the Mac to Modal, stems come back to <folder>/Stems):
    modal run modal_app.py::main --folder "/path/to/music" --dry-run   # cost check only
    modal run modal_app.py::main --folder "/path/to/music" --limit 7

Settings (GPU, how many, stems, format, trim, monthly cap) come from stemsplit.toml (ADR 0024).
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import os

import modal

from stemsplit import config

SETTINGS = config.load()
# The app's Settings > General "Cloud GPU" (Andy 04:34 UTC Dec 24) come in as STEMAPP_CLOUD_* (engine.cloud_env);
# without them stemsplit.toml's [cost] and the defaults below hold.
GPU = os.environ.get("STEMAPP_CLOUD_GPU") or SETTINGS.cost.gpu  # ADR 0018: L4 is cheapest per track
MAX_GPUS = int(os.environ.get("STEMAPP_CLOUD_MAX_GPUS") or SETTINGS.cost.max_gpus)
KEEP_WARM = int(os.environ.get("STEMAPP_CLOUD_KEEP_WARM_S") or 60)  # seconds a GPU stays up after its last song
TIMEOUT = int(os.environ.get("STEMAPP_CLOUD_TIMEOUT_MIN") or 15) * 60  # per call; the hour-long parts calls keep 60 min
# Settings > Split (Andy's Settings-by-step, Dec 24): splitOverlap (how many overlapping passes the splitter makes over
# each stretch of the song: 2 = today, more = smoother, slower) and splitTonal (which model parts make the Tonal stem).
SPLIT_OVERLAP = os.environ.get("STEMAPP_SPLIT_OVERLAP", "")
SPLIT_TONAL = [p for p in os.environ.get("STEMAPP_SPLIT_TONAL", "").split(",") if p]

app = modal.App("stem-splitter")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg")
    .pip_install("torch", "BS-RoFormer==0.4.1", "numpy", "soundfile>=0.12")
    .add_local_python_source("stemsplit")
)
if config.REPO_CONFIG.exists():
    image = image.add_local_file(config.REPO_CONFIG, "/root/stemsplit.toml")

REPO = Path(__file__).resolve().parent

# The one Modal trip (Andy 23:29 UTC Dec 23, pipeline grill Q8): the full song goes up ONCE; on the same upload the
# Splitter makes the stems, the Listener runs Scan's two slow models (md_beat_this on the full song, lv-chordia on the
# Tonal stem: tools/cloud_scan/listen.py, the app's own code) and SongFormer finds the parts. Only raw outputs come
# back; the Mac's rules use them (app/cloud.py, app/songformer.py).
listen_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install("torch", "numpy", "soundfile", "librosa==1.0.1", "soxr", "lv_chordia==1.1.0",
                 "https://github.com/fosfrancesco/md_beat_this/archive/main.zip")
    .env({"TORCH_HOME": "/weights/torch", "HF_HOME": "/weights/hf"})
    .add_local_file(str(REPO / "app" / "chords.py"), "/root/code/chords.py")
    .add_local_file(str(REPO / "tools" / "format_proof.py"), "/root/code/format_proof.py")
    .add_local_file(str(REPO / "tools" / "cloud_scan" / "listen.py"), "/root/code/listen.py")
    .add_local_python_source("stemsplit")  # modal_app imports stemsplit.config in every container
)
voices_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install("audio-separator[gpu]==0.49.2", "librosa==1.0.1")
    .add_local_file(str(REPO / "tools" / "cloud_scan" / "voices.py"), "/root/code/voices.py")
    .add_local_python_source("stemsplit")
)
# The drum listening model's ears (build order step 6, Andy's grill Q10): MERT on the Drums stem, one embedding per
# 2 bars from md_beat_this's downbeats; the head (tools/drum_model/head.py) names grooves and fills on the Mac.
drums_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install("torch", "transformers==5.27.1", "librosa==1.0.1", "nnAudio")
    .env({"HF_HOME": "/weights/hf", "HF_HUB_DISABLE_XET": "1"})
    .add_local_file(str(REPO / "tools" / "drum_model" / "embed.py"), "/root/code/drum_embed.py")
    .add_local_python_source("stemsplit")
)
# SongFormer's own pinned stack (torch 2.4), as songformer-batch/modal/sf_modal.py ran it on Dec 22: its code,
# checkpoints and MuQ live on the "songformer" Volume that run made (run_sf.py, SongFormer/, hf/).
sf_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install_from_requirements(str(REPO / "tools" / "cloud_scan" / "songformer-requirements.txt"))
    .add_local_file(str(REPO / "tools" / "parts_teach" / "gather.py"), "/root/parts_ai/gather.py")
    .add_local_file(str(REPO / "tools" / "parts_teach" / "listen.py"), "/root/parts_ai/listen.py")
    .add_local_file(str(REPO / "tools" / "parts_teach" / "guess.py"), "/root/parts_ai/guess.py")
    .add_local_file(str(REPO / "tools" / "parts_teach" / "net.py"), "/root/parts_ai/net.py")
    .add_local_python_source("stemsplit")
)
sf_volume = modal.Volume.from_name("songformer", create_if_missing=True)
# SongFormer taught Andy's sections (Dec 30 2026, tools/parts_teach, app/partsai.py). The folder holds taught.safetensors
# (the taught piece), muq_config2.json, msd_stats.json and musicfm/, uploaded once, and model.safetensors, which
# taught_ready() puts together from the files already on the Volume. Without them parts() gives SongFormer's parts only.
TAUGHT = "/vol/taught"
# All-In-One (Kim & Nam 2023, the maintained all-in-one-infer: pure-PyTorch attention, no NATTEN build), for the
# parts bake-off against SongFormer (Andy's grill Q9, tools/parts_bakeoff.py). It separates the song itself (HTDemucs).
a1_image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg", "libsndfile1")
    .pip_install("torch", "torchaudio", "all-in-one-infer==3.1.0")
    .env({"TORCH_HOME": "/weights/torch", "HF_HOME": "/weights/hf", "HF_HUB_DISABLE_XET": "1"})
    .add_local_python_source("stemsplit")
)

weights_volume = modal.Volume.from_name("stem-splitter-weights", create_if_missing=True)
WEIGHTS_DIR = "/weights"
# Warp-first order (ADR 0039): full tracks are uploaded here first, then split on a burst of GPUs.
inbox = modal.Volume.from_name("stem-splitter-inbox", create_if_missing=True)
INBOX_DIR = "/inbox"


@app.cls(
    image=image,
    gpu=GPU,
    volumes={WEIGHTS_DIR: weights_volume, INBOX_DIR: inbox},
    timeout=TIMEOUT,
    max_containers=MAX_GPUS,
    scaledown_window=KEEP_WARM,
    secrets=[modal.Secret.from_dict({"STEMAPP_SPLIT_OVERLAP": SPLIT_OVERLAP})],
    # L4s get preempted; retry the input instead of losing it (ADR 0022).
    retries=modal.Retries(max_retries=3, initial_delay=1.0, backoff_coefficient=1.0),
)
class Splitter:
    @modal.enter()
    def load(self):
        from stemsplit.separate import Separator

        had_weights = any(Path(WEIGHTS_DIR).glob("*.ckpt"))
        self.separator = Separator(weights_dir=WEIGHTS_DIR, device="cuda")
        if os.environ.get("STEMAPP_SPLIT_OVERLAP"):
            self.separator.ckpt = dataclasses.replace(self.separator.ckpt, num_overlap=int(os.environ["STEMAPP_SPLIT_OVERLAP"]))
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
        listen: bool = False,
    ):
        """Warp-first (ADR 0035, 0039): split a full track already uploaded to the inbox Volume, untrimmed."""
        from stemsplit.process import process_track

        try:
            inbox.reload()
            audio = (Path(INBOX_DIR) / key).read_bytes()
            result = process_track(self.separator, audio, threshold_db, fmt, suffix, recipes, fade_ms, True, trim=False)
            if listen:  # the Tonal stem for the Listener's chords, the Vocals stem for the lead/backing split: on
                for lab, tag in (("tonal", "ton"), ("vocals", "vox"), ("drums", "drm")):  # the same Volume (no 2nd upload)
                    if result.audio.get(lab) is not None:
                        (Path(INBOX_DIR) / stem_key(key, tag, result.ext)).write_bytes(result.audio[lab])
                inbox.commit()
            return index, result
        except Exception as e:
            return index, f"{type(e).__name__}: {e}"


def stem_key(key: str, tag: str, ext: str = "flac") -> str:
    return f"{key}.{tag}.{ext}"


def ton_key(key: str, ext: str = "flac") -> str:
    return stem_key(key, "ton", ext)


@app.cls(
    image=listen_image,
    gpu=GPU,
    volumes={WEIGHTS_DIR: weights_volume, INBOX_DIR: inbox},
    timeout=TIMEOUT,
    max_containers=MAX_GPUS,
    scaledown_window=KEEP_WARM,
    retries=modal.Retries(max_retries=3, initial_delay=1.0, backoff_coefficient=1.0),
)
class Listener:
    """Scan's two slow models on a GPU (tools/cloud_scan/listen.py)."""

    @modal.enter()
    def load(self):
        import sys

        sys.path.insert(0, "/root/code")
        from listen import Ears

        self.ears = Ears()
        weights_volume.commit()  # md_beat_this's checkpoint, fetched once

    @modal.method()
    def hear(self, key: str, ton: str | None) -> dict:
        inbox.reload()
        t = Path(INBOX_DIR) / ton if ton else None
        r = self.ears.hear(str(Path(INBOX_DIR) / key), str(t) if t and t.exists() else None)
        r["key"], r["ears"] = key, self.ears.info
        return r


@app.cls(image=voices_image, gpu=GPU, volumes={WEIGHTS_DIR: weights_volume, INBOX_DIR: inbox}, timeout=TIMEOUT,
         max_containers=MAX_GPUS, scaledown_window=KEEP_WARM)
class Singers:
    """The lead/backing split of the Vocals stem, for the vocal kind (tools/cloud_scan/voices.py)."""

    @modal.enter()
    def load(self):
        import sys

        sys.path.insert(0, "/root/code")
        from voices import Voices

        self.v = Voices(f"{WEIGHTS_DIR}/karaoke")
        weights_volume.commit()

    @modal.method()
    def hear(self, key: str) -> dict:
        inbox.reload()
        try:
            return self.v.hear(str(Path(INBOX_DIR) / key))
        except Exception as e:  # noqa: BLE001
            return {"error": f"voices: {type(e).__name__}: {e}"[:300]}


@app.cls(image=drums_image, gpu=GPU, volumes={WEIGHTS_DIR: weights_volume, INBOX_DIR: inbox}, timeout=TIMEOUT,
         max_containers=MAX_GPUS, scaledown_window=KEEP_WARM)
class DrumEars:
    @modal.enter()
    def load(self):
        import sys

        sys.path.insert(0, "/root/code")
        from drum_embed import Ears

        self.e = Ears("cuda")
        weights_volume.commit()

    @modal.method()
    def hear(self, key: str, downs: list) -> dict:
        import librosa
        import numpy as np
        from drum_embed import SR

        inbox.reload()
        try:
            d = np.asarray(downs, float)
            if len(d) < 3:
                return {"error": "drums: too few downbeats"}
            bar = float(np.median(np.diff(d)))
            y, _ = librosa.load(str(Path(INBOX_DIR) / key), sr=SR, mono=True)
            starts = d[::2]
            E = self.e.song(y, starts, bar)
            return {"starts": np.round(starts[:len(E)], 3).tolist(), "bar_s": round(bar, 4),
                    "emb": np.round(E, 4).tolist(), "model": "MERT-v1-95M"}
        except Exception as e:  # noqa: BLE001
            return {"error": f"drums: {type(e).__name__}: {e}"[:300]}


@app.function(image=sf_image, gpu=GPU, volumes={"/vol": sf_volume, INBOX_DIR: inbox}, timeout=60 * 60, max_containers=MAX_GPUS)
def parts(keys: list) -> dict:
    """SongFormer on a batch of full songs on the inbox Volume: {key: [[start, end, label], ...]} or {key: "error"}, and
    under "taught" what the copy taught Andy's sections heard: {key: answer} (none when it isn't there or fails)."""
    import json
    import os
    import subprocess
    import tempfile

    inbox.reload()
    tmp = Path(tempfile.mkdtemp())
    (tmp / "in").mkdir()
    names = {}
    for i, k in enumerate(keys):
        src = Path(INBOX_DIR) / k
        if src.exists():
            f = tmp / "in" / f"s{i}{Path(k).suffix or '.flac'}"
            f.symlink_to(src)
            names[k] = f
    env = dict(os.environ, SF_DEVICE="cuda", HF_HOME="/vol/hf")
    p = subprocess.run(["python", "/vol/run_sf.py", str(tmp / "out")] + [str(f) for f in names.values()], env=env,
                       capture_output=True, text=True)
    out = {}
    for k in keys:
        f = names.get(k)
        r = tmp / "out" / f"{f.stem}.json" if f else None
        try:
            out[k] = [[round(float(x["start"]), 3), round(float(x["end"]), 3), x["label"]] for x in json.loads(r.read_text())]
        except Exception:  # noqa: BLE001
            out[k] = "SongFormer: " + (p.stdout + p.stderr)[-300:]
    out["taught"] = _taught(names, tmp)
    return out


def _taught(names: dict, tmp: Path) -> dict:
    """{inbox key: the taught parts AI's answer (app/partsai.py keeps it)}. Never stops SongFormer's own parts."""
    import json
    import subprocess

    if not names or not all((Path(TAUGHT) / f).exists() for f in ("taught.safetensors", "model.safetensors")):
        return {}
    try:
        (tmp / "songs.json").write_text(json.dumps([{"key": f.stem, "path": str(f)} for f in names.values()]))
        for cmd in (["listen.py", "--model", TAUGHT, "--songs", str(tmp / "songs.json"), "--out", str(tmp / "heard"), "--device", "cuda"],
                    ["guess.py", "--taught", f"{TAUGHT}/taught.safetensors", "--heard", str(tmp / "heard"), "--out", str(tmp / "taught.json")]):
            p = subprocess.run(["python", "/root/parts_ai/" + cmd[0], *cmd[1:]], capture_output=True, text=True, timeout=30 * 60)
            print(p.stdout[-2000:], p.stderr[-1000:])
            p.check_returncode()
        got = json.loads((tmp / "taught.json").read_text())
        return {k: got[f.stem] for k, f in names.items() if f.stem in got}
    except Exception as e:  # noqa: BLE001
        print(f"taught parts: {type(e).__name__}: {e}")
        return {}


@app.function(image=sf_image, volumes={"/vol": sf_volume}, timeout=30 * 60, memory=16384)
def taught_ready():
    """Once, after the taught files are uploaded: `modal run modal_app.py::taught_ready`."""
    import subprocess

    if not (Path(TAUGHT) / "model.safetensors").exists():
        subprocess.run(["python", "/root/parts_ai/gather.py", "--volume", "/vol", "--out", TAUGHT], check=True)
        sf_volume.commit()
    print("ready:", sorted(p.name for p in Path(TAUGHT).iterdir()))


def inbox_key(track: Path) -> str:
    """Name on the inbox Volume: the file's own name plus its size, so a changed file is uploaded again."""
    return f"{track.stat().st_size}-{track.name}"


@app.local_entrypoint()
def main(
    folder: str, out: str = "", limit: int = 0, fmt: str = "", dry_run: bool = False, cap: float = 0.0,
    warp_first: bool = False, gpus: int = 0, stream: bool = False, checked: bool = False, listen: bool = False,
):
    from stemsplit import batch, cost

    src = Path(folder).expanduser()
    settings = config.load(src)
    fmt = fmt or settings.stems.format
    threshold_db, fade_ms, recipes = settings.trim.threshold_db, settings.trim.fade_ms, settings.stems.recipes
    if SPLIT_TONAL and "tonal" in recipes:
        recipes = dict(recipes, tonal=SPLIT_TONAL)
    # Warp-first stems sit beside their full track, untrimmed, under its MIK name (ADR 0035, 0041).
    out_dir = src if warp_first else (Path(out).expanduser() if out else src / "Stems")
    tracks = batch.pending_tracks(src, out_dir, limit or None, require_bpm=not warp_first, any_name=warp_first)
    if stream:  # the app adds songs as they pass its Check; one long run, each song split as it lands
        return _stream(src, out_dir, fmt, recipes, threshold_db, fade_ms, settings, gpus, listen)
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

    trip = Trip(src) if listen and warp_first else None

    def results_inbox(ts):
        inputs = ((i, inbox_key(t), fmt, t.suffix.lower(), recipes, threshold_db, fade_ms, bool(trip)) for i, t in enumerate(ts))
        for out in splitter.split_inbox.starmap(inputs, order_outputs=False, return_exceptions=True):
            if isinstance(out, BaseException):
                continue
            i, result = out
            if not isinstance(result, str):
                if trip:  # the same upload goes on to the Listener and SongFormer; the Volume is freed when they're done
                    trip.start(ts[i], inbox_key(ts[i]), result)
                else:
                    try:
                        inbox.remove_file(inbox_key(ts[i]))  # stems are back: free the Volume
                    except Exception:
                        pass
            yield ts[i], RuntimeError(result) if isinstance(result, str) else result
            if trip:
                trip.poll()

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
    if trip:
        trip.finish()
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


@app.function(image=a1_image, gpu=GPU, volumes={WEIGHTS_DIR: weights_volume, INBOX_DIR: inbox}, timeout=60 * 60)
def allin1(keys: list) -> dict:
    """All-In-One's parts for full songs on the inbox Volume: {key: [[start, end, label], ...]} or {key: "error"}."""
    import tempfile

    from allin1_infer import analyze

    inbox.reload()
    tmp = Path(tempfile.mkdtemp())
    out = {}
    for k in keys:
        try:
            r = analyze(str(Path(INBOX_DIR) / k), device="cuda", multiprocess=False, demix_dir=str(tmp / "demix"),
                        spec_dir=str(tmp / "spec"))
            r = r[0] if isinstance(r, list) else r
            out[k] = [[round(float(x.start), 3), round(float(x.end), 3), str(x.label)] for x in r.segments]
        except Exception as e:  # noqa: BLE001
            out[k] = f"All-In-One: {type(e).__name__}: {e}"[:300]
    weights_volume.commit()
    return out


@app.local_entrypoint()
def structure(songs: str):
    """The parts bake-off (tools/parts_bakeoff.py list makes songs.json): SongFormer and All-In-One on the same full
    songs. Writes songformer.json and allin1.json ({rel: segments}) beside songs.json."""
    import json

    m = json.loads(Path(songs).read_text())
    keys = {}
    with inbox.batch_upload(force=True) as b:
        for x in m:
            f = Path(x["path"])
            k = f"bake-{abs(hash(x['rel'])) % 10 ** 12}{f.suffix}"
            keys[k] = x["rel"]
            b.put_file(str(f), "/" + k)
    print(f"structure: {len(keys)} songs up; SongFormer and All-In-One running")
    ks = list(keys)
    sf_call = parts.spawn(ks)
    a1_calls = [allin1.spawn(ks[i:i + 6]) for i in range(0, len(ks), 6)]
    a1 = {}
    for c in a1_calls:
        a1.update(c.get())
    sf = sf_call.get()
    sf.pop("taught", None)
    for name, got in (("songformer", sf), ("allin1", a1)):
        (Path(songs).parent / f"{name}.json").write_text(json.dumps({keys[k]: v for k, v in got.items()}, indent=1))
        print(f"  {name}: {sum(isinstance(v, list) for v in got.values())} of {len(keys)} songs")
    for k in ks:
        try:
            inbox.remove_file(k)
        except Exception:  # noqa: BLE001
            pass


class Trip:
    """The Mac's side of the one Modal trip: for each song whose stems came back, its beats + chords (Listener) and
    parts (SongFormer, in batches) are heard from the same upload. Each song's raw outputs land in
    <folder>/.listen/<song file name>.json, which the app keeps (tools/cloud_scan/mac.py take_split), and its files
    leave the inbox Volume."""

    BATCH = 16  # songs per SongFormer call (its models load once per call)

    def __init__(self, folder: Path):
        self.out = folder / ".listen"
        self.out.mkdir(exist_ok=True)
        self.ears, self.voices, self.sf, self.wait_sf, self.songs = {}, {}, [], [], {}

    def start(self, track: Path, key: str, result):
        st = track.stat()
        ton = stem_key(key, "ton", result.ext) if "tonal" in result.audio else None
        vox = stem_key(key, "vox", result.ext) if "vocals" in result.audio else None
        drm = stem_key(key, "drm", result.ext) if "drums" in result.audio else None
        self.songs[key] = {"full": str(track), "name": track.name, "sig": {"size": int(st.st_size), "mtime": int(st.st_mtime)},
                           "ton": ton, "vox": vox, "drm": drm, "t0": __import__("time").time()}
        self.ears[key] = Listener().hear.spawn(key, ton)
        self.voices[key] = Singers().hear.spawn(vox) if vox else None
        self.wait_sf.append(key)
        if len(self.wait_sf) >= self.BATCH:
            self._sf_go()

    def _sf_go(self):
        if self.wait_sf:
            self.sf.append((list(self.wait_sf), parts.spawn(list(self.wait_sf))))
            self.wait_sf = []

    def poll(self, block: bool = False):
        import json

        for key, fc in list(self.ears.items()):
            try:
                self.songs[key]["ears"] = fc.get(timeout=None if block else 0)
            except TimeoutError:
                continue
            except Exception as e:  # noqa: BLE001
                self.songs[key]["ears"] = {"error": f"{type(e).__name__}: {e}"[:300]}
            del self.ears[key]
            x = self.songs[key]
            downs = ((x["ears"] or {}).get("md_beats") or {}).get("downs")
            x["drum_call"] = DrumEars().hear.spawn(x["drm"], downs) if x["drm"] and downs else None
        for key, x in self.songs.items():  # the drums are heard once the downbeats are in
            fc = x.get("drum_call")
            if "drum_ears" in x or "drum_call" not in x:
                continue
            if fc is None:
                x["drum_ears"] = None
                continue
            try:
                x["drum_ears"] = fc.get(timeout=None if block else 0)
            except TimeoutError:
                continue
            except Exception as e:  # noqa: BLE001
                x["drum_ears"] = {"error": f"drums: {type(e).__name__}: {e}"[:300]}
        for key, fc in list(self.voices.items()):
            if fc is None:
                self.songs[key]["voices"] = None
            else:
                try:
                    self.songs[key]["voices"] = fc.get(timeout=None if block else 0)
                except TimeoutError:
                    continue
                except Exception as e:  # noqa: BLE001
                    self.songs[key]["voices"] = {"error": f"voices: {type(e).__name__}: {e}"[:300]}
            del self.voices[key]
        for item in list(self.sf):
            keys, fc = item
            try:
                got = fc.get(timeout=None if block else 0)
            except TimeoutError:
                continue
            except Exception as e:  # noqa: BLE001
                got = {k: f"SongFormer: {type(e).__name__}: {e}"[:300] for k in keys}
            for k in keys:
                self.songs[k]["songformer"] = got.get(k, "SongFormer: no answer")
                self.songs[k]["partsai"] = (got.get("taught") or {}).get(k)
            self.sf.remove(item)
        for key, x in list(self.songs.items()):
            if "ears" not in x or "songformer" not in x or "voices" not in x or "drum_ears" not in x:
                continue
            de = x["drum_ears"] or {}
            e = x["ears"]
            sfr = x["songformer"]
            vo = x["voices"] or {}
            row = {"full": x["full"], "sig": x["sig"], "md_beats": e.get("md_beats"), "lv_segs": e.get("lv_segs"),
                   "songformer": sfr if isinstance(sfr, list) else None, "partsai": x.get("partsai"),
                   "secs": e.get("secs"), "ears": e.get("ears"),
                   "voices": None if vo.get("error") or not vo else vo,
                   "drum_ears": None if de.get("error") or not de else de,
                   "errors": [m for m in (e.get("error"), None if isinstance(sfr, list) else sfr, vo.get("error"),
                                          de.get("error")) if m]}
            f = self.out / f"{x['name']}.json"
            f.with_suffix(".tmp").write_text(json.dumps(row))
            f.with_suffix(".tmp").replace(f)
            for k in (key, x["ton"], x["vox"], x["drm"]):
                if k:
                    try:
                        inbox.remove_file(k)
                    except Exception:  # noqa: BLE001
                        pass
            del self.songs[key]
            print(f"  heard {x['name']}{' (' + '; '.join(row['errors']) + ')' if row['errors'] else ''}", flush=True)

    def finish(self):
        self._sf_go()
        while self.songs:
            self.poll(block=True)


@app.local_entrypoint()
def listen(manifest: str, gpus: int = 0, no_voices: bool = False, parts_only: bool = False, no_drums: bool = False):
    """The catch-up run below, reported in the app's job log so the library health button shows it (Andy's grill
    Dec 24: every job shows, app or not)."""
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent / "app"))
    import jobs
    with jobs.run("cloud", "Cloud scan on Modal"):
        _listen(manifest, gpus, no_voices, parts_only, no_drums)


def _listen(manifest: str, gpus: int = 0, no_voices: bool = False, parts_only: bool = False, no_drums: bool = False):
    """Catch-up (Andy's grill Q8: the ~3,800 songs split before the one trip): beats, chords and parts for songs that
    already have stems. manifest = tools/cloud_scan/mac.py pick's manifest.json; each song sends its shrunk copies
    (the audio exactly as each model reads it). Results land in <manifest folder>/results/<id>.json; mac.py apply
    keeps them. --no-voices leaves out the lead/backing split (Dec 24 catch-up: ~2 min a song on an L4, most of the
    run's time and cost); vocal kind then goes by pitch and the singer's sex, without the BGV tag. --parts-only
    (Andy 13:43 UTC Dec 24, "make the cloud catchup not so heavy"): only SongFormer's parts, one small 24 kHz copy a
    song; these songs already have the Mac's beats and chords, and the drum ears wait for the drum model. --no-drums
    leaves out the drum ears only (the drum model is off until it's scored)."""
    import json

    m = json.loads(Path(manifest).read_text())
    res = Path(manifest).parent / "results"
    res.mkdir(exist_ok=True)
    todo = [x for x in m["songs"] if not (res / f"{x['id']}.json").exists()]
    have = {e.path.rsplit("/", 1)[-1] for e in inbox.listdir("/")}
    print(f"listen: {len(todo)} of {len(m['songs'])} songs to hear")
    ears = Listener.with_options(max_containers=gpus)() if gpus else Listener()
    singers = Singers.with_options(max_containers=gpus)() if gpus else Singers()
    drum_ears = DrumEars.with_options(max_containers=gpus)() if gpus else DrumEars()
    pending = []  # [(chunk, {id: listener call}, SongFormer call)]: chunks keep uploading while earlier ones are heard

    def collect(block: bool):
        for item in list(pending):
            chunk, calls, sf = item
            try:
                got = sf.get(timeout=None if block else 0)
            except TimeoutError:
                continue
            except Exception as e:  # noqa: BLE001
                got = {x["sf_up_key"]: f"SongFormer: {type(e).__name__}: {e}"[:300] for x in chunk}
            for x in chunk:
                ec, vc, dc = calls[x["id"]]
                try:
                    de = dc.get() if dc else {}
                except Exception as err:  # noqa: BLE001
                    de = {"error": f"drums: {type(err).__name__}: {err}"[:300]}
                try:
                    e = ec.get() if ec else {}
                except Exception as err:  # noqa: BLE001
                    e = {"error": f"{type(err).__name__}: {err}"[:300]}
                try:
                    vo = vc.get() if vc else {}
                except Exception as err:  # noqa: BLE001
                    vo = {"error": f"voices: {type(err).__name__}: {err}"[:300]}
                sfr = got.get(x["sf_up_key"])
                row = {"id": x["id"], "md_beats": e.get("md_beats"), "lv_segs": e.get("lv_segs"), "secs": e.get("secs"),
                       "songformer": sfr if isinstance(sfr, list) else None,
                       "partsai": (got.get("taught") or {}).get(x["sf_up_key"]),
                       "voices": vo if vo and not vo.get("error") else None,
                       "drum_ears": de if de and not de.get("error") else None,
                       "errors": [m_ for m_ in (e.get("error"), None if isinstance(sfr, list) else sfr, vo.get("error"),
                                                de.get("error")) if m_]}
                (res / f"{x['id']}.json").write_text(json.dumps(row))
                for part in ("ful_up_key", "ton_up_key", "sf_up_key", "vox_up_key", "drm_up_key"):
                    if x.get(part):
                        try:
                            inbox.remove_file(x[part])
                        except Exception:  # noqa: BLE001
                            pass
            pending.remove(item)
            print(f"  heard {len(chunk)} more ({sum(1 for _ in res.glob('*.json'))} of {len(m['songs'])})", flush=True)

    for i in range(0, len(todo), Trip.BATCH):
        chunk = todo[i:i + Trip.BATCH]
        with inbox.batch_upload(force=True) as b:
            for x in chunk:
                for part in ("sf_up",) if parts_only else ("ful_up", "ton_up", "sf_up") + (() if no_drums else ("drm_up",)) + (() if no_voices else ("vox_up",)):
                    f = x.get(part) or {"ton_up": x.get("ton"), "vox_up": x.get("vox"), "drm_up": x.get("drm")}.get(part, x["ful"])
                    if not f:
                        continue
                    k = f"cu-{x['id']}.{part}{Path(f).suffix}"
                    x[part + "_key"] = k
                    if k not in have:
                        b.put_file(str(f), "/" + k)
        calls = {x["id"]: (None, None, None) for x in chunk} if parts_only else {x["id"]: (ears.hear.spawn(x["ful_up_key"], x.get("ton_up_key")),
                           singers.hear.spawn(x["vox_up_key"]) if x.get("vox_up_key") else None,
                           drum_ears.hear.spawn(x["drm_up_key"], x["downs"]) if x.get("drm_up_key") and x.get("downs") else None)
                 for x in chunk}
        pending.append((chunk, calls, parts.spawn([x["sf_up_key"] for x in chunk])))
        print(f"  sent {min(i + Trip.BATCH, len(todo))}/{len(todo)}", flush=True)
        collect(False)
    while pending:
        collect(True)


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


def _stream(src: Path, out_dir: Path, fmt, recipes, threshold_db, fade_ms, settings, gpus, listen: bool = False):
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
                fc = splitter.split_inbox.spawn(len(order) - 1, key, fmt, suffix, recipes, threshold_db, fade_ms, bool(trip))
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
                    if trip:
                        trip.start(t, key, result)
                    else:
                        try:
                            inbox.remove_file(key)
                        except Exception:  # noqa: BLE001
                            pass
                print(f"  split {t.name} in {time.time() - started[t.name]:.1f} s", flush=True)
                yield t, RuntimeError(result) if isinstance(result, str) else result
            if trip:
                trip.poll()
            time.sleep(1)

    trip = Trip(src) if listen else None
    summary = batch.run(order, out_dir, results, settings=settings, warp_first=True)
    if trip:
        trip.finish()
    print(f"done: {summary['ok']} ok, {len(summary['failed'])} failed")
    for f in summary["failed"]:
        print("  failed:", f[:200])


def _pack_ok(track: Path) -> bool:
    try:
        import soundfile as sf

        return sf.info(str(track)).subtype in ("PCM_16", "PCM_24")
    except Exception:  # noqa: BLE001
        return False
