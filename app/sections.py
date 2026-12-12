"""tonA / tonB section loops (ADR 0073, Andy 2026-12-12).

Two short loop files cut from the tonal stem: (tonA) from the song's calmer section, (tonB) from its busiest one
(a solo or break may win). The FULL song decides the sections, bar by bar on the full song's warp map:
busyness (spectral flux) plus brightness (spectral centroid) separated parts best on 20 Motown songs; loudness
did not. A section must be an established groove; the cut starts where the old part has fully stopped (checked
bar by bar and on the bar's first beat), so strings fading out of the verse before don't open the loop.
Fades and outros are left out. The calm part must repeat (Andy 2026-12-12 04:42: not the intro). When the two parts are too alike, nothing is cut and the song is flagged.
"""
from __future__ import annotations

import numpy as np

N, HOP = 2048, 512


def _frames(y, sr):
    """Per-frame spectral flux, centroid, level (dB) and 12-note chroma of a mono signal."""
    if len(y) < N:
        y = np.pad(y, (0, N - len(y)))
    n = 1 + (len(y) - N) // HOP
    idx = np.arange(N)[None, :] + HOP * np.arange(n)[:, None]
    win = np.hanning(N).astype(np.float32)
    out_flux, out_cen, out_db = np.empty(n), np.empty(n), np.empty(n)
    out_chr = np.zeros((n, 12), np.float32)
    freqs = np.fft.rfftfreq(N, 1 / sr)
    band = (freqs > 55) & (freqs < 4000)
    pc = np.zeros(len(freqs), int)
    pc[band] = np.round(12 * np.log2(freqs[band] / 440.0)).astype(int) % 12
    onehot = np.zeros((len(freqs), 12), np.float32)
    onehot[np.where(band)[0], pc[band]] = 1
    prev = None
    for s in range(0, n, 2048):  # in chunks, to keep memory small on long songs
        fr = y[idx[s:s + 2048]] * win
        mag = np.abs(np.fft.rfft(fr, axis=1))
        lm = np.log1p(mag * 10)
        p = np.vstack([prev if prev is not None else lm[:1], lm[:-1]])
        out_flux[s:s + len(fr)] = np.maximum(lm - p, 0).sum(axis=1)
        out_cen[s:s + len(fr)] = (mag * freqs).sum(axis=1) / (mag.sum(axis=1) + 1e-9)
        out_db[s:s + len(fr)] = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)
        out_chr[s:s + len(fr)] = (mag ** 2) @ onehot
        prev = lm[-1:]
    t = (np.arange(n) * HOP + N / 2) / sr
    return t, out_flux, out_cen, out_db, out_chr


def _span_means(t, vals, edges):
    i = np.searchsorted(t, edges)
    return np.array([[v[a:b].mean() if b > a else np.nan for v in vals] for a, b in zip(i[:-1], i[1:])])


def _z(x):
    s = np.nanstd(x)
    return (x - np.nanmean(x)) / (s if s > 1e-9 else 1.0)


def find(full_audio, sr, markers, bars: int = 8):
    """The two sections, from the full song's audio and warp map [[beat, sec], ...].

    Returns {"a": (start_beat, end_beat), "b": (...), "gap": std units, "sure": bool, "why": str}."""
    y = np.asarray(full_audio, np.float32)
    if y.ndim == 2:
        y = y.mean(axis=1)
    mb = np.array([m[0] for m in markers], float)
    ms = np.array([m[1] for m in markers], float)
    if len(mb) < 2:
        return {"sure": False, "why": "no warp map"}

    def time_at(b):
        b = np.asarray(b, float)
        slope0 = (ms[1] - ms[0]) / (mb[1] - mb[0])
        slope1 = (ms[-1] - ms[-2]) / (mb[-1] - mb[-2])
        return np.where(b < mb[0], ms[0] + (b - mb[0]) * slope0,
                        np.where(b > mb[-1], ms[-1] + (b - mb[-1]) * slope1, np.interp(b, mb, ms)))

    dur = len(y) / sr
    last_beat = mb[-1] + (dur - ms[-1]) * (mb[-1] - mb[-2]) / max(ms[-1] - ms[-2], 1e-6)
    nb = int(np.floor(last_beat / 4))  # whole bars from the 1.1.1 (the Drop)
    if nb < 2 * bars:
        return {"sure": False, "why": "song too short for two sections"}
    bar_b = np.arange(nb + 1) * 4.0
    bar_t = time_at(bar_b)
    t, fl, ce, db, ch = _frames(y, sr)
    feats = _span_means(t, (fl, ce, db), bar_t)
    beat_t = time_at(np.arange(nb * 4 + 1, dtype=float))
    bfeats = _span_means(t, (fl, ce), beat_t)
    # repetition (Andy 2026-12-12 04:42): the calm part must be a groove that repeats, not the intro. Each bar is its
    # 4 beats' note content (chroma); a window repeats when its bars match the bars 1, 2 or 4 later.
    bi = np.searchsorted(t, beat_t)
    bc = np.array([ch[a:b].mean(axis=0) if b > a else np.zeros(12) for a, b in zip(bi[:-1], bi[1:])])
    bc = bc / (np.linalg.norm(bc, axis=1, keepdims=True) + 1e-9)
    barv = bc[:nb * 4].reshape(nb, 48)
    barv = barv / (np.linalg.norm(barv, axis=1, keepdims=True) + 1e-9)

    def repeat(k):
        best = 0.0
        for p in (1, 2, 4):
            j = np.arange(k, min(k + bars, nb) - p)
            if len(j):
                best = max(best, float(np.mean(np.sum(barv[j] * barv[j + p], axis=1))))
        return best

    # fades and outros: the last 16 bars, and everything after the level drops >6 dB below the median for good
    lvl = feats[:, 2]
    use = np.ones(nb, bool)
    use[max(0, nb - 16):] = False
    quiet = lvl < np.nanmedian(lvl) - 6
    k = nb
    while k > 0 and quiet[k - 1]:
        k -= 1
    use[k:] = False
    n = int(use.sum()) if use.all() else int(np.argmin(use))  # bars kept: 0..n-1
    if n < 2 * bars:
        return {"sure": False, "why": "too few bars before the outro"}
    fz, cz = _z(feats[:n, 0]), _z(feats[:n, 1])
    score = fz + cz
    sm = np.convolve(np.r_[score[0], score, score[-1]], np.ones(3) / 3, mode="valid")
    sd = float(np.nanstd(score)) or 1.0

    # stretches: split where neighbouring 4-bar means step by more than 1 std; every stretch at least 4 bars
    cuts = [0]
    i = 4
    while i <= n - 4:
        if abs(np.nanmean(sm[i:i + 4]) - np.nanmean(sm[i - 4:i])) > sd and i - cuts[-1] >= 4:
            cuts.append(i)  # the exact start is settled bar by bar in refine()
            i += 4
        else:
            i += 1
    cuts.append(n)
    st = [(a, b, float(np.nanmean(score[a:b]))) for a, b in zip(cuts[:-1], cuts[1:])]

    zb = (bfeats[:, 0] - np.nanmean(feats[:n, 0])) / (np.nanstd(feats[:n, 0]) or 1) \
        + (bfeats[:, 1] - np.nanmean(feats[:n, 1])) / (np.nanstd(feats[:n, 1]) or 1)

    def refine(a, b):
        """First downbeat, from 2 bars before to 4 after the boundary, where the bar AND its first beat sit inside
        the section's own range (the old part has fully stopped)."""
        med, s = float(np.nanmedian(score[a:b])), float(np.nanstd(score[a:b])) or sd / 2
        lo, hi = med - max(s, 0.5 * sd), med + max(s, 0.5 * sd)
        for k in range(max(0, a - 2), min(n - bars, a + 4) + 1):
            if lo <= score[k] <= hi and lo <= zb[k * 4] <= hi:
                return k
        return a

    long = [x for x in st if x[1] - x[0] >= bars]  # shorter sections give way to the next-best (Andy)
    if len(long) < 2:
        return {"sure": False, "gap": 0.0, "why": "calm and busy parts too alike (one groove all through)"}
    R = np.array([repeat(k) for k in range(n - bars + 1)])
    thr = float(np.median(R))  # at least as repetitive as the song's typical 8 bars
    B = max(long, key=lambda x: x[2])
    kb = refine(B[0], B[1])
    A = ka = None
    for cand in sorted(long, key=lambda x: x[2]):  # calmest first; skip a calm part that doesn't repeat (an intro)
        if cand is B:
            continue
        k0 = refine(cand[0], cand[1])
        if R[min(k0, len(R) - 1)] >= thr:
            A, ka = cand, k0
            break
        ks = [k for k in range(cand[0], min(cand[1] - bars, len(R) - 1) + 1) if R[k] >= thr]
        if ks:
            A, ka = cand, max(ks, key=lambda k: R[k])
            break
    if A is None:
        return {"sure": False, "gap": 0.0, "why": "no calm part that repeats (only the intro is calm)"}
    gap = (B[2] - A[2]) / sd
    out = {"a": (ka * 4.0, (ka + bars) * 4.0), "b": (kb * 4.0, (kb + bars) * 4.0), "gap": round(gap, 2), "repeat": round(float(R[min(ka, len(R) - 1)]), 2),
           "sure": bool(gap >= 1.0 and A is not B), "why": ""}
    if not out["sure"]:
        out["why"] = "calm and busy parts too alike (busy part only %.1fx a normal swing above the calm one; needs 1.0)" % gap
    return out
