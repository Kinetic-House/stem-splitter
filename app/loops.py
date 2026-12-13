"""loop1 / loop2 finder that learns from Andy's loop regions (Andy 2026-12-13 08:57-08:59).

The old finder (sections.find) stays the default. This one scores every N-bar window from the Drop on clues read
from the saved listening of each stem (hear.py), and the weight of each clue is learned from the loop regions Andy
keeps or moves, every 5 like fills. Clues per window:
  energy   how loud the drums and tonal stem are (loop1 wants low, loop2 high)
  bright   the stems' high bands against their low bands (hats, top of the keys/guitars)
  change   any stem stepping up or down in level, or in sound (its band balance), where the window starts
  pattern  the drum pattern or the tonal stem's rhythm changing where the window starts
  chords   a new chord loop where the window starts (Essentia, when it's installed)
  vocal    how much lead vocal sings over the window (learned: he may want loops with or without it)
  repeat   the window's bars come back somewhere else in the song (not a one-off moment)
  phrase   the window starts on a 4-bar phrase from the Drop
"""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

import numpy as np

import engine as E

CLUES = ("energy", "bright", "change", "pattern", "chords", "vocal", "repeat", "phrase")
# learned weights, one set for loop1 (calm part) and one for loop2 (busy part); "on" 0 = the old finder
DEFAULT = {"on": 0, "a": {"energy": -1.0, "bright": -0.5, "change": 1.0, "pattern": 0.5, "chords": 0.5, "vocal": 0.0, "repeat": 1.0, "phrase": 0.5},
           "b": {"energy": 1.0, "bright": 0.5, "change": 1.0, "pattern": 0.5, "chords": 0.5, "vocal": 0.0, "repeat": 0.5, "phrase": 0.5}}
GRID = {  # the values tried when learning (signs fixed where the clue only makes sense one way)
    "a": {"energy": [-2.0, -1.0, -0.5, 0.0], "bright": [-1.0, -0.5, 0.0], "change": [0.0, 0.5, 1.0, 2.0], "pattern": [0.0, 0.5, 1.0],
          "chords": [0.0, 0.5, 1.0], "vocal": [-1.0, 0.0, 1.0], "repeat": [0.0, 1.0, 2.0], "phrase": [0.0, 0.5, 1.0]},
    "b": {"energy": [0.0, 0.5, 1.0, 2.0], "bright": [0.0, 0.5, 1.0], "change": [0.0, 0.5, 1.0, 2.0], "pattern": [0.0, 0.5, 1.0],
          "chords": [0.0, 0.5, 1.0], "vocal": [-1.0, 0.0, 1.0], "repeat": [0.0, 0.5, 1.0], "phrase": [0.0, 0.5, 1.0]},
}
FEAT_DIR = E.STATE / "loop-features"


def _db(x):
    return 20 * np.log10(np.clip(np.asarray(x, float), 1e-3, None))


def _z(x):
    x = np.asarray(x, float)
    s = float(np.nanstd(x))
    return (x - float(np.nanmean(x))) / (s if s > 1e-9 else 1.0)


def _time_at(markers):
    mb = np.array([m[0] for m in markers], float)
    ms = np.array([m[1] for m in markers], float)
    s0 = (ms[1] - ms[0]) / (mb[1] - mb[0])
    s1 = (ms[-1] - ms[-2]) / (mb[-1] - mb[-2])

    def f(b):
        b = np.asarray(b, float)
        return np.where(b < mb[0], ms[0] + (b - mb[0]) * s0, np.where(b > mb[-1], ms[-1] + (b - mb[-1]) * s1, np.interp(b, mb, ms)))
    return f, mb, ms


def _key(song: Path, markers, bars: int) -> str:
    parts = [str(song), json.dumps(markers), str(bars)]
    for t in ("drm", "ton", "vox"):
        f = E.stem_path(song, t)
        if f:
            st = f.stat()
            parts.append(f"{f}:{st.st_size}:{int(st.st_mtime)}")
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def features(song: Path, markers=None, bars: int = 8) -> dict | None:
    """Per-window clue values for a song (window k = bars k..k+N from the Drop). Cached on disk by stems + warp."""
    song = Path(song)
    if markers is None:
        g = E.read_asd(song) or {}
        markers = g.get("markers")
    if not markers or len(markers) < 2:
        return None
    fk = FEAT_DIR / (_key(song, markers, bars) + ".json")
    try:
        return json.loads(fk.read_text())
    except (OSError, ValueError):
        pass
    H = E._hear()
    stems = {t: f for t in ("drm", "ton", "vox") if (f := E.stem_path(song, t)) and "Silent stems" not in str(f.parent)}
    if "drm" not in stems and "ton" not in stems:
        return None
    time_at, mb, ms = _time_at(markers)
    import soundfile as sf
    dur = sf.info(str(song)).duration
    last_beat = mb[-1] + (dur - ms[-1]) * (mb[-1] - mb[-2]) / max(ms[-1] - ms[-2], 1e-6)
    nb = int(np.floor(last_beat / 4))
    if nb < 2 * bars:
        return None
    bar_t = time_at(np.arange(nb + 1) * 4.0)
    six_t = time_at(np.arange(nb * 16 + 1) / 4.0)  # 16ths, for the patterns
    lv, bands, pat = {}, [], []
    for t, f in stems.items():
        lv[t] = _db(H.levels(f, bar_t))
        if t in ("drm", "ton"):
            lo, hi = ((20, 150), (1500, 6000)) if t == "drm" else ((20, 150), (150, 8000))
            l_lo, l_hi = _db(H.levels(f, bar_t, lo)), _db(H.levels(f, bar_t, hi))
            bands.append(l_hi - l_lo)  # the stem's sound: brighter or darker
            e16 = H.levels(f, six_t)
            v = np.asarray(e16[:nb * 16], float).reshape(nb, 16)
            pat.append(v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9))
    energy = np.mean([lv[t] for t in ("drm", "ton") if t in lv], axis=0)
    bright = np.mean(bands, axis=0) if bands else np.zeros(nb)
    vocal = (lv["vox"] > -12).astype(float) if "vox" in lv else np.zeros(nb)
    P = np.concatenate(pat, axis=1) if pat else np.zeros((nb, 1))
    P = P / (np.linalg.norm(P, axis=1, keepdims=True) + 1e-9)
    C = None
    try:
        cf = E._chords_fn(song)
        if cf is not None:
            C = np.asarray(cf(bar_t), float)[:nb]
    except Exception:  # noqa: BLE001
        C = None
    # the outro and fades are left out, as in the old finder: the last 16 bars and a quiet tail
    n = nb - 16 if nb - 16 >= 2 * bars else nb
    quiet = energy < np.nanmedian(energy) - 6
    while n > 2 * bars and quiet[n - 1]:
        n -= 1
    W = n - bars + 1
    w = 4
    out = {k: [] for k in CLUES}
    for k in range(W):
        sl = slice(k, k + bars)
        out["energy"].append(float(np.mean(energy[sl])))
        out["bright"].append(float(np.mean(bright[sl])))
        out["vocal"].append(float(np.mean(vocal[sl])))
        a0, a1 = max(0, k - w), k
        if a1 - a0 >= 2:  # how much changes where the window starts: the 4 bars before against the 4 from here
            ch = max([abs(float(np.mean(x[a0:a1]) - np.mean(x[k:k + w]))) / 6 for x in lv.values()] +
                     [abs(float(np.mean(x[a0:a1]) - np.mean(x[k:k + w]))) / 6 for x in bands])
            pa, pb = P[a0:a1].mean(axis=0), P[k:k + w].mean(axis=0)
            pt = (1 - float(pa @ pb / (np.linalg.norm(pa) * np.linalg.norm(pb) + 1e-9))) / 0.15
            if C is not None:
                ca, cb = C[a0:a1].sum(axis=0), C[k:k + w].sum(axis=0)
                cd = (1 - float(np.minimum(ca, cb).sum()) / max(1.0, min(ca.sum(), cb.sum()))) / 0.5 if ca.sum() and cb.sum() else 0.0
            else:
                cd = 0.0
        else:  # the Drop itself: everything starts there
            ch, pt, cd = 1.0, 1.0, 1.0 if C is not None else 0.0
        out["change"].append(min(2.0, ch))
        out["pattern"].append(min(2.0, pt))
        out["chords"].append(min(2.0, cd))
        rep = 0.0  # do this window's bars come back anywhere else (at least a window away)?
        blk = P[sl].reshape(-1)
        for j in range(0, nb - bars + 1):
            if abs(j - k) >= bars:
                o = P[j:j + bars].reshape(-1)
                rep = max(rep, float(blk @ o / (np.linalg.norm(blk) * np.linalg.norm(o) + 1e-9)))
        out["repeat"].append(rep)
        out["phrase"].append(1.0 if k % 4 == 0 else 0.0)
    out["n"], out["bars"] = W, bars
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    fk.write_text(json.dumps(out))
    return out


def pick(F: dict, wt: dict):
    """(loop1 start bar, loop2 start bar or None) from the clues and the weights."""
    if not F or F["n"] < 1:
        return None, None
    Z = {k: (_z(F[k]) if k in ("energy", "bright") else np.asarray(F[k], float)) for k in CLUES}
    sa = sum(wt["a"].get(k, 0.0) * Z[k] for k in CLUES)
    ka = int(np.argmax(sa))
    sb = sum(wt["b"].get(k, 0.0) * Z[k] for k in CLUES)
    far = np.abs(np.arange(F["n"]) - ka) >= F["bars"]
    if not far.any():
        return ka, None
    sb = np.where(far, sb, -np.inf)
    return ka, int(np.argmax(sb))


def find(song: Path, markers, bars: int, wt: dict) -> dict:
    F = features(song, markers, bars)
    ka, kb = pick(F, wt)
    if ka is None:
        return {"sure": False, "why": "not enough to go on for the learned loop finder"}
    return {"sure": True, "gap": 0.0, "a": (ka * 4.0, (ka + bars) * 4.0), "b": (kb * 4.0, (kb + bars) * 4.0) if kb is not None else None,
            "how": "learned", "why": "learned from your loop regions"}


def current(song: Path) -> dict:
    import tuning
    w = json.loads(json.dumps(DEFAULT))
    got = tuning.current(song).get("loop") or {}
    w["on"] = int(got.get("on", 0))
    for s in ("a", "b"):
        w[s].update(got.get(s) or {})
    return w


def _hits(ka, kb, good: set) -> tuple:
    """Andy 11:02: his loop1/loop2 are just loops he likes, in no order. A pick counts when it starts on the same
    bar as either of his (each of his counted once)."""
    ha = int(ka is not None and ka in good)
    hb = int(kb is not None and kb in good and not (ha and kb == ka))
    return ha, hb


def score(items: list, wt: dict) -> int:
    """How many of Andy's loop starts the weights get exactly (same bar), in any order."""
    hit = 0
    for F, good in items:
        ha, hb = _hits(*pick(F, wt), good)
        hit += ha + hb
    return hit


def fit(items: list, start: dict) -> tuple:
    """Best weights for Andy's loops: loop1 and loop2 are fitted one after the other (each over its own grid)."""
    best = json.loads(json.dumps(start))
    for side in ("a", "b"):
        keys = list(GRID[side])
        best_s, best_w = -1, best[side]
        for vals in itertools.product(*(GRID[side][k] for k in keys)):
            cand = {**best, side: dict(zip(keys, vals))}
            s = sum(_hits(*pick(F, cand), good)[0 if side == "a" else 1] for F, good in items)
            if s > best_s or (s == best_s and sum(abs(v - best[side].get(k, 0)) for k, v in zip(keys, vals)) <
                              sum(abs(best_w.get(k, 0) - best[side].get(k, 0)) for k in keys)):
                best_s, best_w = s, dict(zip(keys, vals))
        best[side] = best_w
    best["on"] = 1
    return best, score(items, best)
