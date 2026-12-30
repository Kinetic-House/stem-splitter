"""tools/rewarp_dry.py: would today's Q put a song Andy set better on its hits, and keep his count?"""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tools")]
import rewarp_dry as D  # noqa: E402

DUR = 62.0
HITS = [2.0 + 0.5 * i for i in range(120)]  # 120 BPM from 2.0 s
H = {"ful": HITS, "drm": HITS}
STRAIGHT = [[-4.0, 0.0], [0.0, 2.0], [120.0, 62.0]]


def test_a_warp_that_drifted_gets_better():
    his = [[0.0, 2.0], [60.0, 32.0 + 0.045], [120.0, 62.0 + 0.09]]
    r = D.compare(his, STRAIGHT, H, DUR, [0, 32, 64])
    assert r["verdict"] == "better" and r["now"]["on"] == 1 and r["was"]["on"] < 0.6 and r["part_move"] < 0.2


def test_a_good_warp_is_level_and_a_worse_one_is_worse():
    assert D.compare(STRAIGHT, STRAIGHT, H, DUR)["verdict"] == "level"
    assert D.compare(STRAIGHT, [[0.0, 2.0], [120.0, 62.09]], H, DUR)["verdict"] == "worse"


def test_a_lost_beat_is_named_with_its_place():
    his = [[0.0, 2.0], [40.0, 22.0], [41.0, 23.0], [119.0, 62.0]]  # his warp skips a beat at 22 s
    r = D.compare(his, STRAIGHT, H, DUR, [64])
    assert r["verdict"] == "counts differently" and 22 < r["off_from"] < 23.5 and r["off_end"] == 1 and r["part_move"] == 1


def test_the_list_that_keeps_his_count_wins():
    a = {"off_count": 0.2, "now": {"on": 0.99}}
    assert D.best({"a": a, "b": {"off_count": 0.0, "now": {"on": 0.8}}}) == "b"
