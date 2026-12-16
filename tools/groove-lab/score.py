"""Groove rule lab, scoring: today's finder (engine.place_one) vs engine.groove_by_rule with ADTOF or sorter snare
hits (4 of 4 and 3 of 4 backbeat bars), on the songs in <lab>/songs.json (Andy's set Grooves). Runs inside
scoreboard.dry() on the frozen copy (groove-lab/env.sh), its own process. Writes <lab>/results.json."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, "app")
import scoreboard as SB  # noqa: E402

E = SB.E
LAB = Path(sys.argv[1])


def hits(src, r):
    f = LAB / "hits" / src / (hashlib.sha1(r["drm"].encode()).hexdigest()[:16] + ".json")
    h = json.loads(f.read_text())
    if src == "adtof":
        return {"snare": [t - r["off"] for t in h.get("snare", [])]}, h.get("sec")
    return {"snare_beat": h["snare"] or []}, h.get("sec")


rows = json.loads((LAB / "songs.json").read_text())[:int(sys.argv[2]) if len(sys.argv) > 2 else None]
out = []
with SB.dry():
    for i, r in enumerate(rows):
        s = E.rel_to_path(r["rel"])
        if r["gone"]:
            SB.ghost(s)
        b, d, _ = E.beats_for(s)
        b, d = np.asarray(b, float), np.asarray(d, float)
        bar = float(np.median(np.diff(b))) * 4
        res = {"rel": r["rel"], "andy": r["one"], "gone": r["gone"], "bar_s": round(bar, 3), "g": {}}
        t0 = time.time()
        try:
            res["g"]["today"] = {"t": E.place_one(s, b, d)["t"]}
        except Exception as e:  # noqa: BLE001
            res["g"]["today"] = {"t": None, "err": str(e)}
        res["today_sec"] = round(time.time() - t0, 2)
        for src in ("adtof", "sorter"):
            h, hsec = hits(src, r)
            for need in (4, 3):
                why, t0 = {}, time.time()
                try:
                    t = E.groove_by_rule(s, b, d, h, need=need, why=why)
                except Exception as e:  # noqa: BLE001
                    t, why["err"] = None, f"{type(e).__name__}: {e}"
                res["g"][f"{src}{need}"] = {"t": t, **why, "sec": round(time.time() - t0 + (hsec or 0), 2)}
        for name, g in res["g"].items():
            _, right, near, _ = SB._score_time("one", r["one"], g["t"], b, 4)
            g.update(right=right, near=near, bars=None if g["t"] is None else round((g["t"] - r["one"]) / bar, 2))
        out.append(res)
        print(f"{i + 1}/{len(rows)} " + " ".join(f"{k}:{'R' if g['right'] else 'b' if g['near'] else '-'}" for k, g in res["g"].items())
              + f" {r['rel']}", flush=True)
(LAB / "results.json").write_text(json.dumps(out, indent=1, default=float))
for k in out[0]["g"]:
    print(k, sum(x["g"][k]["right"] for x in out), sum(x["g"][k]["near"] for x in out), len(out))
