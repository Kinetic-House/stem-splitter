"""His named drum parts as training rows for the drum model's head (Andy's grill Q10: tuned on his names in Check).
Run with the app's python on the Mac:  python tools/drum_model/his.py OUT.npz
Every Drums block he named (his pick in the drum lane) whose Drums stem was heard on Modal (cloud "drum_ears")
gives its 2-bar windows with his name. Fills: his Fill flags (Flag as... > Fill) and the fills he set."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[2] / "app")]
import engine as E  # noqa: E402


def rows():
    import cloud
    import lanes
    X, names, fills, songs = [], [], [], set()
    for x in E.tray():
        rel = x.get("rel")
        try:
            s = E.rel_to_path(rel)
            drm = E.stem_path(s, "drm")
            d = cloud.get(drm, "drum_ears") if drm else None
        except Exception:  # noqa: BLE001
            continue
        if not d or not d.get("emb"):
            continue
        m = E.mark_of(s) or {}
        fix = lanes.fixes(m, "drm", drafts=False)
        flags = [f for f in m.get("andy_flags") or [] if f.get("kind") == "Fill"]
        st = np.asarray(d["starts"], float)
        span = 2 * float(d["bar_s"])
        emb = np.asarray(d["emb"], np.float32)
        is_fill = np.array([any(f.get("t0", -1) - 0.1 <= a + span and a <= f.get("t1", -1) for f in flags) for a in st])
        named = np.full(len(st), "", dtype=object)
        for blk in lanes._cached(rel, "drums", lanes._drums):
            n = fix.get(lanes._k(blk["b0"]))
            if n and "s0" in blk:
                named[(st >= blk["s0"] - 0.1) & (st + span <= blk["s1"] + 0.1 * span)] = n
        keep = (named != "") | is_fill
        if keep.any():
            songs.add(rel)
            X.extend(emb[keep])
            names.extend(named[keep].tolist())
            fills.extend(is_fill[keep].tolist())
    return np.asarray(X), np.asarray(names, dtype=str), np.asarray(fills, bool), len(songs)


if __name__ == "__main__":
    X, n, f, songs = rows()
    np.savez(sys.argv[1], X=X, name=n, fill=f)
    print(f"{songs} songs of his: {int((n != '').sum())} named windows, {int(f.sum())} fill windows -> {sys.argv[1]}")
