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


def tempo_sections(markers) -> list[dict]:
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
    return [{"b0": s["b0"], "b1": s["b1"], "beats": s["beats"], "bpm": round(s["bpm"], 2)} for s in out]


def main_tempo(markers) -> float | None:
    """The tempo most of the song is played at, or None when the song has no real tempo change (then every caller
    keeps the tempo it always used). Sections within 3% of each other count together (a 96 verse and a 96 last
    verse); the biggest pile of beats wins; its tempo is the beat-weighted one of its sections."""
    secs = [s for s in tempo_sections(markers) if s["beats"] > 0]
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
    return round(best, 3)


def song_tempo(markers) -> float | None:
    """The tempo a warped song is named, tagged and played at: the most-used one for a song with tempo changes,
    else first to last marker, rounded to a whole number (Andy 06:48 Dec 18: "the app stretches the song to the
    nearest whole number")."""
    mk = sorted((float(b), float(t)) for b, t in markers)
    if len(mk) < 2:
        return None
    m = main_tempo(mk)
    t = m if m is not None else 60 * (mk[-1][0] - mk[0][0]) / max(1e-6, mk[-1][1] - mk[0][1])
    return float(round(t)) or t
