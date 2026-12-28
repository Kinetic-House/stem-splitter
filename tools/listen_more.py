"""Other listeners for the 1 (thread "Improve tempo, Bar 1 and grid accuracy", Dec 28): the misses that are left are
mostly the listener counting the 1 on another beat, and listening to stems did not help, so this hears the full song
with DIFFERENT listeners and lets the scoreboard say whether any of them, or their vote, counts better.

  md3   md_beat_this with all 3 models of its ensemble (Scan uses 1 for speed; on Dec 21 the 3 scored Bar 1 28 of 51
        against 24, at 31 s a song)
  bt    the older Beat This (final0), which the app still has as its fallback

Read-only: nothing about a song is saved; one JSON is written after every song (run again to carry on). No rules
after the listener; Scan's Bar 1 rule is asked where Bar 1 would go on each one's 1s.

  python tools/listen_more.py SET.json SCORE.json [--out more.json] [--only md3,bt]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def listeners(only):
    import torch
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    out = {}
    if "md3" in only:
        from md_beat_this.inference import File2Beats as MD
        out["md3"] = MD(checkpoint_path="run1", device=dev, steps=8, snippets=True, num_models=3)
    if "bt" in only:
        from beat_this.inference import File2Beats as BT
        out["bt"] = BT(checkpoint_path="final0", device=dev, dbn=False)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set")
    ap.add_argument("score")
    ap.add_argument("--out", default=str(Path.home() / "Documents/Stem Extractor/scan-improve/stem-listen/more.json"))
    ap.add_argument("--only", default="md3,bt")
    a = ap.parse_args()
    import engine as E
    rels = json.loads(Path(a.set).read_text())
    rows = {r["rel"]: r for r in json.loads(Path(a.score).read_text())["rows"]}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(out.read_text()) if out.exists() else {}
    L = listeners([x for x in a.only.split(",") if x])
    t_all = time.time()
    for i, rel in enumerate(rels, 1):
        rec = done.get(rel) or {}
        if all(k in rec or f"{k}_error" in rec for k in L):
            continue
        song = E.rel_to_path(rel)
        row = rows.get(rel) or {}
        for name, fn in L.items():
            if name in rec:
                continue
            t0 = time.time()
            try:
                b, d = fn(str(song))
                b, d = np.asarray(b, float), np.asarray(d, float)
                one = None
                if len(b) > 4:
                    try:
                        one = E.scan_bar1(song, b, d, hits=row.get("band_hits") or None)
                    except Exception as e:  # noqa: BLE001
                        rec[f"{name}_bar1_error"] = str(e)[:200]
                rec[name] = {"beats": [round(float(x), 4) for x in b], "downs": [round(float(x), 4) for x in d],
                             "bar1": None if one is None else round(float(one), 4), "secs": round(time.time() - t0, 1)}
            except Exception as e:  # noqa: BLE001
                rec[f"{name}_error"] = str(e)[:200]
        done[rel] = rec
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(done))
        tmp.replace(out)
        print(f"{i:3d}/{len(rels)} {time.time() - t_all:5.0f}s {Path(rel).name}  "
              + " ".join(f"{k}={v['secs']}s" for k, v in rec.items() if isinstance(v, dict)), flush=True)
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
