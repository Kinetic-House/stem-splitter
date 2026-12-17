"""Chord fixing on the Tonal bar (Andy 23:25 UTC Dec 17): his Tonal-bar chords are the parts' chords. No audio."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine  # noqa: E402
import lanes  # noqa: E402


def test_andy_chords_from_his_starts():
    m = {"lane_cuts": {"ton": [
        {"b": 0, "n": "Am", "by": "app"},
        {"b": 4, "n": "F", "by": "andy"},
        {"b": 8, "n": "C", "by": "andy"},
        {"b": 12, "n": "", "by": "andy"},
    ]}}
    assert lanes.andy_chords(m) == [(4.0, 8.0, "F"), (8.0, 12.0, "C")]  # Scan's own block (by app) is not his


def test_andy_chords_from_single_picks_without_starts():
    m = {"chord_fix": {"8": {"c": "G7", "b1": 12}, "16": "Em"}}
    assert lanes.andy_chords(m) == [(8.0, 12.0, "G7"), (16.0, 17.0, "Em")]


def test_drafts_only_when_asked():
    m = {"lane_draft": {"ton": {"cuts": [{"b": 0, "n": "D", "by": "andy"}, {"b": 4, "n": "", "by": "andy"}]}}}
    assert lanes.andy_chords(m) == []
    assert lanes.andy_chords(m, drafts=True) == [(0.0, 4.0, "D")]


def test_tonal_bars_take_the_chord_filling_most_of_the_bar():
    tonal = [(4.0, 8.0, "F"), (9.0, 10.0, "G")]
    # part from beat 0 to 16, 4 beats a bar: bar 2 is his F; bar 3 has G for only a quarter -> not his
    assert engine._tonal_bars(tonal, 0, 16, 4) == [None, "F", None, None]
    assert engine._tonal_bars([(8.0, 10.0, "C")], 0, 16, 4) == [None, None, "C", None]  # half a bar counts
    assert engine._tonal_bars([], 0, 8, 4, n_heard=3) == [None, None, None]
