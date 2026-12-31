"""Warp a song to the hits in its Drums stem (Andy Dec 31 2026, on six old Set songs: "use the drums stem hits to warp in",
"answer using the drums hits the band is using the tambouring to keep timing").

Scan's and Q's usual markers sit on the band's average timing (hand.js THIN_AVG, his pick of Dec 26), with one marker on a
hit every 16 beats. Here every marker is a real hit of the Drums stem, at the moment the sound starts in the audio, and
every beat a drum plays on lies within TOL of the grid (LOOSE where the drummer's own wobble would make the playback jerk). The beat count is that of the warp it starts from; it is never
taken from the drums, so bars and parts keep their numbers.

  python tools/drum_pin.py OUT.json REL ... [--tol MS] [--lead tambourine] [--lone MS]     reads only; OUT.json fits tools/put_warp.py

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
from warpmap import WarpMap, song_tempo  # noqa: E402

WINDOWS = (0.09, 0.06, 0.045)  # s around where the beat is expected; it closes in as the drift is learned
SIDE = 4       # beats either side that say how far the drums are off here
TOL = 0.005    # s: a drum hit on a beat may lie this far off the line between two markers
LOOSE = 0.012  # s: ... or this far, where a marker less keeps the playback from jerking
LONE = 0.025   # s: a hit this far off the line between the hits beside it is a push, a flam or a fill, not the beat
JERK = 0.05    # the speed of two neighbouring stretches may differ this much before a marker is worth dropping
STEEP = 0.12   # in a stretch without drums, a marker that bends the speed this much more than the starting warp does there goes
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


def pins(ref: WarpMap, hits, end: float, main=(), lone: float = LONE) -> dict:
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
    for _ in range(len(out)):  # the furthest lone hit first: another drum hit on the line takes its place, or it goes
        bs = sorted(out)
        line = [out[a] + (out[c] - out[a]) * (b - a) / (c - a) for a, b, c in zip(bs, bs[1:], bs[2:]) if c - a <= GAP]
        mid = [b for a, b, c in zip(bs, bs[1:], bs[2:]) if c - a <= GAP]
        e = [abs(out[b] - x) for b, x in zip(mid, line)]
        if not e or max(e) <= lone:
            break
        n = int(np.argmax(e))
        near = [t for t in H[bisect.bisect_left(H, line[n] - TOL * 2):bisect.bisect_right(H, line[n] + TOL * 2)]]
        if near:
            out[mid[n]] = min(near, key=lambda t: abs(t - line[n]))
        else:
            del out[mid[n]]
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
    keep = sorted(keep)
    speed = lambda a, z: (pts[z][1] - pts[a][1]) / (pts[z][0] - pts[a][0])
    while len(keep) > 2:  # the worst jerk first, while every hit stays within LOOSE
        jerk = [(abs(speed(b, c) / speed(a, b) - 1), n) for n, (a, b, c) in enumerate(zip(keep, keep[1:], keep[2:]), 1)]
        for j, n in sorted(jerk, reverse=True):
            a, z = keep[n - 1], keep[n + 1]
            if j <= JERK:
                return [pts[i] for i in keep]
            if all(abs(pts[i][1] - pts[a][1] - (pts[i][0] - pts[a][0]) * speed(a, z)) <= max(LOOSE, tol) for i in range(a + 1, z)):
                keep.pop(n)
                break
        else:
            break
    return [pts[i] for i in keep]


def warp(ref: list, saved: list, hits, dur: float, main=(), tol: float = TOL, one: float | None = None, lone: float = LONE) -> list:
    """The whole warp: saved's own markers up to Bar 1, the drum hits after it, ref's markers where the drums are out."""
    R, S = WarpMap(ref), WarpMap(saved)
    one = float(S.time(0.0)) if one is None else one
    got = pins(R, hits, dur - 0.05, main, lone)
    if not got:
        return []
    pts = [[0.0, one]] + [[b, got[b]] for b in sorted(got)]
    out = [pts[0]]
    run = [pts[0]]
    beat = song_tempo(saved)
    beat = 60 / beat if beat else (R.t[-1] - one) / R.b[-1]
    bends = lambda a, z: abs((z[1] - a[1]) / (float(R.time(z[0])) - float(R.time(a[0]))) - 1) > STEEP
    calm = lambda new, last: [m for m in new if not bends(last, m)]
    for p, q in zip(pts, pts[1:]):
        if q[0] - p[0] >= GAP:
            out += needed(run, tol)[1:]
            lean = lambda b: np.interp(b, [p[0], q[0]], [p[1] - float(R.time(p[0])), q[1] - float(R.time(q[0]))])  # noqa: B023
            fill = calm([[b, t + float(lean(b))] for b, t in ref if p[0] + 1 < b < q[0] - 1], p)
            while fill and bends(fill[-1], q):
                fill.pop()
            out += fill + [q]
            run = [q]
        else:
            run.append(q)
    out += needed(run, tol)[1:]
    b, t = out[-1]
    late = t - float(R.time(b))
    out += calm([[x, y + late] for x, y in ref if x > b + 1 and t < y + late < dur - 0.05], out[-1])
    b, t = out[-1]
    if t < dur - 0.05:
        out.append([b + (dur - t) / beat, dur])
    before = [[float(x), float(y)] for x, y in saved if x < -1e-6]
    if not before and one > 0.05:  # nothing pinned there: the music before Bar 1 stays where it plays now
        before = [[round(float(S.beat(0.0)), 4), 0.0]]
    return before + [[round(x, 4), round(y, 4)] for x, y in out]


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


def jumps(mk: list) -> dict:
    """How much the playback speed changes from one stretch to the next: the largest, and how many are over 5%."""
    s = np.array([(z[1] - a[1]) / (z[0] - a[0]) for a, z in zip(mk, mk[1:]) if a[0] >= 0])
    j = np.abs(s[1:] / s[:-1] - 1)
    return {"max": round(float(j.max()), 3), "at": round(mk[len(mk) - len(s) + int(np.argmax(j))][1], 1), "over5": int((j > 0.05).sum()), "of": len(j)} if len(j) else {}


def song(rel: str, tol: float, lead: str = "drums", lone: float = LONE) -> dict:
    import drift_run as DR
    import engine as E
    import hits as HI
    import soundfile as sf
    s = E.rel_to_path(rel)
    saved = sorted([float(b), float(t)] for b, t in (E.read_asd(s) or {}).get("markers") or [])
    kinds, m = HI.drum_kinds(s) or {}, E.mark_of(s) or {}
    x, sr = sf.read(str(E.stem_path(s, "drm")), dtype="float32", always_2d=True)
    x, dur = x.mean(1), sf.info(str(s)).duration
    at = {t: attack(x, sr, t) for v in kinds.values() for t in v}
    first = ("other",) if lead == "tambourine" else ("kick", "snare")
    hits, main = sorted(at.values()), sorted(at[t] for k in first for t in kinds.get(k, []))
    S, one = WarpMap(saved), float(WarpMap(saved).time(0.0))
    if m.get("drop") is not None and abs(float(m["drop"]) - one) <= 0.005:  # his Bar 1, to the last digit
        one = float(m["drop"])
    got = DR.hear(rel)
    heard = DR.look({**got, "bar1": one}).get("markers") or []
    parts = [float(p["b"]) for p in m.get("parts") or [] if p.get("b") is not None]
    rows = {}
    for name, ref in {"saved": saved, "heard": heard}.items():
        if len(ref) < 2:
            continue
        mk = warp(ref, saved, hits, dur, main, tol, one, lone)
        if len(mk) < 2:
            continue
        N, k = WarpMap(mk), np.arange(0, np.floor(S.beat(dur - 1)))
        slip = N.beat(S.time(k)) - k
        r = np.diff([t for _, t in mk]) / np.diff([b for b, _ in mk]) * song_tempo(saved) / 60
        whole = [i for i, (b, _) in enumerate(mk) if b >= 0][:-1]
        rows[name] = {"markers": mk, "count_same": bool(np.all(np.abs(slip) < 0.35)), "slip_from": next((round(float(S.time(i))) for i, v in zip(k, slip) if abs(v) >= 0.35), None),
                      "parts_ms": [[p, round(1000 * float(N.time(p) - S.time(p)))] for p in parts], "score": score(mk, hits, one), "on_hits": sum(min(abs(t - h) for h in hits) < 1e-3 for _, t in (mk[i] for i in whole)),
                      "jumps": jumps(mk), "stretch": [round(float(r[whole].min()), 3), round(float(r[whole].max()), 3)] if whole else None}
    lag = [1000 * (t - a) for t, a in at.items()]
    return {"rel": rel, "bar1": round(one, 4), "bpm": round(song_tempo(saved), 3), "was": saved, "hits": {k: len(v) for k, v in kinds.items()}, "hit_lag_ms": [round(float(q), 1) for q in np.percentile(lag, (10, 50, 90))] if lag else None,
            "saved_score": score(saved, hits, one), "from": rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path)
    ap.add_argument("rel", nargs="+")
    ap.add_argument("--tol", type=float, default=1000 * TOL)
    ap.add_argument("--lead", choices=("drums", "tambourine"), default="drums", help="the sound that wins where two are near the beat")
    ap.add_argument("--lone", type=float, default=1000 * LONE, help="ms a single hit may be off the hits beside it and still be pinned")
    a = ap.parse_args(argv)
    out = []
    for rel in a.rel:
        r = song(rel, a.tol / 1000, a.lead, a.lone / 1000)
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
            print(f"  {k}" + (f": {len(v['markers'])} markers, {v['on_hits']} on a hit, count same {v['count_same']} (from {v['slip_from']} s), stretch {v['stretch']}, jumps {v['jumps']}, parts {v['parts_ms']}" if v else f": {len(r['was'])} markers"))
            for q in sc:
                print("    ", *q)
    a.out.write_text(json.dumps(out))


if __name__ == "__main__":
    main()
