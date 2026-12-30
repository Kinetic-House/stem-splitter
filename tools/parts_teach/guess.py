"""What the parts AI taught Andy's sections says about songs listen.py heard: the last step, a second or two a song. Runs in the
cloud right after listen.py (modal_app.parts).

    guess.py --taught taught.safetensors --heard DIR --out answers.json

answers.json = {key: {"v", "fps", "names", "starts"}}, as app/partsai.py keeps them.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent))
FPS = 8.333
ORDER = [0, 1, 2, 3, 4, 5, 26, 40, 6]  # SongFormer's numbers for partsai.NAMES, then silence


def main(argv=None):
    from net import Net, hear
    from safetensors.torch import load_file
    ap = argparse.ArgumentParser()
    ap.add_argument("--taught", required=True)
    ap.add_argument("--heard", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    a = ap.parse_args(argv)
    v = hashlib.sha256(Path(a.taught).read_bytes()).hexdigest()[:8]
    net = Net().to(a.device)
    net.load_state_dict({k: t.float() for k, t in load_file(a.taught).items()})
    out, pack = {}, lambda x: base64.b64encode(np.asarray(x, "<f2").tobytes()).decode()
    for f in sorted(Path(a.heard).glob("*.npz")):
        nl, el = hear(net, torch.from_numpy(np.load(f)["x"].astype("float32")))
        out[f.stem] = {"v": v, "fps": FPS, "names": pack(torch.log_softmax(nl[:, ORDER], 1).numpy()), "starts": pack(el.numpy())}
    Path(a.out).write_text(json.dumps(out))
    print("guessed", len(out), "songs with", v)


if __name__ == "__main__":
    main()
