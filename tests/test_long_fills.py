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


def test_song_is_over_numbers_find_the_early_fill():
    """Andy 05:45 Dec 21: the measured 'off' per bar of The Song Is Over (bars 26-47); the fill he fixed by hand at
    1:32-1:44 (bars 34-38) sits under the song-wide yardstick (0.844) but well above the bars around it."""
    off = [1.0, .51, .32, .30, .24, .26, .33, .38, .42, .55, .56, .83, .51, .30, .26, .24, .29, .32, .53, .61, .78, .69]
    loud = [0.0] + [1.0] * (len(off) - 1)
    d = [72.12, 74.86, 77.4, 79.9, 82.36, 84.8, 87.26, 89.68, 92.1, 94.56, 96.98, 99.36, 101.7, 104.06, 106.46, 108.82,
         111.2, 113.58, 115.94, 118.32, 120.72, 123.04, 125.4]
    ref = np.ones(16)
    R = [ref * l + o * (1 if i % 2 else -1) * 0 for i, (o, l) in enumerate(zip(off, loud))]
    R = [np.r_[np.full(8, l * (1 + o)), np.full(8, l * (1 - o))] if l else np.zeros(16) for o, l in zip(off, loud)]
    got = FL.long_fills(R, ref, d)
    assert any(abs(g["t"][0] - 92.1) < 0.01 and abs(g["t"][1] - 104.06) < 0.01 for g in got), got


def test_fills_only_lead_into_a_new_part():
    # Andy 23:45 UTC Dec 23: only the fills into a new part, from their 16th to that part's 1
    import fills as F
    downs = [float(2 * i) for i in range(40)]
    cands = [{"t": [13.5, 14.0], "kind": "4", "dev": 1.2},   # lands on bar 8: no part there -> gone
             {"t": [31.5, 32.02], "kind": "4", "dev": 1.0},  # into the chorus at 32 s -> kept, ends on its 1
             {"t": [30.0, 32.0], "kind": "long", "dev": 1.4}]  # a busier two-bar run into the same part wins
    got = F.into_parts(cands, [0.0, 32.0, 64.0], downs)
    assert got == [{"t": [30.0, 32.0], "kind": "long", "dev": 1.4}]
    assert F.into_parts(cands[:2], [32.1], downs) == [{"t": [31.5, 32.0], "kind": "4", "dev": 1.0}]
