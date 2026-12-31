"""Scan's own warp markers (Andy's cards Dec 27-28: Scan sets the songs it is sure of by itself).

One fixed tempo from Bar 1, and the audio pulled onto it: the beats Scan heard, each on its hit, then only the markers
the song needs. Which markers are needed (every hit locked to its beat, _lock), the music before Bar 1 and
the two end markers that hold the tempo follow the page's own rules (app/ui/hand.js lockMarks, handPickupMarks,
handFix), so the song opens like one he warped; tests/test_scanwarp.py runs the page's code on the same input. A loose
drumless song gets a marker on every bar.

Arithmetic on lists only: no audio is read and nothing is saved. Who may be written to is the caller's job.

    markers(beats, hits, bar1, dur, bpm=None, fills=(), loose=False, drm_all=None, corners=(), average=False) -> [[beat, seconds], ...]
    on_hits(beats, hits, bar1) -> 0 to 1; under TRUST the markers are doubtful
"""
from __future__ import annotations

import bisect
import math

import pickup
import steady
import warpmap

THIN_MS, LONE_MS, THIN_AVG, PHRASE = 5.0, 15.0, 8, 16  # hand.js THIN_MS, LONE_MS, THIN_AVG, PHRASE_BEATS
LONE, LOOSE, JERK, QUIET = 0.04, 0.012, 0.05, 16  # _lock (hand.js LOCK_*): s, s, share of the speed, beats
STEEP, LOOSER = 0.14, 0.02  # ... and where the speed would jump more than Andy has heard and liked (E.T.I., Answer)
PICK_CLOSE = 0.025
SNAP = 0.04  # s: a hit this near a heard beat is that beat (hand.js quantize, onIt)
TRUST = 0.9  # on_hits: of 117 checked songs Scan was sure of, 60 reach it and 54 of those match his warp (85 of all 117)


def _r3(x: float) -> float:
    return math.floor(x * 1000 + 0.5) / 1000  # as the page's Math.round


def _near(xs: list, t: float, w: float):
    i = bisect.bisect_left(xs, t)
    c = [x for x in xs[max(0, i - 1):i + 1] if abs(x - t) <= w]
    return min(c, key=lambda x: abs(x - t)) if c else None


def tempo(beats, bar1: float) -> float | None:
    """The one tempo the song is set to: what the page shows for a song with no warp yet (tempoNow)."""
    b = sorted(float(x) for x in beats)
    if len(b) < 8:
        return None
    k = min(range(len(b)), key=lambda i: abs(b[i] - bar1))
    return warpmap.song_tempo([[i - k, t] for i, t in enumerate(b) if i >= k])


def _count(beats: list, hits: list, bar1: float, main: float, fills: list, soft: set | None = None) -> list:
    """soft, when given, gets the beats with no hit under them. Every beat Scan's listener heard from Bar 1 on, on the hit it belongs to (within SNAP), else where it was heard.

    The listener keeps the count. The page's Q counts by itself from hit to hit, and on Andy's checked songs that lost
    or gained a beat on 46 of the 117 songs Scan was sure of; this did on 17, and no song got worse (tools/warp_score.py,
    Dec 28). A gap of two beats is counted as two, and a beat heard twice as one, so the bars stay whole."""
    if not beats:
        return []
    i = min(range(len(beats)), key=lambda k: abs(beats[k] - bar1))
    B, last, out = 0, beats[i], []
    d = [z - a for a, z in zip(beats, beats[1:])]

    def pace(j):
        """The band's own beat around the j-th gap where it plays a bit slower or faster than the song's one tempo: in a
        slow opening (Neighborhood #1: 112 before 130) a late beat is one beat, not two."""
        near = sorted(d[max(0, j - 4):j + 5])
        g = near[len(near) // 2]
        return g if 0.75 < g / main < 1.33 else main
    for j, t in enumerate(beats[i + 1:], i):
        n = round((t - last) / pace(j))
        if n < 1:
            continue
        B, last = B + n, t
        if any(a + 0.03 < t < z - 0.03 for a, z in fills):  # a drum fill plays as the drummer played it
            continue
        h = _near(hits, t, SNAP)
        if h is None and soft is not None:
            soft.add(float(B))
        out.append([float(B), _r3(t if h is None else h)])
    return out


def on_hits(beats, hits: dict, bar1: float) -> float:
    """How much of the song the markers can be trusted on, 0 to 1: the share of Scan's beats from Bar 1 on with a hit
    under them. Below TRUST Scan is guessing where many beats fall, and the song gets the unsure mark."""
    H = sorted(map(float, hits.get("ful") or []))
    b = [float(t) for t in beats if t >= bar1 - 0.05]
    return sum(_near(H, t, SNAP) is not None for t in b) / len(b) if b and H else 0.0


def _before(beats: list, hits: dict, drm_all, bar1: float, main: float) -> list:
    """The music before Bar 1 (hand.js handPickupMarks): a pickup's first note on its 16th, an intro counted back."""
    pre = lambda xs: sorted(float(t) for t in xs or [] if 0.02 < float(t) < bar1 - 0.05)
    raw: list = []
    for k in pickup.LEAD_STEMS:
        got = pre((drm_all or hits.get("drm")) if k == "drm" else hits.get(k))
        if len(got) >= pickup.MIN_HITS:
            raw = got
            break
    H: list = []
    for t in raw:
        if not H or t - H[-1] > 0.03:
            H.append(t)
    if not H:
        return []
    f = H[0]
    quarter = lambda x: math.floor(4 * x + 0.5) / 4
    if pickup.lead_beats(f, bar1, beats, main) > pickup.longest():
        bt = [t for t in beats if f - 0.1 <= t < bar1 - 0.3 * main]
        iv = [z - a for a, z in zip(bt, bt[1:])] + ([bar1 - bt[-1]] if bt else [])
        if len(iv) < 4:
            B = quarter((f - bar1) / main)
            return [[B, _r3(f)]] if B < 0 else []
        mean = sum(iv) / len(iv)
        out = []
        for k, t in enumerate(reversed(bt), 1):
            h = _near(H, t, 0.125 * mean)
            out.insert(0, [float(-k), _r3(t if h is None else h)])
        if f < bt[0] - 0.05:
            B = -len(bt) + quarter((f - bt[0]) / mean)
            if B < -len(bt) - 1e-6:
                out.insert(0, [B, _r3(f)])
        return out
    Bf = min(-0.25, quarter((f - bar1) / main))
    at = lambda h: Bf + (h - f) * (0 - Bf) / (bar1 - f)
    eighth = lambda x: math.floor(8 * x + 0.5) / 8
    out = [[Bf, _r3(f)]]
    if all(abs(at(h) - eighth(at(h))) * (bar1 - f) / -Bf <= PICK_CLOSE for h in H[1:]):
        return out
    for h in H[1:]:
        B = eighth(at(h))
        if out[-1][0] + 1e-6 < B <= -0.125 + 1e-6:
            out.append([B, _r3(h)])
    return out


def _smooth(pts: list, can: list) -> list:
    """Each point that can move, at the band's average time over THIN_AVG beats either side (hand.js thinSmooth)."""
    on = [m for m in pts if abs(m[0] - round(m[0])) < 1e-6]
    bs = [m[0] for m in on]
    sm = []
    for m, c in zip(pts, can):
        near = on[bisect.bisect_left(bs, m[0] - THIN_AVG):bisect.bisect_right(bs, m[0] + THIN_AVG)] if c else []
        near = [x for x in near if (x[0] < 0) == (m[0] < 0)]
        if len(near) < 3:
            sm.append(m)
            continue
        mb, mt = sum(x[0] for x in near) / len(near), sum(x[1] for x in near) / len(near)
        sxx = sum((x[0] - mb) ** 2 for x in near)
        k = sum((x[0] - mb) * (x[1] - mt) for x in near) / sxx if sxx else 0
        sm.append([m[0], _r3(mt + k * (m[0] - mb))])
    return sm


def _lock(pts: list, soft=(), alt=()) -> list:
    """Every hit on its beat (hand.js lockMarks; Andy Dec 31 2026: "use the drums stem hits to warp in", then "yes very
    goood" to six songs warped so). Every marker is a hit where it was played, never an average. A beat nobody plays on (soft)
    gets none; only in a stretch of QUIET beats or more without a hit does the listener's average time hold every 8th beat.
    A hit more than LONE off the line between the hits beside it is a push or a fill: another hit of the Drums stem (alt)
    on that line takes its place (a tambourine that keeps time beside a pushed kick), or it gets no marker.
    Where the band goes to another speed the hit is on the line of the bar before or after it (turn), so it stays. Then the fewest
    markers that keep every hit within THIN_MS, or within LOOSE where one less keeps the playback from jerking (LOOSER where the jerk is over STEEP;
    if one single hit is all that causes it, that hit is a push too)."""
    whole = lambda m: abs(m[0] - round(m[0])) < 1e-6
    can = [whole(m) and m[0] != 0 for m in pts]
    is_soft = [c and m[0] in soft for m, c in zip(pts, can)]
    sm = _smooth(pts, can) if any(is_soft) else pts
    hard = [m[0] for m, x in zip(pts, is_soft) if not x]
    P = []  # [beat, seconds, can go]
    for m, a, c, x in zip(pts, sm, can, is_soft):
        if x:
            i = bisect.bisect(hard, m[0])
            near = [abs(m[0] - h) for h in hard[max(0, i - 1):i + 1]]
            if round(m[0]) % 8 or min(near, default=QUIET) < 4 or (hard[i] if i < len(hard) else pts[-1][0]) - (hard[i - 1] if i else pts[0][0]) < QUIET:
                continue
        P.append([m[0], (a if x else m)[1], c])
    P = [p for i, p in enumerate(P) if not p[2] or ((i == 0 or p[1] > P[i - 1][1] + 0.001) and (i == len(P) - 1 or p[1] < P[i + 1][1] - 0.001))]
    line = lambda i, j, k: P[i][1] + (P[k][1] - P[i][1]) * (P[j][0] - P[i][0]) / (P[k][0] - P[i][0])
    turn = lambda j: any(0 <= k < len(P) and abs(P[j][1] - line(i, j, k)) <= LONE / 2 for i, k in ((j - 1, j - 3), (j + 1, j + 3)))
    alt = sorted(alt)
    for _ in range(2 * len(P)):  # the furthest lone hit first
        e = [abs(P[j][1] - line(j - 1, j, j + 1)) if P[j][2] and P[j + 1][0] - P[j - 1][0] <= 8 and not turn(j) else 0 for j in range(1, len(P) - 1)]
        if not e or max(e) <= LONE:
            break
        j = 1 + max(range(len(e)), key=lambda i: e[i])
        at = line(j - 1, j, j + 1)
        h = _near(alt, at, 0.01)
        if h is None:
            P.pop(j)
        else:
            P[j][1] = _r3(h)
    keep = {i for i, p in enumerate(P) if not p[2]} | {0, len(P) - 1}
    ends = sorted(keep)
    todo = list(zip(ends, ends[1:]))
    while todo:
        a, z = todo.pop()
        if z - a < 2:
            continue
        err = [abs(P[i][1] - line(a, i, z)) for i in range(a + 1, z)]
        if max(err) > THIN_MS / 1000 + 1e-9:
            w = a + 1 + max(range(len(err)), key=lambda i: err[i])
            keep.add(w)
            todo += [(a, w), (w, z)]
    keep = sorted(keep)
    speed = lambda a, z: (P[z][1] - P[a][1]) / (P[z][0] - P[a][0])
    for most, loose, lone in ((JERK, LOOSE, 0), (STEEP, LOOSER, 0), (STEEP, LOOSER, 1)):  # the worst jerk first; one that could be heard may cost a little more
        while True:
            jerk = sorted((-abs(speed(b, c) / speed(a, b) - 1), n) for n, (a, b, c) in enumerate(zip(keep, keep[1:], keep[2:]), 1) if P[b][2])
            n = next((n for j, n in jerk if -j > most and sum(abs(P[i][1] - line(keep[n - 1], i, keep[n + 1])) > loose + 1e-9 for i in range(keep[n - 1] + 1, keep[n + 1])) <= lone), None)
            if n is None:
                break
            keep.pop(n)
    return [P[i][:2] for i in keep]


def _thin(pts: list, soft=()) -> list:
    """Only the markers the song needs (hand.js thinSmooth + thinMarks at "follow the band, 2 bars"). The 1 of every 4 bars
    is pinned on its hit; in soft (no hit there: a stop, a held note) it goes like any other beat."""
    whole = lambda m: abs(m[0] - round(m[0])) < 1e-6
    can = [whole(m) and m[0] != 0 and not (m[0] > 0 and round(m[0]) % PHRASE == 0 and m[0] not in soft) for m in pts]
    sm = _smooth(pts, can)
    fixed = [m[1] for m, c in zip(pts, can) if not c]  # the average can carry a beat past a marker that stays: it goes
    ok = [not c or bisect.bisect(fixed, m[1] + 0.001) == bisect.bisect(fixed, o[1]) == bisect.bisect(fixed, m[1] - 0.001)
          for m, o, c in zip(sm, pts, can)]
    sm, can = [m for m, k in zip(sm, ok) if k], [c for c, k in zip(can, ok) if k]
    keep = {i for i, c in enumerate(can) if not c} | {0, len(sm) - 1}
    ends = sorted(keep)
    todo = list(zip(ends, ends[1:]))
    while todo:
        a, z = todo.pop()
        if z - a < 2:
            continue
        k = (sm[z][1] - sm[a][1]) / ((sm[z][0] - sm[a][0]) or 1e-9)
        err = [0 if i in (a, z) else abs(sm[i][1] - (sm[a][1] + (sm[i][0] - sm[a][0]) * k)) for i in range(a, z + 1)]
        off = [e > THIN_MS / 1000 for e in err]
        worst = [i for i in range(1, len(err) - 1) if off[i] and (off[i - 1] or off[i + 1] or err[i] > LONE_MS / 1000)]
        if worst:
            w = a + max(worst, key=lambda i: err[i])
            keep.add(w)
            todo += [(a, w), (w, z)]
    return [sm[i] for i in sorted(keep)]


def markers(beats, hits: dict, bar1: float, dur: float, bpm: float | None = None, fills=(), loose: bool = False,
            drm_all=None, notes=None, corners=(), average: bool = False) -> list:
    """The song's warp as Scan would set it, in beats from Bar 1; [] when there is no beat to go by.

    notes: every note start of the Tonal stem, given only for a song with hardly any drums. When they show it was played to
    one steady tempo (steady.py), the warp is that exact tempo with no markers but the two ends: the beat listener slips on
    such songs (Obsession, Ready for Love) and the notes don't.

    average: the old way, "Follow the band, 2 bars" (Andy's pick of Dec 26 until Dec 31), instead of every hit on its beat.

    corners (average only): seconds where the song goes to another tempo; the averaging stops there, or it rounds the change off (154 ms late
    on 88 to 60).

    beats: Scan's beats (s). hits: hits.song_hits ({"ful", "drm", "ton", "vox"}). fills: [(start, end)] in seconds,
    left as the drummer played them. loose: engine.loose_song (a drumless song that wanders: a marker every bar)."""
    b = sorted(float(x) for x in beats)
    one, dur = _r3(float(bar1)), float(dur)
    bpm = bpm or tempo(b, one)
    if not bpm or not 0 <= one < dur:
        return []
    f = steady.fit(notes, one, float(bpm)) if notes else None
    if steady.sure(f):
        beat = 60 / f["bpm"]
        return [[round(-one / beat, 4), 0.0]] * (one > 0.05) + [[0.0, one], [round((dur - one) / beat, 4), round(dur, 4)]]
    main, soft = 60 / float(bpm), set()
    add = _count(b, sorted(map(float, hits.get("ful") or [])), one, main, [(float(a), float(z)) for a, z in fills if z > a], soft)
    if loose:
        add = [m for m in add if m[0] % 4 == 0]
    add += _before(b, hits, drm_all, one, main)
    out: list = []
    for m in sorted(add + [[0.0, one]]):  # in order in beats and seconds, Bar 1 always kept
        if out and m[1] <= out[-1][1] + 0.01:
            if m[0] != 0:
                continue
            while out and m[1] <= out[-1][1] + 0.01:
                out.pop()
        out.append(m)
    if not loose and not average:
        out = _lock(out, soft, drm_all or ())
    elif not loose:
        cut = sorted({min(range(len(out)), key=lambda i: abs(out[i][1] - c)) for c in corners} - {0, len(out) - 1})
        ends = [0, *cut, len(out) - 1]
        out = out[:1] + [m for x, y in zip(ends, ends[1:]) for m in _thin(out[x:y + 1], soft)[1:]] if cut else _thin(out, soft)
    a, z = out[0], out[-1]  # the end markers: before the first and after the last, the song runs at its one tempo
    if a[1] > 0.05:
        out.insert(0, [_r3(a[0] - a[1] / main), 0.0])
    if z[1] < dur - 0.05:
        out.append([_r3(z[0] + (dur - z[1]) / main), round(dur, 4)])
    return out
