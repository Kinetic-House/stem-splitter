"""app/sure.py: is Scan sure of its answer, the snare-beat fix, the tempo fence."""
import sys
from pathlib import Path

import numpy as np
import pytest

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


def test_one_tempo_heard_on_20_ms_steps_is_not_two_tempos():
    t = [round(0.59 * i / 0.02) * 0.02 for i in range(64)]  # 101.7 BPM: gaps of 0.58 and 0.60
    a, b = t, [round(x + 0.01 * (i % 3 == 0), 3) for i, x in enumerate(t)][24:]
    assert abs(S.steady_tempo(a) - 101.7) < 0.3
    up = [round(0.591 * i / 0.02) * 0.02 for i in range(64)]
    dn = [round(0.589 * i / 0.02) * 0.02 for i in range(64)]
    assert abs(S.tempo_of(up) / S.tempo_of(dn) - 1) > S.SAME_TEMPO  # what the middle gap made of it
    assert abs(S.steady_tempo(up) / S.steady_tempo(dn) - 1) < 0.01
    v = S.sure(a, a[0], b, t[24::4])
    assert v["sure"], v


def test_a_beat_at_two_speeds_still_gives_a_number():
    b = np.cumsum([0.0] + [0.3] * 10 + [0.6] * 10)
    assert S.steady_tempo(b) == S.tempo_of(b)


def test_tempos_really_apart_stay_unsure():
    b2 = [BEATS[24] + 60 / 126 * i for i in range(40)]
    assert "two tempos (120 and 126)" in S.sure(BEATS, BEATS[0], b2, b2[::4])["why"]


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


# ---- wired into Scan (engine.sure_listen / sure_of) ----

def test_engine_moves_bar_1_off_a_snare_beat_and_says_it_is_sure():
    import engine as E
    kick, crack = _drums(0)
    heard = {"second": {"cut": 12.0, "beats": BEATS[24:], "downs": BEATS[24::4]},
             "kick": kick.tolist(), "crack": crack.tolist()}
    t, v = E.sure_of(BEATS, BEATS[3], heard)  # Scan's rule put Bar 1 on beat 4
    assert t == BEATS[4] and v["moved"] == 1 and v["sure"] is True and v["why"] == ""


def test_engine_is_unsure_when_the_second_listen_disagrees_or_is_missing():
    import engine as E
    t, v = E.sure_of(BEATS, BEATS[0], {"second": {"cut": 12.0, "beats": BEATS[24:], "downs": BEATS[26::4]}})
    assert t == BEATS[0] and v["sure"] is False and v["moved"] == 0 and "different beats" in v["why"]
    assert E.sure_of(BEATS, BEATS[0], {"second_error": "boom"})[1]["why"] == "no second listen"
    assert E.sure_of(BEATS, None, {})[1]["sure"] is False


def test_an_unsure_song_starts_on_the_first_drum_hit():
    """Light, Off the table, Maybe (Dec 30): Andy's Bar 1 is the first drum hit; Scan took a later bar."""
    import engine as E
    unsure = {"second": {"cut": 12.0, "beats": BEATS[24:], "downs": BEATS[26::4]}, "level": [1.0] * len(BEATS)}
    hit = {**unsure, "first_hit": float(BEATS[0]) + 0.02}
    t, v = E.sure_of(BEATS, BEATS[8], hit, BEATS[::4])
    assert t == BEATS[0] and v["first_hit"] and v["sure"] is False
    assert E.sure_of(BEATS, BEATS[8], hit, BEATS[1::4])[0] == BEATS[8]  # not a 1 by the listener's bar lines
    assert E.sure_of(BEATS, BEATS[8], {**hit, "first_hit": float(BEATS[0]) + 0.2}, BEATS[::4])[0] == BEATS[8]  # between beats
    late = [1.0] + [0.0] * 15 + [1.0] * (len(BEATS) - 16)  # one early hit, the drums come in 4 bars later
    assert E.sure_of(BEATS, BEATS[16], {**hit, "level": late}, BEATS[::4])[0] == BEATS[16]
    assert E.sure_of(BEATS, BEATS[8], unsure, BEATS[::4])[0] == BEATS[8]  # no drums heard


def test_a_sure_song_keeps_its_bar_1():
    import engine as E
    heard = {"second": {"cut": 12.0, "beats": BEATS[24:], "downs": BEATS[24::4]}, "level": [1.0] * len(BEATS), "first_hit": float(BEATS[0])}
    t, v = E.sure_of(BEATS, BEATS[8], heard, BEATS[::4])
    assert t == BEATS[8] and v["sure"] is True and "first_hit" not in v


def test_second_listen_hears_the_song_from_40_percent_in(tmp_path):
    import soundfile as sf
    sr = 8000
    f = tmp_path / "song.wav"
    sf.write(str(f), np.zeros(sr * 10, np.float32), sr)
    seen = {}

    def listener(path):
        seen["secs"] = sf.info(path).frames / sr
        return [0.5, 1.0], [0.5]
    got = S.second_listen(f, listener)
    assert got["cut"] == 4.0 and abs(seen["secs"] - 6.0) < 0.01
    assert got["beats"] == [4.5, 5.0] and got["downs"] == [4.5]  # in song time


def test_fence_grid_doubles_a_slow_grid_and_keeps_the_1s():
    b = np.arange(40) * (60 / 57.0) + 0.5  # 57 BPM, the 1 on beat 2
    d = b[2::4]
    nb, nd, w = S.fence_grid(b, d)
    assert abs(S.tempo_of(nb) - 114) < 0.5 and "doubled" in w
    assert all(np.min(np.abs(nd - x)) < 1e-6 for x in d)  # every old 1 is still a 1
    assert abs((nd[1] - nd[0]) - 4 * 60 / 114.0) < 1e-6  # a bar is four new beats


def test_fence_grid_halves_a_fast_grid_on_the_1s_beats():
    b = np.arange(80) * (60 / 214.0) + 0.2
    d = b[3::4]
    nb, nd, w = S.fence_grid(b, d)
    assert abs(S.tempo_of(nb) - 107) < 0.5 and "halved" in w
    assert np.min(np.abs(nb - d[0])) < 1e-6 and abs(nd[0] - d[0]) < 1e-6


def test_fence_grid_leaves_tempos_inside_the_range_alone():
    for bpm in (60.5, 120, 184.62, 190):
        b = np.arange(40) * (60 / bpm)
        nb, nd, w = S.fence_grid(b, b[::4])
        assert w == "" and len(nb) == len(b)


def test_two_listens_an_octave_apart_outside_the_range_count_as_one_tempo():
    b = np.arange(80) * (60 / 114.0)
    b2 = np.arange(40) * (60 / 57.0)
    v = S.sure(b, b[0], b2, b2[::4])
    assert "two tempos" not in (v["why"] or "")


def test_unsure_word_only_on_songs_scan_set_itself():
    import engine as E
    sv = {"sure": False, "why": "two listens put the 1 on different beats"}
    assert E.unsure_word({"scan_sure": sv}) == sv["why"]
    assert E.unsure_word({"scan_sure": {"sure": True, "why": ""}}) is None
    assert E.unsure_word({"scan_sure": sv, "confirmed": True}) is None  # he checked it: his answer stands
    assert E.unsure_word({"scan_sure": sv, "locked": True}) is None
    assert E.unsure_word({}) is None


def test_sureness_in_percent_for_scans_own_guesses_only():
    import engine as E
    mk = {"scan_sure": {"agree": 0.314}, "scan_warp": {"trust": 1.0}, "key_check": {"conf": 0.5}}
    assert E.sureness(mk) == {"beat": 30, "warp": 100, "key": 50}
    assert E.sureness({**mk, "confirmed": True}) == {} and E.sureness({**mk, "locked": True}) == {}  # his answers
    assert E.sureness({**mk, "key_by_andy": True}) == {"beat": 30, "warp": 100}
    assert E.sureness({}, 71) == {"parts": 71} and E.sureness({"parts_by_andy": True}, 71) == {}
    assert E.sureness({"scan_sure": {"agree": 0.0}}) == {"beat": 0} and E.sureness({}) == {}


def test_bar_1_before_the_first_beat_scan_counted_is_never_100():
    """Andy Jan 2 2027, Romeo: Bar 1 at 17.3 s said 100%, Scan's beats start at 23.0 s, and that is where he counts the 1."""
    import engine as E
    romeo = {"drop": 17.2999, "scan_sure": {"sure": True, "agree": 1.0}, "scan_warp": {"bpm": 126.83, "trust": 0.931, "beats": [407, 23.0, 216.0],
             "markers": [[-36.5, 0.0], [0, 17.30], [1, 21.803], [2, 22.639]]}}
    assert E.sureness(romeo)["beat"] == 10 and "first beat" in E.unsure_word(romeo)
    good = {**romeo, "drop": 23.0, "scan_warp": {**romeo["scan_warp"], "markers": [[-12, 17.3], [0, 23.0], [16, 30.57]]}}
    assert E.sureness(good)["beat"] == 94 and E.unsure_word(good) is None
    assert E.sureness({**good, "scan_warp": {"trust": 0.5}})["beat"] == 94  # no warp kept: nothing to compare
    assert E.bar1_adrift({**good, "scan_warp": romeo["scan_warp"]})  # beat 0 to 1 takes 4.5 s
    assert E.unsure_word({**romeo, "locked": True}) is None


def test_a_bar_1_where_almost_nothing_plays_is_marked_not_moved(tmp_path):
    """Andy Jan 2 2027, My Hair: a voice leak in the Drums stem, 30 dB under the drums, took the 1; the band comes in at 14 s."""
    import engine as E
    sf = pytest.importorskip("soundfile")
    sr, rng = 8000, np.random.default_rng(1)
    def stem(name, start, leak=0.0, n=60):
        y = rng.normal(0, 0.1, n * sr)
        y[:int(start * sr)] *= leak
        sf.write(tmp_path / name, y.astype(np.float32), sr)
        return tmp_path / name
    drm, ton = stem("d.wav", 14, leak=0.03), stem("t.wav", 14, leak=0.001)
    assert S.quiet_at([drm, ton], 6.6) and not S.quiet_at([drm, ton], 14.0)
    assert not S.quiet_at([drm, stem("keys.wav", 5)], 6.6)  # the keys play there
    assert not S.quiet_at([stem("soft.wav", 5, n=60)], 6.6) and S.quiet_at([drm], 6.6)  # one stem only
    beat = np.zeros(60 * sr, np.float32)  # short kicks 0.7 s apart, silence between (Where's Your Head)
    for k in range(80):
        beat[int(0.7 * k * sr):int((0.7 * k + 0.12) * sr)] = 0.4
    sf.write(tmp_path / "kick.wav", beat, sr)
    assert not any(S.quiet_at([tmp_path / "kick.wav"], 7.0 + d) for d in (-0.05, -0.03, 0, 0.03, 0.05))
    assert not S.quiet_at([], 6.6) and not S.quiet_at([stem("none.wav", 60)], 6.6)  # nothing to go by
    mk = {"drop": 6.6, "scan_sure": {"sure": True, "agree": 1.0, "quiet_at": 6.6}}
    assert E.sureness(mk)["beat"] == 10 and "almost nothing plays" in E.unsure_word(mk)
    moved = {**mk, "drop": 14.09}  # Bar 1 moved since: the mark is gone
    assert E.sureness(moved)["beat"] == 94 and E.unsure_word(moved) is None
    assert E.unsure_word({**mk, "locked": True}) is None
