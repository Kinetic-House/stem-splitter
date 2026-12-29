"""Sandbox seed for chords.test.js: two songs whose Beats, Bar 1 and Parts he checked (not set), and a Chords test of them
(testruns.chords_run). Run it with the sandbox server's STEMAPP_* env, before the server starts."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import chords as CH  # noqa: E402
import engine as E  # noqa: E402
import numpy as np  # noqa: E402
import testruns  # noqa: E402

rels = [x["rel"] for x in E.tray()][:2]
f = E.STATE / "train.json"
d = json.loads(f.read_text()) if f.exists() else {}
for r in rels:
    E.save_mark(E.rel_to_path(r), drop=4.8, my_markers=[], locked=False, confirmed=False, parts_by_andy=True,
                parts=[{"b": 0, "name": "Verse", "by": "andy"}, {"b": 32, "name": "Chorus", "by": "andy"}])
    t = np.arange(0, 120, 2048 / 44100)  # what the listening model read: a new chord every 4 s
    E._save_heard(E.stem_path(E.rel_to_path(r), "ton"), f"chords{CH.VERSION}", {"ch": np.array([("Am", "F", "C", "G")[int(x / 4) % 4] for x in t]), "t": t})
    d.setdefault("songs", {})[r] = {"step": 2, "at": 1, "done": [True, False, True, False, False, False, False, True], "checked": [0, 2, 7]}
f.write_text(json.dumps(d))
print(json.dumps(testruns.chords_run(rels, "Chords")["rels"]))
