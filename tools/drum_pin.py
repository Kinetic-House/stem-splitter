"""Warp a song to the hits in its Drums stem (Andy Dec 31 2026, on six old Set songs: "use the drums stem hits to warp in",
"answer using the drums hits the band is using the tambouring to keep timing").

Scan's and Q's usual markers sit on the band's average timing (hand.js THIN_AVG, his pick of Dec 26), with one marker on a
hit every 16 beats. Here every marker is a real hit of the Drums stem, at the moment the sound starts in the audio, and
every beat a drum plays on lies within TOL of the grid. The beat count is that of the warp it starts from; it is never
taken from the drums, so bars and parts keep their numbers.

  python tools/drum_pin.py OUT.json REL ... [--tol MS]     reads only; OUT.json fits tools/put_warp.py

What happens where no drum plays on 8 beats or more: the markers of the starting warp stay there. Before Bar 1: his markers stay.
"""
from __future__ import annotations

import argparse
import bisect
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
from warpmap import WarpMap  # noqa: E402

WINDOWS = (0.09, 0.06, 0.045)  # s around where the beat is expected; it closes in as the drift is learned
SIDE = 4       # beats either side that say how far the drums are off here
TOL = 0.005    # s: a drum hit on a beat may lie this far off the line between two markers
GAP = 8        # beats with no drum hit: the drums are out
MOST = 0.12    # a beat this much shorter or longer than the starting warp's there: the hit isn't this beat's


def attack(x, sr: int, t: float, back: float = 0.045, on: float = 0.03) -> float:
    """Where the sound of the hit at t starts: the first ms that rises over a quarter of the way to the hit's peak."""
    a = max(0, int((t - back) * sr))
    w = max(1, sr // 1000)
    seg = np.abs(x[a:int((t + on) * sr)])
    n = len(seg) // w
    if n < 20:
        return t
    env = seg[:n * w].reshape(n, w).max(1)
    p = int(np.argmax(env))
    low = float(np.median(env[:10]))
    if env[p] < 2 * low + 1e-4:
        return t
    i = p
    while i > 0 and env[i - 1] > low + 0.25 * (env[p] - low):
        i -= 1
    return a / sr + i * w / sr


def pins(ref: WarpMap, hits, end: float, main=()) -> dict:
    """{beat: seconds}: the drum hit each whole beat from Bar 1 belongs to. main: the kicks and snares among the hits;
    one of them within the window wins over a hat or tambourine nearer by."""
    H, M = sorted(map(float, hits)), sorted(map(float, main))
    k = np.arange(1, int(np.floor(ref.beat(end) + 1e-6)) + 1)
    t0 = ref.time(k.astype(float))
    lean, got = np.zeros(len(k)), {}
    for w in WINDOWS:
        got = {}
        for i, e in enumerate(t0 + lean):
            for L in (M, H):
                a, z = bisect.bisect_left(L, e - w), bisect.bisect_right(L, e + w)
                if z > a:
                    got[i] = min(L[a:z], key=lambda t: abs(t - e))
                    break
        idx = np.array(sorted(got), int)
        if not len(idx):
            return {}
        off = np.array([got[i] - t0[i] for i in idx])
        far = np.empty(len(k))
        for i in range(len(k)):
            near = off[np.abs(idx - i) <= SIDE]
            far[i] = np.median(near) if len(near) else np.nan
        ok = ~np.isnan(far)
        lean = np.interp(np.arange(len(k)), np.flatnonzero(ok), far[ok])
    out, last = {}, (0.0, float(ref.time(0.0)))
    for i in sorted(got):
        b, t = float(k[i]), got[i]
        want = t0[i] - float(ref.time(last[0]))
        if t <= last[1] or abs((t - last[1]) / want - 1) > MOST:
            continue
        out[b] = t
        last = (b, t)
    return out


def needed(pts: list, tol: float = TOL) -> list:
    """The fewest of the pinned hits that keep every other one within tol of the line. None is moved."""
    keep, todo = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while todo:
        a, z = todo.pop()
        if z - a < 2:
            continue
        s = (pts[z][1] - pts[a][1]) / (pts[z][0] - pts[a][0])
        e = [abs(pts[i][1] - pts[a][1] - (pts[i][0] - pts[a][0]) * s) for i in range(a + 1, z)]
        if max(e) > tol:
            w = a + 1 + int(np.argmax(e))
            keep.add(w)
            todo += [(a, w), (w, z)]
    return [pts[i] for i in sorted(keep)]


def warp(ref: list, saved: list, hits, dur: float, main=(), tol: float = TOL) -> list:
    """The whole warp: saved's own markers up to Bar 1, the drum hits after it, ref's markers where the drums are out."""
    R, S = WarpMap(ref), WarpMap(saved)
    one = float(S.time(0.0))
    got = pins(R, hits, dur - 0.05, main)
    if not got:
        return []
    pts = [[0.0, one]] + [[b, got[b]] for b in sorted(got)]
    out = [pts[0]]
    run = [pts[0]]
    for p, q in zip(pts, pts[1:]):
        if q[0] - p[0] >= GAP:
            out += needed(run, tol)[1:]
            lean = lambda b: np.interp(b, [p[0], q[0]], [p[1] - float(R.time(p[0])), q[1] - float(R.time(q[0]))])  # noqa: B023
            out += [[b, t + float(lean(b))] for b, t in ref if p[0] + 1 < b < q[0] - 1] + [q]
            run = [q]
        else:
            run.append(q)
    out += needed(run, tol)[1:]
    b, t = out[-1]
    late = t - float(R.time(b))
    out += [[x, y + late] for x, y in ref if x > b + 1 and t < y + late < dur - 0.05]
    b, t = out[-1]
    beat = (float(R.time(R.beat(dur))) - float(R.time(R.beat(dur) - 4))) / 4
    if t < dur - 0.05:
        out.append([b + (dur - t) / beat, dur])
    return [[float(x), float(y)] for x, y in saved if x < -1e-6] + [[round(x, 4), round(y, 4)] for x, y in out]


def score(mk: list, hits, one: float, sec: float = 20.0) -> list:
    """Every `sec` seconds: [from, beats with a drum hit within 90 ms, share of those within 10 ms, within 20 ms, middle offset ms,
    share of ALL drum hits within 20 ms of a 16th or a triplet 8th]. Hits are the drums' own, no listener in it."""
    W, H = WarpMap(mk), np.sort(np.asarray(hits, float))
    out = []
    for a in np.arange(max(one, 0), H[-1] if len(H) else 0, sec):
        k = np.arange(np.ceil(W.beat(a) - 1e-6), np.ceil(W.beat(a + sec) - 1e-6))
        t = W.time(k)
        j = np.clip(np.searchsorted(H, t), 1, len(H) - 1)
        d = np.where(np.abs(H[j] - t) < np.abs(H[j - 1] - t), H[j] - t, H[j - 1] - t)
        d = d[np.abs(d) <= 0.09]
        h = H[(H >= a) & (H < a + sec)]
        b, spb = W.beat(h), sec / max(1e-6, float(W.beat(a + sec) - W.beat(a)))
        g = np.min([np.abs(b * n - np.round(b * n)) / n for n in (4, 3)], axis=0) * spb if len(h) else np.array([])
        out.append([round(float(a), 1), len(d), *([round(float(np.mean(np.abs(d) <= x)), 2) for x in (0.01, 0.02)] if len(d) else [None, None]),
                    round(1000 * float(np.median(d))) if len(d) else None, round(float(np.mean(g <= 0.02)), 2) if len(g) else None])
    return out


def song(rel: str, tol: float) -> dict:
    import drift_run as DR
    import engine as E
    import hits as HI
    import soundfile as sf
    from warpmap import song_tempo
    s = E.rel_to_path(rel)
    saved = sorted([float(b), float(t)] for b, t in (E.read_asd(s) or {}).get("markers") or [])
    kinds, m = HI.drum_kinds(s) or {}, E.mark_of(s) or {}
    x, sr = sf.read(str(E.stem_path(s, "drm")), dtype="float32", always_2d=True)
    x, dur = x.mean(1), sf.info(str(s)).duration
    at = {t: attack(x, sr, t) for v in kinds.values() for t in v}
    hits, main = sorted(at.values()), sorted(at[t] for k in ("kick", "snare") for t in kinds.get(k, []))
    S, one = WarpMap(saved), float(WarpMap(saved).time(0.0))
    got = DR.hear(rel)
    heard = DR.look({**got, "bar1": one}).get("markers") or []
    parts = [float(p["b"]) for p in m.get("parts") or [] if p.get("b") is not None]
    rows = {}
    for name, ref in {"saved": saved, "heard": heard}.items():
        if len(ref) < 2:
            continue
        mk = warp(ref, saved, hits, dur, main, tol)
        if len(mk) < 2:
            continue
        N, k = WarpMap(mk), np.arange(0, np.floor(S.beat(dur - 1)))
        slip = N.beat(S.time(k)) - k
        r = np.diff([t for _, t in mk]) / np.diff([b for b, _ in mk]) * song_tempo(saved) / 60
        whole = [i for i, (b, _) in enumerate(mk) if b >= 0][:-1]
        rows[name] = {"markers": mk, "count_same": bool(np.all(np.abs(slip) < 0.35)), "slip_from": next((round(float(S.time(i))) for i, v in zip(k, slip) if abs(v) >= 0.35), None),
                      "parts_ms": [[p, round(1000 * float(N.time(p) - S.time(p)))] for p in parts], "score": score(mk, hits, one), "on_hits": sum(min(abs(t - h) for h in hits) < 1e-3 for _, t in (mk[i] for i in whole)),
                      "stretch": [round(float(r[whole].min()), 3), round(float(r[whole].max()), 3)] if whole else None}
    lag = [1000 * (t - a) for t, a in at.items()]
    return {"rel": rel, "bar1": round(one, 4), "bpm": round(song_tempo(saved), 3), "was": saved, "hits": {k: len(v) for k, v in kinds.items()}, "hit_lag_ms": [round(float(q), 1) for q in np.percentile(lag, (10, 50, 90))] if lag else None,
            "saved_score": score(saved, hits, one), "from": rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("rel", nargs="+")
    ap.add_argument("--tol", type=float, default=1000 * TOL)
    a = ap.parse_args(argv)
    out = []
    for rel in a.rel:
        r = song(rel, a.tol / 1000)
        ok = [k for k, v in r["from"].items() if v["count_same"]]
        good = lambda k: sum((q[1] or 0) * (q[3] or 0) for q in r["from"][k]["score"])  # noqa: B023,E731
        r["pick"] = max(ok, key=good) if ok else None
        if r["pick"]:
            r["fix"] = r["from"][r["pick"]]["markers"]
        out.append(r)
        print(f"\n{rel}\n  tempo {r['bpm']}, Bar 1 {r['bar1']}, hits {r['hits']}, hit time after the sound starts {r['hit_lag_ms']} ms, pick {r['pick']}")
        print("  from s: beats with a drum, within 10 ms, 20 ms, middle ms, all hits on a 16th or triplet")
        for k, sc in [("NOW", r["saved_score"])] + [(k, v["score"]) for k, v in r["from"].items()]:
            v = r["from"].get(k)
            print(f"  {k}" + (f": {len(v['markers'])} markers, {v['on_hits']} on a hit, count same {v['count_same']} (from {v['slip_from']} s), stretch {v['stretch']}, parts {v['parts_ms']}" if v else f": {len(r['was'])} markers"))
            for q in sc:
                print("    ", *q)
    a.out.write_text(json.dumps(out))


if __name__ == "__main__":
    main()
