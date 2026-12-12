import sys; sys.path.insert(0,'.')
from lab import *
import lab, phase
def bpb_of(b, d):
    di = sorted({int(np.argmin(abs(b - x))) for x in d})
    return int(round(float(np.median(np.diff(di))))) if len(di) > 2 else 4
def felt_drop(s, b, d):
    """Songs Beat This counts in 3: its downbeats are the felt beats (12/8). Bars = 4 felt beats; which one is the 1
    comes from bass + chords + backbeat; then the usual groove finder on the felt grid."""
    f = np.asarray(d, float)
    P, _ = phase.phases(s, f, f[::4])
    out = {}
    L = lab._beat_levels(s, f)
    for nm in ("comb", "bass", "chords"):
        p = P[nm]
        if p is None: continue
        k = lab._groove_drop(f, f[p::4], L)
        out[nm] = None if k is None else round(float(f[k]), 2)
    k = lab._groove_drop(f, f, L)  # any felt beat
    out["any"] = None if k is None else round(float(f[k]), 2)
    return out, 60 / float(np.median(np.diff(f)))
if __name__ == "__main__":
    for name, tr in sorted(TRUTH.items()):
        s = MROOT / name; b, d, note = beats_for(s)
        bp = bpb_of(b, d)
        if bp == 4: continue
        i = int(np.argmin(abs(b - tr["drop"]))) if "drop" in tr else None
        dn = None if i is None else float(d[np.argmin(abs(d - tr["drop"]))])
        print(f"{name[:40]:40s} bpb={bp} tracked={60/np.median(np.diff(b)):.0f} truth={tr} nearest_down={dn}")
        if bp in (3, 6):
            print("    felt:", *felt_drop(s, b, d))
