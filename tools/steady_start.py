#!/usr/bin/env python3
"""No-drum songs with a loose opening: can the Tonal stem's own hits say where a beat you can count starts?

Andy's card Dec 28 ("Where I can start counting"): on a no-drum song that opens loosely, Bar 1 is the first 1 where a
steady beat can be counted (Memo Blue at 1:08). The listener's beats can't tell (they wander all song: 18 of 31 exact
fell to 12 at best), so this tries the hits themselves: from a candidate 1, lay a straight grid at the song's beat
length over the next N beats and count how many of those beats have a Tonal hit. Bar 1 = the first of the listener's
1s, at or after today's guess, where at least `share` of them do; none found in the first `reach` seconds = today's
guess stays. Reads a full scan-score.json (tools/scan_score.py, rows with hits.ton); writes nothing.

    python tools/steady_start.py SCORE.json
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timing_board as T  # noqa: E402

NEAR = 0.07  # a hit this close to a grid beat counts as on it


def on_grid(hits: np.ndarray, t0: float, period: float, n: int) -> float:
    """The share of n straight beats from t0 that have a hit."""
    if not len(hits):
        return 0.0
    g = t0 + period * np.arange(n)
    j = np.clip(np.searchsorted(hits, g), 1, len(hits) - 1)
    return float(np.mean(np.minimum(np.abs(hits[j] - g), np.abs(hits[j - 1] - g)) <= NEAR))


def start(row: dict, n: int = 8, share: float = 0.6, reach: float = 150.0):
    """Bar 1 by the rule, or today's guess when nothing in reach is countable."""
    t = row.get("scan_bar1_now")
    b, d = np.asarray(row["beats"], float), np.asarray(row["downs"], float)
    h = np.asarray(((row.get("hits") or {}).get("ton")) or [], float)
    if t is None or len(b) < 16 or not len(h):
        return t
    period = float(np.median(np.diff(b)))
    for x in d[(d >= t - 0.12) & (d <= t + reach)]:
        if on_grid(h, float(x), period, n) >= share:
            return float(x)
    return t


def main(path: str):
    rows = [T.fenced(r) for r in json.loads(Path(path).read_text())["rows"]]
    nd = [r for r in rows if T.kind_of(r) == "no drums" and r.get("scan_bar1_now") is not None and r.get("his_drop") is not None]
    have = [r for r in nd if ((r.get("hits") or {}).get("ton"))]
    print(f"{len(nd)} no-drum songs with his Bar 1, {len(have)} with Tonal hits")
    ex0 = sum(abs(r["scan_bar1_now"] - r["his_drop"]) < 0.15 for r in nd)
    l0 = sum(T.why(r, r["beats"], r["downs"], r["scan_bar1_now"]) is None for r in nd)
    print(f"today: his exact Bar 1 {ex0}, bar lines on his 1 {l0}\n")
    best = None
    for n in (8, 16):
        for share in (0.5, 0.6, 0.75, 0.9):
            ex = lines = moved = 0
            for r in nd:
                t2 = start(r, n, share)
                ex += abs(t2 - r["his_drop"]) < 0.15
                lines += T.why(r, r["beats"], r["downs"], t2) is None
                moved += abs(t2 - r["scan_bar1_now"]) > 0.05
            print(f"beats {n:2d} share {share:.2f}: exact {ex:2d}  lines {lines:2d}  moved {moved:2d}")
            if best is None or ex > best[0]:
                best = (ex, n, share)
    _, n, share = best
    print(f"\nbest (beats {n}, share {share}), song by song where it moves Bar 1:")
    for r in nd:
        t, t2 = r["scan_bar1_now"], start(r, n, share)
        if abs(t2 - t) > 0.05:
            a, c = abs(t - r["his_drop"]) < 0.15, abs(t2 - r["his_drop"]) < 0.15
            print(f"  {'+' if c and not a else '-' if a and not c else ' '} {t:7.1f} -> {t2:7.1f}  his {r['his_drop']:7.1f}  {Path(r['rel']).name[:50]}")
    print("\nshare of straight beats with a hit at his Bar 1 vs at today's guess (8 beats):")
    for r in nd:
        b = np.asarray(r["beats"], float)
        h = np.asarray(((r.get("hits") or {}).get("ton")) or [], float)
        if len(b) < 16 or not len(h):
            continue
        p = float(np.median(np.diff(b)))
        print(f"  his {on_grid(h, r['his_drop'], p, 8):.2f}  scan {on_grid(h, r['scan_bar1_now'], p, 8):.2f}  {Path(r['rel']).name[:50]}")


if __name__ == "__main__":
    main(sys.argv[1])
