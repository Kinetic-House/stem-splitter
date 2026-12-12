"""Andy's marked test songs: today's groove finder alone vs the three-way vote (read-only; hear cache only).

usage: python tools/eval_votes.py "<folder>" ["<folder>" ...]   (repo root, warp venv)"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

T20 = json.loads((Path(__file__).parent / "data" / "app-test-20-truths.json").read_text())
tot = {"groove": 0, "vote": 0, "n": 0}
piles = {}
for folder in map(Path, sys.argv[1:]):
    for s in sorted(p for p in folder.iterdir() if p.suffix.lower() in (".flac", ".wav") and not p.name.startswith("._")
                    and not any(p.stem.endswith(f"({t})") for t in ("drm", "ton", "vox", "fill", "tonA", "tonB", "perc"))):
        truth = T20.get(s.name, {}).get("drop")
        if truth is None:
            truth = next((v for k, v in E.TEST_DROPS.items() if k.lower() in s.name.lower()), None)
        try:
            b, d, _ = E.beats_for(s)
            b, d = np.asarray(b, float), np.asarray(d, float)
            t, how, _ = E.suggest_drop(s, b, d)
            seen = E.DROP_SEEN.get(str(s), {})
            seen["vocal"] = E.vocal_drop(s, b, d)
            v = E.vote_drop(t, seen, b)
            sec = E.find_section(s, b, d, v)
            pile = E.drop_pile(s, b, v, how, [], sec)
        except Exception as e:  # noqa: BLE001
            print(f"{s.name[:44]:44s} skipped: {e}")
            continue
        piles[pile["pile"]] = piles.get(pile["pile"], 0) + 1
        tol = min(0.15, 0.33 * float(np.median(np.diff(b))))
        line = f"{s.name[:44]:44s} groove={t:7.2f} vote={v:7.2f} "
        line += f"g={seen.get('groove')} d={seen.get('density')} v={seen.get('vocal')} | {pile['pile']}: {'; '.join(pile['pile_why'])}"
        if truth is not None:
            tot["n"] += 1
            tot["groove"] += abs(t - truth) <= tol
            tot["vote"] += abs(v - truth) <= tol
            line = f"truth={truth:7.2f} " + line + ("" if abs(v - truth) <= tol else f"  VOTE OFF {v - truth:+.2f}")
        print(line)
print(f"Drops right: groove finder {tot['groove']}/{tot['n']}, vote {tot['vote']}/{tot['n']}; piles {piles}")
