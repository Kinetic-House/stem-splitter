import sys; sys.path.insert(0,'.')
from lab import *
import lab, meter
def ac(x, lag):
    x = x - x.mean(); den = float((x*x).sum()) + 1e-9
    return float((x[:-lag]*x[lag:]).sum())/den if 0 < lag < len(x)//2 else 0.0
def env_ac(f, band, T, mults):
    e = lab._H.env(f, band); e = e/(e.max()+1e-9)
    return {m: ac(e, int(round(m*T/HOP))) for m in mults}
def count(s, b, d):
    drm = stem_path(s, "drm"); ton = stem_path(s, "ton")
    if not drm or "_Silent" in str(drm.parent): return None
    T = float(np.median(np.diff(b)))
    sub = env_ac(drm, None, T, (1/3, 1/2, 2/3))
    L = lab._beat_levels(s, b)
    sn, kk, bs = L["snare"], L["kick"], L["bass"]
    r = {}
    for nm, x in (("sn", sn), ("kk", kk), ("bs", bs), ("dr", L["drm"])):
        r[nm] = {l: ac(np.asarray(x, float), l) for l in (2, 3, 4, 6, 8, 12)}
    three = np.mean([r[k][3] + r[k][6] for k in ("sn", "kk", "dr")]); four = np.mean([r[k][2] + r[k][4] for k in ("sn", "kk", "dr")])
    swing = max(sub[1/3], sub[2/3]) - sub[1/2]
    return {"T": T, "three": three, "four": four, "swing": swing, "bass12": r["bs"][12], "bass8": r["bs"][8], "bass6": r["bs"][6], "bass4": r["bs"][4], "bass3": r["bs"][3]}
if __name__ == "__main__":
    names = sorted(TRUTH) + [n for n in BEATS if any(k in n for k in ("Blues At Sunrise", "Blues at Sunrise", "Superstition", "Natural Woman", "Bring It On Home", "Try a Little Tenderness", "These Arms of Mine", "I've Been Loving You", "Three O'Clock", "Thrill Is Gone", "At Last"))][:14]
    for name in names:
        s = MROOT / name; b, d, _ = beats_for(s); c = count(s, b, d)
        if not c: print(name[:40], "no drums"); continue
        verdict = "THREES" if c["three"] > c["four"] + 0.1 else ("fours" if c["four"] > c["three"] + 0.1 else "unclear")
        print(f"{name[:40]:40s} bt_bpb={meter.bpb_of(b,d)} bpm={60/c['T']:5.1f} three={c['three']:+.2f} four={c['four']:+.2f} swing={c['swing']:+.2f} bass3/4/6/8/12={c['bass3']:+.2f}/{c['bass4']:+.2f}/{c['bass6']:+.2f}/{c['bass8']:+.2f}/{c['bass12']:+.2f} -> {verdict}{' swung' if c['swing']>0.05 else ''}")
