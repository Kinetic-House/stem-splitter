"""Make a review round for review.test.js: 3 songs with his answers (the 2nd one set). Usage: seed_review.py <sandbox dir>
(run with the sandbox server's STEMAPP_* env, before the server starts)"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import engine as E  # noqa: E402
import testruns  # noqa: E402

rels = [x["rel"] for x in E.tray()][:3]
f = Path(sys.argv[1]) / "state" / "train.json"
d = json.loads(f.read_text()) if f.exists() else {}
for i, r in enumerate(rels):
    E.save_mark(E.rel_to_path(r), drop=4.8, my_markers=[], **({"locked": True, "confirmed": True} if i == 1 else {"locked": False, "confirmed": False}))
    d.setdefault("songs", {})[r] = {"step": 7, "at": 1, "done": [True] + [False] * 6 + [True], "checked": [0, 7]}
f.write_text(json.dumps(d))
testruns._write({"runs": [{"id": 1, "name": "T1", "for": "x", "rels": [x["rel"] for x in E.tray()][3:5]}]})
print(testruns.review_run(rels, "Scan disagrees"))
