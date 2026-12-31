#!/usr/bin/env python3
"""Each of Scan's Bar 1 rules scored alone (Andy's card Dec 27: a rule that doesn't raise the score is removed).

Two steps. On the Mac (reads audio, writes only its own JSON):
    python tools/rule_score.py listen SCORE.json --out rules.json
For every song in SCORE.json (tools/scan_score.py) it asks engine.scan_bar1 for Bar 1 with all rules on, with each rule
left out in turn, and with all of them out (his Dec 28 rule: the first 1 where music plays). Anywhere, in seconds:
    python tools/rule_score.py score SCORE.json rules.json
(Dec 28 run, 200 songs, his exact Bar 1: all rules 119; without drums-come-in 81; without soft drums 113; without
strum 116; without the vocal-stem band rule 119, so that rule was removed; snap moves under 0.07 s, not measurable.)
prints, per variant, on how many songs Scan's bar lines from that Bar 1 are his (timing_board.why), and which songs
each rule fixes or breaks.
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = ("strum", "soft_drums", "drums_in", "snap", "swell")
SAYS = {"strum": "no drums: first strong strum", "soft_drums": "soft drums judged on their own level",
        "drums_in": "Bar 1 where the drums come in", "snap": "land on the nearest hit",
        "swell": "off a noise swell, onto the drum right after it"}


def variants():
    return [("all rules", ())] + [(f"without: {SAYS[r]}", (r,)) for r in RULES] + [("no rules (first 1 with music)", RULES)]


def listen(score: Path, out: Path, limit: int = 0):
    sys.path.insert(0, str(HERE.parent / "app"))
    import engine as E
    rows = json.loads(score.read_text())["rows"]
    res, errs = {}, {}
    for i, r in enumerate(rows[:limit or None]):
        song = E.rel_to_path(r["rel"])
        if not song.exists():
            errs[r["rel"]] = "gone"
            continue
        got = {}
        for name, skip in variants():
            try:
                t = E.scan_bar1(song, r["beats"], r["downs"], hits=r.get("band_hits") or None, skip=skip)
                got[name] = None if t is None else round(float(t), 4)
            except Exception as e:  # noqa: BLE001
                errs[r["rel"]] = f"{name}: {e}"[:200]
        res[r["rel"]] = got
        if i % 20 == 0:
            print(f"{i + 1}/{len(rows)}", flush=True)
    out.write_text(json.dumps({"bar1": res, "errors": errs}))
    print(f"{len(res)} songs, {len(errs)} errors -> {out}")


def score(score: Path, rules: Path):
    sys.path.insert(0, str(HERE))
    import timing_board as T
    rows = {r["rel"]: T.fenced(r) for r in json.loads(score.read_text())["rows"]}
    got = json.loads(rules.read_text())["bar1"]
    right = {}
    for name, _ in variants():
        ok = set()
        for rel, g in got.items():
            r = rows.get(rel)
            if r is None or g.get(name) is None or r.get("his_drop") is None:
                continue
            if T.why(r, r["beats"], r["downs"], g[name]) is None:
                ok.add(rel)
        right[name] = ok
    base = right["all rules"]
    n = sum(1 for rel in got if rel in rows and rows[rel].get("his_drop") is not None)
    print(f"Bar lines from Scan's Bar 1 are his, of {n} songs\n")
    for name, _ in variants():
        ok = right[name]
        fixed, broke = sorted(ok - base), sorted(base - ok)
        print(f"{len(ok):4d}  {name}" + ("" if name == "all rules" else f"   (leaving it out fixes {len(fixed)}, breaks {len(broke)})"))
        for tag, rels in (("  + ", fixed), ("  - ", broke)):
            for rel in rels[:12]:
                print(tag + Path(rel).name[:70])
    return {k: len(v) for k, v in right.items()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("listen", "score"))
    ap.add_argument("score")
    ap.add_argument("rules", nargs="?")
    ap.add_argument("--out", default="rules.json")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    if a.step == "listen":
        listen(Path(a.score), Path(a.out), a.limit)
    else:
        score(Path(a.score), Path(a.rules))
