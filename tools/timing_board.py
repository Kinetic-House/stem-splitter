"""The timing scoreboard (Andy "go", 23:08 UTC Dec 27, thread "Improve tempo, Bar 1 and grid accuracy").

One frozen set of songs Andy checked, split by kind of song, and one table that scores any way of finding the beats
against his answers: tempo, whether Bar 1 lands on a real 1, whether it lands on his Bar 1, and how many beats sit on
his grid. A change to Scan goes live only when it wins here overall and no kind of song loses.

Read-only and audio-free: it reads tools/scan_score.py's rows (Scan's grid, his answers) and, for other listeners,
candidate files {rel: {"beats": [...], "downs": [...], "bar1": seconds or null}} (tools/stem_listen.py writes them).

  python tools/timing_board.py SCORE.json --freeze SET.json [--n 40]     pick the frozen set, spread across kinds
  python tools/timing_board.py SCORE.json [--set SET.json] [--listen stem-listen.json] [--cand name=file.json ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

KINDS = ("no drums", "soft drums", "in 3", "tempo moves", "long intro", "drums")
TEMPO_TOL = 0.03   # his tempo within 3%
ONE_TOL = 0.15     # seconds from a line of his grid (train.on_a_one)
F_TOL = 0.07       # seconds: a beat on his grid (the usual beat-tracking window)
LISTENER_NAMES = {"ful_raw": "full raw", "drm": "drums", "ton": "tonal"}
LEAD_BEATS = 4.5   # music this long before his Bar 1 = an intro (pickup.longest + slack)


def tempo_of(beats) -> float | None:
    b = np.asarray(beats, float)
    return float(60.0 / np.median(np.diff(b))) if len(b) > 4 and np.median(np.diff(b)) > 0 else None


def his_tempo(row: dict) -> float | None:
    return row.get("his_tempo_note") or row.get("his_tempo_asd")


FENCE = (60.0, 190.0)  # Andy 04:05-04:12 Dec 28: tempos sit between 60 and 190 (app/sure.py FENCE)


def fenced(row: dict) -> dict:
    """The song with HIS answer counted inside the tempo fence: a tempo under 60 is read at double time (Andy on
    Mistake 40, I Lost Everything 51.5, Greatest X 57: "lets double"), his beat numbers doubled with it so his bar
    lines stay where they are and gain one between. A song already inside the fence comes back as it is."""
    t = his_tempo(row)
    f = 1
    while t and t * f < FENCE[0] and t * f * 2 <= FENCE[1]:
        f *= 2
    if f == 1:
        return row
    out = dict(row)
    for k in ("his_tempo_note", "his_tempo_asd"):
        if row.get(k):
            out[k] = row[k] * f
    out["asd_markers"] = [[b * f, sec] for b, sec in row.get("asd_markers") or []]
    return out


def threes(beats, downs) -> float:
    """The share of the listener's bars that are 3 beats long (meter.threes)."""
    b, d = np.asarray(beats, float), np.asarray(downs, float)
    if len(b) < 8 or len(d) < 8:
        return 0.0
    gaps = np.diff(np.searchsorted(b, d - 0.03))
    return float(np.mean(gaps == 3)) if len(gaps) else 0.0


def tempo_moves(beats) -> bool:
    """The beat, bar by bar, sits more than 5% off the song's tempo for over a sixth of the song."""
    b = np.asarray(beats, float)
    if len(b) < 40:
        return False
    bars = b[4::4] - b[:-4:4]
    return float(np.mean(np.abs(bars / np.median(bars) - 1) > 0.05)) > 1 / 6


def kind_of(row: dict, extra: dict | None = None) -> str:
    """One kind per song, the hardest that fits. `extra` = what only the audio tells (stem_listen: {"spill": bool})."""
    f = row.get("firsts") or {}
    b, d = row.get("beats") or [], row.get("downs") or []
    if f.get("drm") is None:
        return "no drums"
    if (extra or {}).get("spill"):
        return "soft drums"
    if str(row.get("time") or "") in ("3/4", "6/8", "12/8") or threes(b, d) > 0.5:
        return "in 3"
    if tempo_moves(b):
        return "tempo moves"
    t, first = his_tempo(row), min(v for v in f.values() if v is not None)
    if row.get("his_drop") is not None and t and (row["his_drop"] - first) * t / 60 > LEAD_BEATS:
        return "long intro"
    return "drums"


def his_beat(row: dict, t: float) -> float | None:
    """Where a time sits on HIS grid, in beats from his Bar 1 (0 = Bar 1). His warp markers when he placed some (the
    grid follows them), else a straight grid at his tempo from his Bar 1."""
    mk = sorted((float(b), float(s)) for b, s in row.get("asd_markers") or [])
    if len(mk) >= 2 and row.get("his_drop") is not None:
        bb, tt = np.array([m[0] for m in mk]), np.array([m[1] for m in mk])
        if np.all(np.diff(tt) > 0):
            if t <= tt[0]:
                k = bb[0] + (t - tt[0]) * (bb[1] - bb[0]) / (tt[1] - tt[0])
            elif t >= tt[-1]:
                k = bb[-1] + (t - tt[-1]) * (bb[-1] - bb[-2]) / (tt[-1] - tt[-2])
            else:
                k = float(np.interp(t, tt, bb))
            return float(k - np.interp(row["his_drop"], tt, bb))
    bpm = his_tempo(row)
    if row.get("his_drop") is None or not bpm:
        return None
    return (t - row["his_drop"]) * bpm / 60


def his_beats(row: dict, dur: float | None = None) -> np.ndarray:
    """The beat lines of his grid in seconds, from his Bar 1 to the song's end."""
    bpm, t1 = his_tempo(row), row.get("his_drop")
    if t1 is None or not bpm:
        return np.array([])
    end = dur or row.get("dur") or (max(row.get("beats") or [t1]) + 1)
    mk = sorted((float(b), float(s)) for b, s in row.get("asd_markers") or [])
    if len(mk) >= 2 and all(y[1] > x[1] for x, y in zip(mk, mk[1:])):
        bb, tt = np.array([m[0] for m in mk]), np.array([m[1] for m in mk])
        k0 = float(np.interp(t1, tt, bb))
        ks = np.arange(np.ceil(k0 - 1e-6), bb[-1] + 1e-6)
        out = np.interp(ks, bb, tt)
        tail = np.arange(out[-1] + 60 / bpm, end, 60 / bpm) if len(out) else np.array([])
        return np.r_[out, tail]
    return np.arange(t1, end, 60 / bpm)


def f_measure(found, truth, tol: float = F_TOL) -> float | None:
    a, b = np.sort(np.asarray(found, float)), np.sort(np.asarray(truth, float))
    if not len(a) or not len(b):
        return None
    a = a[(a >= b[0] - tol) & (a <= b[-1] + tol)]  # only where his grid runs (nothing before his Bar 1 is his answer)
    if not len(a):
        return 0.0
    i = np.clip(np.searchsorted(b, a), 1, len(b) - 1)
    near = np.minimum(np.abs(a - b[i - 1]), np.abs(a - b[i]))
    hit = int(np.sum(near <= tol))
    hit = min(hit, len(b))
    p, r = hit / len(a), hit / len(b)
    return 0.0 if p + r == 0 else 2 * p * r / (p + r)


def ones_right(row: dict, beats, downs, bar1: float, bar: int = 4) -> bool:
    """Is the listener's 1 a real 1? (Andy 23:32 UTC Dec 27: Bar 1 = the first real 1 where music plays; which bar
    he called Bar 1, under whichever rule he had that day, no longer counts.) Judged from his Bar 1 ON, where his
    grid is his answer: the listener's bar lines there (its Bar 1 carried forward in bars of its own beats) must sit
    on his bar lines more often than not. Before his Bar 1 he set no grid (a free-time intro), so nothing is judged
    there. With too few beats to carry forward, the Bar 1 itself must be whole bars from his."""
    ht = his_tempo(row) or tempo_of(beats) or 120
    tol = ONE_TOL * ht / 60
    b = np.asarray(beats, float)
    lines = []
    if len(b) > 8:
        i0 = int(np.argmin(np.abs(b - bar1)))
        lines = [float(t) for t in b[i0 % bar::bar] if t >= row["his_drop"] - ONE_TOL]
    if len(lines) < 4:
        k = his_beat(row, bar1)
        return bool(k is not None and abs(k - round(k)) <= tol and round(k) % bar == 0)
    ks = [his_beat(row, t) for t in lines]
    ok = [k is not None and abs(k - round(k)) <= tol and round(k) % bar == 0 for k in ks]
    return bool(np.mean(ok) > 0.5)


CAUSES = ("tempo", "in 3", "drifts", "wrong beat", "1 moves", "no answer")


def why(row: dict, beats, downs, bar1=None, bar: int = 4) -> str | None:
    """Why a listener's bar lines are not his (None when they are): "tempo" (not his tempo, so no grid can fit),
    "in 3" (it counts bars of 3 against his bars of 4), "drifts" (right tempo, but under 6 in 10 of its bar lines sit
    on ANY beat of his grid: its beats wander off), "wrong beat" (its bar lines sit on his beats, mostly on one other
    beat of the bar: the 1 is on his 2, 3 or 4), "1 moves" (on his beats, but the beat they sit on changes through
    the song), "no answer"."""
    if row.get("his_drop") is None:
        return None
    b = np.asarray(beats, float)
    if len(b) < 9:
        return "no answer"
    if bar1 is None:
        d = np.asarray(downs, float)
        bar1 = float(d[0]) if len(d) else float(b[0])
    if ones_right(row, beats, downs, bar1, bar):
        return None
    ht, bpm = his_tempo(row), tempo_of(b)
    if ht and bpm and abs(bpm / ht - 1) > TEMPO_TOL:
        return "tempo"
    if threes(beats, downs) > 0.5:
        return "in 3"
    tol = ONE_TOL * (ht or bpm or 120) / 60
    i0 = int(np.argmin(np.abs(b - bar1)))
    ks = [his_beat(row, float(t)) for t in b[i0 % bar::bar] if t >= row["his_drop"] - ONE_TOL]
    ks = [k for k in ks if k is not None]
    if not ks:
        return "no answer"
    on = [k for k in ks if abs(k - round(k)) <= tol]
    if len(on) < 0.6 * len(ks):
        return "drifts"
    ph = np.bincount([int(round(k)) % bar for k in on], minlength=bar)
    return "wrong beat" if ph.argmax() != 0 and ph.max() > 0.5 * len(on) else "1 moves"


def first_one(row: dict, beats, bar1, bar: int = 4) -> bool:
    """The older, kinder count (train.on_a_one): only the listener's Bar 1 itself must be whole bars from his."""
    k = his_beat(row, bar1)
    tol = ONE_TOL * (his_tempo(row) or tempo_of(beats) or 120) / 60
    return bool(k is not None and abs(k - round(k)) <= tol and round(k) % bar == 0)


def score(row: dict, beats, downs, bar1=None, bar: int = 4) -> dict:
    """One listener's answer for one song against his: tempo 'ok' / 'half-double' / 'off', one (Bar 1 on a real 1 of
    his grid), exact (on his Bar 1), f (its beats on his grid). A field is None where he gave no answer."""
    out = {"tempo": None, "one": None, "exact": None, "f": None}
    ht, bpm = his_tempo(row), tempo_of(beats)
    if ht and bpm:
        r = bpm / ht
        out["tempo"] = "ok" if abs(r - 1) <= TEMPO_TOL else "half-double" if min(abs(r - 2), abs(r - 0.5) * 2) <= 2 * TEMPO_TOL else "off"
    if row.get("his_drop") is not None:
        if bar1 is None:
            d = np.asarray(downs, float)
            bar1 = float(d[0]) if len(d) else None
        if bar1 is None:
            out["one"] = out["exact"] = False
        else:
            out["exact"] = bool(abs(bar1 - row["his_drop"]) <= ONE_TOL)
            out["one"] = ones_right(row, beats, downs, bar1, bar)
        out["f"] = f_measure(beats, his_beats(row))
    return out


def fold(beats, ref_bpm: float):
    """A listener's beats at the octave nearest a reference tempo: every other beat when it counts double, the
    midpoints added when it counts half. Stems are often heard an octave apart from the full song."""
    b = np.asarray(beats, float)
    bpm = tempo_of(b)
    if not bpm or not ref_bpm:
        return b
    r = bpm / ref_bpm
    if 1.8 <= r <= 2.2:
        return b[::2]
    if 0.45 <= r <= 0.55:
        return np.sort(np.r_[b, (b[:-1] + b[1:]) / 2])
    return b


def agreement(cands: dict) -> float | None:
    """How much the listeners agree, 0-1: the mean beat F between each pair, octaves folded. High = trust the grid;
    low = put the song in front of Andy (the plan's step 3)."""
    names = [k for k, c in cands.items() if c and len(c.get("beats") or []) > 8]
    if len(names) < 2:
        return None
    ref = tempo_of(cands[names[0]]["beats"])
    fs = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            x, y = fold(cands[a]["beats"], ref), fold(cands[b]["beats"], ref)
            lo, hi = max(x[0], y[0]), min(x[-1], y[-1])  # only where both hear something
            x, y = x[(x >= lo) & (x <= hi)], y[(y >= lo) & (y <= hi)]
            f = f_measure(x, y) if len(x) and len(y) else None
            if f is not None:
                fs.append(f)
    return float(np.mean(fs)) if fs else None


def vote(cands: dict, base: str = "scan") -> dict | None:
    """The stems' vote: the listener the others agree with most (octaves folded to `base`'s tempo), with the
    agreement it got. Returns {"pick": name, "beats", "downs", "bar1", "agree"} or None."""
    names = [k for k, c in cands.items() if c and len(c.get("beats") or []) > 8]
    if not names:
        return None
    ref = tempo_of(cands[base]["beats"]) if base in names else tempo_of(cands[names[0]]["beats"])
    best, top = None, -1.0
    for a in names:
        fs = [f_measure(fold(cands[b]["beats"], ref), fold(cands[a]["beats"], ref)) or 0.0 for b in names if b != a]
        m = float(np.mean(fs)) if fs else 0.0
        if m > top + 1e-9 or (abs(m - top) <= 1e-9 and a == base):
            best, top = a, m
    c = cands[best]
    return {"pick": best, "beats": c["beats"], "downs": c.get("downs") or [], "bar1": c.get("bar1"), "agree": top}


def freeze(rows: list, n: int = 40, extras: dict | None = None) -> list:
    """The frozen set: n songs spread evenly across the kinds, the same ones every time (ordered by a hash of the
    name, so neither the order of the rows nor new songs change who is picked first)."""
    by: dict = {k: [] for k in KINDS}
    for r in rows:
        if r.get("his_drop") is None or not his_tempo(r):
            continue
        by[kind_of(r, (extras or {}).get(r["rel"]))].append(r["rel"])
    for k in by:
        by[k].sort(key=lambda rel: hashlib.sha1(rel.encode()).hexdigest())
    out, i = [], 0
    while len(out) < n and any(i < len(v) for v in by.values()):
        for k in KINDS:
            if i < len(by[k]) and len(out) < n:
                out.append(by[k][i])
        i += 1
    return out


def board(rows: list, cands: dict, extras: dict | None = None) -> dict:
    """{listener: {kind: {"n", "tempo", "half_double", "one", "exact", "f"}}} with an "all" kind. `cands` =
    {listener: {rel: {"beats", "downs", "bar1"}}}; a song a listener has no answer for counts as a miss for it."""
    out: dict = {}
    for name, got in cands.items():
        t: dict = {}
        for r in rows:
            c = got.get(r["rel"])
            s = score(r, c["beats"], c.get("downs") or [], c.get("bar1")) if c and len(c.get("beats") or []) > 4 else \
                {"tempo": "off", "one": False, "exact": False, "f": 0.0}
            for k in (kind_of(r, (extras or {}).get(r["rel"])), "all"):
                x = t.setdefault(k, {"n": 0, "tempo": 0, "half_double": 0, "one": 0, "exact": 0, "fs": [],
                                     "first_one": 0, "why": {}})
                if c and len(c.get("beats") or []) > 4 and r.get("his_drop") is not None:
                    b1 = c.get("bar1") if c.get("bar1") is not None else (c.get("downs") or c["beats"])[0]
                    x["first_one"] += first_one(r, c["beats"], b1)
                    w = why(r, c["beats"], c.get("downs") or [], c.get("bar1"))
                else:
                    w = "no answer"
                if w:
                    x["why"][w] = x["why"].get(w, 0) + 1
                x["n"] += 1
                x["tempo"] += s["tempo"] == "ok"
                x["half_double"] += s["tempo"] == "half-double"
                x["one"] += bool(s["one"])
                x["exact"] += bool(s["exact"])
                if s["f"] is not None:
                    x["fs"].append(s["f"])
        for x in t.values():
            x["f"] = round(float(np.mean(x.pop("fs") or [0.0])), 3)
        out[name] = t
    return out


def table(bd: dict) -> str:
    lines = []
    for k in (*KINDS, "all"):
        rows = [(n, t[k]) for n, t in bd.items() if k in t]
        if not rows:
            continue
        lines.append(f"\n{k} ({rows[0][1]['n']} songs)")
        lines.append(f"  {'listener':<12}{'tempo':>7}{'half/dbl':>10}{'real 1':>8}{'his Bar 1':>11}{'beats F':>9}")
        for n, x in rows:
            lines.append(f"  {n:<12}{x['tempo']:>7}{x['half_double']:>10}{x['one']:>8}{x['exact']:>11}{x['f']:>9.2f}"
                         f"   first 1 {x.get('first_one', 0)}; misses: "
                         + (", ".join(f"{c} {x['why'][c]}" for c in CAUSES if x.get("why", {}).get(c)) or "none"))
    return "\n".join(lines)


def candidates(rows: list, listen: dict | None = None) -> tuple[dict, dict]:
    """The listeners to score: Scan as it is today (the rows), and from a stem_listen file each stem, the full song
    with no rules after the listener ("full raw"), and their vote. Also {rel: {"spill", "agree"}}."""
    cands = {"scan": {r["rel"]: {"beats": r.get("beats") or [], "downs": r.get("downs") or [],
                                 "bar1": r.get("scan_bar1_now")} for r in rows}}
    extras: dict = {}
    for r in rows:
        L = (listen or {}).get(r["rel"])
        if not L:
            continue
        per = {"scan": cands["scan"][r["rel"]]}
        for src, got in L.items():  # every listener in the file (stem_listen: ful_raw/drm/ton; listen_more: md3, bt, ...)
            name = LISTENER_NAMES.get(src, src)
            if isinstance(got, dict) and len(got.get("beats") or []) > 4:
                cands.setdefault(name, {})[r["rel"]] = per[name] = got
        others = {k: per[k] for k in per if k != "scan"}
        v = vote(others if len(others) >= 2 else per, base="full raw" if "full raw" in per else "scan")
        if v:
            cands.setdefault("vote", {})[r["rel"]] = v
        extras[r["rel"]] = {"spill": bool(L.get("spill")), "agree": agreement({k: per[k] for k in per if k != "scan"})}
    return cands, extras


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("--freeze")
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--set")
    ap.add_argument("--listen")
    ap.add_argument("--cand", action="append", default=[])
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = [fenced(r) for r in json.loads(Path(a.score).read_text())["rows"]]
    listen = json.loads(Path(a.listen).read_text()) if a.listen else None
    if a.freeze:
        rels = freeze(rows, a.n)
        Path(a.freeze).write_text(json.dumps(rels, indent=1))
        print(f"{len(rels)} songs -> {a.freeze}")
        return
    if a.set:
        keep = set(json.loads(Path(a.set).read_text()))
        rows = [r for r in rows if r["rel"] in keep]
    cands, extras = candidates(rows, listen)
    for c in a.cand:
        name, f = c.split("=", 1)
        cands[name] = json.loads(Path(f).read_text())
    bd = board(rows, cands, extras)
    print(table(bd))
    if a.out:
        per = [{"rel": r["rel"], "kind": kind_of(r, extras.get(r["rel"])), **extras.get(r["rel"], {}),
                "why": {n: why(r, g[r["rel"]]["beats"], g[r["rel"]].get("downs") or [], g[r["rel"]].get("bar1"))
                        for n, g in cands.items() if r["rel"] in g},
                **{n: score(r, g[r["rel"]]["beats"], g[r["rel"]].get("downs") or [], g[r["rel"]].get("bar1"))
                   for n, g in cands.items() if r["rel"] in g}} for r in rows]
        Path(a.out).write_text(json.dumps({"board": bd, "songs": per}, indent=1))


if __name__ == "__main__":
    main()
