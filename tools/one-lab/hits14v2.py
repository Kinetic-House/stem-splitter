"""Drum-hit sorter v2: learn each song's snare from where it repeats in the bar.
Hits on beats 2 and 4 vs hits on 1 and 3 give a per-song 'snare direction' in sound-shape space; every hit is
scored along it. If 2&4 hits don't sound clearly different from 1&3 hits, the song is 'unclear' -> LarsNet."""
import numpy as np
from scipy.signal import stft, find_peaks
import hits14 as HT  # lab copy of hits.py
SR, HOP = HT.SR, HT.HOP
EDGES = np.geomspace(40, 11000, 17)
def hit_shapes(path):
    x = HT.load(path); f, _, Z = stft(x, SR, nperseg=1024, noverlap=1024 - HOP, boundary=None); M = np.abs(Z) ** 2
    B = np.array([M[(f >= a) & (f < b)].sum(0) for a, b in zip(EDGES[:-1], EDGES[1:])])
    L = np.log1p(np.abs(Z)); flux = np.r_[0, np.maximum(L[:, 1:] - L[:, :-1], 0).sum(0)]
    pk, _ = find_peaks(flux, height=np.percentile(flux, 70), distance=int(0.04 * SR / HOP))
    fps = SR / HOP; w = int(0.04 * fps); lt = slice(int(0.07 * fps), int(0.14 * fps))
    t, V, E = [], [], []
    for p in pk:
        if p + lt.stop >= M.shape[1]: break
        e = B[:, p:p + w].sum(1) + 1e-10; ring = np.log(B[8:, p + lt.start:p + lt.stop].mean() / (B[8:, p:p + w].mean() + 1e-12) + 1e-6)
        s = np.log(e); s = s - s.mean()
        t.append(p / fps); V.append(np.r_[s, ring]); E.append(e.sum())
    return np.array(t), np.array(V), np.log10(np.array(E))
def per_beat(t, V, E, b, n, d0):
    """snare strength per beat, plus separation (how clearly 2&4 hits differ from 1&3 hits)."""
    b = np.asarray(b); k0 = int(np.argmin(abs(b - d0))); pos = (np.arange(len(b)) - k0) % n
    near = [np.where((t >= x - 0.04) & (t <= x + 0.06))[0] for x in b]
    loudest = np.array([i[np.argmax(E[i])] if len(i) else -1 for i in near])
    if n != 4: return None, 0.0
    on = lambda ps: np.array([loudest[j] for j in range(len(b)) if pos[j] in ps and loudest[j] >= 0])
    A, Bq = on((1, 3)), on((0, 2))
    if len(A) < 16 or len(Bq) < 16: return None, 0.0
    def direction(a, bq):
        v = V[a].mean(0) - V[bq].mean(0); return v / (np.linalg.norm(v) + 1e-9)
    # separation measured split-half (learn on odd bars, test on even) so it isn't trivially high
    h = lambda X: (X[::2], X[1::2])
    (A1, A2), (B1, B2) = h(A), h(Bq); u = direction(A1, B1)
    pa, pb = V[A2] @ u, V[B2] @ u; sep = (np.median(pa) - np.median(pb)) / (np.std(np.r_[pa, pb]) + 1e-9)
    u = direction(A, Bq); sa, sb = np.median(V[A] @ u), np.median(V[Bq] @ u)
    eq = np.percentile(E[A], 20)
    out = np.zeros(len(b))
    for j, i in enumerate(near):
        if len(i) == 0: continue
        sc = (V[i] @ u - sb) / (sa - sb + 1e-9); sc = np.where(E[i] >= eq, sc, 0)
        out[j] = float(np.clip(sc.max(), 0, 1.5))
    return out, float(sep)
