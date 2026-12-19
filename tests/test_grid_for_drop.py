"""Andy 17:00 Dec 18 (Brain Damage): a Bar 1 dragged between the cached grid's beats re-tracks the grid there."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def _setup(monkeypatch, cached):
    saved = {}
    monkeypatch.setattr(E, "beats_for", lambda s: (cached, cached[::4], "n"))
    monkeypatch.setattr(E, "store_beats", lambda s, b, d, n: saved.update(b=np.asarray(b), d=np.asarray(d)))
    monkeypatch.setattr(E, "_log", lambda *a: None)
    return saved


def test_on_the_grid_does_nothing(monkeypatch):
    saved = _setup(monkeypatch, 0.291 + 0.49 * np.arange(100))
    assert E.grid_for_drop(Path("x"), 0.291 + 0.49 * 8, fresh=([], [], "")) is None and not saved


def test_between_beats_takes_beat_this_again(monkeypatch):
    saved = _setup(monkeypatch, 0.291 + 0.49 * np.arange(100))  # re-tracked from his old Bar 1 at 0.291
    bt = 0.045 + 0.49 * np.arange(100)  # Beat This's own grid
    assert E.grid_for_drop(Path("x"), 0.036, fresh=(bt, bt[::4], "bt")) == "beat this"
    assert abs(saved["b"][0] - 0.045) < 1e-6


def test_between_beats_no_beat_this_moves_the_grid(monkeypatch):
    saved = _setup(monkeypatch, 0.291 + 0.49 * np.arange(100))
    assert E.grid_for_drop(Path("x"), 0.036, fresh=(0.291 + 0.49 * np.arange(100), [], "")) == "moved"
    assert abs(saved["b"][0] - 0.036) < 1e-6 and np.allclose(np.diff(saved["b"][:5]), 0.49)


def test_a_small_drag_under_a_quarter_beat_still_moves_the_grid(monkeypatch):
    """Girl Gone Bad (76 BPM): the 1 dragged 0.16 s (a fifth of a beat) onto the first drum hit snapped back."""
    saved = _setup(monkeypatch, 0.291 + 0.79 * np.arange(100))
    assert E.grid_for_drop(Path("x"), 0.291 + 0.79 * 8 + 0.16, fresh=(0.291 + 0.79 * np.arange(100), [], "")) == "moved"
    assert abs(saved["b"][8] - (0.291 + 0.79 * 8 + 0.16)) < 1e-6


def test_within_beat_this_frame_does_nothing(monkeypatch):
    saved = _setup(monkeypatch, 0.291 + 0.79 * np.arange(100))
    assert E.grid_for_drop(Path("x"), 0.291 + 0.79 * 8 + 0.02, fresh=([], [], "")) is None and not saved


def test_moving_the_one_keeps_the_markers():
    """Message to Michael: markers on the drums stay; only the 1's marker moves."""
    mk = [[-2, 0.38], [0, 1.78], [8, 7.38], [16, 13.05], [32, 24.29]]
    out = E.move_bar1_markers(mk, 1.63)
    assert out == [[-2.0, 0.38], [0.0, 1.63], [8.0, 7.38], [16.0, 13.05], [32.0, 24.29]]


def test_one_on_another_beat_renumbers():
    mk = [[0, 1.78], [4, 4.5], [8, 7.38], [16, 13.05]]
    out = E.move_bar1_markers(mk, 4.51)
    assert out[0] == [-4.0, 1.78] and [0.0, 4.51] in out and [4.0, 7.38] in out


def test_a_one_dragged_before_the_first_marker_keeps_the_markers():
    """Andy 23:49 Dec 18: a map that starts on Bar 1 used to rebuild when the 1 was dragged earlier."""
    out = E.move_bar1_markers([[0, 1.78], [8, 7.38], [16, 13.05]], 1.08)
    assert out == [[0.0, 1.08], [1.0, 1.78], [9.0, 7.38], [17.0, 13.05]]


def test_a_one_dragged_past_a_marker_keeps_the_rest():
    out = E.move_bar1_markers([[-2, 0.38], [0, 1.78], [8, 7.38]], 0.30)
    assert out and [0.0, 0.30] in out and all(t > 0.30 for b, t in out if b > 0)
    assert E.move_bar1_markers([[0, 1.78]], 1.0) is None


def test_the_pages_dragged_one_counts_as_a_bar1_move():
    """edit.js always sends regrid=True with a dragged 1: it must still keep the markers (PR 285 missed this)."""
    assert E.bar1_move_only({"drop": 1.63, "regrid": True})
    assert not E.bar1_move_only({"drop": 1.63, "regrid": True, "half": True})
    assert not E.bar1_move_only({"drop": 1.63, "anchor": [8, 7.3]})
    assert not E.bar1_move_only({"drop": 1.63}, refit="x")
    assert not E.bar1_move_only({"regrid": True})


def test_regrid_from_this_one_rebuilds():
    assert not E.bar1_move_only({"drop": 1.63, "regrid": True, "rebuild": True})


def test_a_tapped_tempo_is_kept_when_bar1_moves(monkeypatch):
    """Andy 21:30 Dec 19: he tapped 65 on a 97.5 song, then moved Bar 1. Beat This's 97.5 grid must not come back."""
    tapped = 0.3 + (60 / 65) * np.arange(100)
    saved = _setup(monkeypatch, tapped)
    bt = 0.3 + (60 / 97.5) * np.arange(150)  # Beat This has a beat right at the new Bar 1
    drop = float(bt[5])
    assert E.grid_for_drop(Path("x"), drop, fresh=(bt, bt[::4], "bt")) == "moved"
    assert abs(60 / np.median(np.diff(saved["b"])) - 65) < 0.01 and np.min(abs(saved["b"] - drop)) < 1e-6
