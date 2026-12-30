"""Put SongFormer's three files, as they lie on Andy's Modal volume, into the one model.safetensors that listen.py and teach.py read.

    gather.py --volume DIR --out MODEL_DIR

DIR (searched whole): SongFormer.safetensors (its own small part), pretrained_msd.pt (MusicFM) and MuQ's model.safetensors
(OpenMuQ/MuQ-large-msd-iter, in the hf cache). Nothing in DIR changes.
"""
from __future__ import annotations

import argparse
from pathlib import Path


def one(root: Path, name: str, big: int) -> Path:
    hits = [p for p in root.rglob(name) if p.is_file() and p.stat().st_size > big]
    if not hits:
        raise SystemExit(f"no {name} over {big // 10**6} MB in {root}")
    return min(hits, key=lambda p: len(p.parts))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--volume", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import torch
    from safetensors.torch import load_file, save_file
    root, out = Path(a.volume), {}
    f = one(root, "SongFormer.safetensors", 50 * 10**6)
    for k, v in load_file(str(f)).items():
        out["songformer." + k.removeprefix("ema_model.")] = v
    g = one(root, "pretrained_msd.pt", 10**9)
    s = torch.load(str(g), map_location="cpu", weights_only=False)
    for k, v in s.get("state_dict", s).items():
        out["musicfm." + k.removeprefix("model.")] = v.contiguous().clone()
    h = one(root, "model.safetensors", 10**9)
    for k, v in load_file(str(h)).items():
        out["muq." + k] = v
    n = {p: sum(k.startswith(p) for k in out) for p in ("songformer.", "musicfm.", "muq.")}
    if n != {"songformer.": 64, "musicfm.": 465, "muq.": 525}:
        raise SystemExit(f"not the files expected: {n}")
    Path(a.out).mkdir(parents=True, exist_ok=True)
    save_file(out, str(Path(a.out) / "model.safetensors"))
    print("made", Path(a.out) / "model.safetensors", "from", f, g, h, sep="\n  ")


if __name__ == "__main__":
    main()
