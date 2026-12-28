"""Songs in 3 (Andy's grill, Dec 23 2026, thread "Settle songs in 3 and time signatures").

The beat tracker hears some songs with bars of 3 beats (111 of 3,183 on Dec 23). Two kinds:

- A slow 12/8 (or 6/8) ballad: the tracker counts the small pulse (These Arms of Mine at 176). Andy: count it at the
  BIG beat (a third of the pulse, ~59), one song bar = one Live bar, triplet grid.
- A real waltz (3/4): Andy: keep its real tempo on Live's 4/4 grid. Its 3-beat loop runs over the grid and resets every
  12 beats (4 bars of 3/4 = 3 Live bars). Parts snap to the waltz 1s, loops are 12 beats long.

Scan guesses which from the drums (Andy's card 00:16): in a 12/8 ballad the snare plays on big beats 2 and 4, so it
repeats every 6 pulses but not every 3; in a waltz the snare repeats every bar (3 beats). Tested on his library on
Dec 23 (snare repeat at 6 minus at 3: These Arms of Mine 0.97, Moulin Rouge -0.01, Christmas Time Is Here -0.14).
No drums to go on: a pulse whose third is 40 BPM or more is a ballad, else a waltz. He fixes it in Check either way.

Scan's guess is kept on the song as mark "time_scan"; his own pick is mark "time" (grooves.time_sig reads both).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

TRIPLE_TIMES = ("12/8", "6/8")  # counted at the big beat, on the triplet grid
THREES = 0.5      # share of the tracker's bars that are 3 beats long for a song to count as "heard in 3s"
SNARE_GAP = 0.15  # snare repeat at 6 pulses minus at 3: at least this = a 12/8 ballad
SLOW_BIG = 40     # no drums: the pulse's third at or above this = a ballad


def threes(beats, downs) -> float:
    """The share of the tracker's bars (downbeat to downbeat) that are 3 beats long."""
    b = np.asarray(beats, float)
    d = np.asarray(downs, float)
    if len(b) < 8 or len(d) < 8:
        return 0.0
    pos = np.searchsorted(b, d - 0.03)
    gaps = np.diff(pos)
    return float(np.mean(gaps == 3)) if len(gaps) else 0.0


def _ac(x, lag: int) -> float:
    x = np.asarray(x, float)
    if not 0 < lag < len(x) // 2:
        return 0.0
    x = x - x.mean()
    den = float((x * x).sum()) + 1e-9
    return float((x[:-lag] * x[lag:]).sum()) / den


def kind_from(snare, pulse_bpm: float) -> str:
    """"12/8" or "3/4" for a song heard in 3s, from its snare level per pulse (None or flat = no drums)."""
    s = None if snare is None else np.asarray(snare, float)
    if s is not None and len(s) >= 24 and float(s.std()) > 1e-6:
        # a big beat under SLOW_BIG means the tracker already counted something slower than the pulse (Dec 23 redo:
        # 13 songs landed at 31-39 BPM, e.g. Barry White 93.7 -> 30.9): keep the tempo as heard, as a waltz
        return "12/8" if _ac(s, 6) - _ac(s, 3) >= SNARE_GAP and pulse_bpm / 3 >= SLOW_BIG else "3/4"
    return "12/8" if pulse_bpm / 3 >= SLOW_BIG else "3/4"


def felt(beats, downs, kind: str):
    """The grid Scan keeps for its guess: a ballad on its big beat (every 3rd pulse, on the tracker's 1s, bars of 4 big
    beats from its first 1); a waltz as heard. Returns (beats, downs)."""
    b = np.asarray(beats, float)
    d = np.asarray(downs, float)
    if kind not in TRIPLE_TIMES or len(b) < 12:
        return b, d
    di = np.searchsorted(b, d - 0.03)
    di = di[di < len(b)]
    ph = int(np.bincount(di % 3, minlength=3).argmax()) if len(di) else 0
    f = b[ph::3]
    return f, f[0::4]


def four_grid(beats, downs):
    """A song heard in 3s on the 4/4 grid: its big beat (every 3rd pulse, on the tracker's 1s), brought inside Andy's
    60-190 range (sure.fence_grid). Returns (beats, downs, word)."""
    import sure
    f, fd = felt(beats, downs, TRIPLE_TIMES[0])
    nb, nd, said = f, fd, []
    for _ in range(2):  # a slow waltz's big beat can sit under 30: doubled twice, one Live bar = one waltz bar
        nb, nd, w = sure.fence_grid(nb, nd)
        if not w:
            break
        said.append(w)
    return nb, nd, "big beat" + (f", {said[-1]}" if said else "")


def guess(song: Path, beats, downs) -> str | None:
    """Scan's time for a song: "12/8" or "3/4" when the tracker hears it in 3s, else None (4/4)."""
    if threes(beats, downs) <= THREES:
        return None
    import engine as E
    b = np.asarray(beats, float)
    snare = None
    try:
        if E.stem_path(song, "drm") is not None:
            snare = E._beat_levels(song, b)["snare"]
    except Exception:  # noqa: BLE001
        snare = None
    return kind_from(snare, 60.0 / float(np.median(np.diff(b))))


def apply(song: Path, beats=None, downs=None, by: str = "scan") -> dict | None:
    """Scan's guess for one song, kept on it: mark time_scan, and a ballad's grid moved to its big beat (the old grid
    stays in the notebook's history). Returns {"time", "bpm_was", "bpm"} or None for a song in 4."""
    import engine as E
    if beats is None:
        g = E._cached_beats(song)
        if g is None:
            return None
        beats, downs, note = g
    else:
        note = ""
    k = guess(song, beats, downs)
    if k is None:
        return None
    b0 = np.asarray(beats, float)
    bpm_was = 60.0 / float(np.median(np.diff(b0)))
    # Andy's card Dec 28 04:32 UTC ("Like Mistake", replaces his Dec 23 "a waltz keeps its real tempo"): every song heard
    # in 3s, waltz or ballad, goes on its big beat so each Live bar line lands on a 1 of the 3-count, and a big beat
    # under his 60 BPM floor is doubled (a waltz counted at 134 reads 89: one Live bar = two waltz bars). The triplet
    # grid still holds every counted pulse, so the song's time is kept as 12/8 either way.
    nb, nd, how = four_grid(beats, downs)
    with E.LOCK:
        E._nb().set_grid(song, nb, nd, f"in 3: {how} (was {bpm_was:.1f}, {note})"[:200], by=by,
                         why="in 3: big beat on the 4/4 grid", model=E._nb().grid_model(song))
    k = TRIPLE_TIMES[0]
    E.save_mark(song, time_scan=k)
    return {"time": k, "bpm_was": round(bpm_was, 1), "bpm": round(60.0 / float(np.median(np.diff(nb))), 1)}
