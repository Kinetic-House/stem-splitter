"""Andy 18:41 Dec 18: Bar 1 lands on the Drums' hit when the drums play in Bar 1, else on the Tonal's hit when it plays."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import app_steps as A  # noqa: E402

MK = [[-4.0, 8.0], [0.0, 10.0], [16.0, 18.0]]  # 0.5 s a beat


def test_drums_win_when_they_play_in_bar_1():
    hits = {"drm": [9.97, 10.5, 11.0], "ton": [10.02, 11.0]}
    c = []
    out = A.snap_bar1(MK, hits.get, c)
    assert out[1] == [0.0, 9.97] and out[0] == MK[0] and "Drums" in c[0]


def test_tonal_when_no_drums_in_bar_1():
    hits = {"drm": [30.0, 30.5], "ton": [10.03, 10.5, 11.5]}
    assert A.snap_bar1(MK, hits.get)[1] == [0.0, 10.03]


def test_stays_without_a_close_hit_or_any_music():
    assert A.snap_bar1(MK, {"drm": [10.2, 10.5, 11.0]}.get)[1] == [0.0, 10.0]  # 200 ms off: too far
    assert A.snap_bar1(MK, {"ton": [10.01]}.get)[1] == [0.0, 10.0]  # one hit isn't music playing
    assert A.snap_bar1(MK, lambda k: None) == MK
