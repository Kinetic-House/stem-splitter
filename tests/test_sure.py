"""app/sure.py: is Scan sure of its answer, the snare-beat fix, the tempo fence."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import sure as S  # noqa: E402

BEATS = [round(0.5 * i, 3) for i in range(64)]  # 120 BPM


def test_fence_doubles_slow_tempos_and_keeps_andys_fast_ones():
    assert S.fence(40) == 80 and S.fence(51.5) == 103 and S.fence(57) == 114
    assert S.fence(190) == 190 and S.fence(184.62) == 184.62  # Lazy and Top Jimmy stay
    assert S.fence(272) == 136 and S.fence(100) == 100


def test_sure_when_the_second_listen_lands_on_scans_bar_lines():
    downs2 = BEATS[24::4]  # the second listen, from 40% in, on the same bar lines
    v = S.sure(BEATS, BEATS[0], BEATS[24:], downs2)
    assert v["sure"] and v["agree"] > 0.95 and v["why"] == ""


def test_unsure_when_the_second_listen_counts_the_1_two_beats_over():
    v = S.sure(BEATS, BEATS[0], BEATS[24:], BEATS[26::4])
    assert not v["sure"] and "different beats" in v["why"]


def test_unsure_when_the_two_listens_hear_two_tempos():
    v = S.sure(BEATS, BEATS[0], BEATS[24::2], BEATS[24::8])
    assert not v["sure"] and "two tempos (120 and 60)" in v["why"]


def test_unsure_with_no_bar_1():
    assert S.sure(BEATS, None, BEATS, BEATS[::4])["sure"] is False


def _drums(kick_on: int):
    """Kick on the beats kick_on and kick_on + 2 of every four, the snare's crack on the other two."""
    i = np.arange(len(BEATS))
    kick = np.where((i - kick_on) % 2 == 0, 1.0, 0.05)
    kick = np.where((i - kick_on) % 4 == 0, 1.2, kick)  # the 1's kick a little harder than the 3's
    return kick, np.where((i - kick_on) % 2 == 1, 1.0, 0.05)


def test_a_1_on_a_kick_beat_stays():
    kick, crack = _drums(0)
    assert S.snare_shift(BEATS, BEATS[0], kick, crack) == 0
    assert S.snare_shift(BEATS, BEATS[2], kick, crack) == 0  # beat 3 is a kick beat too: not this rule's call


def test_a_1_on_a_snare_beat_moves_to_the_stronger_kick_next_to_it():
    kick, crack = _drums(0)
    assert S.snare_shift(BEATS, BEATS[3], kick, crack) == 1  # beat 4 -> the next 1
    assert S.snare_shift(BEATS, BEATS[5], kick, crack) == -1  # beat 2 -> back to its 1


def test_no_drums_or_unclear_drums_move_nothing():
    flat = np.ones(len(BEATS))
    assert S.snare_shift(BEATS, BEATS[1], None, None) == 0
    assert S.snare_shift(BEATS, BEATS[1], flat, flat) == 0
    assert S.snare_shift(BEATS, BEATS[1], [1.0, 2.0], [1.0, 2.0]) == 0  # lists that don't match the beats
