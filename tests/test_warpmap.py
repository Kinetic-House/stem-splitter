"""Beats <-> seconds through the warp, one rule (app/warpmap.py, Dec 17 architecture review idea 4)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from warpmap import WarpMap  # noqa: E402

# 1.1.1 at 2 s; 120 BPM for 8 beats, then 100 BPM
WM = WarpMap([[0, 2.0], [8, 6.0], [16, 10.8]])


def test_between_markers_is_a_straight_line():
    assert WM.time(4) == pytest.approx(4.0)
    assert WM.time(12) == pytest.approx(8.4)
    assert WM.beat(8.4) == pytest.approx(12)


def test_before_the_first_marker_keeps_the_first_tempo():  # an Intro before 1.1.1: was frozen at 2 s in four copies
    assert WM.time(-8) == pytest.approx(-2.0)
    assert WM.beat(1.0) == pytest.approx(-2)


def test_after_the_last_marker_keeps_the_last_tempo():
    assert WM.time(20) == pytest.approx(13.2)
    assert WM.beat(13.2) == pytest.approx(20)


def test_round_trip_and_arrays():
    b = np.array([-12.0, -1, 0, 3.5, 9, 16, 40])
    assert np.allclose(WM.beat(WM.time(b)), b)
    assert isinstance(WM.time(3), float)


def test_needs_two_markers_and_sorts_them():
    with pytest.raises(ValueError):
        WarpMap([[0, 1.0]])
    assert WarpMap([[8, 6.0], [0, 2.0]]).time(4) == pytest.approx(4.0)
