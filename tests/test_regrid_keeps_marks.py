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


def test_his_marks_leaves_out_the_apps_drift_markers():
    # Andy 21:04 Dec 20 (Behind Blue Eyes): the app's auto markers saved with his edit are not his
    old = [[0, 0.3], [8, 4.3]]
    new = [[0, 0.3], [4, 2.31], [8, 4.3], [12, 6.35]]
    assert E.his_marks(old, new, [], auto=[6.35]) == [2.31]
    assert E.his_marks(old, new, [], auto=None) == [2.31, 6.35]


def test_scans_own_bar_1_never_becomes_his_marker():
    """Neighborhood #1 (Andy Dec 31): he moved Bar 1 on a song Scan had warped; Scan's old 1 at 27.99 was pinned as his."""
    before = {"drop": 27.99, "drop_how": E.BAR1_GUESS_HOW, "scan_warp": {"markers": [[-4, 25.9], [0, 27.99], [500, 288.333]]}}
    new = [[-48, 0.0], [0, 26.098], [4, 27.99], [548, 288.333]]
    assert E.his_marks([], new, [], [0.0, *E.scan_times(before)]) == []
    assert E.scan_times({"drop": 3.0, "drop_how": "Andy"}) == []
