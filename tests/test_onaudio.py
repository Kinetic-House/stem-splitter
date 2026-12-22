"""Everything Andy placed stays on its audio on every grid change (Andy's card 20:32 UTC Dec 22, app/onaudio.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import onaudio  # noqa: E402
from warpmap import WarpMap  # noqa: E402

# 120 BPM, Bar 1 at 10 s on the old grid
OLD = WarpMap([[0, 10.0], [64, 42.0]])
# Bar 1 dragged one bar later (12 s): the same audio is now 4 beats lower
BAR1_LATER = WarpMap([[-4, 10.0], [60, 42.0]])
# x2: every moment has twice the beats
DOUBLE = WarpMap([[0, 10.0], [128, 42.0]])


def test_typed_chords_stay_on_their_part_after_bar1_moves():
    mark = {"parts": [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Chorus"}],
            "part_chords": {"0": "Am F C G", "32": "F G C"}}
    out = onaudio.follow(OLD, BAR1_LATER, mark, {})
    assert [p["b"] for p in out["parts"]] == [-4, 28]
    assert out["part_chords"] == {"-4": "Am F C G", "28": "F G C"}


def test_page_parts_by_time_and_chords_land_on_them():
    mark = {"parts": [{"b": 0, "name": "Verse", "t": 10.0}], "part_chords": {"0": "Am"}}
    edit = {"parts": [{"b": -4, "name": "Verse", "t": 10.0}]}
    out = onaudio.follow(OLD, BAR1_LATER, mark, edit)
    assert out["parts"] == [{"b": -4.0, "name": "Verse"}]
    assert out["part_chords"] == {"-4": "Am"}


def test_stem_bar_starts_and_picks_follow():
    mark = {"parts": [{"b": 0, "name": "Verse"}],
            "lane_cuts": {"drm": [{"b": 0, "n": "Funk A"}, {"b": 16.5, "n": ""}]},
            "drum_fix": {"0": "Funk"}, "lane_ok": {"drm": [0.0]},
            "lane_draft": {"ton": {"cuts": [{"b": 8, "n": "Am"}], "fix": {"8": "Am"}, "ok": ["8"]}}}
    out = onaudio.follow(OLD, BAR1_LATER, mark, {})
    assert [c["b"] for c in out["lane_cuts"]["drm"]] == [-4, 12.5]  # a start on an & stays on an &
    assert out["drum_fix"] == {"-4": "Funk"}
    assert out["lane_ok"] == {"drm": [-4.0]}
    assert out["lane_draft"]["ton"] == {"cuts": [{"b": 4.0, "n": "Am"}], "fix": {"4": "Am"}, "ok": ["4"]}


def test_double_tempo_keeps_the_same_moments():
    mark = {"parts": [{"b": 16, "name": "Chorus"}], "part_chords": {"16": "C"},
            "lane_cuts": {"vox": [{"b": 16, "n": "Lead"}]}, "secA": [16, 32]}
    out = onaudio.follow(OLD, DOUBLE, mark, {})
    assert out["parts"][0]["b"] == 32
    assert out["part_chords"] == {"32": "C"}
    assert out["lane_cuts"]["vox"][0]["b"] == 32
    assert out["secA"] == [32, 64]


def test_nothing_moves_when_the_grid_is_the_same():
    mark = {"parts": [{"b": 8, "name": "Verse"}], "part_chords": {"8": "Am"}, "lane_cuts": {"ton": [{"b": 8, "n": "Am"}]}}
    out = onaudio.follow(OLD, OLD, mark, {})
    assert out["part_chords"] == {"8": "Am"} and out["lane_cuts"]["ton"][0]["b"] == 8 and out["parts"][0]["b"] == 8


def test_no_old_grid_only_places_page_items_by_time():
    out = onaudio.follow(None, OLD, {"part_chords": {"0": "Am"}}, {"loops": [{"b": 0, "t": 18.0}]})
    assert out == {"loops": [{"b": 16.0}]}
