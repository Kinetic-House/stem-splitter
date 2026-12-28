"""How good are the warp markers Scan would set (app/scanwarp.py)? Scored against the warps on Andy's checked songs.

Read-only and audio-free: it works on tools/scan_score.py's rows and writes nothing back. Two questions per song:
  markers    given HIS tempo and Bar 1, how far does each beat land from where his own warp puts it?
  whole      with SCAN'S tempo, Bar 1 and markers (what a library run would write), does the song land like his?
A song is right when 9 beats in 10 land within 30 ms of his (drift Andy lets pass, driftMs) and keep his count.
"straight" is the same tempo and Bar 1 with no markers. Caution: most of his warps began as the page's Q
markers on the same hits, so "right" is partly the app agreeing with itself.

  python tools/warp_score.py SCORE.json[.gz] [--body body.json[.gz] --clues clues.json[.gz]] [--out OUT.json]
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "app")]
import scanwarp  # noqa: E402
import sure as SU  # noqa: E402
import timing_board as TB  # noqa: E402
from warpmap import WarpMap  # noqa: E402

NEAR, SHARE, FULL = 0.030, 0.90, 400  # scan_score keeps the first 400 of his markers


def load(p):
    return json.load(gzip.open(p) if str(p).endswith(".gz") else open(p))


def is_loose(row: dict) -> bool:
    """engine.loose_song from the row alone (a Drums stem that is only bleed can't be told here)."""
    g = np.diff(np.asarray(row["beats"], float))
    return (row.get("firsts") or {}).get("drm") is None and len(g) >= 16 and float(np.std(g) / np.median(g)) > 0.08


def warp(row: dict, bar1: float, bpm: float) -> list:
    return scanwarp.markers(row["beats"], {"ful": row.get("band_hits"), "drm": row.get("drm_hits")}, bar1, row["dur"],
                            bpm, loose=is_loose(row))


def newest(row: dict, clues: dict) -> tuple[dict, float | None]:
    """The song as today's Scan leaves it (engine._finish_heard, sure_of): tempo inside the fence, Bar 1 off a snare beat."""
    b, d, _ = SU.fence_grid(row["beats"], row["downs"])
    one, c = row.get("scan_bar1_now"), clues.get(row["rel"]) or {}
    if one is not None and len(b) == len(row["beats"]):
        i = int(np.argmin(np.abs(np.asarray(b) - one))) + SU.snare_shift(b, one, c.get("kick"), c.get("crack"))
        if abs(b[min(max(i, 0), len(b) - 1)] - one) > 0.15 and 0 <= i < len(b):
            one = float(b[i])
    return {**row, "beats": [float(x) for x in b]}, one


def straight(row: dict, bar1: float, bpm: float) -> list:
    return [[0.0, bar1], [(row["dur"] - bar1) * bpm / 60, row["dur"]]]


def judge(row: dict, mk: list) -> dict | None:
    """The warp mk against his, beat by beat from his Bar 1: {"near": share within 30 ms, "med", "p90" (ms), "ok"}."""
    his = sorted((float(b), float(t)) for b, t in row.get("asd_markers") or [])
    if len(mk) < 2 or len(his) < 2 or any(z[1] <= a[1] for a, z in zip(his, his[1:])):
        return None
    end = his[-1][1] if len(his) >= FULL else row["dur"] - 1
    H, M = WarpMap(his), WarpMap(mk)
    k = np.arange(0, np.floor(H.beat(end)) + 1)
    if len(k) < 16:
        return None
    t = H.time(k + np.round(H.beat(row["his_drop"])))  # his beats are his map's whole numbers; the saved Bar 1 can lag it
    e = np.abs(M.time(np.round(M.beat(t))) - t)  # the nearest beat of mk; one that counts wrongly shows as slipped
    shift = M.beat(t) - k
    slip = np.abs(shift - np.median(np.round(shift)))  # against the count most of the song is on, not its first beat
    return {"near": float(np.mean(e <= NEAR)), "med": float(np.median(e) * 1000), "p90": float(np.percentile(e, 90) * 1000),
            "slipped": float(np.mean(slip > 0.5)), "ok": bool(np.mean((e <= NEAR) & (slip <= 0.5)) >= SHARE)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("--body")
    ap.add_argument("--clues")
    ap.add_argument("--out")
    a = ap.parse_args()
    d = load(a.score)
    sure, clues = {}, {}
    if a.body and a.clues:
        import sure_score as SS
        body, clues = load(a.body), load(a.clues)
        for r in d["rows"]:
            sure[r["rel"]] = SS.judge(TB.fenced(r), body, clues)
    got, left = [], {"no Bar 1 or warp from him": 0, "Scan's tempo is not his": 0}
    for r0 in d["rows"]:
        r = TB.fenced(r0)
        ht, st = TB.his_tempo(r), TB.tempo_of(r["beats"])
        if r.get("his_drop") is None or not ht or not st or judge(r, straight(r, r["his_drop"], ht)) is None:
            left["no Bar 1 or warp from him"] += 1
            continue
        row = {"rel": r["rel"], "kind": TB.kind_of(r), "set": r.get("set"), "tempo_ok": abs(st / ht - 1) <= TB.TEMPO_TOL}
        mk = warp(r, r["his_drop"], ht)
        his = [m for m in r["asd_markers"] if 0 < m[1] < r["dur"] - 0.1]
        row.update(n_his=len(his), n_scan=len(mk) - 2, markers=judge(r, mk), straight=judge(r, straight(r, r["his_drop"], ht)))
        v = sure.get(r["rel"])
        if v:
            row["sure"] = bool(v.get("sure"))
            row["one_ok"] = v.get("one")
        n, b1 = newest(r, clues)
        t = scanwarp.tempo(n["beats"], b1) if b1 is not None else None
        row["whole"] = judge(r, warp(n, b1, t)) if t else None
        row["on_hits"] = round(scanwarp.on_hits(n["beats"], {"ful": r.get("band_hits")}, b1), 3) if t else 0.0
        left["Scan's tempo is not his"] += not row["tempo_ok"]
        got.append(row)
    print(left)

    def line(name, rows, keys=("straight", "markers", "whole")):
        s = f"{name:<26}{len(rows):>4}"
        for k in keys:
            q = [x[k] for x in rows if x.get(k)]
            s += f" | {k} {sum(x['ok'] for x in q):>3}/{len(q):<3} near {100 * np.mean([x['near'] for x in q]):3.0f}%" if q else f" | {k} -"
        print(s)
    fit = [x for x in got if x["tempo_ok"]]
    line("tempo right", fit)
    for k in TB.KINDS:
        q = [x for x in fit if x["kind"] == k]
        if q:
            line("  " + k, q)
    line("he set", [x for x in fit if x["set"]])
    if sure:
        line("sure (all)", [x for x in got if x.get("sure")])
        line("sure, drums or intro", [x for x in got if x.get("sure") and x["kind"] in ("drums", "long intro")])
        line("sure, markers trusted", [x for x in got if x.get("sure") and x["on_hits"] >= scanwarp.TRUST])
        line("sure, markers doubtful", [x for x in got if x.get("sure") and x["on_hits"] < scanwarp.TRUST])
    if a.out:
        Path(a.out).write_text(json.dumps({"rows": got, "left": left}, indent=1))


if __name__ == "__main__":
    main()
