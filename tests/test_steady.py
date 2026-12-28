import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import steady  # noqa: E402

rng = np.random.default_rng(1)
EIGHTHS = 2.221 + np.arange(840) * 30 / 125.99


def test_a_song_on_a_click_finds_its_exact_tempo():
    notes = np.sort(np.r_[EIGHTHS + rng.normal(0, 0.008, len(EIGHTHS)), rng.uniform(2, 200, 250)])
    f = steady.fit(notes, 2.221, 125.0)
    assert abs(f["bpm"] - 125.99) < 0.02 and abs(f["start"] - 2.221) < 0.01
    assert f["near"] > 0.7 and f["drift"] < 0.01


def test_a_song_that_drifts_does_not_fit():
    t = 2.221 + np.cumsum(30 / (125.99 * (1 + 0.02 * np.sin(np.arange(840) / 90))))
    f = steady.fit(t, 2.221, 126.0)
    assert f["drift"] > 0.02 and f["near"] < 0.6
    assert steady.fit(t[:20], 2.221, 126.0) is None
