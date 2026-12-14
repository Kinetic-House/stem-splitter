import sys, os, json
sys.path.insert(0, "app")
import numpy as np, scoreboard as SB
E = SB.E
d0 = json.load(open(sys.argv[1]))["markers"]["intro"]["truth"]
one_t = {t["rel"]: t["one"] for t in SB.truths()}
rows = []
with SB.dry():
    for k, it in d0.items():
        if it is None: continue
        s = E.rel_to_path(k); b, d, _ = E.beats_for(s); b, d = np.asarray(b, float), np.asarray(d, float)
        N = E.bar_len(s); one = one_t[k]
        iI, i1 = int(np.argmin(abs(b - it))), int(np.argmin(abs(b - one)))
        off = (iI - i1) % N  # beats past a 1 on The One's bar grid
        on_db = bool(np.min(abs(d - it)) < 0.08); one_db = bool(np.min(abs(d - one)) < 0.08)
        if off == 0 and abs(b[iI] - it) < 0.1:
            rows.append((os.path.basename(k)[:42], it, one, 0, "on a 1", on_db, one_db, None)); continue
        L = E._beat_levels(s, b)
        K, S, Bs = (np.asarray(L[x], float) for x in ("kick", "snare", "bass"))
        seg = np.arange(iI, min(i1, len(K)))
        if len(seg) < N:
            rows.append((os.path.basename(k)[:42], it, one, off, "too short to judge", on_db, one_db, None)); continue
        def score(p):  # beats where (i - p) % N == 0 are 1s
            ph = (seg - p) % N
            one_ = ph == 0; back = (ph == 1) | (ph == 3) if N == 4 else ph == 1
            return float(K[seg][one_].mean() + Bs[seg][one_].mean() + S[seg][back].mean() - S[seg][~back].mean())
        best = max(range(N), key=score)
        intro_on_1 = (iI - best) % N == 0
        one_ph = (i1 - best) % N
        kind = "phase: intro on a 1, One off by %d" % one_ph if intro_on_1 and one_ph else ("phase: intro and One on 1s (bar count changes between)" if intro_on_1 else "lead-in (the groove's 1s sit elsewhere)")
        rows.append((os.path.basename(k)[:42], it, one, off, kind, on_db, one_db, best))
from collections import Counter
print(Counter(r[4].split(":")[0] if ":" in r[4] else r[4] for r in rows))
for r in rows:
    if r[3] != 0 or r[4] != "on a 1":
        print(f"{r[0]} | intro {r[1]} | One {r[2]} | {r[3]} beats past the One's 1s | {r[4]} | intro on grid downbeat {r[5]} | One on grid downbeat {r[6]}")
