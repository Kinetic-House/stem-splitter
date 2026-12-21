"""Long drum fills (app/fills.py long_fills, Andy 05:38 Dec 21 "long fills"): The Song Is Over's 5-bar fill slipped past
the 1-4 beat finder, so Q warped inside it and the band's 1 landed on 39.4."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import fills as FL  # noqa: E402


def _song(fill_bars=range(20, 25), intro=4, n=40):
    groove = np.tile([1.0, 0.2, 0.5, 0.2], 4)
    R = []
    for k in range(n):
        if k < intro:
            R.append(np.zeros(16))                       # no drums yet
        elif k in fill_bars:
            R.append(np.full(16, 1.6))                   # every 16th hit hard
        else:
            R.append(groove * (1 + 0.05 * np.sin(k)))
    return np.array(R), groove, np.arange(n + 1) * 2.4


def test_five_bar_fill_found():
    R, ref, d = _song()
    got = FL.long_fills(R, ref, d)
    assert [(g["t"], g["bars"]) for g in got] == [([48.0, 60.0], 5)]


def test_drumless_intro_and_steady_song_are_not_fills():
    R, ref, d = _song(fill_bars=())
    assert FL.long_fills(R, ref, d) == []


def test_short_fill_already_covering_it_is_left_alone():
    R, ref, d = _song(fill_bars=(20,))
    assert FL.long_fills(R, ref, d, short=[{"t": [48.0, 50.4]}]) == []
