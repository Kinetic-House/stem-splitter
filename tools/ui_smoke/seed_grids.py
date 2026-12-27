"""Seed made-up BeatNet+ / PLPDP grids for every sandbox song (grids.test.js). Usage: python3 seed_grids.py <sandbox dir>"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sb = Path(sys.argv[1])
tray = json.loads((sb / "state" / "tray.json").read_text())
rows = tray if isinstance(tray, list) else tray.get("rows", list(tray))
d = sb / "state" / "alt-grids"
d.mkdir(parents=True, exist_ok=True)
for r in rows:
    rel = r if isinstance(r, str) else r.get("rel")
    b = np.arange(0.3, 200, 0.6)
    bn = b * 1.02 + 0.05 * np.sin(np.arange(len(b)) / 3)  # 98.04 BPM, wobbling
    pl = np.arange(0.62, 200, 0.605)
    (d / (hashlib.sha1(rel.encode()).hexdigest()[:20] + ".json")).write_text(json.dumps({"rel": rel,
        "beatnet": {"beats": bn.round(3).tolist(), "downs": bn[::4].round(3).tolist()},
        "plpdp": {"beats": pl.round(3).tolist(), "downs": pl[1::4].round(3).tolist()}}))
