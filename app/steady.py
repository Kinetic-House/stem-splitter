"""Does one steady tempo fit the whole song? (Andy Dec 28, Flawed Mangoes - Obsession: a guitar played to a click at 125.99,
where following single hits put the warp half a beat off twice.) Such a song needs no warp markers, only its exact tempo.
Works on note times alone. scanwarp.markers uses it for a song with hardly any drums (tools/nodrum_grid.py scores it)."""
from __future__ import annotations

import numpy as np

NEAR = 0.025  # a note this close to a line of the 8th grid is on it
OVER, DRIFT = 0.35, 0.02  # sure(): Andy's no-drum round (Dec 28) has 2 such songs at 0.47 and 0.66 over chance, the next is at 0.13


def fit(notes, bar1: float, bpm: float, around: float = 0.012, slide: float = 0.04) -> dict | None:
    """The straight 8th grid the notes sit on best: tempo within `around` of bpm, start within `slide` s of bar1.
    {"bpm", "start", "near": share of notes on the grid, "chance": the share random notes would have, "drift": the
    furthest (s) the notes' middle sits off the grid in any 32 beats}. None with too few notes to tell."""
    h = np.asarray(notes, float) - bar1
    h = h[h >= -0.05]
    if len(h) < 40 or not bpm > 0:
        return None

    def off(b, o):
        s = 30 / b
        e = (h - o) / s
        return (e - np.round(e)) * s

    def best(tempos, starts):
        return max(((float(np.mean(np.exp(-(off(b, o) / 0.02) ** 2))), float(b), float(o)) for b in tempos for o in starts))
    step = 0.005 / max(h[-1], 30) * bpm  # a tempo step that moves the song's end by 5 ms
    _, b, o = best(np.arange(bpm * (1 - around), bpm * (1 + around), step * 4), np.arange(-slide, slide + 1e-9, 0.01))
    _, b, o = best(b + np.arange(-6, 7) * step, o + np.arange(-0.008, 0.0081, 0.004))
    e, part = off(b, o), (h * b / 60 // 32).astype(int)
    meds = [abs(float(np.median(e[part == k]))) for k in np.unique(part) if (part == k).sum() >= 8]
    return {"bpm": round(b, 3), "start": round(bar1 + o, 4), "near": float(np.mean(np.abs(e) <= NEAR)),
            "chance": min(1.0, 2 * NEAR * b / 30), "drift": max(meds) if meds else 1.0}


def sure(f: dict | None) -> bool:
    """The song was played to one tempo: far more notes sit on the straight grid than chance puts there, all song long."""
    return bool(f) and f["near"] - f["chance"] >= OVER and f["drift"] <= DRIFT
