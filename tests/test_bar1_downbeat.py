"""Dec 18: Bar 1 counts back from the groove to the first bar of music, the grid carried back to the song's start."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def _grid(first, P=0.5, n=200, phase=0):
    b = first + P * np.arange(n)
    return b, b[phase::4]


def test_downbeat_phase_wins_over_groove(monkeypatch):
    b, d = _grid(0.3, phase=0)  # bar lines at 0.3, 2.3, 4.3 ...
    monkeypatch.setattr(E, "first_instrument", lambda s, t: 0.31)
    groove = float(b[33])  # groove guess 1 beat off the bar lines (index 33 is beat 2 of bar 9)
    assert abs(E.music_bar1(Path("x"), b, groove, downs=d, mode="downbeat") - 0.3) < 1e-6
    assert abs(E.music_bar1(Path("x"), b, groove, downs=d) - float(b[1])) < 1e-6  # default count-back keeps the groove's bar


def test_upbeat_start_gets_next_downbeat(monkeypatch):
    b, d = _grid(0.3)
    monkeypatch.setattr(E, "first_instrument", lambda s, t: 1.3)  # music starts on beat 3 of bar 1
    assert abs(E.music_bar1(Path("x"), b, float(b[40]), downs=d) - 2.3) < 1e-6
    assert abs(E.music_bar1(Path("x"), b, float(b[40]), downs=d, mode="downbeat") - 2.3) < 1e-6


def test_grid_carried_back_before_first_beat(monkeypatch):
    b, d = _grid(2.3)  # Beat This starts a bar late; the music starts at 0.3
    monkeypatch.setattr(E, "first_instrument", lambda s, t: 0.32)
    assert abs(E.music_bar1(Path("x"), b, float(b[40]), downs=d) - 0.3) < 1e-6  # count-back reaches past Beat This's first beat
    g = E._grid_back(b, 0.0)
    assert g[0] >= 0 and abs(g[0] - 0.3) < 1e-6 and np.allclose(np.diff(g), 0.5)


def test_no_music_before_groove_keeps_groove(monkeypatch):
    b, d = _grid(0.3)
    monkeypatch.setattr(E, "first_instrument", lambda s, t: None)
    assert E.music_bar1(Path("x"), b, float(b[40]), downs=d) == float(b[40])
