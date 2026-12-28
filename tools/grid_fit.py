"""Candidate ways to pick the 1 from the listener's beats, for the timing scoreboard (thread "Improve tempo, Bar 1
and grid accuracy", Dec 28). Audio-free: reads tools/scan_score.py's rows and writes one candidate file per way,
{rel: {"beats", "downs", "bar1"}}, for `timing_board.py --cand name=file`.

Andy's rule since 23:32 UTC Dec 27: Bar 1 = the first real 1 where music plays (no intro or groove judgement).

  first      the listener's first 1 at or after the first Drums/Tonal sound (the new rule, on its own 1s as heard)
  majority   the beat of the bar the listener calls "1" most often through the WHOLE song, counted in 4s from one
             beat; Bar 1 = the first such beat where music plays. An intro counted on another beat, or a slip
             midway, no longer decides where every bar line goes.

  python tools/grid_fit.py SCORE.json --out DIR      -> DIR/cand-first.json, DIR/cand-majority.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

EARLY = 0.12  # a 1 this far before the first sound still counts (the hit lands just after the line; engine.scan_bar1)


def music_start(row: dict) -> float | None:
    f = row.get("firsts") or {}
    ts = [f[k] for k in ("drm", "ton") if f.get(k) is not None]
    if not ts and f.get("vox") is not None:  # the band split into the vocal stem (It Won't Be Very Long)
        ts = [f["vox"]]
    return float(min(ts)) if ts else None


def beat_index(beats) -> np.ndarray:
    """Each beat's count from the first one, a gap about twice (or three times) the beats around it counting as two
    (three): where the listener dropped a beat, the count carries on as the music does."""
    b = np.asarray(beats, float)
    if len(b) < 2:
        return np.arange(len(b))
    g = np.diff(b)
    idx = [0]
    for i, x in enumerate(g):
        near = g[max(0, i - 8):i + 9]
        med = float(np.median(near)) if len(near) else float(x)
        idx.append(idx[-1] + max(1, int(round(x / med))) if med > 0 else idx[-1] + 1)
    return np.asarray(idx)


def first_one(row: dict) -> dict | None:
    b, d = np.asarray(row.get("beats") or [], float), np.asarray(row.get("downs") or [], float)
    t0 = music_start(row)
    if len(b) < 5 or t0 is None:
        return None
    if len(d) == 0:
        d = b[::4]
    bar = float(np.median(np.diff(d))) if len(d) >= 2 else 4 * float(np.median(np.diff(b)))
    while d[0] - bar >= t0 - EARLY and d[0] - bar > -0.05:  # 1s carried back to the music's start
        d = np.r_[d[0] - bar, d]
    later = d[d >= t0 - EARLY]
    return {"beats": b.tolist(), "downs": d.tolist(), "bar1": float(later[0]) if len(later) else float(t0)}


def majority(row: dict, bar: int = 4) -> dict | None:
    b, d = np.asarray(row.get("beats") or [], float), np.asarray(row.get("downs") or [], float)
    t0 = music_start(row)
    if len(b) < 9 or t0 is None:
        return None
    idx = beat_index(b)
    if len(d):
        at = np.clip(np.searchsorted(b, d - 0.03), 0, len(b) - 1)
        ph = np.bincount(idx[at] % bar, minlength=bar)
        p = int(ph.argmax())
    else:
        p = 0
    ones = b[idx % bar == p]
    if not len(ones):
        return None
    step = bar * float(np.median(np.diff(b)))
    while ones[0] - step >= t0 - EARLY and ones[0] - step > -0.05:
        ones = np.r_[ones[0] - step, ones]
    later = ones[ones >= t0 - EARLY]
    return {"beats": b.tolist(), "downs": ones.tolist(), "bar1": float(later[0]) if len(later) else float(ones[0])}


def steady_run(beats, downs, bar: int = 4):
    """The longest stretch where the listener's 1s come every `bar` beats without a slip: (index of its first 1 in
    beats, number of bars). An odd bar in an intro, a dropped beat or a recount ends a stretch."""
    b, d = np.asarray(beats, float), np.asarray(downs, float)
    if len(b) < 9 or len(d) < 2:
        return None
    at = np.clip(np.searchsorted(b, d - 0.03), 0, len(b) - 1)
    best, start, n = (at[0], 1), at[0], 1
    for i in range(1, len(at)):
        if at[i] - at[i - 1] == bar:
            n += 1
        else:
            start, n = at[i], 1
        if n > best[1]:
            best = (start, n)
    return int(best[0]), int(best[1])


def anchor(row: dict, bar: int = 4) -> dict | None:
    """The count comes from the steady body of the song, not from its first bars: take the longest stretch of evenly
    counted bars, and count BACK from its first 1 in whole bars to the first 1 where music plays. An intro with an odd
    bar or a loose count then loses its odd beats at the very start instead of shifting every bar after it."""
    b, d = np.asarray(row.get("beats") or [], float), np.asarray(row.get("downs") or [], float)
    t0 = music_start(row)
    run = steady_run(b, d, bar)
    if run is None or t0 is None:
        return majority(row, bar)
    i = run[0]
    while i - bar >= 0 and b[i - bar] >= t0 - EARLY:
        i -= bar
    ones = b[i % bar::bar]
    return {"beats": b.tolist(), "downs": ones.tolist(), "bar1": float(b[i]), "run_bars": run[1]}


WAYS = {"first": first_one, "majority": majority, "anchor": anchor}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    rows = json.loads(Path(a.score).read_text())["rows"]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in WAYS.items():
        got = {}
        for r in rows:
            try:
                c = fn(r)
            except Exception as e:  # noqa: BLE001
                print("error", name, r["rel"], e)
                c = None
            if c:
                got[r["rel"]] = c
        (out / f"cand-{name}.json").write_text(json.dumps(got))
        print(f"{name}: {len(got)} of {len(rows)} songs -> {out / f'cand-{name}.json'}")


if __name__ == "__main__":
    main()
