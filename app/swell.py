"""A Bar 1 that landed on the end of a noise swell instead of the drum right after it.

Andy Dec 31 2026 on We Dont Care (ESC): "it placed the beat 1 a little too early, notice the beat 1 is not on the first
kick drum". The hit finder takes the biggest sudden change in the Drums stem, and a riser that is cut off just before the
kick is one: Bar 1 sat 18 ms early, on the last of the riser, with 12 ms of silence between them.

    after_swell(x, sr, t) -> the drum's own start (s), or None when there is no swell, gap and drum at t
"""
from __future__ import annotations

import numpy as np

BEFORE, REACH = 40, 40   # ms: a swell plays all of this before t; the gap and the drum come within this after it
GAP, QUIET = 4, 0.15     # ms of near silence between them, under this share of the swell
LOUDER = 1.2             # the drum's peak against the swell
START = 0.25             # the drum starts where it reaches this share of its peak (Good Love: the riser's tail reaches 0.23)
FLOOR = 0.10             # and that peak is a real drum, not the stem's own noise (Just Because: 0.03)


def after_swell(x, sr: int, t: float) -> float | None:
    """x: the Drums stem, mono, at least from 50 ms before t to 100 ms after (t counts from the start of x)."""
    ms, i = sr / 1000, int(round(t * 1000))
    n = int(len(x) / ms)
    if i < BEFORE or i + REACH + 30 > n:
        return None
    a = i - BEFORE
    env = np.array([np.abs(x[int((a + k) * ms):int((a + k + 1) * ms)]).max() for k in range(BEFORE + REACH + 30)])
    pre = env[:BEFORE - 2]
    swell = float(np.percentile(pre, 90))
    if swell <= 1e-4 or np.median(pre) < 0.3 * swell:  # one short sound before t is a drum, not a swell
        return None
    low = env < QUIET * swell
    for k in range(BEFORE - 2, BEFORE + REACH - GAP):
        if low[k:k + GAP].all():
            z = k + GAP
            while z < len(env) and low[z]:
                z += 1
            hit = env[z:z + 20]
            if z > BEFORE + REACH or len(hit) < 5 or hit.max() < max(FLOOR, LOUDER * swell):
                return None
            j = z + int(np.argmax(hit >= START * hit.max()))
            return round((a + j) / 1000, 4)
    return None
