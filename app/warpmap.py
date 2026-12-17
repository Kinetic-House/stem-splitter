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
