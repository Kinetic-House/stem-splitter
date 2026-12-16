"""Groove rule lab, step 1: the songs Andy set a Groove on (scoreboard truths "one"), each with its grid and the drum
stem to read hits from. A song whose test copy was trashed reads the same song's library copy, lined up on the old
grid by its drum level envelope (offset: library time = old time + off). Writes <lab>/songs.json. Run with the frozen
copy's env (groove-lab/env.sh): nothing is written to any song."""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, "app")
import scoreboard as SB  # noqa: E402

E = SB.E
LAB = Path(sys.argv[1])


def key(n):
    n = re.sub(r"^[A-G][#b]?m? - [\d.]+ - ", "", n)
    return re.sub(r" \((drm|ful|ton|vox)\)$", "", n).lower().strip()


def offset(old, new):
    """Lag (s) that best lines the new stem's 10 ms level up with the old one's, and how well (corr 0..1)."""
    import hear
    a, b = np.log1p(50 * hear.env(old)), np.log1p(50 * hear.env(new))
    a, b = (a - a.mean()) / (a.std() + 1e-9), (b - b.mean()) / (b.std() + 1e-9)
    best = (0, -1.0)
    for lag in range(-1000, 1001):  # +-10 s
        x, y = (a[:len(a) - lag], b[lag:]) if lag >= 0 else (a[-lag:], b[:len(b) + lag])
        m = min(len(x), len(y))
        if m < 1000:
            continue
        c = float(np.dot(x[:m], y[:m]) / m)
        if c > best[1]:
            best = (lag, c)
    return best[0] / 100, best[1]


drm = {}
for line in open(LAB / "drm-list.txt"):
    p = Path(line.strip())
    drm.setdefault(key(p.stem), []).append(p)
rows = [t for t in SB.truths() if SB.wants(t, "one")]
out = []
with SB.dry():
    for t in rows:
        s = E.rel_to_path(t["rel"])
        if t.get("gone"):
            SB.ghost(s)
        b, d, _ = E.beats_for(s)
        r = {"rel": t["rel"], "one": t["one"], "gone": bool(t.get("gone")), "beats": [round(float(x), 4) for x in b],
             "downs": [round(float(x), 4) for x in d], "off": 0.0, "corr": None}
        f = E.stem_path(s, "drm")
        if t.get("gone"):
            old = f
            cands = [p for p in drm.get(key(Path(t["rel"]).stem), []) if p.exists()]
            fits = sorted((offset(old, p) + (p,) for p in cands), key=lambda x: -x[1])
            if not fits:
                print("no twin", t["rel"])
                continue
            r["off"], r["corr"], f = round(fits[0][0], 2), round(fits[0][1], 3), fits[0][2]
        r["drm"] = str(f)
        r["vox"] = str(E.stem_path(s, "vox") or "")
        out.append(r)
        print(f"{len(out):3d} {'gone' if r['gone'] else '    '} off {r['off']:+6.2f} corr {r['corr']} {t['rel']}", flush=True)
json.dump(out, open(LAB / "songs.json", "w"))
print(len(out), "songs")
