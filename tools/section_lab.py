"""Offline check of the learned Section finder (app/section_learn.py) on Andy's answered Sections.

Run on the Mac from one-app/ with warp/.venv python:  python tools/section_lab.py [out.json]
For every answer-key song with a Section and its audio on disk: today's pick (engine.find_section), the learned
finder trained on all the OTHER songs (leave-one-out), and the learned finder trained on all songs. Read-only:
nothing is saved except the feature cache (state/app/section-features)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import numpy as np  # noqa: E402

import engine as E  # noqa: E402
import questions as Q  # noqa: E402
import section_learn as SL  # noqa: E402

SL.DEFAULT["on"] = 0  # "today" = the clue finder, for the comparison

rows, items = [], []
for rel, a in sorted(E.answer_key().items()):
    if a.get("section") is None or a.get("drop") is None:
        continue
    s = E.rel_to_path(rel)
    if not s.exists():
        continue
    try:
        b, d = Q._beats(s)
        tol = min(0.15, 0.33 * float(np.median(np.diff(b))))
        drop, sec = float(a["drop"]), float(a["section"])
        F = SL.features(s, b, drop)
        if F is None:
            print("no features:", rel)
            continue
        k = SL.truth_k(F, sec, tol)
        t = E.find_section(s, b, d, drop)
        E.SECTION_SEEN.pop(str(s), None)
        bar = float(np.median(np.diff(b))) * E.bar_len(s)
        rows.append({"rel": rel, "k": k, "sec_bars": round((sec - drop) / bar, 2), "today": t, "today_hit": t is not None and abs(t - sec) <= tol,
                     "today_bar": t is not None and abs(t - sec) <= bar * 1.05, "sec": sec, "tol": tol, "bar": bar})
        items.append((F, k))
    except Exception as e:  # noqa: BLE001
        print("skip", rel, e)

n = len(rows)
loo = 0
for i, r in enumerate(rows):
    w, _ = SL.fit([it for j, it in enumerate(items) if j != i], SL.START)  # not DEFAULT: it was fitted on these songs
    kp = SL.pick(items[i][0], w["w"])
    r["loo_k"] = kp
    r["loo_hit"] = kp is not None and kp == r["k"]
    r["loo_bar"] = kp is not None and abs(items[i][0]["t"][kp] - r["sec"]) <= r["bar"] * 1.05
    loo += r["loo_hit"]
    print(f"{i + 1}/{n} {Path(r['rel']).name[:50]:50s} his k={r['k']} loo={kp} today={'hit' if r['today_hit'] else '-'}", flush=True)
wall, sall = SL.fit(items)
dflt = SL.score(items, SL.START["w"])
res = {"songs": n, "on_a_bar": sum(1 for r in rows if r["k"] is not None),
       "today_exact": sum(r["today_hit"] for r in rows), "today_bar": sum(r["today_bar"] for r in rows),
       "default_exact": dflt, "loo_exact": loo, "loo_bar": sum(r["loo_bar"] for r in rows),
       "fit_all_exact": sall, "weights_all": wall, "rows": rows}
print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1))
out = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if out:
    out.write_text(json.dumps(res, indent=1, default=str))
