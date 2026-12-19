"""Andy Dec 19 (Stop Doggin' Me): Beat This counts the song at 195, then 65, then 195, then 65. A regrid on the 195
grid must split the slow stretches evenly, not drift on the fast median and slip after bar 25."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import format_proof as F  # noqa: E402

DATA = Path(__file__).parent / "data" / "stop_doggin_regular_beats.json"


def test_walk_stays_on_a_tracker_that_counts_a_third_as_fast():
    a = json.loads(DATA.read_text())["calls"][0]["args"]
    b = np.asarray(a["beats"], float)
    rb, _ = F.regular_beats(b, a["t_drop"])
    slow = b[(b > 90) & (b < 148)]  # the 65 stretch after bar 25, past the tracker's double beat at 80.7
    assert max(float(np.min(abs(rb - x))) for x in slow) < 0.03
    late = b[b > 179]
    assert max(float(np.min(abs(rb - x))) for x in late) < 0.03
    assert 0.27 < float(np.min(np.diff(rb))) and float(np.max(np.diff(rb))) < 0.35  # no doubled or skipped beats


def test_half_speed_stretch_is_split_in_two():
    fast = np.arange(0, 20, 0.5)
    b = np.r_[fast, np.arange(20, 40, 1.0), np.arange(40, 60, 0.5)]
    rb, _ = F.regular_beats(b, 10.0)
    assert np.allclose(np.diff(rb), 0.5, atol=0.01)
