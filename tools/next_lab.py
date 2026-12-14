"""Next-part lab (Andy 2026-12-14 08:19: "Next parts dont have to be 4, 8 or 16 bars after The One").

Read-only. On every answered song with a next part: how often each variant of the learned Section finder puts it on
his bar (exact) or within a bar, leave-one-song-out for anything fitted (each song scored with weights fitted on the
others). Variants:
  today      the weights the app uses now (with the 4- and 8-bar phrase clues)
  no-phrase  today's weights with the phrase clues (p4, p8) at 0, nothing refitted
  refit      refitted on his answers from START, phrase clues free            (LOO)
  refit-np   refitted with the phrase clues held at 0: no preferred bar count  (LOO)
Run with the app's env (STEMAPP_ROOT / STEMAPP_NOTEBOOKS / STEMAPP_STATE) on a frozen copy.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import scoreboard as SB  # noqa: E402
import section_learn as SL  # noqa: E402


def main():
    rows = [t for t in SB.truths() if t.get("next") is not None]
    items, miss = [], []
    for t in rows:
        s = E.rel_to_path(t["rel"])
        try:
            b = np.asarray(E.beats_for(s)[0], float)
            F = SL.features(s, b, float(t["one"]))
        except Exception as e:  # noqa: BLE001
            miss.append((t["rel"], f"no features ({e})"))
            continue
        if not F:
            miss.append((t["rel"], "no features"))
            continue
        tol = min(0.15, 0.33 * float(np.median(np.diff(b))))
        k = SL.truth_k(F, float(t["next"]), tol)
        bars = (float(t["next"]) - float(t["one"])) / (float(np.median(np.diff(b))) * E.bar_len(s))
        if k is None:
            miss.append((t["rel"], f"his next part is {bars:.2f} bars after The One: not on a bar 1 the finder can pick"))
            continue
        items.append({"rel": t["rel"], "F": F, "k": k, "bars": round(bars, 2)})
    print(f"{len(rows)} songs with a next part; {len(items)} on a bar 1 the finder can pick; {len(miss)} not")
    today = SL.current(E.rel_to_path(rows[0]["rel"]))["w"] if rows else SL.DEFAULT["w"]
    nophrase = {**today, "p4": 0.0, "p8": 0.0}
    start_np = json.loads(json.dumps(SL.START))
    start_np["w"].update(p4=0.0, p8=0.0)

    def res(pick):
        ex = sum(1 for x, p in zip(items, pick) if p == x["k"])
        near = sum(1 for x, p in zip(items, pick) if p is not None and abs(p - x["k"]) <= 1)
        return ex, near

    out = {}
    out["today"] = [SL.pick(x["F"], today) for x in items]
    out["no-phrase"] = [SL.pick(x["F"], nophrase) for x in items]
    for name, start, fixed in (("refit", SL.START, ()), ("refit-np", start_np, ("p4", "p8"))):
        picks = []
        for i, x in enumerate(items):
            rest = [(y["F"], y["k"]) for j, y in enumerate(items) if j != i]
            w, _ = SL.fit(rest, start, fixed=fixed)
            picks.append(SL.pick(x["F"], w["w"]))
        out[name] = picks
    for name, picks in out.items():
        ex, near = res(picks)
        print(f"{name:10s} {ex}/{len(items)} exact, {near} within a bar")
    w_all, sc = SL.fit([(x["F"], x["k"]) for x in items], start_np, fixed=("p4", "p8"))
    print("refit-np weights on all songs:", json.dumps(w_all["w"]), f"({sc}/{len(items)} on the songs it was fitted on)")
    multiple4 = sum(1 for x in items if x["k"] % 4 == 0)
    print(f"his next parts on a multiple of 4 bars: {multiple4}/{len(items)}")
    print("per song (bars after The One: his / today / refit-np):")
    for i, x in enumerate(items):
        print(f"  {x['k']:3d} / {out['today'][i]} / {out['refit-np'][i]}  {Path(x['rel']).stem[:60]}")
    for r, why in miss:
        print(f"  skipped {Path(r).stem[:60]}: {why}")
    Path("next-lab-result.json").write_text(json.dumps({"weights_np": w_all, "n": len(items),
                                                        "scores": {k: res(v) for k, v in out.items()}}, indent=1))


if __name__ == "__main__":
    main()
