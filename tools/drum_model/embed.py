"""The drum listening model's ears (build order step 6; Andy's grill Q10, 23:37 UTC Dec 23: a model trained on drum
audio with groove and fill labels, tuned on his names in Check, scored at ~50 named songs).

MERT-v1-95M (m-a-p, a music model trained on 160k hours) hears each 2-bar window of a Drums stem; its hidden layers,
averaged over time, are the window's embedding (768 x 2 numbers: a middle layer, rhythm, and the last). A small head
(head.py) learns grooves and fills from those embeddings, so retraining on his names takes seconds.

    python embed.py gmd GROOVE_DIR OUT.npz        Google's Groove MIDI Dataset audio (Gillick et al. 2019, CC BY 4.0)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import numpy as np

SR = 24000
MODEL = "m-a-p/MERT-v1-95M"
MID_LAYER = 6


class Ears:
    def __init__(self, device: str = "cpu"):
        import torch
        from transformers import AutoModel, Wav2Vec2FeatureExtractor

        self.torch, self.device = torch, device
        self.m = AutoModel.from_pretrained(MODEL, trust_remote_code=True).eval().to(device)
        self.m.config.output_hidden_states = True
        self.fe = Wav2Vec2FeatureExtractor.from_pretrained(MODEL, trust_remote_code=True)

    def window(self, y: np.ndarray) -> np.ndarray:
        with self.torch.no_grad():
            x = self.fe(y, sampling_rate=SR, return_tensors="pt")
            o = self.m(**{k: v.to(self.device) for k, v in x.items()}, output_hidden_states=True, return_dict=True)
        hs = getattr(o, "hidden_states", None)
        last = o.last_hidden_state[0].mean(0)
        mid = hs[MID_LAYER][0].mean(0) if hs else last
        return self.torch.cat([mid, last]).cpu().numpy().astype(np.float32)

    def song(self, y: np.ndarray, starts_s, bar_s: float) -> np.ndarray:
        """One embedding per 2-bar window starting at each of starts_s."""
        out = []
        n = int(round(2 * bar_s * SR))
        for t in starts_s:
            a = int(round(t * SR))
            w = y[a:a + n]
            if len(w) < n // 2:
                break
            out.append(self.window(np.pad(w, (0, n - len(w)))))
        return np.asarray(out)


def gmd(root: str, out: str):
    import librosa
    ears = Ears()
    rows = [r for r in csv.DictReader(open(Path(root) / "info.csv")) if r["audio_filename"] and r["time_signature"] == "4-4"]
    X, meta = [], []
    for i, r in enumerate(rows):
        y, _ = librosa.load(str(Path(root) / r["audio_filename"]), sr=SR, mono=True)
        bar = 4 * 60 / float(r["bpm"])
        starts = np.arange(0, max(len(y) / SR - bar, 0.01), 2 * bar)[:24]  # a long take: its first 48 bars are plenty
        E = ears.song(y, starts, bar)
        for e in E:
            X.append(e)
            meta.append((r["style"], r["beat_type"], r["split"], r["drummer"], r["id"]))
        if i % 25 == 0:
            print(f"{i}/{len(rows)} {r['id']} {len(X)} windows", flush=True)
            np.savez(out, X=np.asarray(X), meta=np.asarray(meta))
    np.savez(out, X=np.asarray(X), meta=np.asarray(meta))
    print(f"done: {len(X)} windows")


if __name__ == "__main__":
    if sys.argv[1] == "gmd":
        gmd(sys.argv[2], sys.argv[3])
