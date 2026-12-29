"""Sandbox seed for partsagain.test.js: 3 songs with his own parts (the 2nd one set) in a round that asks only parts.
Usage: seed_partsagain.py <sandbox dir> (with the sandbox server's STEMAPP_* env, before the server starts)"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import engine as E  # noqa: E402
import testruns  # noqa: E402

rels = [x["rel"] for x in E.tray()][:3]
names = [(-8, "Intro"), (0, "Verse"), (32, "Verse"), (64, "Pre"), (112, "Chorus"), (120, "Outro")]
for i, r in enumerate(rels):
    E.save_mark(E.rel_to_path(r), drop=4.8, my_markers=[], parts=[{"b": b, "name": n, "by": "andy"} for b, n in names], parts_by_andy=True,
                parts_kept=True, locked=i == 1, confirmed=i == 1)
testruns._write({"runs": [{"id": 1, "name": "T1", "for": "x", "rels": [x["rel"] for x in E.tray()][3:5]}]})
print(testruns.review_run(rels, "Your parts, with singing", asks="parts"))
