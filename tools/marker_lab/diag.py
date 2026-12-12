import sys; sys.path.insert(0,'.')
from lab import *
import lab
def show(sub, t0=None, n=20):
    name = next(k for k in TRUTH if sub.lower() in k.lower()); tr = TRUTH[name]
    s = MROOT / name; b, d, note = beats_for(s)
    L = lab._beat_levels(s, b)
    vx = stem_path(s, "vox"); V = np.clip(lab._H.levels(vx, b), 0, 2) if vx else np.zeros(len(b)-1)
    di = {int(np.argmin(abs(b - x))) for x in d}
    i0 = 0 if t0 is None else max(0, int(np.argmin(abs(b - t0))) - 6)
    print(name, tr, "beat", round(float(np.median(np.diff(b))),3), note[:50])
    for i in range(i0, min(i0 + n, len(b) - 1)):
        mark = "D" if i in di else " "
        tm = "".join(k[0].upper() for k, v in tr.items() if abs(v - b[i]) < 0.2)
        print(f" {i:3d} {b[i]:7.2f} {mark} K{L['kick'][i]:.2f} S{L['snare'][i]:.2f} D{L['drm'][i]:.2f} B{L['bass'][i]:.2f} O{L['other'][i]:.2f} V{V[i]:.2f} {tm}")
for a in sys.argv[1:]:
    sub, _, t = a.partition("@"); show(sub, float(t) if t else None)
