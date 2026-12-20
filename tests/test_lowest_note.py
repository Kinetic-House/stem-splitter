"""Andy 21:52 Dec 20: drumless stretches follow the lowest note played there, only clear attacks (no bleed, no rumble)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import app_steps as A  # noqa: E402


def _guitar(sr=44100, secs=12.0, bpm=120.0, f0=82.4, late=0.0):
    t = np.arange(int(secs * sr)) / sr
    x = 0.02 * np.sin(2 * np.pi * 30 * t)  # rumble under the note's range
    P = 60 / bpm
    beats = np.arange(0, secs - 0.5, P)
    for i, b in enumerate(beats):
        b2 = b + (late if i >= 8 else 0)
        a = int(b2 * sr)
        n = np.arange(int(0.4 * sr)) / sr
        x[a:a + len(n)] += 0.4 * np.exp(-n * 8) * (np.sin(2 * np.pi * f0 * n) + 0.5 * np.sin(2 * np.pi * 2 * f0 * n))
    return x.astype(np.float32)[:, None], beats


def test_lowest_note_finds_the_low_e():
    x, _ = _guitar()
    f = A.lowest_note(x, 44100, 0.5, 11.0)
    assert f is not None and 75 <= f <= 90


def test_lowest_note_attacks_follow_late_strums(tmp_path):
    import soundfile as sf
    x, beats = _guitar(late=0.04)
    sf.write(tmp_path / "ton.wav", x, 44100)
    rb = beats  # the grid sits on the first 8 strums; the rest are played 40 ms late
    got = A.lowest_note_attacks(tmp_path / "ton.wav", rb, [True] * len(rb))
    late = [g - b for g, b in zip(got[10:20], rb[10:20]) if g is not None]
    assert len(late) >= 8 and abs(np.median(late) - 0.04) < 0.015
