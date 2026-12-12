import sys; sys.path.insert(0,'.')
from lab import *
import lab
def chord_votes(s, b):
    ton = stem_path(s, "ton")
    try: ch, t = lab._chord_frames(ton)
    except Exception: return np.zeros(4)
    t = np.asarray(t); idx = np.searchsorted(t, b)
    labs = []
    for i in range(len(b) - 1):
        sel = ch[idx[i]:idx[i+1]]
        labs.append(max(set(sel), key=sel.count) if sel else None)
    v = np.zeros(4)
    for i in range(1, len(labs) - 1):
        if labs[i] and labs[i-1] and labs[i] != labs[i-1] and labs[i+1] == labs[i]: v[i % 4] += 1
    return v
def phases(s, b, d):
    L = lab._beat_levels(s, b); n = (len(b) - 1) // 4 * 4
    def ph(x): return np.array([x[p:n:4].mean() for p in range(4)])
    K, S, B = ph(L["kick"]), ph(L["snare"]), ph(L["bass"])
    di = [int(np.argmin(abs(b - x))) % 4 for x in d]
    bt = np.bincount(di, minlength=4)
    cv = chord_votes(s, b)
    bb = np.array([S[(p+1) % 4] + S[(p+3) % 4] - S[p] - S[(p+2) % 4] for p in range(4)])  # backbeat: snare on 2 and 4
    kb = np.array([K[p] + K[(p+2) % 4] - K[(p+1) % 4] - K[(p+3) % 4] for p in range(4)])
    z = lambda x: (x - x.mean()) / (x.std() + 1e-9)
    comb = z(B) + z(cv) + 0.5 * z(bb + kb) + 0.5 * z(bt.astype(float))
    return {"beatthis": int(bt.argmax()), "bass": int(B.argmax()), "kick": int(K.argmax()), "chords": int(cv.argmax()) if cv.sum() >= 8 else None,
            "backbeat": int(bb.argmax()), "comb": int(comb.argmax())}, bt
if __name__ == "__main__":
    tot = {}; N = 0
    for name, tr in sorted(TRUTH.items()):
        s = MROOT / name; b, d, note = beats_for(s)
        di = sorted({int(np.argmin(abs(b - x))) for x in d}); bpb = int(round(float(np.median(np.diff(di)))))
        beat = float(np.median(np.diff(b)))
        tp = []
        for k in ("drop", "section", "intro"):
            if k in tr:
                i = int(np.argmin(abs(b - tr[k])))
                if abs(b[i] - tr[k]) < 0.3 * beat: tp.append(i % 4)
        P, bt = phases(s, b, d)
        truth = max(set(tp), key=tp.count) if tp else None
        print(f"{name[:36]:36s} bpb={bpb} truthph={tp} " + " ".join(f"{k}={v}" for k, v in P.items()), bt)
        if truth is not None and bpb == 4 and len(set(tp)) == 1:
            N += 1
            for k, v in P.items(): tot[k] = tot.get(k, 0) + (v == truth)
    print(N, tot)
