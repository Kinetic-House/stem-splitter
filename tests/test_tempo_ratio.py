"""Andy 14:00 Dec 19: a tapped 65 on a 97 BPM song regrids at 2/3 the tempo, one beat staying on Bar 1."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def test_two_thirds_keeps_bar1():
    b = 0.3 + np.arange(200) * 60 / 97
    nb = E.ratio_beats(b, 2 / 3, b[20])
    assert abs(60 / np.median(np.diff(nb)) - 97 * 2 / 3) < 0.01
    assert np.min(np.abs(nb - b[20])) < 1e-9
    assert nb[0] >= b[0] - 1e-9 and nb[-1] <= b[-1] + 1e-9


def test_follows_a_drifting_band():
    b = np.cumsum(np.linspace(0.60, 0.64, 300))
    nb = E.ratio_beats(b, 1.5, None)
    assert np.allclose(nb[::3], b[: len(nb[::3]) * 2 : 2])  # every 3rd new beat = every 2nd old beat


def test_tapped_65_on_a_195_grid_is_a_third():
    b = np.arange(400) * 60 / 195
    assert E.tempo_ratio(b, 65) == 1 / 3
    assert E.tempo_ratio(b, 97.5) == 1 / 2
    assert abs(E.tempo_ratio(b, 170) - 170 / 195) < 1e-9  # not near a simple ratio: exact


def test_a_tapped_65_on_100_stays_65():
    b = np.arange(300) * 0.6
    assert abs(E.tempo_ratio(b, 65) - 0.65) < 1e-9
