"""What the parts AI (SongFormer) hears in a song, kept small, so it can be taught Andy's sections (Andy 05:29 UTC Dec 30 2026:
"ok teach the ai the 69 songs"). It only reads the songs and writes one .npz a song.

    listen.py --model DIR --songs songs.json --out DIR [--device mps|cpu|cuda]

DIR holds SongFormer's files (huggingface.co/ASLP-lab/SongFormer: model.safetensors, muq_config2.json, msd_stats.json,
musicfm/). songs.json = [{"key": …, "path": …}]. Each .npz: x = 1024 numbers, 8.333 times a second (what SongFormer's
own first layers make of its two listeners, MuQ and MusicFM), dur = seconds. A song already there is skipped, so a stopped run
goes on. The two listeners run one after the other: only one is in memory at a time, and each does the same sums in small
pieces (`lean`): the plain way needs over 10 GB for a 200 s song, which Andy's 16 GB Mac doesn't have.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

SR, WIN, CHUNK, LAYER = 24000, 420, 30, 10
TOKENS = 25  # both listeners: 25 a second


def audio(path: str) -> np.ndarray:
    import soundfile as sf
    import soxr
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    return soxr.resample(x, sr, SR, quality="HQ").astype("float32") if sr != SR else x


def windows(n: int) -> list:
    """The 420 s windows SongFormer cuts a long song in; most songs are one."""
    return [(a, min(a + WIN * SR, n)) for a in range(0, n, WIN * SR) if min(a + WIN * SR, n) - a > 1024]


def lean(net, steps: int = 256):
    """The listener with the same answer in far less memory: its first (picture) layers a few seconds at a time, its attention
    `steps` rows at a time, and no layers after the one that is read."""
    import math
    import torch
    from transformers.models.wav2vec2_conformer.modeling_wav2vec2_conformer import Wav2Vec2ConformerSelfAttention as Att

    def attend(self, hidden_states, attention_mask=None, relative_position_embeddings=None, output_attentions=False):
        if attention_mask is not None or self.position_embeddings_type == "relative" or self.training:
            raise ValueError("only for listening, with turning positions and no mask")
        b, n, _ = hidden_states.shape
        h = hidden_states
        if self.position_embeddings_type == "rotary":
            h = self._apply_rotary_embedding(h, relative_position_embeddings)
        q, k, v = (f(z).view(b, n, self.num_heads, self.head_size).transpose(1, 2)
                   for f, z in ((self.linear_q, h), (self.linear_k, h), (self.linear_v, hidden_states)))
        k = k.transpose(-2, -1)
        o = torch.cat([torch.softmax(torch.matmul(q[:, :, i:i + steps], k) / math.sqrt(self.head_size), dim=-1) @ v
                       for i in range(0, n, steps)], dim=2)
        return self.linear_out(o.transpose(1, 2).reshape(b, n, -1)), None

    def picture(front, x, piece: int = 1024, edge: int = 32):  # both a multiple of 4: it makes 1 step of every 4 frames
        n, out = x.shape[-1], []
        for i in range(0, n, piece):
            a = max(0, i - edge)
            y = front(x[..., a:min(n, i + piece + edge)])
            out.append(y[:, (i - a) // 4:(i - a) // 4 + piece // 4])
        return torch.cat(out, dim=1)

    m = getattr(net, "model", net)
    m.conformer.layers = m.conformer.layers[:LAYER + 1]
    for z in m.conformer.modules():
        if isinstance(z, Att):
            z.forward = attend.__get__(z)
    front = m.conv.forward
    m.conv.forward = lambda x: picture(front, x)
    return net


def hear(net, x, a: int, b: int):
    """Layer 10 over the whole window, and over the same window heard 30 s at a time."""
    import torch
    whole = net(x[a:b])
    parts = [net(x[c:min(c + CHUNK * SR, b)]) for c in range(a, b, CHUNK * SR) if min(c + CHUNK * SR, b) - c > 1024]
    return whole.float().cpu(), torch.cat([p.float().cpu() for p in parts], dim=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", required=True)
    ap.add_argument("--songs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="")
    ap.add_argument("--plain", action="store_true", help="the listeners' own way, which needs far more memory (to compare)")
    a = ap.parse_args()
    os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
    root, out = Path(a.model).resolve(), Path(a.out)
    sys.path.insert(0, str(root))
    out.mkdir(parents=True, exist_ok=True)
    import torch
    from safetensors import safe_open
    dev = a.device or ("mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu")
    songs = [s for s in json.loads(Path(a.songs).read_text()) if not (out / (s["key"] + ".npz")).exists()]
    print(len(songs), "songs to hear on", dev, flush=True)

    def weights(prefix):
        with safe_open(str(root / "model.safetensors"), "pt") as f:
            return {k[len(prefix):]: f.get_tensor(k) for k in f.keys() if k.startswith(prefix)}

    def fit(net, sd):  # weight_norm is stored under its new or its old name, by torch version
        have = set(net.state_dict())
        ren = {}
        for k, v in sd.items():
            for x, y in (("parametrizations.weight.original0", "weight_g"), ("parametrizations.weight.original1", "weight_v")):
                k = k if k in have else k.replace(x, y) if k.replace(x, y) in have else k.replace(y, x) if k.replace(y, x) in have else k
            ren[k] = v
        net.load_state_dict(ren)
        return (net if a.plain else lean(net)).eval().to(dev)

    def muq():
        from muq import MuQ
        from omegaconf import OmegaConf
        net = fit(MuQ(OmegaConf.load(root / "muq_config2.json")), weights("muq."))
        return lambda x: net(x[None], output_hidden_states=True)["hidden_states"][LAYER]

    def musicfm():
        from musicfm.model.musicfm_25hz import MusicFM25Hz
        from transformers.models.wav2vec2_conformer import modeling_wav2vec2_conformer as W
        # its settings would be fetched from huggingface.co; they are the same as the ones in muq_config2.json
        cfg = W.Wav2Vec2ConformerConfig(**json.loads((root / "muq_config2.json").read_text())["w2v2_config"])
        W.Wav2Vec2ConformerConfig.from_pretrained = classmethod(lambda cls, *_a, **_k: cfg)
        net = fit(MusicFM25Hz(is_flash=False, stat_path=str(root / "msd_stats.json")), weights("musicfm."))
        return lambda x: net.get_predictions(x[None])[1][LAYER]

    tmp = out / "tmp"
    tmp.mkdir(exist_ok=True)
    with torch.no_grad():
        for name, make in (("muq", muq), ("musicfm", musicfm)):
            net = None
            for i, s in enumerate(songs):
                f = tmp / f"{s['key']}.{name}.npz"
                if f.exists():
                    continue
                net = net or make()
                t = time.time()
                try:
                    x = audio(s["path"])
                    x = torch.from_numpy(x).to(dev)
                    got = {}
                    for j, (p, q) in enumerate(windows(len(x))):
                        w, c = hear(net, x, p, q)
                        got[f"w{j}"], got[f"c{j}"] = w[0].numpy().astype("float16"), c[0].numpy().astype("float16")
                    np.savez(str(f)[:-4], dur=len(x) / SR, **got)
                    print(f"{name} {i + 1}/{len(songs)} {s['key']} {time.time() - t:.0f} s", flush=True)
                except Exception as e:  # noqa: BLE001 (one song that fails is said, the rest go on)
                    print(f"FAILED {name} {s['key']}: {type(e).__name__}: {e}", flush=True)
                if dev == "mps":
                    torch.mps.empty_cache()
            del net
        # SongFormer's own first layers: 4 x 1024 numbers 25 times a second -> 1024, 8.333 times a second
        from torch import nn
        import torch.nn.functional as F
        w = weights("songformer.")
        for s in songs:
            fa, fb = (tmp / f"{s['key']}.{n}.npz" for n in ("muq", "musicfm"))
            if not (fa.exists() and fb.exists()):
                continue
            A, B, xs = np.load(fa), np.load(fb), []
            for j in range(sum(k.startswith("w") for k in A.files)):
                e = [B[f"c{j}"], A[f"c{j}"], B[f"w{j}"], A[f"w{j}"]]
                n = min(len(v) for v in e)
                e = torch.from_numpy(np.concatenate([v[:n] for v in e], axis=1).astype("float32"))[None]
                xs.append(first(e, w, F)[0].numpy().astype("float16"))
            np.savez_compressed(str(out / s["key"]), x=np.concatenate(xs), dur=float(A["dur"]))
            fa.unlink()
            fb.unlink()
    print("done:", len(list(out.glob("*.npz"))), "songs heard", flush=True)


def first(e, w, F):
    """SongFormer's model.py up to its transformer, without dropout. e: [1, T, 4096]."""
    x = F.linear(e, w["mixed_win_downsample.weight"], w["mixed_win_downsample.bias"])
    x = F.layer_norm(x, x.shape[-1:], w["input_norm.weight"], w["input_norm.bias"])
    c = x.transpose(1, 2)
    d = F.conv1d(c, w["down_sample_conv.depthwise_conv.weight"], stride=3, groups=c.shape[1])
    d = F.conv1d(d, w["down_sample_conv.pointwise_conv.weight"])
    r = F.avg_pool1d(c, 3, 3)
    if "down_sample_conv.residual_conv.weight" in w:
        r = F.conv1d(r, w["down_sample_conv.residual_conv.weight"])
    y = (d + r).transpose(1, 2)
    return F.gelu(F.layer_norm(y, y.shape[-1:], w["down_sample_conv.norm1.weight"], w["down_sample_conv.norm1.bias"]))


if __name__ == "__main__":
    main()
