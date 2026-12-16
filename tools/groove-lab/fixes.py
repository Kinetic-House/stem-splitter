"""Groove rule lab, fixes (coordinator 05:13 Dec 16): the backbeat check loosened in turn - wider tolerance, snares on
1&3 of the grid accepted (grid phase), 2 OR 4, grid off by an 8th, ADTOF snare-or-hat - each with 4 and 3 of 4 bars,
scored against today (from results.json) on the same frozen songs. Writes <lab>/fixes.json."""
import hashlib, json, sys, time
from pathlib import Path
import numpy as np
sys.path.insert(0, "app")
import scoreboard as SB  # noqa: E402
E = SB.E
LAB = Path(sys.argv[1])
FIX = {"base": {}, "tol1/4": {"tol": 0.25}, "phase13": {"phase13": True}, "2or4": {"either": True},
       "shift8": {"shift8": True}, "snare+hat": {"hat": True},
       "phase13+shift8": {"phase13": True, "shift8": True}, "phase13+shift8+tol1/4": {"phase13": True, "shift8": True, "tol": 0.25}}
rows = json.loads((LAB / "songs.json").read_text())
today = {x["rel"]: x["g"]["today"] for x in json.loads((LAB / "results.json").read_text())}
res = {}
with SB.dry():
    for r in rows:
        s = E.rel_to_path(r["rel"])
        if r["gone"]:
            SB.ghost(s)
        b, d, _ = E.beats_for(s)
        b, d = np.asarray(b, float), np.asarray(d, float)
        h = json.loads((LAB / "hits" / "adtof" / (hashlib.sha1(r["drm"].encode()).hexdigest()[:16] + ".json")).read_text())
        for name, fx in FIX.items():
            sn = h.get("snare", []) + (h.get("hat", []) if fx.get("hat") else [])
            R = {**E.GROOVE_RULE, **fx}
            for need in (4, 3):
                why = {}
                t = E.groove_by_rule(s, b, d, {"snare": [x - r["off"] for x in sn]}, need=need, why=why, R=R)
                _, right, near, _ = SB._score_time("one", r["one"], t, b, 4)
                res.setdefault(f"{name}/{need}", {})[r["rel"]] = {"t": t, "right": right, "near": near, "path": why.get("path")}
out = {}
for k, v in res.items():
    out[k] = {"right": sum(x["right"] for x in v.values()), "near": sum(x["near"] for x in v.values()),
              "fixes": sum(1 for rel, x in v.items() if x["right"] and not today[rel]["right"]),
              "breaks": sum(1 for rel, x in v.items() if today[rel]["right"] and not x["right"]),
              "backbeat": sum(1 for x in v.values() if x["path"] == "backbeat")}
    print(f"{k:28s} right {out[k]['right']:3d} near {out[k]['near']:3d} fixes {out[k]['fixes']:2d} breaks {out[k]['breaks']:2d} backbeat-path {out[k]['backbeat']}")
(LAB / "fixes.json").write_text(json.dumps({"summary": out, "songs": res}, default=float))
