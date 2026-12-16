"""Next part + parts without favourite bar counts, on the scoreboard (Andy 2026-12-14 08:19 / 09:30).

Read-only (scoreboard.dry). Runs the whole scoreboard once per variant on the same answers, so every marker that
hangs off the part finder (Next part, Parts, Intro, Loops, Fills) is compared:
  today       the weights the app uses now
  no-phrase   the 4- and 8-bar phrase clues at 0 (Next part and every chained part start)
  refit-np    weights refitted on all his next parts with the phrase clues held at 0
  refit-np-odd  refit-np, and parts may also be an odd number of bars long without a big change
The refit is scored on the songs it was fitted on: tools/next_lab.py gives the held-out (leave-one-out) number.
Usage (frozen copy env): python tools/next_board.py  -> next-board.json + a table per variant
"""
import copy
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import learner as LR  # noqa: E402
import parts as PT  # noqa: E402
import scoreboard as SB  # noqa: E402
import section_learn as SL  # noqa: E402


def refit_np(rows):
    items = []
    for t in rows:
        if t.get("next") is None:
            continue
        s = E.rel_to_path(t["rel"])
        try:
            b = np.asarray(E.beats_for(s)[0], float)
            F = SL.features(s, b, float(t["one"]))
            k = SL.truth_k(F, float(t["next"]), min(0.15, 0.33 * float(np.median(np.diff(b))))) if F else None
        except Exception:  # noqa: BLE001
            continue
        if k is not None:
            items.append((F, k))
    st = json.loads(json.dumps(SL.START))
    st["w"].update(p4=0.0, p8=0.0)
    w, sc = SL.fit(items, st, fixed=("p4", "p8"))
    return w, sc, len(items)


def main():
    t0 = time.time()
    rows = SB.truths()
    today = SL.current(E.rel_to_path(rows[0]["rel"]))
    nop = copy.deepcopy(today)
    nop["w"].update(p4=0.0, p8=0.0)
    with SB.dry():
        rnp, sc, n = refit_np(rows)
    print(f"refit-np on {n} next parts: {sc} on the songs it was fitted on; weights {json.dumps(rnp['w'])}", flush=True)
    variants = [("today", None, True), ("no-phrase", nop, True), ("refit-np", rnp, True), ("refit-np-odd", rnp, False)]
    boards = {}
    for name, w, odd in variants:
        A = LR.extra()
        if w is not None:
            A["section_w"] = w
        PT.ODD_RULE = odd
        with LR.trying(None, A):
            boards[name] = SB.check(rows=copy.deepcopy(rows))
        PT.ODD_RULE = True
        print(f"\n== {name} ({time.time() - t0:.0f}s)\n" + SB.table(boards[name]), flush=True)
    for name in boards:
        if name != "today":
            g = SB.gate(boards["today"], boards[name], "next")
            print(f"\n{name} vs today: next up={g['up']} down={g['down']} before={g['before']} after={g['after']}")
            for mk, rels in g["broken"].items():
                print(f"  {mk} broken on: " + "; ".join(Path(r).stem[:50] for r in rels[:12]))
    Path("next-board.json").write_text(json.dumps({"weights_np": rnp, "summary": {k: SB.summary(b) for k, b in boards.items()}}, indent=1, default=str))


if __name__ == "__main__":
    main()
