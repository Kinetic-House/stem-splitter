"""Andy 17:11-17:18 UTC Dec 27: no drums -> Bar 1 on the first strong strum; loose songs -> a marker on every bar."""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import app_steps as aps  # noqa: E402


def test_first_strum_skips_soft_notes(tmp_path):
    sr = 22050
    y = 0.02 * np.random.default_rng(0).standard_normal(sr * 6).astype("float32")  # a real stem is never silent
    for t, a in ((0.5, 0.05), (1.5, 0.05), (3.0, 0.8), (4.0, 0.8), (5.0, 0.8)):  # soft picking, then strums
        i = int(t * sr)
        y[i:i + 2000] += a * np.random.default_rng(1).standard_normal(2000).astype("float32")
    f = tmp_path / "ton.wav"
    sf.write(f, y, sr)
    assert abs(aps.first_strum(f) - 3.0) < 0.1


def test_loose_beats():
    steady = np.arange(40) * 0.5
    assert not aps.loose_beats(steady)
    wobbly = np.cumsum(0.5 + 0.08 * np.where(np.arange(40) % 2, 1, -1))
    assert aps.loose_beats(wobbly)
    assert not aps.loose_beats(steady[:10])  # too few beats to judge
