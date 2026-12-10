import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from warpfirst import beat_at, song_key, sound_span, stem_plan, tempo_agrees, time_at  # noqa: E402

from stemsplit.naming import working_stem_name  # noqa: E402

# 100 BPM (0.6 s a beat), the 1 at 2.0 s, a marker every 8 bars
FULL = [[0.0, 2.0], [32.0, 21.2], [64.0, 40.4]]


def test_beat_and_time_round_trip():
    for t in (0.5, 2.0, 10.0, 30.0, 50.0):
        assert abs(time_at(FULL, beat_at(FULL, t, 100), 100) - t) < 1e-9
    assert beat_at(FULL, 0.8, 100) == -2.0  # pickup two beats before the 1


def test_stem_starting_mid_song_gets_the_next_downbeat():
    # first sound at bar 9 beat 3 (beat 34): 1.1.1 is bar 10 (beat 36), the pickup stays in the file before it
    first = time_at(FULL, 34, 100)
    sp = stem_plan(FULL, 100, first, 45.0, 60.0)
    assert sp["downbeat"] == 36.0
    assert abs(sp["cut_start"] - (first - 0.005)) < 1e-3
    assert abs(sp["markers"][0][1] - (time_at(FULL, 36, 100) - sp["cut_start"])) < 1e-3
    assert sp["markers"][1] == [28.0, round(40.4 - sp["cut_start"], 4)]  # full's beat 64 -> stem beat 28


def test_stem_on_a_downbeat_starts_there():
    sp = stem_plan(FULL, 100, time_at(FULL, 32, 100), 45.0, 60.0)
    assert sp["downbeat"] == 32.0
    assert sp["markers"][0] == [0.0, 0.005]


def test_sound_before_the_full_tracks_one_uses_the_full_tracks_one():
    sp = stem_plan(FULL, 100, 0.3, 45.0, 60.0)
    assert sp["downbeat"] == 0.0
    assert abs(sp["markers"][0][1] - (2.0 - 0.295)) < 1e-3


def test_no_downbeat_after_the_last_sound():
    assert stem_plan(FULL, 100, 50.1, 50.15, 60.0) is None  # next downbeat (52.4 s) is after it ends


def test_tempo_check_allows_half_double_and_dotted():
    assert tempo_agrees(99.67, 100.5)
    assert tempo_agrees(65.0, 130.4)
    assert tempo_agrees(120.0, 80.3)
    assert not tempo_agrees(100.0, 104.0)
    assert not tempo_agrees(100.0, None)


def test_sound_span():
    peaks = np.zeros(1000)
    peaks[100:200] = 0.5
    assert sound_span(peaks, 100) == (1.0, 2.0)
    assert sound_span(np.zeros(10), 100) is None


def test_working_names_keep_the_mik_name():
    full = Path("A - 101.18 - John Gary Williams - Come What May (ful).flac")
    assert working_stem_name("vocals", full, "flac") == "A - 101.18 - John Gary Williams - Come What May (vox).flac"
    assert song_key("A - 101.18 - John Gary Williams - Come What May (drm).flac") == song_key(full.name)
