"""Which way of placing warp markers comes nearest to Andy's own grid on songs with no drums? (Andy Dec 28: "Work on the grid")

Read-only. Each song keeps HIS tempo and Bar 1, so only the grid is scored: how far every beat lands from where his saved
warp puts it. The ways are lists of [beat, seconds] made from the listener's first beats, moved onto the notes in
different ways. "counted" also needs the beat to have his number, so a slipped beat never passes as near.

  python tools/nodrum_grid.py [--run ID ...] [--out OUT.json] [--rows ROWS.json] [REL ...]
  python tools/nodrum_grid.py --rows ROWS.json          (score again from the saved rows, no songs read)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "app")]
import scanwarp  # noqa: E402
import steady  # noqa: E402
from warp_slips import at_his_level  # noqa: E402
from warpmap import WarpMap  # noqa: E402


def numbered(beats, bar1: float, main: float) -> np.ndarray:
    """[[beat number from Bar 1, seconds]]: the listener's count, a gap of two beats counted as two."""
    return np.array([[0.0, bar1]] + scanwarp._count([float(t) for t in beats], [], bar1, main, []))


def smooth(p: np.ndarray, reach: int, his_first: bool = True) -> np.ndarray:
    """Each beat on the straight line through its neighbours up to `reach` beats away."""
    out = p.copy()
    for i in range(1 if his_first else 0, len(p)):
        w = p[np.abs(p[:, 0] - p[i, 0]) <= reach]
        if len(w) >= 3:
            out[i, 1] = np.polyval(np.polyfit(w[:, 0] - p[i, 0], w[:, 1], 1), 0)
    return out


def snap(p: np.ndarray, hits, reach: float) -> np.ndarray:
    out, h = p.copy(), np.asarray(sorted(hits), float)
    if len(h):
        for i in range(1, len(p)):
            t = h[np.argmin(np.abs(h - p[i, 1]))]
            if abs(t - p[i, 1]) <= reach:
                out[i, 1] = t
    return out


def follow(p: np.ndarray, hits, reach: float = 0.09, stay: float = 0.05, even: float = 0.03, miss: float = 1.0) -> np.ndarray:
    """The best whole path through the song: each beat goes on a note near it or stays where it was heard (cost `miss`),
    and the path pays for leaving the heard beat (per `stay` s) and for a jump in beat length (per `even` s)."""
    h = np.asarray(sorted(hits), float)
    cand = [[(p[0, 1], 0.0)]]
    for _, t in p[1:]:
        near = h[np.abs(h - t) <= reach] if len(h) else []
        cand.append([(float(t), miss)] + [(float(x), ((x - t) / stay) ** 2) for x in near])
    step = np.diff(p[:, 1])  # the heard gap: only the change against it is paid for
    cost, back = [np.array([c for _, c in cand[0]])], []
    for i in range(1, len(p)):
        a, z = np.array([t for t, _ in cand[i - 1]]), np.array([t for t, _ in cand[i]])
        lo, hi = max(0, i - 5), min(len(step), i + 4)
        gap = float(np.median(step[lo:hi] / np.diff(p[:, 0])[lo:hi])) * (p[i, 0] - p[i - 1, 0])
        J = cost[-1][:, None] + ((z[None] - a[:, None] - gap) / even) ** 2
        back.append(np.argmin(J, 0))
        cost.append(J[back[-1], np.arange(len(z))] + np.array([c for _, c in cand[i]]))
    k = int(np.argmin(cost[-1]))
    out = p.copy()
    for i in range(len(p) - 1, 0, -1):
        out[i, 1] = cand[i][k][0]
        k = int(back[i - 1][k])
    return out


def lean(p: np.ndarray, hits, reach: float = 0.06) -> np.ndarray:
    """All beats moved by the one amount the notes sit early or late of them."""
    h, out = np.asarray(sorted(hits), float), p.copy()
    if len(h):
        d = np.array([h[np.argmin(np.abs(h - t))] - t for t in p[1:, 1]])
        d = d[np.abs(d) <= reach]
        if len(d) >= 16:
            out[1:, 1] += np.median(d)
    return out


def every(p: np.ndarray, n: int) -> np.ndarray:
    return p[p[:, 0] % n == 0]


def ways(r: dict) -> dict:
    main = 60 / r["bpm"]
    b = at_his_level(r["beats"], r["bpm"])
    p = numbered(b, r["bar1"], main)
    ful, ton, raw = r["ful"], r["ton"], r["raw"]
    out = {"straight": np.array([[0.0, r["bar1"]]]),
           "today": np.array(scanwarp.markers(b, {"ful": ful, "drm": r["drm"]}, r["bar1"], r["dur"], r["bpm"], loose=r["loose"])),
           "today + steady": np.array(scanwarp.markers(b, {"ful": ful, "drm": r["drm"]}, r["bar1"], r["dur"], r["bpm"], loose=r["loose"], notes=raw)),
           "heard, each beat": p, "heard, each 2": every(p, 2), "heard, each bar": every(p, 4),
           "heard, smooth 2": smooth(p, 2), "heard, smooth 4": smooth(p, 4), "heard, lean": lean(p, raw),
           "snap 40 ful": snap(p, ful, 0.04), "snap 40 raw": snap(p, raw, 0.04), "snap 70 raw": snap(p, raw, 0.07),
           "snap 40, smooth 2": smooth(snap(p, raw, 0.04), 2),
           "follow ful": follow(p, ful), "follow ton": follow(p, ton), "follow raw": follow(p, raw),
           "follow raw, loose": follow(p, raw, even=0.06), "follow raw, tight": follow(p, raw, even=0.015),
           "follow, smooth 1": smooth(follow(p, raw), 1), "follow, each bar": every(follow(p, raw), 4)}
    return {k: closed(v, r["dur"], main) for k, v in out.items()}


def closed(p, dur: float, main: float) -> list:
    """In order, with the end markers that hold the one tempo."""
    out: list = []
    for b, t in sorted((float(b), float(t)) for b, t in p):
        if not out or (t > out[-1][1] + 0.01 and b > out[-1][0]):
            out.append((b, t))
    if out[0][1] > 0.05:
        out.insert(0, (out[0][0] - out[0][1] / main, 0.0))
    if out[-1][1] < dur - 0.05:
        out.append((out[-1][0] + (dur - out[-1][1]) / main, dur))
    return out


def judge(mk: list, r: dict) -> dict:
    H, M = WarpMap(sorted((float(b), float(t)) for b, t in r["his"])), WarpMap(mk)
    k = np.arange(1, np.floor(H.beat(r["dur"] - 1) - H.beat(r["bar1"])) + 1)
    t = H.time(k + np.round(H.beat(r["bar1"])))
    e = np.abs(M.time(np.round(M.beat(t))) - t)
    c = np.abs(M.beat(t) - k) <= 0.5
    return {"n30": float(np.mean(e <= 0.03)), "n50": float(np.mean(e <= 0.05)), "med": float(np.median(e) * 1000),
            "counted": float(np.mean((e <= 0.05) & c)), "count": float(np.mean(c))}


def his_on_notes(r: dict) -> dict:
    """How near his own beats and markers sit to a note: the most any way that lands on notes could reach."""
    H, h = WarpMap(sorted((float(b), float(t)) for b, t in r["his"])), np.asarray(r["raw"], float)
    k = np.arange(1, np.floor(H.beat(r["dur"] - 1) - H.beat(r["bar1"])) + 1)
    t = H.time(k + np.round(H.beat(r["bar1"])))
    m = np.array([x for _, x in r["his"] if r["bar1"] < x < r["dur"] - 0.1])
    b = np.asarray(r["beats"], float)
    d = lambda a, x: np.array([x[np.argmin(np.abs(x - y))] - y for y in a]) if len(x) and len(a) else np.zeros(0)
    q = d(t, b)
    q = q[np.abs(q) <= 0.1]
    return {"beats": len(k), "markers": len(m), "his markers on a note": round(float(np.mean(np.abs(d(m, h)) <= 0.03)), 2) if len(m) else None,
            "his beats on a note": round(float(np.mean(np.abs(d(t, h)) <= 0.03)), 2), "chance": round(float(min(1, 0.06 * len(h) / r["dur"])), 2),
            "listener late ms": round(float(np.median(q)) * 1000, 1) if len(q) else None}


def ones(r: dict, mk: list) -> float | None:
    """The share of the listener's 1s from Bar 1 on that fall on the same beat of the bar in this count: when it is low, the
    count slipped or the band really moved its 1. None with under 8 of them."""
    M = WarpMap(mk)
    n = [round(float(M.beat(t))) % 4 for t in r.get("downs") or [] if t > r["bar1"] - 0.1]
    return float(np.bincount(n, minlength=4).max() / len(n)) if len(n) >= 8 else None


def show(r: dict, mk: list) -> None:
    """Where the count leaves his: the beats around it, his and the listener's, and which beat the listener's 1s fall on."""
    H, M = WarpMap(sorted((float(b), float(t)) for b, t in r["his"])), WarpMap(mk)
    k = np.arange(0, np.floor(H.beat(r["dur"] - 1) - H.beat(r["bar1"])) + 1)
    t = H.time(k + np.round(H.beat(r["bar1"])))
    off = np.round(2 * (M.beat(t) - k)) / 2
    b = np.asarray(r["beats"], float)
    for i in [0, *(np.flatnonzero(np.diff(off)) + 1)][:14]:
        lo, hi = t[max(0, i - 3)] - 0.05, t[min(len(t) - 1, i + 4)] + 0.05
        cut = lambda x: " ".join(f"{y:.2f}" for y in x if lo <= y <= hi)
        print(f"   from beat {int(k[i])} at {t[i]:.2f} s off by {off[i]:+.1f} | his {cut(t)} | heard {cut(b)} | 1s {cut(r.get('downs') or [])}")
    n = [round(float(M.beat(x))) % 4 for x in r.get("downs") or [] if x > r["bar1"] - 0.1]
    print("   the listener's 1s on beat (0 = the 1): " + "".join(map(str, n)))
    hn = [round(float(H.beat(x) - H.beat(r["bar1"]))) % 4 for x in r.get("downs") or [] if x > r["bar1"] - 0.1]
    print("   the same in his count:                 " + "".join(map(str, hn)))


def read(rel: str) -> dict | None:
    import engine as E
    import hits as H
    import notebook as nb
    import soundfile as sf
    from scan_score import scan_grid
    song = E.rel_to_path(rel)
    if not song.exists():
        return None
    m, mk, g = E.mark_of(song) or {}, (E.read_asd(song) or {}).get("markers") or [], scan_grid(nb, song)
    if len(mk) < 2 or g is None or m.get("drop") is None:
        return None
    cur = nb.grid(song)
    bpm = (E.andy_tempo(cur[2]) if cur is not None else None) or 60 / float(np.median(np.diff(g[0])))
    h = H.song_hits(song, g[0], g[1])
    r3 = lambda xs: [round(float(x), 4) for x in xs if x is not None] if xs is not None else []
    return {"rel": rel, "bpm": float(bpm), "bar1": float(m["drop"]), "dur": float(sf.info(str(song)).duration),
            "his": [[float(b), float(t)] for b, t in mk], "beats": r3(g[0]), "downs": r3(g[1]), "loose": bool(E.loose_song(song, g[0])),
            "ful": r3(h["ful"]), "ton": r3(h["ton"]), "drm": r3(h["drm"]), "raw": r3(E.stem_hits(song, "ton"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int, action="append", default=[])
    ap.add_argument("--rows")
    ap.add_argument("--show", action="append", default=[], help="print where the count leaves his, for songs with this in the name")
    ap.add_argument("--skip", action="append", default=[], help="leave out songs with this in the name")
    ap.add_argument("rels", nargs="*")
    a = ap.parse_args()
    f = Path(a.rows) if a.rows else None
    if f and f.exists() and not (a.run or a.rels):
        rows = json.loads(f.read_text())
    else:
        import testruns
        rels = list(a.rels)
        for i in a.run:
            rels += next(r for r in testruns._read()["runs"] if r["id"] == i)["rels"]
        rows = []
        for rel in dict.fromkeys(rels):
            r = read(rel)
            print(("read  " if r else "no warp, Bar 1 or listener's beats  ") + Path(rel).name, flush=True)
            rows += [r] if r else []
        if f:
            f.write_text(json.dumps(rows))
    rows = [r for r in rows if not any(s.lower() in r["rel"].lower() for s in a.skip)]
    got = {}
    for r in rows:
        mk = ways(r)
        w = {k: judge(v, r) for k, v in mk.items()}
        print(f"\n{Path(r['rel']).name[:46]}: {r['bpm']:.1f} BPM{', loose' if r['loose'] else ''}  {his_on_notes(r)}")
        for k in ("straight", "today", "today + steady", "heard, each beat", "follow raw"):
            print(f"   {k:<18}" + "  ".join(f"{n} {x:.2f}" if n != "med" else f"med {x:.0f} ms" for n, x in w[k].items()))
        st, on = steady.fit(r["raw"], r["bar1"], 60 / float(np.median(np.diff(at_his_level(r["beats"], r["bpm"]))))), ones(r, mk["today"])
        print(f"   one steady tempo: {st and {k: round(v, 3) for k, v in st.items()}}   1s on one beat: {on if on is None else round(on, 2)}"
              f"   beats on a hit: {scanwarp.on_hits(r['beats'], {'ful': r['ful']}, r['bar1']):.2f}")
        if any(s.lower() in r["rel"].lower() for s in a.show):
            show(r, mk["today"])
        for k, v in w.items():
            got.setdefault(k, []).append(v)
    print(f"\n{len(rows)} songs{'':<12}within 30  within 50  median  count kept  songs with 9 in 10 beats near (50 ms) and counted right")
    for k, v in got.items():
        q = lambda n: np.array([x[n] for x in v])
        print(f"{k:<20}{q('n30').mean():>9.3f}{q('n50').mean():>11.3f}{np.median(q('med')):>8.0f}{q('count').mean():>11.2f}{int((q('counted') >= 0.9).sum()):>10}")


if __name__ == "__main__":
    main()
