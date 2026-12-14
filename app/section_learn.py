"""Section finder that learns from where Andy puts the Section (Andy 2026-12-13 12:07 local: "yes" to making the
Section learn from his fixes like the Drop does).

Today's finder (engine.find_section) picks one of three clues (singer, band, chords) or the earliest. Checked on his
35 answered Sections (12:05) it gets 9 and even the best clue per song would only get 13, because his Section often
sits where none of the three fire. This one scores EVERY bar 1 after the Drop (bars 1-39) on a handful of clues and
picks the highest score; the weight of each clue is fitted on his answers. Clues per candidate bar k:
  chg4     any stem (drums, tonal, vocal) stepping up or down in level or sound, 4 bars before vs 4 after
  chg2     the same over 2 bars (a quick change)
  biggest  how much bigger this change is than any change since the Drop (the first real change)
  up       the drums + tonal stem getting louder (+) or quieter (-) here
  pattern  the drum pattern or the tonal stem's rhythm changing here
  chords   a new chord loop here (Essentia, when it's installed)
  singer   the first sung line after the Drop lands here (engine.vocal_drop)
  vox_in   the vocal coming in here (level step up)
  vox_out  the vocal dropping out here
  p4, p8   the bar is a 4-bar / 8-bar phrase from the Drop
  early    -k/8: earlier bars win ties
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

import engine as E

CLUES = ("chg4", "chg2", "biggest", "up", "pattern", "chords", "singer", "vox_in", "vox_out", "p4", "p8", "early")
MAX_BARS = 39
# Andy's 29 answered Sections (Dec 13 lab, marker-lab/section/section-learn-2026-12-13.json): fitted on all of them;
# left-one-out it got 14 exact / 17 within a bar vs today's finder 7 / 8, so it's on for new scans
DEFAULT = {"on": 1, "w": {"chg4": 0.5, "chg2": 0.5, "biggest": -2.0, "up": 0.0, "pattern": 0.0, "chords": 0.5, "singer": 0.5,
                          "vox_in": 0.5, "vox_out": -2.0, "p4": 1.0, "p8": 1.0, "early": 0.5}}
# the hand-set start the Dec 13 lab fitted from (for honest held-out checks: DEFAULT has already seen his songs)
START = {"on": 1, "w": {"chg4": 1.0, "chg2": 0.0, "biggest": 1.0, "up": 0.0, "pattern": 0.5, "chords": 0.5, "singer": 2.0,
                        "vox_in": 0.5, "vox_out": 0.0, "p4": 0.5, "p8": 0.5, "early": 1.0}}
VALUES = (-2.0, -1.0, -0.5, 0.0, 0.5, 1.0, 2.0, 4.0)
FEAT_DIR = E.STATE / "section-features"
FEAT_VERSION = 1


def _db(x):
    return 20 * np.log10(np.clip(np.asarray(x, float), 1e-3, None))


def _key(song: Path, beats, drop_t: float) -> str:
    parts = [str(FEAT_VERSION), str(song), f"{drop_t:.3f}", hashlib.sha1(np.asarray(beats, float).round(3).tobytes()).hexdigest()]
    for t in ("drm", "ton", "vox"):
        f = E.stem_path(song, t)
        if f:
            try:
                st = f.stat()
                parts.append(f"{f}:{st.st_size}:{int(st.st_mtime)}")
            except FileNotFoundError:  # gone from disk, but heard (scoreboard.ghosts)
                parts.append(f"{f}:gone")
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:16]


def features(song: Path, beats, drop_t: float) -> dict | None:
    """{"t": bar times (index k = k bars after the Drop), clue: [value per k]} for k = 0..n-1 (k=0, the Drop itself,
    is never picked). Cached on disk by stems + grid + Drop."""
    song = Path(song)
    bt = np.asarray(beats, float)
    if len(bt) < 8 or drop_t is None:
        return None
    fk = FEAT_DIR / (_key(song, bt, float(drop_t)) + ".json")
    try:
        return json.loads(fk.read_text())
    except (OSError, ValueError):
        pass
    N = E.bar_len(song)
    i0 = int(np.argmin(abs(bt - drop_t)))
    # bar lines from 4 bars before the Drop (or as many as there are) to 4 bars past the last candidate
    pre = min(4, i0 // N)
    idx = [i0 + N * j for j in range(-pre, MAX_BARS + 6) if 0 <= i0 + N * j < len(bt)]
    bar_t = bt[idx]
    nb = len(bar_t) - 1  # spans
    if nb - pre < 6:
        return None
    H = E._hear()
    stems = {t: f for t in ("drm", "ton", "vox") if (f := E.stem_path(song, t)) and "Silent stems" not in str(f.parent)}
    if "drm" not in stems and "ton" not in stems:
        return None
    lv, bands, pat = {}, [], []
    for t, f in stems.items():
        lv[t] = _db(H.levels(f, bar_t))
        if t in ("drm", "ton"):
            lo, hi = ((20, 150), (1500, 6000)) if t == "drm" else ((20, 150), (150, 8000))
            bands.append(_db(H.levels(f, bar_t, hi)) - _db(H.levels(f, bar_t, lo)))
            # 16ths inside each bar, from the beat grid
            bi = np.arange(idx[0], idx[-1] + 1)
            six = np.interp(np.arange(len(bi) * 4 - 3) / 4.0, np.arange(len(bi)), bt[bi])
            e16 = np.asarray(H.levels(f, six), float)
            per = N * 4
            m = (len(e16) // per) * per
            v = e16[:m].reshape(-1, per)[:nb]
            if len(v) < nb:
                v = np.vstack([v, np.zeros((nb - len(v), per))])
            pat.append(v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-9))
    P = np.concatenate(pat, axis=1) if pat else np.zeros((nb, 1))
    energy = np.mean([lv[t] for t in ("drm", "ton") if t in lv], axis=0)
    C = None
    try:
        cf = E._chords_fn(song)
        if cf is not None:
            C = np.asarray(cf(bar_t), float)[:nb]
    except Exception:  # noqa: BLE001
        C = None
    sing_k = None
    try:
        downs = list(bar_t[pre:])
        vt = E.vocal_drop(song, bt, downs, after=float(bar_t[pre]) + 0.5)
        if vt is not None:
            sing_k = int(np.argmin(abs(np.asarray(downs) - vt)))
    except Exception:  # noqa: BLE001
        pass
    vox = lv.get("vox")
    allx = list(lv.values()) + bands

    def step(x, j, w):
        a0 = max(0, j - w)
        if j - a0 < 1 or j + w > nb:
            return 0.0
        return float(np.mean(x[j:j + w]) - np.mean(x[a0:j]))

    n = nb - pre - 3  # candidates need 4 bars after them... at least 2-3 to judge
    out = {k: [] for k in CLUES}
    out["t"] = [float(x) for x in bar_t[pre:pre + n]]
    big = 0.0
    for k in range(n):
        j = pre + k  # span index of bar k after the Drop
        c4 = min(2.0, max(abs(step(x, j, 4)) for x in allx) / 6)
        c2 = min(2.0, max(abs(step(x, j, 2)) for x in allx) / 6)
        out["chg4"].append(c4)
        out["chg2"].append(c2)
        out["biggest"].append(max(0.0, c4 - big) if k > 0 else 0.0)
        if k > 0:
            big = max(big, c4)
        out["up"].append(max(-2.0, min(2.0, step(energy, j, 4) / 6)))
        a0 = max(0, j - 4)
        if j - a0 >= 1:
            pa, pb = P[a0:j].mean(axis=0), P[j:j + 4].mean(axis=0)
            pt = (1 - float(pa @ pb / (np.linalg.norm(pa) * np.linalg.norm(pb) + 1e-9))) / 0.15
            if C is not None and len(C) >= j + 4:
                ca, cb = C[a0:j].sum(axis=0), C[j:j + 4].sum(axis=0)
                cd = (1 - float(np.minimum(ca, cb).sum()) / max(1.0, min(ca.sum(), cb.sum()))) / 0.5 if ca.sum() and cb.sum() else 0.0
            else:
                cd = 0.0
        else:
            pt, cd = 0.0, 0.0
        out["pattern"].append(min(2.0, pt))
        out["chords"].append(min(2.0, cd))
        out["singer"].append(1.0 if sing_k is not None and k == sing_k and k > 0 else 0.0)
        vs = step(vox, j, 2) / 6 if vox is not None else 0.0
        out["vox_in"].append(min(2.0, max(0.0, vs)))
        out["vox_out"].append(min(2.0, max(0.0, -vs)))
        out["p4"].append(1.0 if k and k % 4 == 0 else 0.0)
        out["p8"].append(1.0 if k and k % 8 == 0 else 0.0)
        out["early"].append(-k / 8)
    out["n"] = n
    FEAT_DIR.mkdir(parents=True, exist_ok=True)
    fk.write_text(json.dumps(out))
    return out


def _mat(F: dict) -> np.ndarray:
    return np.array([F[c] for c in CLUES], float).T  # (n, clues)


def pick(F: dict, w: dict) -> int | None:
    """Bar k after the Drop with the best score (never the Drop itself)."""
    if not F or F["n"] < 2:
        return None
    s = _mat(F) @ np.array([w.get(c, 0.0) for c in CLUES])
    s[0] = -np.inf
    return int(np.argmax(s))


def find(song: Path, beats, drop_t: float, w: dict) -> float | None:
    F = features(song, beats, drop_t)
    k = pick(F, w)
    return None if k is None else float(F["t"][k])


def current(song: Path) -> dict:
    import tuning
    w = json.loads(json.dumps(DEFAULT))
    got = tuning.current(song).get("section_w") or {}
    w["on"] = int(got.get("on", w["on"]))
    w["w"].update(got.get("w") or {})
    return w


def truth_k(F: dict, sec_t: float, tol: float) -> int | None:
    """Which candidate bar his Section is on (None when it isn't on a bar 1 we can pick)."""
    t = np.asarray(F["t"], float)
    k = int(np.argmin(abs(t - sec_t)))
    return k if k > 0 and abs(t[k] - sec_t) <= tol else None


def score(items: list, w: dict) -> int:
    """items = [(F, k_true)]: how many Sections the weights get on the exact bar."""
    return sum(1 for F, k in items if k is not None and pick(F, w) == k)


def fit(items: list, start: dict | None = None, rounds: int = 4, fixed: tuple = ()) -> tuple:
    """Best weights for his Sections: coordinate search over VALUES per clue, from the start weights and from a few
    one-clue starts (the best of all wins; ties keep the weights closest to the start). Clues in fixed keep their
    start weight (e.g. p4/p8 at 0: no preferred bar counts)."""
    start = json.loads(json.dumps(start or DEFAULT))
    W0 = np.array([start["w"].get(c, 0.0) for c in CLUES])
    mats = [(_mat(F), k) for F, k in items if k is not None and F and F["n"] >= 2]
    if not mats:
        return start, 0

    K = max(len(M) for M, _ in mats)
    A = np.zeros((len(mats), K, len(CLUES)))
    pad = np.zeros((len(mats), K))
    pad[:, 0] = -np.inf  # never the Drop itself
    for i, (M, _) in enumerate(mats):
        A[i, :len(M)] = M
        pad[i, len(M):] = -np.inf
    truth = np.array([k for _, k in mats])

    def sc(W):
        return int((np.argmax(A @ W + pad, axis=1) == truth).sum())

    seeds = [W0.copy()]
    for i, c in enumerate(CLUES):
        if c != "early" and c not in fixed:
            s = np.zeros(len(CLUES))
            s[i] = 1.0
            s[CLUES.index("early")] = 0.5
            for f in fixed:
                s[CLUES.index(f)] = W0[CLUES.index(f)]
            seeds.append(s)
    best_W, best_s = W0.copy(), sc(W0)
    for W in seeds:
        W = W.copy()
        cur = sc(W)
        for _ in range(rounds):
            moved = False
            for i in range(len(CLUES)):
                if CLUES[i] in fixed:
                    continue
                for v in VALUES:
                    if v == W[i]:
                        continue
                    T = W.copy()
                    T[i] = v
                    s = sc(T)
                    if s > cur:
                        W, cur, moved = T, s, True
            if not moved:
                break
        if cur > best_s or (cur == best_s and np.abs(W - W0).sum() < np.abs(best_W - W0).sum()):
            best_W, best_s = W, cur
    out = {"on": 1, "w": {c: float(v) for c, v in zip(CLUES, best_W)}}
    return out, best_s
