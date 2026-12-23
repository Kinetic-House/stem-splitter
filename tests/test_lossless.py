"""Andy's grill Dec 23 2026: a FLAC made from an MP3 goes to Problems/Not lossless; real recordings never do.
Checked on 14 of his real Soulseek FLACs (all pass) and the same song through MP3 at 128/192/320 (all fail)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import lossless  # noqa: E402


def _noise(cut=None, tilt=0.0, sr=44100, secs=8):
    x = np.random.default_rng(3).standard_normal(sr * secs)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    X /= np.maximum(f, 20) ** 0.5  # pink
    if tilt:
        X *= 10 ** (-tilt * np.maximum(f - 4000, 0) / 1000 / 20)  # an old recording's gentle roll-off (dB per kHz)
    if cut:
        X[f > cut] *= 1e-4
    y = np.fft.irfft(X, len(x))
    y = y / np.abs(y).max() * 0.5
    return (y + np.random.default_rng(4).standard_normal(len(y)) * 2e-5).astype("float32")  # 16-bit dither


def test_real_recordings_pass():
    assert lossless.check_samples(_noise(), 44100)["ok"]
    assert lossless.check_samples(_noise(tilt=2.5), 44100)["ok"]


def test_mp3_walls_fail():
    for cut in (16000, 18500, 19800):
        r = lossless.check_samples(_noise(cut=cut), 44100)
        assert not r["ok"] and abs(r["cutoff"] - cut) < 800, (cut, r)


def test_non_lossless_types_pass(tmp_path):
    p = tmp_path / "a.mp3"
    p.write_bytes(b"x")
    assert lossless.check(p)["ok"]
