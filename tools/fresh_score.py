#!/usr/bin/env python3
"""A fair score of today's Scan: every checked song heard afresh, nothing saved on the song.

The scoreboard (timing_board.py) scores the grids Scan saved when each song was first scanned, some of them weeks
old. This hears each checked song again the way a new scan would today (first listen, half-speed fill, the 60-190
range, songs in 3 on the big beat, Bar 1 rules, the second listen and the snare-beat fix) and keeps the result only
in its own JSON. Two steps:

    python tools/fresh_score.py listen SCORE.json --out fresh.json      # on the Mac, about 25 s a song
    python tools/fresh_score.py score SCORE.json fresh.json             # anywhere, seconds

`score` prints, by kind of song, tempo right and bar lines on his 1 for all songs and for the ones Scan calls sure.
It never calls store_beats, save_mark or any save; the only files the listening may add are the app's own per-stem
hit caches (the same ones the app writes when it hears a stem).
"""
import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def hear(E, song: Path) -> dict:
    """One song as a new scan would hear it today. Returns {"beats", "downs", "note", "time", "bar1", "sure"}."""
    import numpy as np
    import meter
    import sure as SU
    b, d, note = E._fp().song_beats(song)
    b, d, note = E.fill_half(song, np.asarray(b, float), np.asarray(d, float), note)
    b, d, fw = SU.fence_grid(b, d)
    note = f"{note}; {fw}" if fw else note
    time_sig = None
    if meter.guess(song, b, d) is not None:
        b, d, how = meter.four_grid(b, d)
        time_sig, note = meter.TRIPLE_TIMES[0], f"in 3: {how} ({note})"
    import scan_score
    firsts = {k: {"t": v} for k, v in scan_score.firsts_of(E, song).items()}
    heard = E.sure_listen(song, b, firsts)
    t = E.scan_bar1(song, b, d)
    sv = None
    if t is not None:
        t, sv = E.sure_of(b, t, heard, d)
    return {"beats": [round(float(x), 4) for x in b], "downs": [round(float(x), 4) for x in d], "note": str(note)[:200],
            "time": time_sig, "bar1": None if t is None else round(float(t), 4), "sure": sv,
            "second_error": heard.get("second_error"), "drums_error": heard.get("drums_error")}


def listen(score: Path, out: Path, limit: int = 0):
    sys.path.insert(0, str(HERE.parent / "app"))
    sys.path.insert(0, str(HERE))
    import engine as E
    fp = E._fp()
    # a new song has no tempo of his: without this the listener would be handed the answer it is scored against
    fp.TAPPED = lambda p: None
    E.song_bpm = lambda s: None
    fp.CLOUD_BEATS = lambda p: None  # heard on this Mac, as scans are today
    rows = json.loads(score.read_text())["rows"]
    res = json.loads(out.read_text())["songs"] if out.exists() else {}  # picks up where a stopped run left off
    errs, t0 = {}, time.time()
    for i, r in enumerate(rows[:limit or None]):
        if r["rel"] in res:
            continue
        song = E.rel_to_path(r["rel"])
        if not song.exists():
            errs[r["rel"]] = "gone"
            continue
        try:
            res[r["rel"]] = hear(E, song)
        except Exception as e:  # noqa: BLE001
            errs[r["rel"]] = str(e)[:200]
        if i % 5 == 0:
            out.write_text(json.dumps({"songs": res, "errors": errs}))
            print(f"{i + 1}/{len(rows)}  {time.time() - t0:.0f} s", flush=True)
    out.write_text(json.dumps({"songs": res, "errors": errs}))
    print(f"{len(res)} songs, {len(errs)} errors, {time.time() - t0:.0f} s -> {out}")


def score(score: Path, fresh: Path):
    sys.path.insert(0, str(HERE))
    import timing_board as T
    rows = {r["rel"]: T.fenced(r) for r in json.loads(score.read_text())["rows"]}
    got = json.loads(fresh.read_text())["songs"]
    tab = {}
    for rel, g in got.items():
        r = rows.get(rel)
        if r is None or not g.get("beats"):
            continue
        k = T.kind_of(r)
        ht, bpm = T.his_tempo(r), T.tempo_of(g["beats"])
        tempo = bool(ht and bpm and abs(bpm / ht - 1) <= T.TEMPO_TOL)
        one = r.get("his_drop") is not None and g.get("bar1") is not None and T.why(r, g["beats"], g["downs"], g["bar1"]) is None
        sure = bool((g.get("sure") or {}).get("sure"))
        for key in (k, "all"):
            c = tab.setdefault(key, {"n": 0, "tempo": 0, "one": 0, "sure": 0, "s_tempo": 0, "s_one": 0})
            c["n"] += 1
            c["tempo"] += tempo
            c["one"] += one
            if sure:
                c["sure"] += 1
                c["s_tempo"] += tempo
                c["s_one"] += one
    print(f"{'':14s} songs  tempo  1 right   |   sure  tempo  1 right")
    for key in list(T.KINDS) + ["all"]:
        c = tab.get(key)
        if c:
            print(f"{key:14s} {c['n']:5d}  {c['tempo']:5d}  {c['one']:7d}   |  {c['sure']:5d}  {c['s_tempo']:5d}  {c['s_one']:7d}")
    return tab


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("listen", "score"))
    ap.add_argument("score")
    ap.add_argument("fresh", nargs="?")
    ap.add_argument("--out", default="fresh.json")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    if a.step == "listen":
        listen(Path(a.score), Path(a.out), a.limit)
    else:
        score(Path(a.score), Path(a.fresh))
