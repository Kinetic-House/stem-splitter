"""Stem model bake-off on Modal (Andy, 2026-12-11): current SW split vs a new 4-stem recipe.

For each song in a folder, writes into <folder>/_Bakeoff <date>/<song>/ (originals untouched):
    A (vox|drm|ton).flac        current: BS-RoFormer SW, tonal = bass+other+guitar+piano
    B (vox).flac                unwa BS-RoFormer Leap Xe vocals
    B (ton).flac                mix minus Leap Xe vocals minus SW drums
    B (lead).flac               anvuew karaoke BS-RoFormer lead vocal (run on the full mix)
    B (backing).flac            Leap Xe vocals minus karaoke lead
Drums are SW in both (still the best open drum model), so there is no B (drm).

Run on the Mac:
    modal run tools/bakeoff_modal.py --folder "/Volumes/Andy 4TB/Music Stems/Test 3" --dry-run
    modal run tools/bakeoff_modal.py --folder "/Volumes/Andy 4TB/Music Stems/Test 3" --limit 1
"""

from __future__ import annotations

import io
import time
from pathlib import Path

import modal

app = modal.App("stem-bakeoff")

MSST = "/opt/msst"
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "git")
    .pip_install("torch", "BS-RoFormer==0.4.1", "numpy", "soundfile>=0.12", "pyyaml", "einops", "beartype",
                 "rotary-embedding-torch", "packaging")
    .run_commands(f"git clone --depth 1 https://github.com/ZFTurbo/Music-Source-Separation-Training {MSST}")
    .add_local_python_source("stemsplit")
)
weights_volume = modal.Volume.from_name("stem-splitter-weights", create_if_missing=True)
WEIGHTS = "/weights"

HF = "https://huggingface.co"
NEW_MODELS = {
    "leap_xe_voc": (f"{HF}/pcunwa/BS-Roformer-Leap/resolve/main/Xe/bs_leap_xe_voc.ckpt",
                    f"{HF}/pcunwa/BS-Roformer-Leap/resolve/main/Xe/leap_xe_config_voc.yaml"),
    "karaoke": (f"{HF}/anvuew/karaoke_bs_roformer/resolve/main/karaoke_bs_roformer_anvuew.ckpt",
                f"{HF}/anvuew/karaoke_bs_roformer/resolve/main/karaoke_bs_roformer_anvuew.yaml"),
}
AUDIO_EXT = {".flac", ".wav", ".aif", ".aiff", ".mp3", ".m4a"}
GPU_PER_HOUR = 0.80  # L4 on Modal, $/h
EST_GPU_SEC_PER_SONG = 75  # three models at ~25 s each on an L4 for a 4-min song; refined by the first run


def _fetch(url: str, dest: Path) -> Path:
    import shutil
    import urllib.request

    if dest.exists() and dest.stat().st_size > 0:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url, timeout=300) as r, open(tmp, "wb") as out:
        shutil.copyfileobj(r, out, length=1 << 20)
    tmp.rename(dest)
    return dest


def _load_msst(name: str, device: str):
    """Build an MSST-format BS-RoFormer from its own yaml (Leap Xe and the karaoke model use MSST-only options)."""
    import sys

    import torch
    import yaml

    sys.path.insert(0, MSST)
    from models.bs_roformer import BSRoformer  # MSST's class, not lucidrains'

    ckpt_url, conf_url = NEW_MODELS[name]
    ckpt = _fetch(ckpt_url, Path(WEIGHTS) / f"{name}.ckpt")
    conf = yaml.unsafe_load(_fetch(conf_url, Path(WEIGHTS) / f"{name}.yaml").read_text())  # !!python/tuple
    kw = dict(conf["model"])
    kw["use_torch_checkpoint"] = False  # training-only memory saver
    model = BSRoformer(**kw)
    state = torch.load(ckpt, map_location="cpu", weights_only=False)
    if isinstance(state, dict) and "state_dict" in state:
        state = state["state_dict"]
    model.load_state_dict({k.removeprefix("module."): v for k, v in state.items()}, strict=True)
    audio, inf = conf["audio"], conf.get("inference", {})
    return model.to(device).eval(), int(audio["chunk_size"]), min(int(inf.get("num_overlap", 2)), 2)


@app.cls(image=image, gpu="L4", volumes={WEIGHTS: weights_volume}, timeout=20 * 60, max_containers=4, scaledown_window=60,
         retries=modal.Retries(max_retries=2, initial_delay=1.0, backoff_coefficient=1.0))
class Bakeoff:
    @modal.enter()
    def load(self):
        from stemsplit.separate import Separator

        self.sw = Separator(weights_dir=WEIGHTS, device="cuda")
        self.leap = _load_msst("leap_xe_voc", "cuda")
        self.kara = _load_msst("karaoke", "cuda")
        weights_volume.commit()

    @modal.method()
    def run(self, index: int, audio: bytes, suffix: str):
        import numpy as np
        import soundfile as sf

        from stemsplit.separate import decode_audio, demix

        try:
            t0 = time.time()
            mix = decode_audio(audio, 44100, suffix)  # (2, T)
            sw = self.sw.separate(mix, {"vox": ("vocals",), "drm": ("drums",), "ton": ("bass", "other", "guitar", "piano")})
            leap = demix(self.leap[0], mix, self.leap[1], self.leap[2], "cuda", 1)[0].T
            lead = demix(self.kara[0], mix, self.kara[1], self.kara[2], "cuda", 1)[0].T
            out = {
                "A (vox)": sw["vox"], "A (drm)": sw["drm"], "A (ton)": sw["ton"],
                "B (vox)": leap,
                "B (ton)": mix.T - leap - sw["drm"],
                "B (lead)": lead,
                "B (backing)": leap - lead,
            }
            files = {}
            for k, v in out.items():
                buf = io.BytesIO()
                sf.write(buf, np.clip(v, -1, 1).astype(np.float32), 44100, format="FLAC", subtype="PCM_24")
                files[k] = buf.getvalue()
            return index, files, time.time() - t0
        except Exception as e:
            return index, f"{type(e).__name__}: {e}", 0.0


@app.local_entrypoint()
def main(folder: str, limit: int = 0, dry_run: bool = False, out: str = ""):
    root = Path(folder)
    songs = sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXT and not p.name.startswith("."))
    if limit:
        songs = songs[:limit]
    dest = Path(out) if out else root / f"_Bakeoff {time.strftime('%Y-%m-%d')}"
    todo = [s for s in songs if not (dest / s.stem / "B (backing).flac").exists()]
    est = len(todo) * EST_GPU_SEC_PER_SONG / 3600 * GPU_PER_HOUR
    print(f"{len(songs)} songs, {len(todo)} to do -> {dest}; estimated GPU cost ${est:.2f}")
    if dry_run or not todo:
        return
    dest.mkdir(exist_ok=True)
    gpu_sec = 0.0
    calls = ((i, s.read_bytes(), s.suffix) for i, s in enumerate(todo))
    for i, res, sec in Bakeoff().run.starmap(calls, order_outputs=False):
        song = todo[i]
        if isinstance(res, str):
            print(f"FAILED {song.name}: {res}")
            continue
        d = dest / song.stem
        d.mkdir(exist_ok=True)
        for k, b in res.items():
            (d / f"{k}.flac").write_bytes(b)
        gpu_sec += sec
        print(f"done {song.name} in {sec:.0f} s")
    print(f"total separation time {gpu_sec:.0f} s (~${gpu_sec / 3600 * GPU_PER_HOUR:.2f} plus start-up)")
