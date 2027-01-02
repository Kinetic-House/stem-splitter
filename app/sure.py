"""Is Scan sure of this song? (Andy's plan, Dec 27-28: Scan sets every song by itself and puts a quiet "unsure" mark
on the ones it wasn't sure about.)

Measured on his 207 checked songs (thread "Improve tempo, Bar 1 and grid accuracy", tools/sure_score.py):

  second listen   The beat listener hears the song again from 40% in. Where its 1s land on the bar lines Scan drew,
                  Scan's 1 is right on 9 songs in 10 and its tempo on 97 in 100; where they don't, most of Scan's
                  misses are found. Asking the listener again never picked the 1 better (stems, votes, 3 models, the
                  older model, the body alone were all scored and lost); it only tells when to trust it.
  snare beat      The Drums stem says which beats are kick beats and which are snare beats on 94 songs in 100 (kick
                  low on 1 and 3, the snare's crack on 2 and 4). A 1 that sits on a snare beat is moved one beat over
                  (144 right against 142). It can't tell beat 1 from beat 3, and letting kick, bass or chord changes
                  overrule Scan between those two made it much worse, so that stays the listener's call.
  fence           Andy's tempos sit between 60 and 190; a tempo outside is doubled or halved into it.

Everything here is arithmetic on lists (beats, 1s, per-beat levels): no audio is read, so it is tested as it stands.
"""
from __future__ import annotations

import numpy as np

MID = 0.40  # the second listen starts this far into the song
AGREE = 0.70  # share of the second listen's 1s that must sit on Scan's bar lines
NEAR = 0.12  # s: a 1 of the second listen belongs to the Scan beat within this
SAME_TEMPO = 0.03  # the second listen's tempo must be within this of Scan's
SNARE_MARGIN = 0.5  # how clearly the drums must split kick beats from snare beats (in standard deviations)
FENCE = (60.0, 190.0)  # Andy 04:05-04:12 Dec 28: never below 60; fast songs up to 190 stay (Lazy, Top Jimmy)
BAR = 4


def tempo_of(beats) -> float | None:
    b = np.asarray(beats, float)
    if len(b) < 4:
        return None
    g = np.diff(b)
    g = g[g > 0]
    return float(60.0 / np.median(g)) if len(g) else None


def steady_tempo(beats, near: float = 0.15) -> float | None:
    """The tempo from the average ordinary gap (within `near` of the middle one). The listener's beats sit on 20 ms
    steps, so the middle gap alone reads one tempo as 100 on one listen and 103 on the next."""
    b = np.asarray(beats, float)
    g = np.diff(b)
    g = g[g > 0]
    if len(b) < 4 or not len(g):
        return None
    mid = np.median(g)
    ok = g[np.abs(g / mid - 1) <= near]  # empty when the beat jumps between two speeds and the middle falls between them
    return float(60.0 / (ok.mean() if len(ok) else mid))


def fence(bpm: float, lo: float = FENCE[0], hi: float = FENCE[1]) -> float:
    """The tempo doubled or halved into Andy's range (unchanged when no doubling fits, which the range rules out)."""
    t = float(bpm)
    if t <= 0:
        return t
    for _ in range(4):
        if t < lo and t * 2 <= hi:
            t *= 2
        elif t > hi and t / 2 >= lo:
            t /= 2
        else:
            break
    return t


def fence_grid(beats, downs, lo: float = FENCE[0], hi: float = FENCE[1]):
    """Scan's beats brought inside Andy's range (Dec 28: never under 60, fast up to 190): a grid heard under 60 gets a
    beat between every two, one heard over 190 keeps every other beat. The 1s stay on the beats they were on: doubled,
    a bar is two old beats from the first 1; halved, the kept beats are the first 1's and a bar is four of them.
    Returns (beats, downs, word), word '' when nothing changed."""
    b, d = np.asarray(beats, float), np.asarray(downs, float)
    if len(b) < BAR * 2:
        return b, d, ""
    t = tempo_of(b)
    if not t:
        return b, d, ""
    want = fence(t, lo, hi)
    if abs(want / t - 1) < 0.01:
        return b, d, ""
    k = int(np.argmin(np.abs(b - d[0]))) if len(d) else 0  # the beat the first 1 sits on
    if want > t:
        nb = np.sort(np.r_[b, (b[:-1] + b[1:]) / 2])
        nd = nb[(2 * k) % BAR::BAR]
        return nb, nd, f"doubled into range ({t:.1f} to {tempo_of(nb):.1f})"
    nb = b[k % 2::2]
    nd = nb[(k // 2) % BAR::BAR]
    return nb, nd, f"halved into range ({t:.1f} to {tempo_of(nb):.1f})"


def _index_of(beats: np.ndarray, t: float) -> int:
    return int(np.argmin(np.abs(beats - t)))


def agreement(beats, bar1: float, downs2, bar: int = BAR) -> float:
    """How much of the second listen stands behind Scan's bar lines, 0 to 1: the share of its 1s that sit on a Scan
    beat, times the share of those that fall on a bar line counted in `bar`s from Scan's Bar 1."""
    b, d = np.asarray(beats, float), np.asarray(downs2, float)
    if len(b) < 2 * bar or len(d) < 4:
        return 0.0
    i0 = _index_of(b, bar1)
    idx = np.array([_index_of(b, x) for x in d])
    near = np.abs(b[idx] - d) < NEAR
    if near.sum() < 4:
        return 0.0
    on = ((idx[near] - i0) % bar == 0).mean()
    return float(on * near.mean())


def sure(beats, bar1: float | None, beats2, downs2, bar: int = BAR) -> dict:
    """Scan's own view of its answer. {"sure": bool, "agree": 0-1, "why": plain words when unsure}."""
    if bar1 is None or beats is None or len(beats) < 2 * bar:
        return {"sure": False, "agree": 0.0, "why": "no beat found"}
    t1, t2 = steady_tempo(beats), steady_tempo(beats2)
    a = agreement(beats, bar1, downs2, bar)
    if not t1 or not t2:
        return {"sure": False, "agree": a, "why": "the second listen found no beat"}
    if abs(fence(t2) / fence(t1) - 1) > SAME_TEMPO:  # both read inside Andy's range: 57 and 114 are one tempo
        return {"sure": False, "agree": a, "why": f"two listens heard two tempos ({t1:.0f} and {t2:.0f})"}
    if a < AGREE:
        return {"sure": False, "agree": a, "why": "two listens put the 1 on different beats"}
    return {"sure": True, "agree": a, "why": ""}


def _profile(level, i0: int, bar: int) -> np.ndarray | None:
    """The mean of a per-beat level on each of the bar's `bar` places, counted from beat i0 on, in standard deviations."""
    f = np.asarray(level, float)
    s = f.std()
    if len(f) <= i0 + 2 * bar or s <= 0:
        return None
    f = (f - f.mean()) / s
    idx = np.arange(i0, len(f))
    return np.array([f[idx][(idx - p) % bar == 0].mean() for p in range(bar)])


def snare_shift(beats, bar1: float | None, kick, crack) -> int:
    """How many beats to move Bar 1 (0, +1 or -1) so it leaves a snare beat. 0 when the drums don't clearly split
    kick beats from snare beats, when there are no drum levels, or when the 1 is already on a kick beat. The beat
    it moves to is the neighbour with the stronger kick."""
    b = np.asarray(beats, float)
    if bar1 is None or kick is None or crack is None or len(kick) != len(b) or len(crack) != len(b):
        return 0
    i0 = _index_of(b, bar1)
    k, c = _profile(kick, i0, BAR), _profile(crack, i0, BAR)
    if k is None or c is None:
        return 0
    d = k - c  # high on kick beats, low on snare beats
    split = (d[i0 % BAR] + d[(i0 + 2) % BAR]) - (d[(i0 + 1) % BAR] + d[(i0 + 3) % BAR])
    if split > -SNARE_MARGIN:  # Scan's 1 is on a kick beat, or the drums don't say
        return 0
    after, before = k[(i0 + 1) % BAR], k[(i0 - 1) % BAR]
    if i0 == 0 or after >= before:
        return 1
    return -1


FIRST_HIT_NEAR = 0.06  # s: the first drum hit must sit this close to a beat to count as that beat
FULL_DRUMS = 0.5  # a beat's drums are "full" at this share of the song's loud level (its 75th percentile)
STEADY_WITHIN = 8  # beats: the drums play steadily from their first hit when 4 full beats in a row start this soon


def first_hit_one(beats, downs, first_hit: float | None, level) -> int | None:
    """The beat of the first drum hit, when the drums play steadily from it and it is a 1 by the listener's own bar
    lines; else None. Used on songs Scan isn't sure of: his Bar 1 there is the song's first drum hit, where Scan took
    a later bar or the snare-beat rule moved a right 1 off it. On his 254 checked and ticked songs (Dec 30) it put 5
    more on a real 1 and lost none."""
    b, lv = np.asarray(beats, float), np.asarray(level if level is not None else [], float)
    if first_hit is None or len(b) < BAR or len(lv) != len(b) or downs is None or not len(downs):
        return None
    j = _index_of(b, float(first_hit))
    if abs(b[j] - float(first_hit)) > FIRST_HIT_NEAR:
        return None
    full = lv >= FULL_DRUMS * np.percentile(lv, 75)
    if not lv.any() or not any(full[k:k + BAR].all() for k in range(j, min(j + STEADY_WITHIN + 1, len(b) - BAR + 1))):
        return None
    pos = np.bincount([_index_of(b, float(d)) % BAR for d in downs], minlength=BAR)
    return j if j % BAR == int(np.argmax(pos)) else None


# ---- the listening (the only part that reads audio) ----

N_FFT, HOP = 2048, 512
HIT_WIN = 0.05  # s: a hit within this of the beat counts as on it
KICK, CRACK = (30.0, 120.0), (2000.0, 6000.0)  # Hz: the kick's low end, the snare's crack


def second_listen(song, listener, share: float = MID) -> dict:
    """The beat listener's own (beats, 1s) for the song from `share` of the way in, in song time. The cut is a
    temporary WAV, deleted at once; nothing about the song is saved. listener(path) -> (beats, downs)."""
    import tempfile

    import soundfile as sf
    info = sf.info(str(song))
    cut = round(share * info.frames / info.samplerate, 2)
    y, sr = sf.read(str(song), start=int(cut * info.samplerate), dtype="float32", always_2d=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as f:
        sf.write(f.name, y, sr, subtype="PCM_16")
        b, d = listener(f.name)
    return {"cut": cut, "beats": [round(float(x) + cut, 4) for x in b], "downs": [round(float(x) + cut, 4) for x in d]}


def _spec(y: np.ndarray) -> np.ndarray:
    w = np.hanning(N_FFT).astype(np.float32)
    n = max(0, 1 + (len(y) - N_FFT) // HOP)
    out = np.empty((n, N_FFT // 2 + 1), np.float32)
    for a in range(0, n, 4096):  # in chunks, so a long song stays small in memory
        idx = (np.arange(a, min(n, a + 4096)) * HOP)[:, None] + np.arange(N_FFT)[None, :]
        out[a:a + len(idx)] = np.abs(np.fft.rfft(y[idx] * w, axis=1))
    return out


def _band_jump(S: np.ndarray, sr: int, lo: float, hi: float) -> np.ndarray:
    """How much a band's level jumps at each frame, as a share of the band's own loud level in this song."""
    f = np.fft.rfftfreq(N_FFT, 1 / sr)
    e = np.sqrt((S[:, (f >= lo) & (f < hi)] ** 2).sum(axis=1))
    top = float(np.percentile(e, 95)) if len(e) else 0.0
    return np.zeros(len(e)) if top <= 0 else np.concatenate([[0.0], np.maximum(0.0, np.diff(e / top))])


def _at_beats(env: np.ndarray, beats: np.ndarray, sr: int) -> np.ndarray:
    t = (np.arange(len(env)) * HOP + N_FFT / 2) / sr
    out = np.zeros(len(beats))
    for i, b in enumerate(beats):
        a, z = np.searchsorted(t, b - HIT_WIN), np.searchsorted(t, b + HIT_WIN)
        if z > a:
            out[i] = float(env[a:z].max())
    return out


def drum_levels(y: np.ndarray, sr: int, beats) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(kick, crack, level): how hard the Drums stem's low end and the snare's crack hit on each beat, and how loud the
    drums are there."""
    b = np.asarray(beats, float)
    S = _spec(np.asarray(y, np.float32))
    loud = np.log1p(100 * (S ** 2).sum(axis=1))
    return _at_beats(_band_jump(S, sr, *KICK), b, sr), _at_beats(_band_jump(S, sr, *CRACK), b, sr), _at_beats(loud, b, sr)


def drum_levels_of(stem, beats) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    import soundfile as sf
    y, sr = sf.read(str(stem), dtype="float32", always_2d=True)
    return drum_levels(y.mean(axis=1), sr, beats)


QUIET_DB = 20.0  # a stem this far under its own playing level isn't playing (at 15 dB it also marked songs whose 1 was right)

QUIET_SHARE = 0.4  # of the 2 s after Bar 1 a stem must be up for it to count as playing (at 0.5 a right 1 sat on the line)


def _loud_frames(f, start: float, dur: float, step: float = 0.1) -> np.ndarray:
    """The level of every `step` s of a stretch of a stem, in dB."""
    import soundfile as sf
    with sf.SoundFile(str(f)) as s:
        s.seek(min(max(0, int(start * s.samplerate)), s.frames))
        y = s.read(int(dur * s.samplerate), dtype="float32", always_2d=True).mean(axis=1)
        n = int(s.samplerate * step)
    k = len(y) // n
    return 20 * np.log10(np.sqrt((y[:k * n].reshape(k, n) ** 2).mean(axis=1)) + 1e-9)


def quiet_at(stems, t: float, under: float = QUIET_DB) -> bool:
    """Does almost nothing play where Bar 1 sits? Andy Jan 2 2027 (My Hair, Bilal: "the beat 1 was placed is not a musical
    section"): his voice leaked into the Drums stem 30 dB under the real drums and Scan put the 1 there. True when every
    stem given (Drums, Tonal) stays more than `under` dB below its own playing level for most of the 2 s from `t`.
    Each hit is held 0.25 s, so a few short kicks with silence between them count as playing (Where's Your Head, a right 1).
    Of 199 songs he set it flags 5, and Scan's 1 was his on none of them. It only marks the song: moving the 1 to where a
    stem does play was tried and won as many songs as it lost."""
    import soundfile as sf
    heard = False
    for f in stems:
        dur = float(sf.info(str(f)).duration)
        lv = np.concatenate([_loud_frames(f, a, 3.0) for a in np.linspace(20, max(21, dur - 10), 8)])
        lv, fine = lv[lv > -45], _loud_frames(f, t, 2.25, 0.01)
        here = np.array([fine[i:i + 25].max() for i in range(0, min(200, len(fine) - 24), 10)])  # 20 steps of 0.1 s
        if not len(lv) or len(here) < 10:
            continue  # a silent stem, or a 1 at the very end: nothing to go by
        heard = True
        if float((here >= np.percentile(lv, 75) - under).mean()) >= QUIET_SHARE:
            return False
    return heard
