import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import warp_slips as W  # noqa: E402

BEATS = 1.0 + np.arange(300) * 0.5  # 120 BPM, listener


def test_a_warp_that_counts_right_has_no_slip():
    assert W.slips([[0, 1.0], [100, 51.01], [298, 150.0]], BEATS, 1.0, 150, 120) == []
    assert W.slips([[0, 1.02], [298, 150.02]], BEATS[::2], 1.02, 150, 120) == []  # the listener at half his tempo


def test_an_extra_half_beat_and_a_beat_are_found():
    mk = [[0, 1.0], [100, 51.0], [104.5, 53.0], [200.5, 101.0], [205, 103.0], [298, 149.5]]  # +half at 0:52, +1 from 1:42
    s = W.slips(mk, BEATS, 1.0, 150, 120)
    assert [x["beats"] for x in s] == [0.5, 1.0] and all(x["who"] == "warp" for x in s)
    assert 50 < s[0]["from"] < 54 and s[-1]["to"] > 145
