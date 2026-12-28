"""Candidate ways to pick the 1 (tools/grid_fit.py), scored by the timing scoreboard."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import grid_fit as GF  # noqa: E402
import timing_board as TB  # noqa: E402


def row(downs, beats=None, ton=0.0, drm=0.0, drop=8.0):
    b = np.arange(0, 120, 0.5) if beats is None else beats
    return {"rel": "A/x.flac", "beats": list(b), "downs": list(downs), "firsts": {"ton": ton, "drm": drm},
            "his_drop": drop, "his_tempo_note": 120.0, "dur": 120.0, "asd_markers": []}


def test_an_intro_counted_on_another_beat_does_not_decide_the_bar_lines():
    b = np.arange(0, 120, 0.5)
    downs = np.r_[b[1:16:4], b[16::4]]  # the intro's 1s sit on beat 2; from 8 s on they are his
    r = row(downs)
    first, maj = GF.first_one(r), GF.majority(r)
    assert abs(first["bar1"] - 0.5) < 1e-6 and abs(maj["bar1"] - 0.0) < 1e-6
    assert TB.score(r, first["beats"], first["downs"], first["bar1"])["one"] is False
    assert TB.score(r, maj["beats"], maj["downs"], maj["bar1"])["one"] is True


def test_a_dropped_beat_keeps_the_count():
    b = np.arange(0, 120, 0.5)
    keep = np.r_[b[:41], b[42:]]  # the listener missed one beat at 20.5 s
    idx = GF.beat_index(keep)
    assert idx[41] - idx[40] == 2 and idx[-1] == len(b) - 1
    maj = GF.majority(row(b[::4], beats=keep))
    assert all(abs((t / 2.0) - round(t / 2.0)) < 1e-6 for t in maj["downs"])  # every 1 still on his bar lines


def test_bar1_is_the_first_one_where_music_plays():
    b = np.arange(0, 120, 0.5)
    assert abs(GF.majority(row(b[::4], ton=3.9, drm=30.0))["bar1"] - 4.0) < 1e-6
    assert GF.majority({"rel": "x", "beats": list(b), "downs": [], "firsts": {}}) is None


def test_anchor_counts_back_from_the_steady_part():
    """An intro counted one beat off must not shift the song: the count comes from the long steady stretch."""
    beats = [round(0.5 * i, 3) for i in range(64)]
    downs = [beats[1], beats[5]] + [beats[i] for i in range(8, 64, 4)]
    row = {"beats": beats, "downs": downs, "firsts": {"drm": 0.0, "ton": 0.0}}
    got = GF.anchor(row)
    assert got["bar1"] == beats[0]
    assert got["downs"][:3] == [beats[0], beats[4], beats[8]]
