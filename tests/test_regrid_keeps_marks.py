"""Andy Dec 18: "Regrid from this 1" replaces the scan's markers, not the ones he placed or moved."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def test_his_marks():
    old = [[-4, 0.3], [0, 2.3], [8, 6.3], [16, 10.3]]
    new = [[-4, 0.3], [0, 2.3], [8, 6.41], [16, 10.3], [20, 12.3]]
    assert E.his_marks(old, new, []) == [6.41, 12.3]
    assert E.his_marks(new, [[-8, 0.3], [4, 6.41]], [6.41, 12.3]) == [6.41]  # renumbered: still his; 12.3 deleted: gone


def test_keep_marks():
    grid = [[0.0, 2.0], [8.0, 6.0], [16.0, 10.0], [24.0, 14.0]]  # 0.5 s a beat
    assert E.keep_marks(grid, [10.1]) == [[0.0, 2.0], [8.0, 6.0], [16.0, 10.1], [24.0, 14.0]]
    assert E.keep_marks(grid, [7.1]) == [[0.0, 2.0], [10.0, 7.1], [16.0, 10.0], [24.0, 14.0]]  # 2 beats from 8: it goes
    assert E.keep_marks(grid, [2.05]) == grid  # on Bar 1: the 1 wins


def test_marks_between_beats_are_left_out():
    """Andy 22:13 Dec 19: markers made on a 195 grid, regridded at 65: only every third hit is a beat."""
    p = 60 / 65
    grid = [[0.0, 10.0], [160.0, 10 + 160 * p]]
    on, push, third, half = 10 + 40 * p, 10 + 50.1 * p, 10 + (60 + 1 / 3) * p, 10 + 70.5 * p
    assert E.off_beat_marks(grid, [half, on, third, push]) == [third, half]
    assert E.off_beat_marks(grid, None) == []
