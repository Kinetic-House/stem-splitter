"""Feel detection for the song's tempo (Andy 2026-12-12, ADR 0071).

The BPM is the felt drum tempo. Two confusions are settled here, from the drums (drum stem when it exists,
else the full mix), instead of by the BPM in the file name:
- octave (70 vs 140): the tempo whose bars put the snare on beats 2 and 4 (the backbeat) wins;
- 3:2 (Beat This at about 2/3 or 3/2 of the name's BPM, swing/triplet confusion): the beat is tracked again
  near the name's BPM, and the tempo whose beat and bar repeat more clearly in the drums wins.
Only a song the feel still can't settle keeps a tempo flag."""
from __future__ import annotations

from pathlib import Path

import numpy as np

HOP, N = 256, 1024


def band_env(y, sr, lo, hi):
    """Spectral-flux onset envelope of one frequency band (numpy only). Returns (env, seconds per frame)."""
    mono = (y.mean(axis=1) if y.ndim > 1 else y).astype(np.float32)
    if len(mono) < N * 2:
        return np.zeros(1, np.float32), HOP / sr
    frames = np.lib.stride_tricks.sliding_window_view(mono, N)[::HOP]
    win = np.hanning(N).astype(np.float32)
    f = np.fft.rfftfreq(N, 1 / sr)
    sel = (f >= lo) & (f < hi)
    env = np.empty(len(frames), np.float32)
    prev = None
    for i in range(0, len(frames), 4096):
        m = np.log1p(100 * np.abs(np.fft.rfft(frames[i:i + 4096] * win, axis=1)[:, sel]))
        d = np.diff(m, axis=0, prepend=m[:1] if prev is None else prev[None])
        env[i:i + len(m)] = np.maximum(d, 0).sum(axis=1)
        prev = m[-1]
    env -= np.median(env)
    return np.maximum(env, 0), HOP / sr


def _at(env, dt, times, win=0.03):
    """Peak of env within +-win s of each time."""
    w = max(1, int(win / dt))
    out = []
    for t in times:
        i = int(t / dt)
        seg = env[max(0, i - w):min(len(env), i + w + 1)]
        out.append(float(seg.max()) if len(seg) else 0.0)
    return np.asarray(out)


def bar_phase(kick, dt, beats):
    """Which beat (0-3) is the 1: the phase whose beats carry the most kick."""
    k = _at(kick, dt, beats)
    return int(np.argmax([k[p::4].mean() if len(k[p::4]) else 0 for p in range(4)]))


def backbeat(kick, snare, dt, beats):
    """Snare on beats 2 and 4 against beats 1 and 3 (higher = this tempo's bars carry a backbeat)."""
    if len(beats) < 16:
        return 0.0
    p = bar_phase(kick, dt, beats)
    s = _at(snare, dt, beats)
    pos = (np.arange(len(beats)) - p) % 4
    on, off = s[(pos == 1) | (pos == 3)], s[(pos == 0) | (pos == 2)]
    return float(on.mean() / (off.mean() + 1e-6)) if len(on) and len(off) else 0.0


def periodicity(env, dt, period):
    """Normalised autocorrelation of the drums' onsets at one beat and one bar of this tempo."""
    e = env - env.mean()
    den = float((e * e).sum()) + 1e-9
    out = 0.0
    for mult in (1, 4):
        lag = int(round(mult * period / dt))
        if 0 < lag < len(e) // 2:
            out += float((e[:-lag] * e[lag:]).sum()) / den
    return out


def track(env, dt, bpm, tight=100.0):
    """Dynamic-programming beat tracker held near bpm (Ellis 2007). Returns beat times."""
    p = 60.0 / bpm / dt
    n = len(env)
    score = env.astype(np.float64).copy()
    back = np.full(n, -1)
    lo, hi = int(round(p / 2)), int(round(2 * p))
    offs = np.arange(lo, hi + 1)
    pen = -tight * np.log(offs / p) ** 2
    for t in range(hi, n):
        cand = score[t - offs] + pen
        j = int(np.argmax(cand))
        score[t] += cand[j]
        back[t] = t - offs[j]
    t = int(np.argmax(score[-int(p) * 2:])) + n - int(p) * 2
    out = []
    while t >= 0:
        out.append(t)
        t = back[t]
    return np.asarray(out[::-1], float) * dt


def downs_for(kick, dt, beats):
    p = bar_phase(kick, dt, beats)
    return beats[p::4]


def level_jump(beats, win=12):
    """(time, gap before, gap after) when the tracker switches beat level mid-song (e.g. a slow 12/8 blues
    tracked at the triplet rate, then at the dotted quarter), else None."""
    g = np.diff(np.asarray(beats, float))
    if len(g) < 3 * win:
        return None
    med = np.array([np.median(g[i:i + win]) for i in range(0, len(g) - win + 1)])
    lo, hi = med.min(), med.max()
    if hi / lo < 1.4:
        return None
    th = np.sqrt(lo * hi)
    k = int(np.argmax((med > th) != (med[0] > th)))  # first window on the other level
    j = k + int(np.argmax((g[k:k + win] > th) != (med[0] > th)))  # first gap on the other level
    return float(beats[j]), float(med[0]), float(med[min(j + 1, len(med) - 1)])


def one_level(beats):
    """Beats at ONE level through the song when the tracker switched level (see level_jump): the fast
    stretches are thinned to every r-th beat, phase-matched to the slow stretch next to them, then the
    whole grid is doubled until it's in Andy's 60-180 range. None if the ratio isn't 2 or 3."""
    b = np.asarray(beats, float)
    g = np.diff(b)
    win = 12
    med = np.array([np.median(g[i:i + win]) for i in range(0, len(g) - win + 1)])
    lo, hi = med.min(), med.max()
    r = hi / lo
    if not any(abs(r / q - 1) < 0.12 for q in (2, 3)):
        return None
    r, th = int(round(r)), np.sqrt(lo * hi)
    slow = np.r_[g > th, False] | np.r_[False, g > th]  # beats touching a slow gap
    P = float(np.median(g[g > th]))
    S = b[slow]
    out = list(S)
    fast = ~slow
    idx = np.flatnonzero(fast)
    if len(idx):
        runs = np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)
        for run in runs:
            seg = b[run]
            near = S[np.argmin(np.abs(S - seg.mean()))]  # nearest slow beat anchors the phase
            def err(p):
                c = seg[p::r]
                return np.abs(((c - near) / P + 0.5) % 1 - 0.5).mean() if len(c) else 9
            p = min(range(r), key=err)
            out += list(seg[p::r])
    out = np.unique(np.round(np.sort(out), 4))
    keep = np.r_[True, np.diff(out) > 0.5 * P]
    out = out[keep]
    while 60 / np.median(np.diff(out)) < 60:
        out = np.sort(np.r_[out, (out[:-1] + out[1:]) / 2])
    step = float(np.median(np.diff(out[:8])))  # carry the grid back to where tracking began
    while out[0] - step >= b[0] - 0.1 * step:
        out = np.r_[out[0] - step, out]
    return out


def fit_marks(full_path, beats, t_intro, t_drop, is_bar=True, drm_path=None, k_beats=None, down_at=None, whole_beats=False):
    """Andy 2026-12-12: his Intro (a 1) and Drop (the 1.1.1) are two points known to sit on the grid. If the tracked
    grid doesn't fit them (not a whole number of beats apart, or for an Intro not a whole number of bars), track the
    beats again at the tempo that does fit, preferring the one whose drums repeat best, inside 60-180.
    Returns (beats, downs, note) or None when the grid already fits.
    Andy 2026-12-12 05:09: also the Drop plus one warp marker he dragged onto a later 1. Then k_beats is that marker's
    own beat count from the Drop (he says which beat it is), t_intro/t_drop are the earlier/later point and down_at is
    the Drop, where the bars are counted from."""
    import soundfile as sf
    b = np.asarray(beats, float)
    if len(b) < 8 or t_drop is None or t_intro is None or not t_drop > t_intro:
        return None
    idx = np.arange(len(b), dtype=float)
    n = float(np.interp(t_drop, b, idx) - np.interp(t_intro, b, idx))
    span = t_drop - t_intro
    if k_beats:
        # Beat test Dec 18: Beat This's beats sat on the drums better than these re-tracks on 18 of 20 songs (81% vs 58%);
        # the re-track drifted (Bang Bang 74.2 for 75, Off The Table 102 -> 75). So keep Beat This's beats whenever they
        # count the same beats between his two marks: his marker then stays a plain warp marker on top of them.
        if abs(n - k_beats) <= 0.5:
            return None
        r = float(k_beats) / n if n > 0 else 0.0
        if abs(r - 2) <= 0.06 or abs(r - 0.5) <= 0.015:  # half or double time: Beat This's own hits, every other or in between
            nb = np.sort(np.r_[b, (b[:-1] + b[1:]) / 2]) if r > 1 else b
            if r < 1:
                j0 = int(np.argmin(np.abs(b - t_drop)))
                nb = b[(np.arange(len(b)) - j0) % 2 == 0]
            j = int(np.argmin(np.abs(nb - (t_drop if down_at is None else down_at))))
            down = nb[(np.arange(len(nb)) - j) % 4 == 0]
            return nb, down, f"Beat This's beats at {'double' if r > 1 else 'half'} time to fit your 1.1.1 and warp marker [marks]"
        P = span / float(k_beats)
    else:
        unit = 1.0 if whole_beats else 4.0 if is_bar else 0.5  # a Pickup can be on an upbeat (half beats); ADR 0083: an Intro on any whole beat
        if abs(n / unit - round(n / unit)) * unit <= min(0.25, unit / 4) and round(n / unit) >= 1:
            return None  # the marks fit the grid
        k = max(1, round(n / unit)) * unit  # the nearest whole number of beats (bars for an Intro): the smallest change
        P = span / k
        while 60 / P < 60:
            P /= 2
        while 60 / P > 180:
            P *= 2
    src = drm_path if drm_path and Path(drm_path).exists() else full_path
    y, sr = sf.read(str(src), always_2d=True)
    kick, dt = band_env(y, sr, 20, 120)
    snare, _ = band_env(y, sr, 1500, 6000)
    env = kick + snare
    dur = len(y) / sr

    def walk(t0, step, stop):
        """From a mark, beat by beat, each beat snapped to the strongest hit within 8% of a beat; the local beat
        length follows the band slowly (live tempo)."""
        out, t, p = [], t0, P
        while (step > 0 and t + p < stop) or (step < 0 and t - p > stop):
            g = t + step * p
            w = max(1, int(0.08 * p / dt))
            c = int(round(g / dt))
            lo, hi = max(0, c - w), min(len(env), c + w + 1)
            if hi > lo and env[lo:hi].max() > 0:
                g = (lo + int(np.argmax(env[lo:hi]))) * dt + N / 2 / sr
            t = g  # the beat length stays the marks' own (it used to follow the hits and slid: Off The Table 102 -> 75)
            out.append(t)
        return out
    between = list(t_intro + P * np.arange(1, int(round(span / P))))  # straight between the two marks
    after = walk(t_drop, +1, dur - 0.05)
    before = walk(t_intro, -1, 0.0)
    nb = np.array(sorted(before) + [t_intro] + between + [t_drop] + after)
    j = int(np.argmin(np.abs(nb - (t_drop if down_at is None else down_at))))
    down = nb[(np.arange(len(nb)) - j) % 4 == 0]
    import format_proof as fp
    what = "your 1.1.1 and warp marker" if k_beats else "your Intro and 1.1.1"
    return nb, down, f"re-tracked from {what} ({fp.fit_tempo(nb):.1f}; old grid didn't fit them) [marks]"


HALVE_ABOVE = 170.0  # Andy's card 19:36 Dec 21
AS_HEARD = True  # Andy 02:03 Dec 21: an untapped song keeps the beat tracker's own tempo level
LEAN_HALF_IN = ("New R&B", "Hip Hop")  # folders whose unclear tempos lean half-time (Andy 07:15)
HALF_MARGIN = 0.3  # backbeat scores closer than this = the feel isn't clear -> the slower (half-time) level


def decide(full_path, beats, downs, bpm, drm_path=None):
    """Returns (beats, downs, note) with the tempo settled by feel, or None to leave Beat This's grid as is.
    The note says what was decided; only 'TEMPO MISMATCH' or 'TEMPO OFF' notes become flags."""
    import soundfile as sf
    import format_proof as fp
    src = drm_path if drm_path and Path(drm_path).exists() else full_path
    y, sr = sf.read(str(src), always_2d=True)
    kick, dt = band_env(y, sr, 20, 120)
    snare, _ = band_env(y, sr, 1500, 6000)
    drums = kick + snare
    beats, downs = np.asarray(beats, float), np.asarray(downs, float)
    found = fp.fit_tempo(beats)
    notes = []
    # 3:2 (swing/triplet confusion): track again near the name's BPM, and keep the tempo whose beat and bar repeat
    if bpm:
        r = found / bpm
        if any(abs(r / q - 1) <= 0.05 for q in (2 / 3, 3 / 2, 4 / 3, 3 / 4)):
            a, b = periodicity(drums, dt, 60 / found), periodicity(drums, dt, 60 / bpm)
            if b > a * 1.05:
                beats = track(drums, dt, bpm) + N / 2 / sr  # frame centre = the onset
                downs = downs_for(kick, dt, beats)
                found = fp.fit_tempo(beats)
                notes.append(f"re-tracked at the name's tempo ({found:.1f}; feel {b:.2f} vs {a:.2f})")
            elif a > b * 1.05:
                notes.append(f"kept Beat This {found:.1f} over the name's {bpm:g} (feel {a:.2f} vs {b:.2f})")
            else:
                return beats, downs, f"TEMPO MISMATCH: Beat This {found:.1f} vs name {bpm:g}, feel can't tell (listen list)"
    # octave (70 vs 140): the tempo whose bars carry the backbeat. Andy's card 02:03 Dec 21 ("use md beat this for now
    # and then do a check to refine this later"): with no tempo of his, Scan keeps md_beat_this's tempo as it hears it
    # (no backbeat pick, no 60-180 range, no R&B/Hip Hop lean); the octave pick runs only on a tempo he tapped.
    cands = [(found, beats)]
    if len(beats) > 32 and (bpm or not AS_HEARD):
        k = _at(kick, dt, beats)
        o = 0 if k[0::2].mean() >= k[1::2].mean() else 1
        cands.append((found / 2, beats[o::2]))
        cands.append((found * 2, np.sort(np.r_[beats, (beats[:-1] + beats[1:]) / 2])))
    if len(beats) > 32 and not bpm and AS_HEARD and found > HALVE_ABOVE:
        # Andy's card 19:36 Dec 21: as heard, except anything above 170 is halved (on his 52 tapped songs: 47 right vs 45,
        # fixes Eli's Comin' 183 and Love Is Stronger Than Pride 175, breaks none; the snare test fixed none)
        k = _at(kick, dt, beats)
        o = 0 if k[0::2].mean() >= k[1::2].mean() else 1
        cands = [(found / 2, beats[o::2])]
    cands = [(t, b) for t, b in cands if 60 <= t <= 180] or cands[:1]  # Andy's felt range: 60-180 for every song
    sc = sorted(((backbeat(kick, snare, dt, b), t, b) for t, b in cands), key=lambda x: -x[0])
    best = sc[0]
    # Andy 07:09: when the feel isn't clear, it still decides, leaning half-time ("usually R&B is halftime"; 5 of his
    # 6 New R&B re-tracks went to the slower level). No tempo question for half vs double any more.
    modern = bool(bpm or not AS_HEARD) and any(k in str(full_path) for k in LEAN_HALF_IN)  # Andy 07:15: only modern R&B and Hip Hop lean half-time
    close = [x for x in sc if best[0] - x[0] < HALF_MARGIN] if modern else []
    oct_unsure = not modern and len(sc) > 1 and best[0] - sc[1][0] < 0.1 and not bpm and abs(np.log(sc[1][1] / best[1])) > 0.5
    if not modern and len(sc) > 1 and best[0] - sc[1][0] < 0.1 and bpm:  # feel can't tell: the octave nearest the name
        best = min(sc[:2], key=lambda x: abs(np.log(x[1] / bpm)))
        notes.append(f"octave by name ({best[1]:.1f}, backbeat too close)")
    elif len(close) > 1:
        slow = min(close, key=lambda x: x[1])
        if slow is not best:
            notes.append(f"half-time by default ({fp.fit_tempo(slow[2]):.1f}; backbeat {slow[0]:.2f} vs {best[0]:.2f} at {best[1]:.1f})")
        best = slow
        if best[2] is not beats and not notes:
            notes.append(f"half-time by default ({found:.1f} -> {fp.fit_tempo(best[2]):.1f})")
    elif best[2] is not beats:
        notes.append(f"{'folded double' if best[1] < found else 'filled half'} time by feel ({found:.1f} -> {fp.fit_tempo(best[2]):.1f}, backbeat {best[0]:.2f})")
    if best[2] is not beats:
        beats = best[2]
        downs = downs_for(kick, dt, beats)
    tempo = fp.fit_tempo(beats)
    jump = level_jump(beats)
    if jump:  # Andy 2026-12-12: one beat level through the song; slow 12/8 blues end up at ~72 (triplets on Live's 1/4T)
        one = one_level(beats)
        if one is None:
            return beats, downs, f"TEMPO JUMP: the beat changes from {jump[1]:.2f} s to {jump[2]:.2f} s apart at {jump[0]:.0f} s (listen list)"
        beats = one
        downs = downs_for(kick, dt, beats)
        tempo = fp.fit_tempo(beats)
        notes.append(f"one beat level through the song (tracker jumped at {jump[0]:.0f} s; now {tempo:.1f})")
    if bpm and not (any(abs(tempo / bpm / q - 1) <= 0.1 for q in (0.5, 1, 2)) or any(abs(tempo / bpm / q - 1) <= 0.05 for q in (2 / 3, 3 / 2, 4 / 3, 3 / 4))):
        return beats, downs, f"TEMPO MISMATCH: {tempo:.1f} vs name {bpm:g} (listen list)"
    if oct_unsure:  # Motown/soul/pop (Andy 07:15 kept these as before): can't tell half from double time -> ask
        return beats, downs, f"TEMPO MISMATCH (half or double): {tempo:.1f} or {sc[1][1]:.1f}, backbeat too close (listen list)"
    if bpm and any(abs(tempo / bpm / q - 1) <= 0.1 for q in (0.5, 2)):
        if not modern:  # Andy 05:28: half-time beats vs the name -> ask, never Easy
            return beats, downs, f"TEMPO MISMATCH (half or double): {tempo:.1f} vs name {bpm:g} (listen list)"
        notes.append(f"feel says {tempo:.1f}, name {bpm:g}")  # Andy 07:09: modern R&B/Hip Hop: the feel decides
    if bpm and not notes and 0.9 <= tempo / bpm <= 1.1 and not 0.98 <= tempo / bpm <= 1.02:
        return beats, downs, f"TEMPO OFF {abs(tempo / bpm - 1) * 100:.1f}%: Beat This {tempo:.2f} vs name {bpm:g} (listen list)"
    return beats, downs, ("; ".join(notes) or f"tempo ok ({tempo:.2f}{', name ' + format(bpm, 'g') if bpm else ''})") + " [feel]"
