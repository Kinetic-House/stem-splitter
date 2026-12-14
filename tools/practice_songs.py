"""Practice songs with known answers (2026-12-14).

Eight made-up songs, each built so that where The One is can't be argued with: the band from the first beat, a drum
intro, a quiet keys intro, a bass pickup, a sung opening, a soft verse with the bass coming in late, a late-starting
file and an instrumental. Every song comes with its drum, tonal and vocal stems and a 100 BPM grid that is exact,
so this tests the marker finders and not the beat finder.

It is a safety test, not a score: real songs are harder. A finder change that breaks one of these broke something
basic, and that shows in seconds, without any of Andy's answers.

    python tools/practice_songs.py make  "/path/to/Music Stems/Practice songs"
    python tools/practice_songs.py check "/path/to/Music Stems/Practice songs"

`check` needs STEMAPP_ROOT to be the folder above (the library) and a scratch STEMAPP_STATE. It writes no markers.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 44100
BEAT = 0.6  # 100 BPM
BAR = 4 * BEAT

# name: (bars, drums from, bass from, chords from, voice from, chorus at, extras), bars counted from 0
SONGS = {
    "Am - 100 - Band Start - Straight In": (40, 0, 0, 0, 8, 16, {}),
    "C - 100 - Drum Intro - Four Bars Of Drums": (44, 4, 4, 4, 12, 20, {"drum_intro": True}),
    "Dm - 100 - Quiet Intro - Keys First": (48, 8, 8, 0, 8, 24, {}),
    "G - 100 - Pickup - Bass Leads In": (40, 2, 2, 2, 10, 18, {"pickup": True}),
    "Em - 100 - Vocal First - Sung Opening": (48, 8, 8, 0, 0, 24, {}),
    "F - 100 - Late Bass - Soft Verse": (48, 0, 16, 0, 4, 16, {}),
    "A - 100 - Offset - Starts Late": (40, 0, 0, 0, 8, 16, {"off": 0.3}),
    "Bb - 100 - Instrumental - No Singer": (40, 2, 2, 0, 999, 16, {}),
}
# where The One is, in seconds: the first 1 where the band's groove sets in (Andy 2026-12-12 06:00 and 06:26)
THE_ONE = {
    "Straight In": 0.0, "Four Bars Of Drums": 9.6, "Keys First": 19.2, "Bass Leads In": 4.8, "Sung Opening": 19.2,
    "Soft Verse": 9.6, "Starts Late": 0.3, "No Singer": 4.8,
}
KNOWN_MISS: set = set()
# "Soft Verse" (drums and chords from bar 0, singer on bar 4, bass on bar 16): The One is the singer's bar 4, 9.6 s
# (Andy 2026-12-14 17:24: the singer over anything keeping time; drums and chords without bass are not the band's
# groove yet). Until the per-bar steady-drums test it was placed where the bass comes in, 12 bars late.


def _put(y, at, x, g=1.0):
    i = int(at * SR)
    n = min(len(x), len(y) - i)
    if n > 0 and i >= 0:
        y[i:i + n] += x[:n] * g


def _tone(f, d, dec):
    t = np.arange(int(d * SR)) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t * dec)


def _noise(rng, d, dec, lo, hi):
    n = int(d * SR)
    X = np.fft.rfft(rng.standard_normal(n) * np.exp(-np.arange(n) / SR * dec))
    f = np.fft.rfftfreq(n, 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, n)


def make(folder: Path):
    rng = np.random.default_rng(7)
    t = np.arange(int(.18 * SR)) / SR
    kick = np.sin(2 * np.pi * (55 + 90 * np.exp(-t * 40)) * t) * np.exp(-t * 18)
    snare, hat = _noise(rng, .14, 28, 1500, 6000) * 3, _noise(rng, .04, 90, 7000, 1e9) * 2
    (folder / "Stems").mkdir(parents=True, exist_ok=True)
    for name, (bars, d0, b0, c0, v0, ch0, x) in SONGS.items():
        off = x.get("off", 0.0)
        n = int((bars * BAR + off + 1) * SR)
        drm, ton, vox = np.zeros(n), np.zeros(n), np.zeros(n)
        roots = [55, 55, 73.4, 65.4]
        for b in range(bars):
            t0 = off + b * BAR
            chorus = b >= ch0 and (b - ch0) % 16 < 8
            full = b >= d0
            if full or x.get("drum_intro"):
                for q in range(4):
                    if q in (0, 2):
                        _put(drm, t0 + q * BEAT, kick, .9)
                    if q in (1, 3) and full:
                        _put(drm, t0 + q * BEAT, snare, .5)
                    for e in range(2):
                        _put(drm, t0 + q * BEAT + e * BEAT / 2, hat, .25 if full else .15)
                if full and (b + 1 == ch0 or (b > ch0 and (b + 1 - ch0) % 8 == 0)):  # a fill into the next part
                    for e in range(8):
                        _put(drm, t0 + 2 * BEAT + e * BEAT / 4, snare, .45)
            if b >= b0:
                for q in range(4):
                    _put(ton, t0 + q * BEAT, _tone(roots[b % 4], BEAT * .9, 3), .5)
            if b >= c0:
                r = roots[b % 4] * 4
                for f in (r, r * 1.26, r * 1.5):
                    _put(ton, t0, _tone(f, BAR, .6), .12 * (1.6 if chorus else 1))
            if b >= v0 and (b - v0) % 4 < 3:
                f = 440 * (1.19 if chorus else 1) * (1 + .12 * ((b % 4) - 1))
                tt = np.arange(int(BAR * .9 * SR)) / SR
                env = np.minimum(1, tt * 8) * np.minimum(1, (BAR * .9 - tt) * 6)
                _put(vox, t0, np.sin(2 * np.pi * f * tt + 3 * np.sin(2 * np.pi * 5.5 * tt)) * env, .3)
        if x.get("pickup"):  # the bass alone on beat 4 before the band lands
            _put(ton, off + d0 * BAR - BEAT, _tone(82.4, BEAT * .9, 3), .6)
        full_mix = drm + ton + vox
        full_mix /= max(1.0, np.abs(full_mix).max() / .95)
        sf.write(folder / f"{name}.flac", np.stack([full_mix] * 2, 1), SR)
        for tag, y in (("drm", drm), ("ton", ton), ("vox", vox)):
            sf.write(folder / "Stems" / f"{name} ({tag}).flac", np.stack([y * .9] * 2, 1), SR)
    return len(SONGS)


def grid(song: Path):
    """The exact 100 BPM grid of a practice song: (beats, downbeats)."""
    off = 0.3 if "Starts Late" in song.name else 0.0
    b = off + np.arange(0.0, sf.info(str(song)).duration - 0.7, BEAT)
    return b, b[::4]


def check(folder: Path) -> list:
    """[(song, The One the app picks, the true One, right)] from engine.place_one on the exact grid. Writes nothing."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import engine as E
    out = []
    for song in sorted(folder.glob("*.flac")):
        key = next((k for k in THE_ONE if k in song.name), None)
        if key is None:
            continue
        b, d = grid(song)
        t = float(E.place_one(song, b, d)["t"])
        out.append((key, round(t, 2), THE_ONE[key], abs(t - THE_ONE[key]) <= 0.15))
    return out


def main(argv):
    if len(argv) != 3 or argv[1] not in ("make", "check"):
        print(__doc__)
        return 2
    folder = Path(argv[2]).expanduser()
    if argv[1] == "make":
        print(f"made {make(folder)} practice songs with stems in {folder}")
        return 0
    rows = check(folder)
    for key, t, true, ok in rows:
        note = "" if ok else ("  (known miss)" if key in KNOWN_MISS else "  <-- BROKEN")
        print(f"{'right' if ok else 'WRONG':5}  {key:20} The One at {t:6.2f} s, should be {true:5.2f} s{note}")
    print(f"{sum(r[3] for r in rows)} of {len(rows)} right")
    return 1 if any(not ok and key not in KNOWN_MISS for key, _, _, ok in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
