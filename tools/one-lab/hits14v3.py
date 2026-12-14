"""Drum-hit sorter v3: per-song NMF. Starts from generic kick / snare / hat sound templates (plus 2 free 'other'
parts for toms, cymbals and bleed), lets them adapt to the song's own kit, splits every moment into how much of
each it holds (so a snare and a hat on the same beat both show), finds hits in each part separately, and
uses where hits recur in the bar as a gentle hint. No training data: templates are hand-made."""
import numpy as np
from scipy.signal import stft, find_peaks
import hits as HT
SR, HOP, NB = 22050, 256, 64
FPS = SR / HOP
_f = np.fft.rfftfreq(2048, 1 / SR); _e = np.geomspace(30, 11000, NB + 1); FC = np.sqrt(_e[:-1] * _e[1:])
BANDS = np.array([(_f >= a) & (_f < b) for a, b in zip(_e[:-1], _e[1:])], float)
g = lambda fc, oct: np.exp(-np.log2(FC / fc) ** 2 / (2 * oct ** 2))
CFG = dict(sn_body=220, sn_crack=4000, sn_crack_oct=1.5, sn_crack_w=.7, keep=.3, th=.15, share=0.0)
def templates(c):
    W = np.array([g(60, .6) + .05 * g(3000, 1),                                        # kick: low thump, a little beater click
                  .8 * g(c["sn_body"], .6) + c["sn_crack_w"] * g(c["sn_crack"], c["sn_crack_oct"]),  # snare: mid body AND a crack
                  g(9000, .6) + .3 * g(6000, .5),                                       # hat: highs only
                  .4 * np.ones(NB) * (FC > 2000),                                       # other: cymbal wash
                  g(140, .5) + .2 * g(800, 1)]).T                                       # other: toms
    return W / W.sum(0)
PARTS = ("kick", "snare", "hat")
def nmf(V, W0, it_fixed=25, it_adapt=35, keep=.3):
    W = W0.copy(); K = W.shape[1]; H = np.full((K, V.shape[1]), V.mean() + 1e-9); one = np.ones_like(V)
    for k in range(it_fixed + it_adapt):
        R = V / (W @ H + 1e-12); H *= (W.T @ R) / (W.T @ one + 1e-12)
        if k >= it_fixed:  # let the kit sounds adapt to this song, but stay near their roles
            R = V / (W @ H + 1e-12); W *= (R @ H.T) / (one @ H.T + 1e-12)
            W = (1 - keep) * W / (W.sum(0) + 1e-12) + keep * W0
    return W, H
def analyse(path, c=CFG):
    x = HT.load(path); _, _, Z = stft(x, SR, nperseg=2048, noverlap=2048 - HOP, boundary=None)
    V = BANDS @ np.abs(Z) + 1e-9
    W0 = templates(c); W, H = nmf(V, W0, keep=c["keep"]); tot = (W @ H).sum(0) + 1e-12
    out = {}
    for k, p in enumerate(PARTS):
        a = H[k] * W[:, k].sum(); on = np.r_[0, np.maximum(np.diff(a), 0)]   # hits = sharp rises in this part only
        pk, _ = find_peaks(on, height=np.percentile(on, 90) * .5, distance=int(.05 * FPS))
        lv = np.array([a[q:q + 4].max() for q in pk]); ref = np.percentile(lv, 95) if len(lv) else 1
        sh = np.array([(W[:, k:k+1] @ H[k:k+1, q:q + 4]).sum() / tot[q:q + 4].sum() for q in pk]) if len(pk) else np.array([])
        keep = (lv >= c["th"] * ref) & (sh >= c["share"])   # loud enough for this song, and this part is a real share of the sound
        out[p] = (pk[keep] / FPS, lv[keep] / ref)
    return out
def per_beat(h, b, n, d0, prior=.25):
    b = np.asarray(b); k0 = int(np.argmin(abs(b - d0))); pos = (np.arange(len(b)) - k0) % max(n, 1)
    res = {}
    for p, (t, v) in h.items():
        s = np.zeros(len(b))
        for j, x in enumerate(b):
            m = (t >= x - .04) & (t <= x + .06)
            if m.any(): s[j] = min(v[m].max(), 1.5)
        prof = np.array([s[pos == q].mean() if (pos == q).any() else 0 for q in range(max(n, 1))]); prof /= prof.max() + 1e-9
        res[p] = s * ((1 - prior) + prior * prof[pos])   # gentle hint: parts that recur at this bar position count a bit more
    return res
