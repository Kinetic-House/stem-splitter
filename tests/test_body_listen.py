"""tools/body_listen.py: only the stitching is testable without the listener."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import body_listen as BL  # noqa: E402


def test_stitch_keeps_scans_beats_before_the_cut_and_the_cuts_ones():
    beats = [0.5 * i for i in range(20)]
    b2 = [5.01 + 0.5 * i for i in range(10)]
    d2 = [5.51, 7.51]
    b, d = BL.stitch(beats, 4.9, b2, d2)
    assert b[:10] == beats[:10]  # 0.0 .. 4.5 kept, 5.0 replaced by the cut's own 5.01
    assert b[10] == 5.01 and len(b) == 20
    assert d == d2


def test_stitch_with_nothing_heard_keeps_scans_start():
    b, d = BL.stitch([0.0, 0.5, 1.0, 1.5], 1.0, [], [])
    assert b == [0.0, 0.5] and d == []
