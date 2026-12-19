"""Bar 1 placement: where the song's 1 lands, decided in one place (Dec 18 2026, thread "Improve the app's code
structure again").

Every way of setting Bar 1 ends here: Scan's own guess while it builds a warp, Andy's moves from the ruler, the arrow
keys, Check and the Lab, a "Regrid from this 1", and the rack's pad starts (which use the same zero-line nudge).

Two rules:
- SCAN'S GUESS snaps onto a hit first (Andy 18:41 Dec 18): the Drums' nearest hit when the drums play in Bar 1, else
  the Tonal's when it plays music there, never more than 70 ms or a fifth of a beat away.
- A HAND MOVE stays where Andy put it (Andy's card, 22:52 Dec 18): no second snap after he lets go, an Option (free)
  drag stays free. The page's own snap while he drags (to a hit he can see) is the only snap a hand move gets.
Both then nudge the 1 by under 1 ms onto the zero line (Andy 20:24 Dec 18), so no clip starts with a click. The nudge
listens to the same files every time: the full song plus every stem that isn't in Silent stems.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

WIN = 0.001   # the zero-line nudge looks this far either side (seconds)
CTX = 0.005   # ... over this much audio either side, to scale each wave by its own loudness
STEP = 1 / 96000
HIT_WIN = 0.07  # Scan's guess snaps to a hit this close (and never more than a fifth of a beat)


# ---------- the zero line ----------

def zero_offset(reads, win: float = WIN, ctx: float = CTX) -> float:
    """How far (seconds, within +-win) to move so that every wave in reads is closest to the zero line together.
    reads = [(audio file, the time in that file that is "here")]. Each wave is scaled by its own loudness around that
    time, so a loud stem doesn't outvote a quiet one; a wave that is silent there can't click and is left out; an
    unreadable file is skipped. Ties go to the smaller move. 0.0 when nothing is readable."""
    import soundfile as sf
    waves = []
    for f, t in reads:
        try:
            with sf.SoundFile(str(f)) as fh:
                sr = fh.samplerate
                a = max(0, int((float(t) - ctx) * sr))
                fh.seek(a)
                y = fh.read(int(2 * ctx * sr), always_2d=True)
        except Exception:  # noqa: BLE001
            continue
        if not len(y):
            continue
        y = y.mean(axis=1)
        sc = float(np.sqrt(np.mean(y ** 2)))
        if sc < 1e-5:
            continue
        waves.append((y / sc, a / sr - float(t), sr))
    if not waves:
        return 0.0
    cand = np.arange(-win, win + 1e-9, STEP)
    cost = np.zeros(len(cand))
    for y, off, sr in waves:
        cost += np.abs(np.interp(cand, off + np.arange(len(y)) / sr, y))
    return float(cand[int(np.argmin(cost + 1e-4 * np.abs(cand) / win))])


def on_zero_line(t: float, paths, win: float = WIN, ctx: float = CTX) -> float:
    """t nudged (under win) to where every file in paths is closest to the zero line, all read at the same time t."""
    return round(float(t) + zero_offset([(f, t) for f in paths], win, ctx), 6)


def files(song: Path) -> list[Path]:
    """What the Bar 1 nudge listens to: the full song and each stem that isn't a silent (bleed-only) one."""
    import engine as E
    out = [Path(song)]
    for k in ("drm", "ton", "vox"):
        f = E.stem_path(Path(song), k)
        if f and "Silent stems" not in str(f.parent):
            out.append(f)
    return out


# ---------- Scan's hit snap ----------

def snap_to_hit(mk, hits_for, checks=None, win: float = HIT_WIN):
    """Scan's guess only. The Bar 1 warp marker moves onto the nearest hit within win (never more than a fifth of a
    beat) of the Drums stem when the drums play in Bar 1 (2+ hits in its first bar), else of the Tonal stem when it
    plays music there (2+ hits in the bar), else stays. hits_for(kind) -> sorted hit seconds or None.
    Returns the markers (Bar 1 moved, nothing else)."""
    z = _one(mk)
    if z is None:
        return mk
    t = float(mk[z][1])
    nxt = next((m for m in mk[z + 1:] if m[0] > 0), None)
    spb = (float(nxt[1]) - t) / float(nxt[0]) if nxt else 0.5
    w, bar = min(win, 0.2 * spb), 4 * spb
    for kind, label in (("drm", "Drums"), ("ton", "Tonal")):
        try:
            h = hits_for(kind)
        except Exception:  # noqa: BLE001
            h = None
        if not h:
            continue
        h = np.asarray(h, float)
        if int(((h >= t - w) & (h < t + bar - w)).sum()) < 2:
            continue  # this stem doesn't play in Bar 1
        j = int(np.argmin(abs(h - t)))
        if abs(h[j] - t) > w:
            continue
        out = [list(m) for m in mk]
        out[z][1] = round(float(h[j]), 4)
        if checks is not None:
            checks.append(f"Bar 1 on the {label} hit ({(h[j] - t) * 1000:+.0f} ms)")
        return out
    return mk


# ---------- the one entry point ----------

def place(mk, paths, *, by_hand: bool, hits_for=None, checks=None):
    """The warp markers with their Bar 1 marker placed. by_hand: Andy put it there, so it only gets the zero-line nudge;
    otherwise (Scan's guess) it snaps to a hit first when hits_for is given. paths = the files the nudge listens to
    (files(song)). Other markers are never touched. Returns new markers (or mk itself when there is no Bar 1)."""
    if _one(mk) is None:
        return mk
    if not by_hand and hits_for is not None:
        mk = snap_to_hit(mk, hits_for, checks)
    z = _one(mk)
    zt = on_zero_line(float(mk[z][1]), paths)
    if zt == mk[z][1]:
        return mk
    if checks is not None:
        checks.append(f"Bar 1 on the zero line ({(zt - float(mk[z][1])) * 1000:+.2f} ms)")
    out = [list(m) for m in mk]
    out[z][1] = zt
    return out


def move(mk, drop: float):
    """Andy moves the 1 to time drop (Andy 21:16 Dec 18, Message to Michael): only the Bar 1 marker moves; the markers
    already on the music keep their times, and every beat is renumbered when the 1 lands on another beat (the audio
    between stretches a little). mk: [beat, seconds]. Returns (new markers, n) where n is the old beat number the new 1
    sits on (whole beats; what the Section and anything else counted from Bar 1 shift by), or (None, 0) when there is
    no map to move it in (fewer than 2 markers).
    Andy 23:49 Dec 18 "moving the bar 1 is still regridding": a 1 dragged before the first marker (a map that starts on
    Bar 1) or after the last one used to give up here, and the save rebuilt the whole grid. Now the beat is counted on
    past the ends at the end markers' tempo, and a marker the 1 would cross (one that sat between it and its beat) is
    dropped, so a plain drag never falls back to a rebuild."""
    mk = sorted([float(b), float(t)] for b, t in (mk or []))
    if len(mk) < 2 or drop is None or float(drop) < 0:
        return None, 0
    from warpmap import WarpMap
    drop = float(drop)
    n = round(WarpMap(mk).beat(drop))
    out = [[b - n, t] for b, t in mk if abs(b - n) > 1e-6 and abs(t - drop) > 1e-3]
    out = [m for m in out if (m[0] < 0) == (m[1] < drop)]  # nothing may cross the new 1
    out = sorted(out + [[0.0, drop]])
    if len(out) < 2 or any(out[i][1] >= out[i + 1][1] or out[i][0] >= out[i + 1][0] for i in range(len(out) - 1)):
        return None, 0
    return out, n


def _one(mk):
    return next((i for i, m in enumerate(mk or []) if abs(float(m[0])) < 1e-6), None)
