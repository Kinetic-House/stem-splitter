"""Andy 06:00 Dec 21: "the hits could be tighter to the transients". Flux hits are moved onto the sound's jump."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import drums as D  # noqa: E402


def _hits_song(sr=22050, at=(1.0, 1.5, 2.0, 2.5)):
    rng = np.random.default_rng(1)
    x = (rng.standard_normal(sr * 3) * 0.003).astype(np.float32)  # quiet bleed
    for t in at:
        i = int(t * sr)
        n = int(0.12 * sr)
        x[i:i + n] += (rng.standard_normal(n) * np.exp(-np.arange(n) / (0.03 * sr))).astype(np.float32) * 0.5
    return x


def test_hits_land_on_the_jump():
    sr, at = 22050, (1.0, 1.5, 2.0, 2.5)
    x = _hits_song(sr, at)
    early = [t - 0.012 for t in at]  # where flux frames put them
    got = D.to_attacks(x, sr, early)
    assert all(abs(g - t) <= 0.002 for g, t in zip(got, at)), got


def test_no_jump_keeps_the_time():
    sr = 22050
    x = (np.sin(np.arange(sr * 2) * 0.05) * np.linspace(0, 0.5, sr * 2)).astype(np.float32)  # a slow swell
    assert D.to_attacks(x, sr, [1.0]) == [1.0]


def test_never_past_the_next_hit():
    sr = 22050
    x = _hits_song(sr, (1.0, 1.03))
    got = D.to_attacks(x, sr, [0.99, 1.025])
    assert got[0] < 1.025 and got[0] <= got[1]
