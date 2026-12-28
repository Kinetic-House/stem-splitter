"""Score app/sure.py on Andy's checked songs: how often Scan is right where it says it is sure, and what the
snare-beat fix does to the 1. Reads only the data files the Mac tools wrote, so it runs anywhere in seconds.

  python tools/sure_score.py SCORE.json BODY.json CLUES.json

  SCORE   tools/scan_score.py (his answers and Scan's beats)
  BODY    tools/body_listen.py (the second listen, "mid")
  CLUES   tools/clue_listen.py (kick and snare levels on every beat)
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sure as S  # noqa: E402
import timing_board as TB  # noqa: E402


def judge(row: dict, body: dict, clues: dict) -> dict | None:
    """One song: Scan's answer, the answer with the snare-beat fix, and whether Scan is sure of it."""
    b, one = np.asarray(row.get("beats") or [], float), row.get("scan_bar1_now")
    if one is None or len(b) < 8:
        return None
    c = clues.get(row["rel"]) or {}
    step = S.snare_shift(b, one, c.get("kick"), c.get("crack"))
    i = int(np.argmin(np.abs(b - one))) + step
    i = i if 0 <= i < len(b) else i - step
    mid = (body.get(row["rel"]) or {}).get("mid") or {}
    b2 = [x for x in mid.get("beats") or [] if x >= (mid.get("cut") or 0)]
    v = S.sure(b, float(b[i]), b2, mid.get("downs") or [])
    has = row.get("his_drop") is not None
    return {"kind": TB.kind_of(row), "sure": v["sure"], "why_unsure": v["why"], "moved": step,
            "scan": TB.why(row, b, row["downs"], one) if has else "no answer",
            "fixed": TB.why(row, b, b[i % 4::4].tolist(), float(b[i])) if has else "no answer",
            "tempo_ok": bool(TB.his_tempo(row)) and abs(TB.tempo_of(b) / TB.his_tempo(row) - 1) <= TB.TEMPO_TOL}


def table(got: list) -> str:
    out = [f"{'':13}{'songs':>6}{'1 right':>9}{'tempo':>7}   |  {'sure':>5}{'1 right':>9}{'tempo':>7}   |  {'unsure':>6}{'1 right':>9}"]
    for kind in [k for k in TB.KINDS if any(g["kind"] == k for g in got)] + ["all"]:
        G = [g for g in got if kind in ("all", g["kind"])]
        A, U = [g for g in G if g["sure"]], [g for g in G if not g["sure"]]
        r = lambda X: sum(g["fixed"] is None for g in X)  # noqa: E731
        t = lambda X: sum(g["tempo_ok"] for g in X)  # noqa: E731
        out.append(f"{kind:13}{len(G):6d}{r(G):9d}{t(G):7d}   |  {len(A):5d}{r(A):9d}{t(A):7d}   |  {len(U):6d}{r(U):9d}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("body")
    ap.add_argument("clues")
    a = ap.parse_args()
    rows = [TB.fenced(r) for r in json.loads(Path(a.score).read_text())["rows"]]
    body, clues = json.loads(Path(a.body).read_text()), json.loads(Path(a.clues).read_text())
    got = [g for g in (judge(r, body, clues) for r in rows) if g]
    print(f"Scan's 1 right: {sum(g['scan'] is None for g in got)} of {len(got)}; "
          f"with the snare-beat fix: {sum(g['fixed'] is None for g in got)} "
          f"(moved {sum(g['moved'] != 0 for g in got)}, fixed {sum(bool(g['scan']) and g['fixed'] is None for g in got)}, "
          f"broke {sum(g['scan'] is None and bool(g['fixed']) for g in got)})\n")
    print(table(got))
    print("\nmisses left in the sure songs:", dict(Counter(g["fixed"] for g in got if g["sure"] and g["fixed"])))
    print("why unsure:", dict(Counter(g["why_unsure"].split(" (")[0] for g in got if not g["sure"])))


if __name__ == "__main__":
    main()
