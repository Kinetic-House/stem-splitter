"""Beats <-> seconds through a song's warp markers, in one place (Dec 17 architecture review idea 4).

Between two warp markers, time is straight-line between them. Before the first marker and after the last, it carries on
at the tempo of the nearest stretch (the first two or the last two markers), as Live does. Before this module, 11 copies
did this three different ways; four froze at the first/last marker, so an Intro before the first marker got the
marker's time.

    wm = WarpMap.of(song)        # None when the song has no warp (fewer than 2 markers)
    wm.time(b)                   # beats from 1.1.1 -> seconds; a number or an array
    wm.beat(t)                   # seconds -> beats
"""
from __future__ import annotations

import math

import numpy as np


class WarpMap:
    def __init__(self, markers):
        mk = sorted((float(m[0]), float(m[1])) for m in markers)
        if len(mk) < 2:
            raise ValueError("a warp map needs 2 markers")
        self.markers = mk
        self.b = np.array([m[0] for m in mk], float)
        self.t = np.array([m[1] for m in mk], float)
        b, t = self.b, self.t
        self._spb0 = (t[1] - t[0]) / max(1e-9, b[1] - b[0])      # seconds per beat of the first stretch
        self._spb1 = (t[-1] - t[-2]) / max(1e-9, b[-1] - b[-2])  # ... and of the last

    @classmethod
    def of(cls, song) -> "WarpMap | None":
        """The full song's (or a stem's) warp from its .asd; None without one."""
        import engine as E
        mk = (E.read_asd(song) or {}).get("markers") or []
        return cls(mk) if len(mk) >= 2 else None

    def time(self, b):
        x = np.asarray(b, float)
        y = np.where(x < self.b[0], self.t[0] + (x - self.b[0]) * self._spb0,
                     np.where(x > self.b[-1], self.t[-1] + (x - self.b[-1]) * self._spb1, np.interp(x, self.b, self.t)))
        return float(y) if y.ndim == 0 else y

    def beat(self, t):
        x = np.asarray(t, float)
        y = np.where(x < self.t[0], self.b[0] + (x - self.t[0]) / self._spb0,
                     np.where(x > self.t[-1], self.b[-1] + (x - self.t[-1]) / self._spb1, np.interp(x, self.t, self.b)))
        return float(y) if y.ndim == 0 else y


# ---------- songs with tempo changes (Andy 05:56 Dec 18) ----------
# "Can we make the bpm analysis for songs that have tempo changes or sections with different bpms, and then the app
# warps them to the tempo that is most used for the song?" The warp markers already follow every section's own beats,
# so a warped song plays at one tempo in Live and in the app whatever it changes to. What changes here is WHICH one
# tempo: the one most of the song is played at, not the average of first-to-last marker (a 96 song with a 120 chorus
# used to come out ~104, a tempo it never plays at). A song without a real change keeps its old tempo exactly.
SECTION_TOL = 0.04   # a stretch joins the section it follows when within 4% of the section's tempo
CHANGE_MIN = 0.06    # a section counts as another tempo when more than 6% away from the main one ...
CHANGE_BEATS = 16    # ... and at least 4 bars long


def _sections(markers) -> list[dict]:
    """tempo_sections before rounding: what main_tempo and the page's wpSections (app/ui/warp.js) work from."""
    """The song's tempo sections from its warp markers [[beat, sec], ...]: runs of marker-to-marker stretches within
    4% of each other. Each: {"b0", "b1" (beats), "bpm", "beats"}. Short wobbles (under 4 bars) stay separate
    sections; callers that only want real changes look at "beats"."""
    mk = sorted((float(b), float(t)) for b, t in markers)
    out: list[dict] = []
    for (b0, t0), (b1, t1) in zip(mk, mk[1:]):
        if b1 - b0 <= 1e-6 or t1 - t0 <= 1e-6:
            continue
        bpm = 60 * (b1 - b0) / (t1 - t0)
        cur = out[-1] if out else None
        if cur and abs(bpm / cur["bpm"] - 1) <= SECTION_TOL and abs(cur["b1"] - b0) < 1e-6:
            n = cur["beats"] + (b1 - b0)
            cur["secs"] += t1 - t0
            cur.update(b1=b1, beats=n, bpm=60 * n / cur["secs"])
        else:
            out.append({"b0": b0, "b1": b1, "beats": b1 - b0, "secs": t1 - t0, "bpm": bpm})
    return out


def tempo_sections(markers) -> list[dict]:
    """The song's tempo sections from its warp markers [[beat, sec], ...]: runs of marker-to-marker stretches within
    4% of each other. Each: {"b0", "b1" (beats), "bpm", "beats"}. Short wobbles (under 4 bars) stay separate
    sections; callers that only want real changes look at "beats"."""
    return [{"b0": s["b0"], "b1": s["b1"], "beats": s["beats"], "bpm": round(s["bpm"], 2)} for s in _sections(markers)]


def _main(markers) -> float | None:
    """main_tempo before rounding (the same steps as the page's wpMainTempo)."""
    secs = [s for s in _sections(markers) if s["beats"] > 0]
    if not secs:
        return None
    best, best_n = None, -1.0
    for s in secs:
        pile = [x for x in secs if abs(x["bpm"] / s["bpm"] - 1) <= 0.03]
        n = sum(x["beats"] for x in pile)
        if n > best_n:
            best_n = n
            best = 60 * n / sum(60 * x["beats"] / x["bpm"] for x in pile)
    if not any(s["beats"] >= CHANGE_BEATS and abs(s["bpm"] / best - 1) > CHANGE_MIN for s in secs):
        return None
    return best


def main_tempo(markers) -> float | None:
    """The tempo most of the song is played at, or None when the song has no real tempo change (then every caller
    keeps the tempo it always used). Sections within 3% of each other count together (a 96 verse and a 96 last
    verse); the biggest pile of beats wins; its tempo is the beat-weighted one of its sections."""
    m = _main(markers)
    return None if m is None else round(m, 3)


def song_tempo(markers) -> float | None:
    """The tempo a warped song is named, tagged and played at: the most-used one for a song with tempo changes,
    else first to last marker, rounded to a whole number (Andy 06:48 Dec 18: "the app stretches the song to the
    nearest whole number")."""
    mk = sorted((float(b), float(t)) for b, t in markers)
    if len(mk) < 2:
        return None
    m = _main(mk)  # unrounded, and rounded half up like the page's Math.round (wpSongTempo), so both say the same tempo
    t = m if m is not None else 60 * (mk[-1][0] - mk[0][0]) / max(1e-6, mk[-1][1] - mk[0][1])
    return float(math.floor(t + 0.5)) or t


def fill_quiet(main, extra, reach: float = 2.0, few: int = 3) -> list[float]:
    """main's hits, plus extra's hits wherever main is quiet: fewer than `few` main hits within `reach` seconds either
    side (a stray bleed hit in a drumless intro doesn't count as the drums playing). Sorted."""
    import bisect
    M = sorted(float(h) for h in main)
    keep = [float(h) for h in extra if bisect.bisect_right(M, h + reach) - bisect.bisect_left(M, h - reach) < few]
    return sorted(M + keep)


# ---------- drift markers on open (Andy 18:27 Dec 18 "auto markers") ----------
def drift_bars(markers, hits, tol: float = 0.03, bar: int = 4) -> list[list[float]]:
    """Where the drums drift off the warp grid (Brain Damage's last 12 bars ran 20-60 ms ahead with no marker), the
    bar's 1 gets a warp marker on the drums, bar by bar from Bar 1. A bar counts as drifted when the median of its beats'
    nearest drum hits (each within a quarter of a beat) is further off than tol (the "Let the band drift up to" setting,
    30 ms). Bars that already have a marker are left alone. Returns the markers to add, [[beat, sec], ...], walking the
    map as it grows. Worked out here, with the song, so the page only shows them (it used to work this out itself)."""
    import bisect
    if not markers or len(markers) < 2 or not hits or len(hits) < 8:
        return []
    H = sorted(float(h) for h in hits)

    def near(t, w):
        i = bisect.bisect_left(H, t)
        best, d = None, w
        for j in (i - 1, i):
            if 0 <= j < len(H) and abs(H[j] - t) <= d:
                d, best = abs(H[j] - t), H[j]
        return best

    P = sorted([float(b), float(t)] for b, t in markers)
    add, last = [], P[-1][0]
    wm = WarpMap(P)
    # Andy 21:3x Dec 20 (Behind Blue Eyes: 73 bars of music before the drums, before Bar 1): bars before Bar 1 count too,
    # from the first marker's bar (still on Bar 1's bar lines).
    B = float(math.floor(P[0][0] / bar) * bar) if P[0][0] < 0 else 0.0
    while B + bar <= last + 1e-6:
        if not any(abs(m[0] - B) < 0.05 for m in P):
            offs, one = [], None
            for j in range(bar):
                t = wm.time(B + j)
                h = near(t, 0.25 * (wm.time(B + j + 1) - t))
                if h is not None:
                    offs.append(h - t)
                    if j == 0:
                        one = h - t
            if len(offs) >= 2:
                med = sorted(offs)[len(offs) // 2]
                if abs(med) > tol:
                    off = one if one is not None and abs(one - med) <= 0.015 else med
                    m = [B, round(wm.time(B) + off, 4)]
                    add.append(m)
                    P = sorted(P + [m])
                    wm = WarpMap(P)
        B += bar
    return add


def fill_half_stretches(beats, downs, period, low_hits=None, min_beats: int = 8):
    """Andy 21:3x Dec 20 (Behind Blue Eyes): Beat This tracked the 73-bar acoustic intro at half speed (66 vs 132 BPM),
    so the grid gave it 38 bars. Where a run of at least min_beats beats is 1.8-2.2 x `period` (the song's beat) apart,
    the midpoints are added, and each bar there becomes two (a down between two downs). With low_hits (the Tonal
    stem's low end), at least half the midpoints must have a hit within an eighth of a beat, or the run is left alone
    (a slow part that really is slow). Returns (beats, downs, runs added [(t0, t1), ...])."""
    import bisect
    b = sorted(float(x) for x in beats)
    d = sorted(float(x) for x in downs)
    if len(b) < min_beats + 1 or not period or period <= 0:
        return b, d, []
    H = sorted(float(h) for h in low_hits) if low_hits else None
    gaps = [b[i + 1] - b[i] for i in range(len(b) - 1)]
    half = [1.8 * period <= g <= 2.2 * period for g in gaps]
    runs, i = [], 0
    while i < len(half):
        if not half[i]:
            i += 1
            continue
        j = i
        while j < len(half) and half[j]:
            j += 1
        if j - i >= min_beats:
            runs.append((i, j))  # gaps i..j-1, beats i..j
        i = j

    def near(t, w):
        k = bisect.bisect_left(H, t)
        return any(0 <= q < len(H) and abs(H[q] - t) <= w for q in (k - 1, k))

    add_b, add_d, done = [], [], []
    for i, j in runs:
        mids = [(b[k] + b[k + 1]) / 2 for k in range(i, j)]
        if H is not None and sum(near(m, period / 4) for m in mids) < 0.5 * len(mids):
            continue
        add_b += mids
        t0, t1 = b[i], b[j]
        dd = [x for x in d if t0 - 1e-6 <= x <= t1 + 1e-6]
        add_d += [(dd[k] + dd[k + 1]) / 2 for k in range(len(dd) - 1)]
        done.append((round(t0, 3), round(t1, 3)))
    return sorted(b + add_b), sorted(d + add_d), done
