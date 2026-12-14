"""The soft-verse rule's "steady drums" test counts bars, not beats."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def _levels(kick, snare, drm, bars=8):
    return {"kick": np.tile(kick, bars).astype(float), "snare": np.tile(snare, bars).astype(float),
            "drm": np.tile(drm, bars).astype(float)}


def test_a_kick_on_one_and_three_is_steady():
    L = _levels([1, 0, 1, 0], [0, 0, 0, 0], [1, 0.1, 1, 0.1])
    assert (L["kick"] >= 0.4).mean() == 0.5  # the old per-beat count: half the beats, never the 3 in 4 it asked for
    assert E._steady_drums(L, 0, 32, E.VERSE1)


def test_kick_and_backbeat_is_steady():
    assert E._steady_drums(_levels([1, 0, 1, 0], [0, 1, 0, 1], [1, 1, 1, 1]), 0, 32, E.VERSE1)


def test_one_hit_every_other_bar_is_not_steady():
    L = {k: np.concatenate([v[:4], np.zeros(4)] * 4) for k, v in _levels([1, 0, 1, 0], [0, 1, 0, 1], [1, 1, 1, 1]).items()}
    assert not E._steady_drums(L, 0, 32, E.VERSE1)


def test_a_lone_hit_per_bar_with_the_kit_down_is_not_steady():
    assert not E._steady_drums(_levels([1, 0, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0]), 0, 32, E.VERSE1)


def test_no_drums_is_not_steady():
    assert not E._steady_drums(_levels([0, 0, 0, 0], [0, 0, 0, 0], [0.1, 0.1, 0.1, 0.1]), 0, 32, E.VERSE1)
