"""What would today's Q do to the songs Andy has set? (Andy 02:39 UTC Dec 30 2026: "can we update the already set songs to
how the new tuning works and it maintain the hits aligned?")

Read-only: no notebook and no warp is written. For each Set song it builds the warp the app would make today (scanwarp, the
same count and thinning as the page's Q since Dec 28) from HIS Bar 1 (beat 0 of his saved warp) and HIS tempo, and compares
the two on the same hits:
  on the hits   of the beats with a hit within 100 ms, the share that sit within 20 ms of it (all hits / drums only)
  count         does the new warp number the beats as his does? Where it doesn't, bars and parts would be renumbered
  parts         how far the start of each part would move, in beats

Both beat lists are tried when there are two (the notebook's, and a newer one heard by relisten_beats.py hear).

  python tools/rewarp_dry.py OUT.json [--heard FOLDER] [--skip-round N] [REL ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "app"), str(Path(__file__).resolve().parent)]
import scanwarp  # noqa: E402
import warpmap  # noqa: E402
from warp_slips import at_his_level, ms  # noqa: E402
from warpmap import WarpMap  # noqa: E402

HAS, ON, GAIN = 0.100, 0.020, 0.03


def on_hits(wm, hits, one: float, end: float) -> dict:
    """How the warp's whole beats sit on the hits: share within ON of those with a hit within HAS, middle distance (ms)."""
    h = np.sort(np.asarray(hits or [], float))
    k = np.arange(np.ceil(wm.beat(one) - 1e-6), np.floor(wm.beat(end)) + 1)
    if not len(h) or not len(k):
        return {"on": None, "ms": None, "n": 0}
    t = wm.time(k)
    i = np.clip(np.searchsorted(h, t), 1, len(h) - 1) if len(h) > 1 else np.zeros(len(t), int)
    d = np.minimum(np.abs(h[i] - t), np.abs(h[i - 1] - t)) if len(h) > 1 else np.abs(h[0] - t)
    d = d[d <= HAS]
    return {"on": round(float(np.mean(d <= ON)), 3) if len(d) else None, "ms": round(1000 * float(np.median(d)), 1) if len(d) else None, "n": int(len(d))}


def compare(his: list, new: list, hits: dict, dur: float, parts=()) -> dict:
    """His warp against a new one with the same Bar 1. parts: beat numbers of his part starts."""
    H, N = WarpMap(his), WarpMap(new)
    one, end = H.time(0.0), dur - 0.5
    k = np.arange(0, np.floor(H.beat(end)) + 1)
    t = H.time(k)
    c = N.beat(t) - k
    off = np.abs(c) > 0.4
    where = [int(i) for i in np.flatnonzero(off)[:1]]
    p = [float(N.beat(H.time(b)) - b) for b in parts if 0 <= H.time(b) <= dur]
    out = {"was": on_hits(H, hits.get("ful"), one, end), "now": on_hits(N, hits.get("ful"), one, end),
           "was_drm": on_hits(H, hits.get("drm"), one, end), "now_drm": on_hits(N, hits.get("drm"), one, end),
           "off_count": round(float(off.mean()), 3), "off_from": round(float(t[where[0]]), 1) if where else None,
           "off_end": round(float(c[-1]), 2), "part_move": round(max(map(abs, p), default=0.0), 2),
           "moved_ms": round(1000 * float(np.median(np.abs(N.time(k + np.round(c)) - t))), 1), "n_was": len(his), "n_now": len(new)}
    a, b = out["was"]["on"], out["now"]["on"]
    out["verdict"] = ("counts differently" if off.mean() > 0.01 else "can't tell" if a is None or b is None
                      else "better" if b - a >= GAIN else "worse" if a - b >= GAIN else "level")
    return out


def best(rows: dict) -> str:
    """Of the warps from each beat list: the one that keeps his count, then the one that sits best on the hits."""
    return min(rows, key=lambda k: (rows[k]["off_count"] > 0.01, -(rows[k]["now"]["on"] or 0)))


def song(rel: str, heard: Path | None) -> dict:
    import engine as E
    import fills as FL
    import hits as H
    import soundfile as sf
    s, nb = E.rel_to_path(rel), E._nb()
    m, his = E.mark_of(s), (E.read_asd(s) or {}).get("markers") or []
    g, dur = nb.grid(s), sf.info(str(s)).duration
    if len(his) < 2 or g is None:
        return {"rel": rel, "verdict": "no warp or no beats"}
    his = [[float(b), float(t)] for b, t in his]
    bpm, one = warpmap.song_tempo(his), float(WarpMap(his).time(0.0))
    lists = {"notebook": (g[0], g[1])}
    f = heard and heard / (hashlib.sha1(rel.encode()).hexdigest()[:12] + ".json")
    if f and f.exists():
        n = json.loads(f.read_text()).get("new")
        if n:
            lists["heard again"] = (n["beats"], n["downs"])
    h, drm_all = H.for_warp(s, H.song_hits(s, *map(np.asarray, lists["notebook"])))
    parts = [float(p["b"]) for p in m.get("parts") or [] if p.get("b") is not None]
    rows, mks = {}, {}
    for k, (b, d) in lists.items():
        b = at_his_level(b, bpm)
        fl = [x["t"] for x in FL.find(s, np.asarray(b), np.asarray(d, float), one, one_per_kind=False)]
        mk = scanwarp.markers(b, h, one, dur, bpm, fl, E.loose_song(s, b), drm_all)
        if len(mk) >= 2:
            rows[k], mks[k] = compare(his, mk, h, dur, parts), mk
    if not rows:
        return {"rel": rel, "verdict": "no warp could be made"}
    k = best(rows)
    return {"rel": rel, "bpm": round(bpm, 2), "bar1": round(one, 3), "drop": m.get("drop"), "his_markers": len(m.get("my_markers") or []),
            "list": k, **rows[k], "markers": mks[k], "was_markers": his, "other": {x: r["verdict"] for x, r in rows.items() if x != k}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("--heard", type=Path)
    ap.add_argument("--skip-round", type=int)
    ap.add_argument("rels", nargs="*")
    a = ap.parse_args()
    import engine as E
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the index the open app is using
    skip = set()
    if a.skip_round:
        from relisten_beats import round_rels
        skip = set(round_rels(a.skip_round))
    rels = a.rels or [r for r in E.tray_map() if r not in skip and E.rel_to_path(r).is_file() and E.mark_of(E.rel_to_path(r)).get("locked")]
    got = []
    for rel in rels:
        try:
            r = song(rel, a.heard)
        except Exception as e:  # noqa: BLE001  one bad song never ends the pass
            r = {"rel": rel, "verdict": "error", "error": f"{type(e).__name__}: {e}"[:200]}
        got.append(r)
        a.out.write_text(json.dumps(got, indent=1))
        x = lambda k: "-" if not r.get(k) or r[k]["on"] is None else f"{100 * r[k]['on']:.0f}"  # noqa: E731
        print(f"{r['verdict']:<18} {rel.rsplit('/', 1)[-1]} | {r.get('bpm')} | hits {x('was')} -> {x('now')} | drums {x('was_drm')} -> {x('now_drm')} | "
              + (f"off from {ms(r['off_from'])}, {r['off_end']:+} at the end | " if r.get("off_from") is not None else "")
              + (f"parts {r['part_move']} | markers {r['n_was']} -> {r['n_now']} | {r['list']}" if "n_was" in r else r.get("error", "")), flush=True)
    n: dict = {}
    for r in got:
        n[r["verdict"]] = n.get(r["verdict"], 0) + 1
    print(json.dumps(n))


if __name__ == "__main__":
    main()
