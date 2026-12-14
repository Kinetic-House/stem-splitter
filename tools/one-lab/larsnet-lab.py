"""Lab only: split drum stems into kick / snare / toms / hi-hat / cymbals with LarsNet on Modal, and bring back
per-stem loudness envelopes (100 per second), not audio. Separate from the stem-splitter app.
LarsNet weights: CC BY-NC 4.0 (non-commercial). Run: modal run larsnet-lab.py
"""
import io
import json
import time
from pathlib import Path

import modal

app = modal.App("larsnet-lab")
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git", "unzip", "libsndfile1")
    .pip_install("torch==2.1.2", "torchaudio==2.1.2", "soundfile", "pyyaml", "tqdm", "numpy<2", "gdown")
    .run_commands(
        "git clone https://github.com/polimi-ispl/larsnet /larsnet",
        "cd /larsnet && gdown 1U8-5924B1ii1cjv9p0MTPzayb00P4qoL -O models.zip && unzip -q models.zip && rm models.zip && ls",
    )
)
HOP = 441  # 100 frames a second at 44.1 kHz


@app.cls(image=image, gpu="T4", timeout=900, max_containers=10)
class Split:
    @modal.enter()
    def load(self):
        import os, sys
        os.chdir("/larsnet")
        sys.path.insert(0, "/larsnet")
        from larsnet import LarsNet
        self.net = LarsNet(device="cuda", config="config.yaml")

    @modal.method()
    def run(self, audio: bytes) -> dict:
        import numpy as np, soundfile as sf, torch, torchaudio as ta
        x, sr = sf.read(io.BytesIO(audio), dtype="float32", always_2d=True)
        x = torch.from_numpy(x.T.copy())
        if sr != self.net.sr:
            x = ta.functional.resample(x, sr, self.net.sr)
        t0 = time.time()
        stems = self.net(x)
        torch.cuda.synchronize()
        secs = time.time() - t0
        env = {}
        for k, y in stems.items():
            m = y.float().pow(2).mean(0).cpu().numpy()
            n = len(m) // HOP
            env[k] = np.sqrt(m[: n * HOP].reshape(n, HOP).mean(1)).astype(np.float32)
        buf = io.BytesIO()
        np.savez_compressed(buf, **env)
        return {"npz": buf.getvalue(), "gpu_secs": secs, "audio_secs": x.shape[-1] / self.net.sr}


@app.local_entrypoint()
def main(limit: int = 0):
    here = Path(__file__).parent / "larsnet"
    songs = json.loads((here / "songs.json").read_text())
    todo = [s for s in songs if s["drm"] and not (here / (Path(s["rel"]).stem + ".npz")).exists()]
    if limit:
        todo = todo[:limit]
    print(f"{len(todo)} drum stems to split")
    t0 = time.time()
    log = []
    for s, r in zip(todo, Split().run.map((Path(s["drm"]).read_bytes() for s in todo), return_exceptions=True)):
        name = Path(s["rel"]).stem
        if isinstance(r, Exception):
            print("FAILED", name, r)
            continue
        (here / (name + ".npz")).write_bytes(r["npz"])
        log.append({"song": name, "gpu_secs": r["gpu_secs"], "audio_secs": r["audio_secs"]})
        print(f"{name[:50]:50} {r['gpu_secs']:6.1f} s GPU for {r['audio_secs']:5.0f} s of audio")
    prev = json.loads((here / "log.json").read_text()) if (here / "log.json").exists() else []
    (here / "log.json").write_text(json.dumps(prev + log, indent=1))
    print(f"done {len(log)} in {time.time() - t0:.0f} s wall, {sum(x['gpu_secs'] for x in log):.0f} s GPU inference")
