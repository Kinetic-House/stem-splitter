"""Songs in 3 (Andy's grill, Dec 23 2026): Scan tells a slow 12/8 ballad from a waltz (app/meter.py)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import meter  # noqa: E402


def grid(bpm, n=240, per_bar=3):
    b = np.arange(n) * 60.0 / bpm
    return b, b[::per_bar]


def test_threes_counts_bars_of_three():
    b, d = grid(176)
    assert meter.threes(b, d) == 1.0
    b, d = grid(120, per_bar=4)
    assert meter.threes(b, d) == 0.0


def test_ballad_snare_on_big_beats_2_and_4():
    """12 pulses a bar, snare on big beats 2 and 4 = pulses 3 and 9: repeats every 6, not every 3."""
    s = np.array([1.0 if i % 6 == 3 else 0.1 for i in range(240)])
    assert meter.kind_from(s, 176) == "12/8"


def test_waltz_snare_every_bar():
    """ONE-two-three: snare on 2 and 3 of every bar repeats every 3 beats."""
    s = np.array([0.1 if i % 3 == 0 else 1.0 for i in range(240)])
    assert meter.kind_from(s, 180) == "3/4"


def test_no_drums_goes_by_speed():
    assert meter.kind_from(None, 176) == "12/8"   # These Arms of Mine: 59 big beats
    assert meter.kind_from(None, 79) == "3/4"     # Moulin Rouge: a third would be 26
    assert meter.kind_from(np.zeros(100), 79) == "3/4"


def test_felt_grid_takes_every_third_pulse_on_the_ones():
    b, d = grid(176)
    d = d[1:]  # the tracker's 1s start on pulse 3 (phase 0 still)
    fb, fd = meter.felt(b, d, "12/8")
    assert abs(60 / np.median(np.diff(fb)) - 176 / 3) < 0.1
    assert fb[0] == b[0] and len(fd) == len(fb[::4])
    wb, wd = meter.felt(b, d, "3/4")
    assert len(wb) == len(b)  # a waltz keeps the grid it was heard on


def test_no_big_beat_under_40():
    import numpy as np
    from meter import kind_from
    snare = np.tile([1.0, 0, 0, 0, 0, 0], 20)  # a snare every 6 pulses = 12/8 by the drums
    assert kind_from(snare, 176) == "12/8"
    assert kind_from(snare, 93.7) == "3/4"  # its third would be 31 BPM: keep the heard tempo
