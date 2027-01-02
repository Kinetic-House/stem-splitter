"""The drift run: scanned songs whose tempo wanders off the straight grid the page draws get warp markers.

Andy Dec 31 2026, after The Alchemist's snare left the grid at bar 21: "do this for all the songs that have been scanned
if you detect tempo change warp them".

  python tools/drift_run.py plan [--out PLAN.json] [--rel REL]     which songs drift, before and after on paper (reads only)
  python tools/drift_run.py redo OLD_PLAN.json --out PLAN.json [--songs N]   the songs that plan wrote, with every hit locked to its beat (reads only)
  python tools/drift_run.py truth SCORE.json[.gz]                  the same markers against Andy's own warps (reads only)
  python tools/drift_run.py write PLAN.json [--songs N] [--write]  dry unless --write
  python tools/library_run.py undo RUN_FOLDER [--rel REL] [--write]

A song is taken only when library_run says it isn't Andy's (his, checked, in a Check round, a saved warp: never) and it has
no markers yet. It gets "scan_warp" in its notebook, as a library run writes it: no .asd, never Set. Bar 1 and the tempo
stay as the page shows them. A song Scan never called sure keeps, or gets, the unsure mark.

A song that goes to another tempo altogether (over FAR off) is followed there too, onto its one tempo, when its hits show the
beats (FOLLOW); if they don't, and it only happens in the second half (The Alchemist's drumless ending), it is warped up to there.
Left alone and listed: the other songs with another tempo, and songs the markers don't clearly help.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent / "app"), str(HERE)) if p not in sys.path]
import scanwarp  # noqa: E402
from warpmap import WarpMap  # noqa: E402

OFF = 0.040     # s: a stretch this far off the grid is one Andy sees (the snare at bar 21 was 45 ms early)
STRETCH = 16    # beats: 4 bars
HEARD = 6       # beats with a hit under them, for a stretch to count
FAR = 1.25      # a stretch this much slower or faster is another tempo
HALF = 0.12     # this near half or double, the listener only counted every second or every half beat: the count holds
SHIFT = 0.010   # s: a steady song's drums this far behind or ahead of its grid by the same amount all song (ESC, Dec 31)
FOLLOW = 0.6    # beats with a hit under them from another tempo on, to follow it
GOOD = 0.85     # beats within 40 ms, for a warp that leaves a stretch off
WORSE = 0.05    # the raw drum hits may lose this much of on_beat() to the markers, not more (Secret Love lost 12 points)
INTRO = 8       # beats heard before Bar 1, to follow the intro by them
JUMPY = 0.15    # a stretch of the intro this much off the song's one tempo is not trusted to its hits
MOST = 0.5      # another tempo only after this much of the song (a slow ending): warped up to there
WINDOW = 20     # s: a warp is judged stretch by stretch, never by the whole song alone
WOBBLE = 0.15   # two stretches between markers may differ this much in speed (E.T.I. at 13% sounded right to Andy)
HEARD_JUMP = 0.20  # ... and never more than this, even where the old warp jumps more
TAKE = {None, "done by a run", "hard: tempo jump or odd tempo", "hard: tempo moves"}
MOVES = "the tempo moves in this song"


# ---------- what the page draws ----------
def steady_tempo(beats) -> float | None:
    """hand.js steadyTempo: the exact tempo of a song played to one, else None."""
    b = np.sort(np.asarray(beats, float))
    n = len(b)
    if n < 48:
        return None
    g, c = float(np.median(np.diff(b))), 0.0
    if g <= 0:
        return None
    line = lambda k, t: tuple(float(x) for x in np.polyfit(k, t, 1))  # noqa: E731
    for _ in range(2):
        k = np.r_[0, np.cumsum(np.maximum(0, np.floor(np.diff(b) / g + 0.5)))]
        g, c = line(k, b)
        if g <= 0:
            return None
    o = b - (g * k + c)
    on = np.abs(o - np.median(o)) < 0.05
    if on.sum() < 0.8 * n:
        return None
    g, c = line(k[on], b[on])
    e = b - (g * k + c)
    if g <= 0 or (np.abs(e) <= 0.030).sum() < 0.9 * n:
        return None
    part = np.floor(k / 16)
    if any((part == p).sum() >= 6 and abs(np.median(e[part == p])) > 0.030 for p in np.unique(part)):
        return None
    bpm = 60 / g
    w = float(np.floor(bpm + 0.5))
    return w if abs(bpm / w - 1) * (b[-1] - b[0]) < 0.03 else float(np.floor(bpm * 100 + 0.5) / 100)


def page_beat(beats) -> float:
    """song.js beatLen: seconds per beat of the straight grid."""
    st = steady_tempo(beats)
    if st:
        return 60 / st
    d = np.diff(np.sort(np.asarray(beats, float)))
    mid = float(np.sort(d)[len(d) // 2])
    return float(d[np.abs(d / mid - 1) <= 0.08].mean()) if mid > 0 else 0.0


def straight(beats, bar1: float) -> list:
    """song.js startWarp for a song with no markers."""
    b, spb = sorted(map(float, beats)), page_beat(beats)
    n = max(4, int(np.floor((b[-1] - bar1) / spb + 0.5)))
    return [[0.0, round(bar1, 4)], [float(n), round(bar1 + n * spb, 4)]]


# ---------- how far off ----------
def played(beats, hits, bar1: float, main: float, fills=()) -> list:
    """[[beat, seconds]]: Scan's beats from Bar 1 on that have a hit under them, on that hit, counted by the listener."""
    soft: set = set()
    got = scanwarp._count(sorted(map(float, beats)), sorted(map(float, hits)), bar1, main, [f for f in fills if f[1] > f[0]], soft)
    return [m for m in got if m[0] not in soft]


def offs(mk: list, on: list, main: float) -> dict:
    """The played beats against the grid mk: share within 10, 20 and 40 ms, and every 4 bars' middle offset (ms, + = late)."""
    if not on:
        return {"n": 0, "w10": 0.0, "w20": 0.0, "w40": 0.0, "worst": 0.0, "bad": []}
    k, t = np.array(on, float).T
    e = (WarpMap(mk).beat(t) - k) * main
    out = []
    for a in np.arange(0, k[-1] + 1, STRETCH):
        q = e[(k >= a) & (k < a + STRETCH)]
        if len(q) >= HEARD:
            out.append((int(a // 4) + 1, float(np.median(q))))
    bad = [[bar, round(x * 1000)] for bar, x in out if abs(x) > OFF]
    return {"n": len(k), "w10": round(float(np.mean(np.abs(e) <= 0.01)), 3), "w20": round(float(np.mean(np.abs(e) <= 0.02)), 3), "w40": round(float(np.mean(np.abs(e) <= 0.04)), 3),
            "worst": round(max((abs(x) for _, x in out), default=0) * 1000), "bad": bad}


def on_beat(mk: list, drums, bar1: float, main: float) -> float:
    """Of the raw drum hits near a beat of mk (whichever beat, so no count is trusted), the share within 40 ms of it."""
    b = WarpMap(mk).beat(np.array([t for t in drums or [] if t >= bar1 - 0.05], float))
    e = np.abs(b - np.round(b))
    e = e[e <= 0.15] * main
    return float(np.mean(e <= 0.04)) if len(e) >= 32 else 0.0


def far(beats, bar1: float, main: float) -> tuple[str, float] | None:
    """The first stretch of 8 gaps at another tempo: (why this song can't be followed past it by one count, where it starts)."""
    b = np.array([t for t in sorted(map(float, beats)) if t >= bar1 - 0.05])
    d = np.diff(b)
    if len(d) < 8:
        return "too few beats", 0.0
    g = d / main
    for q in (0.5, 2):
        g = np.where(np.abs(d / main / q - 1) <= HALF, g / q, g)
    r = np.array([np.median(g[i:i + 8]) for i in range(len(g) - 7)])
    if max(r.max(), 1 / r.min()) <= FAR:
        return None
    i = int(np.argmax(np.maximum(r, 1 / r) > FAR))
    j = min(i + 8, len(r) - 1)  # the tempo it goes to, not the first step there
    t = float(b[i + 3])  # 5 of the 8 gaps are at it
    return f"another tempo: about {60 / main / r[j]:.0f} instead of {60 / main:.0f} BPM at {int(t // 60)}:{int(t % 60):02d}", t


def jumpy(mk: list) -> bool:
    """A stretch before Bar 1 over JUMPY off the song's one tempo (which mk's last stretch runs at)."""
    main = (mk[-1][1] - mk[-2][1]) / (mk[-1][0] - mk[-2][0])
    pre = [m for m in mk if m[0] <= 0]
    r = [(z[1] - y[1]) / (z[0] - y[0]) / main for y, z in zip(pre, pre[1:])]
    return any(max(x, 1 / x) > 1 + JUMPY for x in r)


def on_intro_hits(mk: list, pts: list, bar1: float, main: float, hits) -> list | None:
    """mk with every beat of the intro (pts, counted back from Bar 1) locked to the hit it is played on, as from Bar 1 on: the
    guitar or synth before the drums come in. Andy Dec 31, Stuck Between Stations: "i just fixed the intro", 16 beats of guitar
    that had one marker. None when the hits show too few of the beats, or mk already sits on them."""
    H = sorted(float(h) for h in hits if h < bar1 - 0.05)
    at = [scanwarp._near(H, t, scanwarp.SNAP) for _, t in pts]
    on = [[k, round(h, 3)] for (k, _), h in zip(pts, at) if h is not None]
    if len(on) < max(4, FOLLOW * len(pts)):
        return None
    pre = scanwarp._lock([[k, round(h, 3) if h is not None else t] for (k, t), h in zip(pts, at)] + [[0.0, round(bar1, 3)]],
                         {k for (k, _), h in zip(pts, at) if h is None})[:-1]
    if not pre:
        return None
    if pre[0][1] > 0.05:
        pre.insert(0, [round(pre[0][0] - pre[0][1] / main, 3), 0.0])
    new = pre + [m for m in mk if m[0] >= 0]
    k, t = np.array(on, float).T
    tight = lambda m: float(np.mean(np.abs(WarpMap(m).beat(t) - k) * main <= 0.0125))  # noqa: E731
    return new if tight(new) >= tight(mk) + 0.05 and not jumpy([x for x in new if x[1] > 0 or x[0] >= 0]) else None


def with_intro(mk: list, beats, bar1: float, main: float, hits=()) -> list:
    """mk with its music before Bar 1 on the beats Scan's listener heard there, counted back from Bar 1.

    scanwarp takes the first hit before Bar 1 as a pickup. In an intro without drums that can be the singer's first word
    while the band has been playing for 7 bars (The Alchemist, Andy Dec 31: "the alchemist intro is still off"): one jerky
    bar, and the rest at the song's one tempo. And on a loose intro its markers can jump about (JUMPY). In both cases: the beats
    heard, as far back as they keep one count, and the song's one tempo before that. A short pickup stays as it is."""
    b = [t for t in sorted(map(float, beats)) if t < bar1 - 0.3 * main]
    own = [m for m in mk if m[0] < 0 and m[1] > 0]  # not the end marker at 0 s
    late = len(b) >= INTRO and (not own or own[0][1] >= b[0] + INTRO * main)
    pts, k = [], 0
    for t, nxt in zip(reversed(b), [bar1, *reversed(b)]):
        n = max(1, round((nxt - t) / main))
        if abs((nxt - t) / n / main - 1) > FAR - 1:
            break  # not one count from here back
        k -= n
        pts.insert(0, [float(k), round(t, 3)])
    if hits and len(pts) >= INTRO:
        got = on_intro_hits(mk, pts, bar1, main, hits)
        if got:
            return got
    if not late and not (own and own[0][0] < -4.5 and jumpy(mk)):
        return mk
    if late and steady_tempo([t for t in beats if t >= bar1 - 0.05]):
        return mk  # played to a click: the intro is too, and the straight line holds it better than beats heard without drums
    if len(pts) < INTRO:
        return mk if late else [[round(-bar1 / main, 3), 0.0]] + [m for m in mk if m[0] >= 0]
    pre = scanwarp._thin([*pts, [0.0, round(bar1, 3)]])[:-1]
    if pre[0][1] > 0.05:
        pre.insert(0, [round(pre[0][0] - pre[0][1] / main, 3), 0.0])
    return pre + [m for m in mk if m[0] >= 0]


def level(beats, bar1: float, main: float) -> list:
    """The beats with every stretch counted at the level (as heard, every second, or twice as many) nearest the main tempo, so
    one beat of the list is one beat of the grid also where the song goes to another tempo."""
    b = [t for t in sorted(map(float, beats)) if t >= bar1 - 0.05]
    d = np.diff(b)
    pre = [t for t in sorted(map(float, beats)) if t < bar1 - 0.05]
    if len(d) < 9:
        return pre + b
    g = np.array([np.median(d[max(0, i - 4):i + 5]) for i in range(len(d))]) / main
    out, half = [b[0]], False
    for t0, t1, r in zip(b, b[1:], g):
        if r > 2 ** 0.5:
            out += [(t0 + t1) / 2, t1]
            half = False
        elif r < 0.5 ** 0.5 and not half:
            half = True  # every second beat
        else:
            out.append(t1)
            half = False
    return pre + out


def corners(beats) -> list:
    """Where the beat goes over 10% faster or slower within a bar (s)."""
    b = np.sort(np.asarray(beats, float))
    d = np.diff(b)
    if len(d) < 16:
        return []
    c = np.array([abs(np.log(np.median(d[i:i + 4]) / np.median(d[i - 4:i]))) if 4 <= i <= len(d) - 4 else 0.0 for i in range(len(d))])
    top = lambda i: i - 6 + int(np.argmax(np.r_[np.zeros(6), c, np.zeros(6)][i:i + 13]))  # noqa: E731
    out = []
    for i in np.flatnonzero(c > np.log(1.1)):
        if top(i) == i:  # the step itself: the gap that differs most from the one before, near by
            j = max(range(max(1, i - 2), min(len(d), i + 3)), key=lambda q: abs(np.log(d[q] / d[q - 1])))
            out.append(float(b[j]))
    return out


def there(beats, ful, bar1: float, start: float) -> float:
    """From where the other tempo starts: the share of beats with a hit under them."""
    return scanwarp.on_hits(beats, {"ful": ful}, max(bar1, start))


def shift(beats, bar1: float, on: list, main: float, now: dict) -> dict | None:
    """A song at one steady tempo whose Bar 1 sits on a hit a little off the main groove: the straight grid moved onto the
    groove. Only counted and listed ("shift"); write() leaves it alone."""
    if not steady_tempo(beats) or not on:
        return None
    k, t = np.array(on, float).T
    by = float(np.median((WarpMap(straight(beats, bar1)).beat(t) - k) * main))
    if abs(by) < SHIFT:
        return None
    z = offs(straight(beats, bar1 + by), on, main)
    return {"what": "shift", "by": round(by * 1000, 1), "then": z} if z["w10"] >= now["w10"] + 0.2 and not z["bad"] else None


def judge(beats, hits: dict, bar1: float, dur: float, fills=(), loose: bool = False, drm_all=None) -> dict:
    """One song on paper: the straight grid, the markers, and whether to write them."""
    import sure as SU
    ful = hits.get("ful") or []
    bpm = SU.steady_tempo(sorted(beats), 0.08)
    out = {"bar1": round(float(bar1), 4), "bpm": round(bpm, 3), "trust": round(scanwarp.on_hits(beats, hits, bar1), 3), "markers": []}
    on = played(beats, ful, bar1, 60 / bpm, fills)
    line = straight(beats, bar1)
    out["now"] = offs(line, on, 60 / bpm)
    if out["now"]["n"] < 32:
        return {**out, "what": "too few hits"}
    if not out["now"]["bad"]:
        w = far(beats, bar1, 60 / bpm)
        if w:  # Scan heard another tempo, but no hits show it
            return {**out, "far": w[0], "what": "left", "why": w[0]}
        return {**out, **(shift(beats, bar1, on, 60 / bpm, out["now"]) or {"what": "on the grid"})}
    main = 60 / bpm
    w = far(beats, bar1, main)
    if not w:
        return {**out, **warp(beats, hits, bar1, dur, bpm, fills, loose, drm_all, line)}
    out["far"] = w[0]
    b = level(beats, bar1, main)
    out["there"] = round(there(b, ful, bar1, w[1]), 2)
    if out["there"] >= FOLLOW:  # the drums (or the band) show where the beats of the other tempo fall
        got = warp(b, hits, bar1, dur, bpm, fills, loose, drm_all, line)
        if got["what"] == "warp":
            return {**out, **got, "follows": True}
        out["tried"] = got.get("then")
    if w[1] - bar1 < MOST * (max(beats) - bar1):
        return {**out, "what": "left", "why": w[0]}
    got = warp([t for t in b if t < w[1]], hits, bar1, dur, bpm, fills, loose, drm_all, line)  # the straight grid goes on from there
    return {**out, **got, "until": round(w[1], 2)} if got["what"] == "warp" else {**out, "what": "left", "why": w[0]}


def warp(beats, hits, bar1, dur, bpm, fills, loose, drm_all, line) -> dict:
    """The markers for these beats against the straight grid `line`."""
    main = 60 / bpm
    on = played(beats, hits.get("ful") or [], bar1, main, fills)
    a = offs(line, on, main)
    mk = scanwarp.markers(beats, hits, bar1, dur, bpm, fills, loose, drm_all, corners=corners(beats))
    mk = with_intro(mk, beats, bar1, main, hits.get("ful") or ())
    if len(mk) < 3 or any(z[0] <= y[0] or z[1] <= y[1] for y, z in zip(mk, mk[1:])):
        return {"now": a, "what": "left", "why": "no clean markers"}
    z = offs(mk, on, main)
    most = z["w40"] >= GOOD and len(z["bad"]) <= len(a["bad"]) / 4  # a bar or two of it still off, out of many
    if not a["bad"] or (z["bad"] and not most) or z["w40"] < a["w40"] or z["w20"] < a["w20"]:
        return {"now": a, "then": z, "what": "left", "why": "the markers don't clearly help"}
    if on_beat(mk, drm_all, bar1, main) < on_beat(line, drm_all, bar1, main) - WORSE:
        return {"now": a, "then": z, "what": "left", "why": "the drums alone sit worse"}
    return {"now": a, "then": z, "what": "warp", "markers": mk}


# ---------- every hit locked to its beat ----------
def windows(mk: list, on: list, main: float) -> list:
    """[[from (s), beats, share of them within 10 ms of the grid], ...] for every WINDOW seconds."""
    k, t = np.array(on, float).T
    e = np.abs(WarpMap(mk).beat(t) - k) * main
    w = np.floor(t / WINDOW)
    return [[int(a * WINDOW), int((w == a).sum()), round(float(np.mean(e[w == a] <= 0.0101)), 2)] for a in np.unique(w)]


def speeds(mk: list) -> float:
    """The largest change of playback speed from one stretch between markers to the next, from Bar 1 on."""
    v = [(z[1] - y[1]) / (z[0] - y[0]) for y, z in zip(mk, mk[1:]) if y[0] >= 0]
    return round(max((max(q / p, p / q) - 1 for p, q in zip(v, v[1:])), default=0.0), 3)


def one_off(bar1: float, beats, drums) -> float:
    """How far Bar 1 is from the nearest kick or snare in beats there, 0 to 1; about 0.5 = between two of them (Neighborhood #1)."""
    b = np.sort(np.asarray(beats, float))
    D = np.sort(np.asarray(drums or [], float))
    d = np.diff(b[(b > bar1 - 4) & (b < bar1 + 6)])
    if not len(D) or len(d) < 4:
        return 0.0
    return round(min(1.0, float(np.min(np.abs(D - bar1))) / float(np.median(d))), 2)


def count_in_doubt(beats, bar1: float, main: float) -> bool:
    """A late beat that is one beat at the band's own speed there, but two at the song's one tempo (Neighborhood #1's opening, 112
    before 130). Which is right can't be told from the hits: on Andy's checked songs each way was right about as often."""
    b = np.array([t for t in sorted(map(float, beats)) if t >= bar1 - 0.05])
    d = np.diff(b)
    for i, x in enumerate(d):
        g = float(np.median(d[max(0, i - 4):i + 5]))
        if 0.75 < g / main < 1.33 and round(x / g) != round(x / main):
            return True
    return False


def relock(was: list, got: dict) -> dict:
    """The song's markers `was` against the ones judge() makes now (scanwarp._lock), on the same hits. "warp" only when they
    are better, no stretch is worse, the count is the same and the playback doesn't jerk."""
    j = look(got)
    main, new = 60 / j["bpm"], j.get("markers") or []
    if j["what"] != "warp":
        return {**j, "what": "keep", "why": f"no better markers: {j.get('why') or j['what']}", "markers": []}
    b = level(got["b"], got["bar1"], main) if j.get("follows") else got["b"]
    on = [m for m in played(b, got["hits"]["ful"], got["bar1"], main, got["fills"]) if m[1] <= j.get("until", 1e9)]
    a, z, k = WarpMap(was), WarpMap(new), np.array([m[0] for m in on if m[0] > 0], float)
    x, y = windows(was, on, main), windows(new, on, main)
    out = {**j, "was": was, "now": offs(was, on, main), "then": offs(new, on, main), "windows": [[p[0], p[1], p[2], q[2]] for p, q in zip(x, y)],
           "jump": [speeds(was), speeds(new)], "drums": [round(on_beat(m, got["drm_all"], got["bar1"], main), 3) for m in (was, new)]}
    d = np.abs(z.beat(a.time(k)) - k)
    slip = float(max((np.median(d[i:i + 8]) for i in range(max(1, len(d) - 7))), default=0.0)) if len(d) else 0.0  # one beat the old average cut across is no slip
    out["one off"] = one_off(got["bar1"], got["b"], got.get("beat_drums"))
    why = ("Bar 1 is between two drum hits" if 0.35 <= out["one off"] <= 0.65 else "the count is in doubt" if count_in_doubt(b, got["bar1"], main) else "the count changes" if slip > 0.3 else "the playback would jerk" if out["jump"][1] > min(HEARD_JUMP, max(WOBBLE, out["jump"][0] + 0.02))
           else "a stretch gets worse" if any(q < p - 0.1 for _, n, p, q in out["windows"] if n >= 8)
           else "the drums alone sit worse" if out["drums"][1] < out["drums"][0] - 0.02
           else "no better" if out["then"]["w10"] < out["now"]["w10"] + 0.02 else None)
    return {**out, "slip": round(slip, 3), **({"what": "keep", "why": why} if why else {})}


def kicks_and_snares(song) -> list:
    import hits as H
    kinds, at = H.drum_kinds(song) or {}, H.drum_starts(song)
    return [at.get(round(float(t), 4), float(t)) for k in ("kick", "snare") for t in kinds.get(k) or []]


def redo(rows: list, heard: Path, hands, songs: int | None = None, say=print) -> dict:
    """relock() for each song an earlier plan wrote whose markers are still that plan's."""
    import engine as E
    import hits as H
    had = {(x["rel"], x["at"]): x["got"] for x in map(json.loads, heard.read_text().splitlines())}
    out, left, t0 = [], {}, time.time()
    rows = [r for r in rows if r["what"] == "warp"][:songs]
    for i, r in enumerate(rows):
        song = E.rel_to_path(r["rel"])
        w, m = hands.why_not(r["rel"]), E.mark_of(song)
        got = had.get((r["rel"], r["at"]))
        w = w if w not in TAKE else "other markers now" if (m.get("scan_warp") or {}).get("markers") != r["markers"] else None if got else "not heard"
        if w:
            left[w] = left.get(w, 0) + 1
            continue
        try:
            sh, drm = H.for_warp(song, got["hits"])
            j = relock(r["markers"], {**got, "hits": sh, "drm_all": drm or [], "beat_drums": kicks_and_snares(song)})
            out.append({"rel": r["rel"], "kind": "locked", "at": E._nb().position(song), **j, "beats": r["beats"]})
        except Exception as e:  # noqa: BLE001
            out.append({"rel": r["rel"], "kind": "locked", "what": "error", "why": f"{type(e).__name__}: {e}"[:200]})
        if i % 100 == 99:
            say(f"{i + 1} of {len(rows)}, {time.time() - t0:.0f} s")
    return {"rows": out, "left out": left}


# ---------- the library ----------
def hear(rel: str, one: float | None = None, grid: tuple | None = None) -> dict:
    """What judge() needs of a song of the library, from what the app already heard. one, grid: another Bar 1 or other
    beats than the song has now (tools/double_check.py)."""
    import engine as E
    import fills as FL
    import hits as H
    import soundfile as sf
    song = E.rel_to_path(rel)
    b, d = grid or E._nb().grid(song)[:2]
    m, sh = E.mark_of(song), H.song_hits(song, b, d)
    one = (m.get("scan_warp") or {}).get("bar1") if one is None else one
    if one is None:
        one = E.scan_bar1(song, b, d, hits=sh.get("clear", sh["ful"]))
    if one is None:
        return {"bar1": None}
    fl = [f["t"] for f in FL.find(song, b, d, float(d[0]) if len(d) else None, one_per_kind=False)]
    sh, drm_all = H.for_warp(song, sh)
    keep = {k: [round(float(t), 4) for t in sh.get(k) or []] for k in ("ful", "drm", "ton", "vox")}
    return {"b": [float(x) for x in b], "hits": keep, "bar1": float(one), "dur": sf.info(str(song)).duration, "fills": [[float(x) for x in f] for f in fl],
            "loose": bool(E.loose_song(song, b)), "drm_all": drm_all or []}


def look(got: dict) -> dict:
    """judge() on what hear() returned."""
    if got["bar1"] is None:
        return {"what": "left", "why": "no Bar 1 found"}
    b = got["b"]
    return {**judge(b, got["hits"], got["bar1"], got["dur"], got["fills"], got["loose"], got["drm_all"]), "beats": [len(b), round(b[0], 4), round(b[-1], 4)]}


def plan(rels, hands, say=print, heard: Path | None = None) -> dict:
    """heard: a file (a line per song) that keeps what hear() found, so a stopped plan goes on where it was and a changed
    rule is judged again without hearing."""
    import engine as E
    rows, left, had = [], {}, {}
    if heard and heard.exists():
        had = {(x["rel"], x["at"]): x["got"] for x in map(json.loads, heard.read_text().splitlines())}
    whys = {r: hands.why_not(r) for r in rels}  # songs whose tempo moves first, then the ones never warped, then the rest
    rels = sorted(rels, key=lambda r: 0 if str(whys[r]).startswith("hard: tempo") else 1 if whys[r] in TAKE and E.mark_of(E.rel_to_path(r)).get("scan_warp") else 2)
    for i, rel in enumerate(rels):
        w = whys[rel]
        m = E.mark_of(E.rel_to_path(rel)) if w in TAKE else {}
        if w in TAKE and (m.get("scan_warp") or {}).get("markers"):
            w = "has Scan's markers"
        if w not in TAKE:
            left[w] = left.get(w, 0) + 1
            continue
        sv = m.get("scan_sure") or {}
        kind = (w or "new").replace("hard: ", "") if w != "done by a run" else "sure, no markers" if m.get("scan_warp") else "unsure"
        try:
            at = E._nb().position(E.rel_to_path(rel))
            got = had.get((rel, at))
            if got is None:
                got = hear(rel)
                if heard:
                    with heard.open("a") as f:
                        f.write(json.dumps({"rel": rel, "at": at, "got": got}) + "\n")
            rows.append({"rel": rel, "kind": kind, "at": at, "was_why": sv.get("why"), **look(got)})
        except Exception as e:  # noqa: BLE001  one bad song never ends the run
            rows.append({"rel": rel, "kind": kind, "what": "error", "why": f"{type(e).__name__}: {e}"[:200]})
        if i % 200 == 199:
            say(f"{i + 1} looked at, {len(rows)} judged")
    return {"rows": rows, "left out": left}


def fields_for(row: dict, m: dict) -> dict:
    """What goes into the song's notebook."""
    import engine as E
    import library_run as LR
    sv = dict(m.get("scan_sure") or {"sure": False, "why": MOVES, "run": LR.RUN_V})
    if sv.get("why", "").endswith("so no warp markers"):
        sv["why"] = "many beats have no hit under them, so check the warp markers"
    out = {"scan_sure": sv, "scan_warp": {k: row[k] for k in ("bar1", "bpm", "trust", "markers", "beats")}}
    if m.get("drop") is None or abs(float(m["drop"]) - row["bar1"]) > 0.005:
        out.update(drop=row["bar1"], drop_how=E.BAR1_GUESS_HOW, confirmed=False)
    return out


def keep(row: dict, hands, folder: Path) -> str | None:
    """Save one song. Returns why it was left alone instead, or None."""
    import engine as E
    import library_run as LR
    song, nb = E.rel_to_path(row["rel"]), E._nb()
    nb._STAMP["t"] = 0.0  # look now, not a second later, whether the app has written
    w, m = hands.why_not(row["rel"]), E.mark_of(song)
    if w not in TAKE:
        return w
    if (m.get("scan_warp") or {}).get("markers", []) != row.get("was", []):  # redo(): only over the markers it was judged against
        return "has other markers" if row.get("was") else "has Scan's markers"
    g = nb.grid(song)
    if nb.position(song) != row["at"] or [len(g[0]), round(float(g[0][0]), 4), round(float(g[0][-1]), 4)] != row["beats"]:
        return "changed since the plan"
    sid = nb.id_of(song)
    f = nb._doc_file(sid)
    (folder / "before").mkdir(parents=True, exist_ok=True)
    shutil.copy2(f, folder / "before" / f.name)
    nb.update(song, by="app", why="library run", **fields_for(row, m))
    LR.line(folder, {"rel": row["rel"], "sid": sid, "at": row["at"], "end": nb.position(song), "what": row["kind"], "markers": len(row["markers"]),
                     "now": row["now"], "then": row["then"]})
    return None


def write(rows: list, hands, folder: Path, songs: int | None, do: bool, say=print) -> dict:
    import engine as E
    import library_run as LR
    rows = [r for r in rows if r["what"] == "warp"]
    if not do:
        say(f"would warp {len(rows[:songs])} songs")
        return {}
    was, left, errs, done = LR.prints(E._nb()), {}, [], 0
    for r in rows:
        if songs is not None and done >= songs or (folder / "STOP").exists():
            break
        try:
            w = keep(r, hands, folder)
        except Exception as e:  # noqa: BLE001
            errs.append([r["rel"], f"{type(e).__name__}: {e}"[:200]])
            if len(errs) >= 5:
                break
            continue
        if w:
            left[w] = left.get(w, 0) + 1
        else:
            done += 1
    mine, now = {x["sid"] for x in LR.lines(folder)}, LR.prints(E._nb())
    rep = {"folder": str(folder), "warped": done, "left alone": left, "errors": errs,
           "other notebooks changed": sorted(k for k in set(was) | set(now) if was.get(k) != now.get(k) and k not in mine)}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "report.json").write_text(json.dumps(rep, indent=1))
    return rep


# ---------- against his warps ----------
def truth(rows: list) -> list:
    """Songs he warped, as if nobody had: from his Bar 1, does the straight grid or do the markers land nearer his warp?"""
    import warp_score as WS
    out = []
    for r in rows:
        if r.get("his_drop") is None or len(r.get("beats") or []) < 48 or not r.get("band_hits"):
            continue
        j = judge(r["beats"], {"ful": r["band_hits"], "drm": r.get("drm_hits")}, float(r["his_drop"]), r["dur"], loose=WS.is_loose(r))
        a = WS.judge(r, straight(r["beats"], float(r["his_drop"])))
        z = WS.judge(r, j["markers"]) if j["markers"] else None
        if a:
            out.append({"rel": r["rel"], "what": j["what"], "far": j.get("far"), "follows": j.get("follows", False), "there": j.get("there"), "tried": j.get("tried"), "most": bool((j.get("then") or {}).get("bad")), "trust": j["trust"], "straight": a, "markers": z})
    return out


def wobble(b: list) -> int:
    """How unevenly the beats were heard (ms): the middle distance from the middle of their two neighbours."""
    b = np.asarray(b, float)
    return round(1000 * float(np.median(np.abs(b[1:-1] - (b[:-2] + b[2:]) / 2)))) if len(b) > 2 else 0


def intro_truth(rows: list) -> list:
    """The music before his Bar 1: how near his own beats there the markers land, without and with with_intro()."""
    import sure as SU
    import warp_score as WS
    out = []
    for r in rows:
        his = sorted((float(x), float(t)) for x, t in r.get("asd_markers") or [])
        one, b = r.get("his_drop"), r.get("beats") or []
        if one is None or len(b) < 48 or len(his) < 3 or not r.get("band_hits") or any(z[1] <= y[1] for y, z in zip(his, his[1:])):
            continue
        bpm = SU.steady_tempo(sorted(b), 0.08)
        was = scanwarp.markers(b, {"ful": r["band_hits"], "drm": r.get("drm_hits")}, one, r["dur"], bpm, loose=WS.is_loose(r))
        now = with_intro(was, b, one, 60 / bpm, r["band_hits"])
        if len(was) < 2 or now == was or not any(0 < m[1] < one - 0.05 for m in his):  # no marker of his there: only his line, carried back
            continue
        H = WarpMap(his)
        k = np.arange(np.ceil(H.beat(max(b[0], 0.0))), np.round(H.beat(one)))
        t = H.time(k)
        near = lambda mk: float(np.mean(np.abs(WarpMap(mk).time(np.round(WarpMap(mk).beat(t))) - t) <= 0.04))  # noqa: E731
        if len(k) >= 4:
            out.append({"rel": r["rel"], "beats": len(k), "straight": near(straight(b, one)), "was": near(was), "now": near(now),
                        "off": round(1000 * float(np.median(np.abs(WarpMap(straight(b, one)).time(np.round(WarpMap(now).beat(np.array([x for x in b if x < one])))) - np.array([x for x in b if x < one]))))),
                        "wobble": wobble([x for x in b if x < one]), "his": sum(0 < m[1] < one - 0.05 for m in his)})
    return out


def one_truth(rows: list) -> list:
    """Scan's Bar 1 against his, before and after shift(): songs where both are on the same beat."""
    import sure as SU
    out = []
    for r in rows:
        one, his, b = r.get("scan_bar1_now"), r.get("his_drop"), r.get("beats") or []
        if one is None or his is None or len(b) < 48 or not r.get("band_hits") or abs(one - his) > 0.12:
            continue
        main = 60 / SU.steady_tempo(sorted(b), 0.08)
        on = played(b, r["band_hits"], one, main)
        now = offs(straight(b, one), on, main)
        got = shift(b, one, on, main, now) if not now["bad"] else None
        out.append({"rel": r["rel"], "steady": steady_tempo(b) is not None, "was": round((one - his) * 1000, 1), "by": got["by"] if got else 0.0})
    return out


def summary(rows: list) -> dict:
    t: dict = {}
    for r in rows:
        k = t.setdefault(r["kind"], {})
        w = r["what"] if r["what"] != "left" else "left: " + r["why"].split(":")[0]
        k[w] = k.get(w, 0) + 1
    return t


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("do", choices=("plan", "redo", "truth", "write"))
    ap.add_argument("file", nargs="?", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--heard", type=Path, help="redo: the .heard.jsonl the old plan kept, when it isn't beside it")
    ap.add_argument("--rel", action="append", help="plan, write: only this song (write: more than one may be given)")
    ap.add_argument("--songs", type=int)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.do == "truth":
        import warp_score as WS
        rows = WS.load(a.file)["rows"]
        ones = one_truth(rows)
        for name, q in (("all", ones), ("steady", [x for x in ones if x["steady"]]), ("moved", [x for x in ones if x["by"]])):
            if q:
                w, z = np.abs([x["was"] for x in q]), np.abs([x["was"] + x["by"] for x in q])
                print(f"Bar 1, {name}: {len(q)} songs | ms off his, median {np.median(w):.0f} -> {np.median(z):.0f} | within 10 ms {np.mean(w <= 10):.0%} -> {np.mean(z <= 10):.0%} | nearer {np.sum(z < w - 3)}, further {np.sum(z > w + 3)}")
        for x in ones:
            if x["by"]:
                print(f"  {x['was']:+.0f} ms, moved {x['by']:+.0f} -> {x['was'] + x['by']:+.0f} | {Path(x['rel']).stem}")
        for x in intro_truth(rows):
            print(f"  intro, {x['beats']} beats ({x['his']} of his markers): within 40 ms of his, straight {x['straight']:.0%}, before {x['was']:.0%}, now {x['now']:.0%} | wobble {x['wobble']} off {x['off']} ms | {Path(x['rel']).stem}")
        got = truth(rows)
        for x in got:
            if x["what"] == "warp" and x["most"]:
                print(f"warped, a stretch still off: near {x['straight']['near']:.0%} -> {x['markers']['near']:.0%} | {Path(x['rel']).stem}")
            if x["far"]:
                print(f"{x['what']:<5} follows {x['follows']!s:<5} {x['far']} | hits there {x['there']} tried {x['tried']} | near {x['straight']['near']:.0%} -> {x['markers']['near'] if x['markers'] else 0:.0%}, slipped {x['straight']['slipped']:.0%} -> {x['markers']['slipped'] if x['markers'] else 0:.0%} | {Path(x['rel']).stem}")
        for lo, hi in ((0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.01), (0, 1.01)):
            q = [x for x in got if x["markers"] and lo <= x["trust"] < hi]
            if q:
                n = lambda k: np.mean([x[k]["near"] for x in q])  # noqa: E731
                better = sum(x["markers"]["near"] > x["straight"]["near"] + 0.02 for x in q)
                worse = sum(x["markers"]["near"] < x["straight"]["near"] - 0.02 for x in q)
                print(f"trust {lo:.1f}-{min(hi, 1):.1f}: {len(q):>3} songs | within 30 ms of his: straight {n('straight'):.0%}, markers {n('markers'):.0%} | better {better}, worse {worse}")
        if a.out:
            a.out.write_text(json.dumps(got))
        return
    import engine as E
    import library_run as LR
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    hands = LR.Hands()
    if a.do == "plan":
        rels = a.rel if a.rel else [r for r, x in hands.tray.items() if x.get("st") == "done"]
        got = plan(rels, hands, say=lambda s: print(s, flush=True), heard=a.out and a.out.with_suffix(".heard.jsonl"))
        if a.out:
            a.out.write_text(json.dumps(got))
        print(json.dumps({"songs": summary(got["rows"]), "left out": got["left out"]}, indent=1))
        return
    if a.do == "redo":
        got = redo(json.loads(a.file.read_text())["rows"], a.heard or a.file.with_suffix(".heard.jsonl"), hands, a.songs, say=lambda s: print(s, flush=True))
        a.out.write_text(json.dumps(got))
        print(json.dumps({"songs": summary([{**r, "what": r["what"] + (": " + r["why"].split(":")[0] if r["what"] == "keep" else "")} for r in got["rows"]]), "left out": got["left out"]}, indent=1))
        return
    folder = E.STATE / "undo" / "library-run" / (time.strftime("%Y%m%d-%H%M%S") + "-drift")
    print(json.dumps(write([r for r in json.loads(a.file.read_text())["rows"] if not a.rel or r["rel"] in a.rel], hands, folder, a.songs, a.write), indent=1))


if __name__ == "__main__":
    main()
