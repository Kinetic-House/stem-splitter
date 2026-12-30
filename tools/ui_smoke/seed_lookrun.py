"""Sandbox seed for lookrun.test.js: a Lab checklist (testruns.review_run with look) of 4 songs. The 1st is set and has an
old part past its end, the 2nd has no parts, the 4th starts ticked. Run with the sandbox server's STEMAPP_* env."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "app"))
import engine as E  # noqa: E402
import testruns  # noqa: E402

rels = [x["rel"] for x in E.tray()][:4]
names = [(0, "Verse"), (32, "Verse"), (64, "Chorus")]
for i, r in enumerate(rels):
    ps = names + ([(4000, "Bridge")] if i == 0 else []) if i != 1 else []
    E.save_mark(E.rel_to_path(r), drop=4.8, my_markers=[], parts=[{"b": b, "name": n, "by": "andy"} for b, n in ps], parts_by_andy=bool(ps),
                parts_kept=bool(ps), locked=i == 0, confirmed=True)
look = ["1 old part past the end of the song: right-click the last part to remove it. Verse 1, 9 touch: one part, unless the band clearly comes in or drops out",
        "No sections yet", "Scan’s guess: nothing stands out", "You checked it already"]
print(testruns.review_run(rels, "Set songs: sections", asks="parts", look=dict(zip(rels, look)), seen=rels[3:]))
