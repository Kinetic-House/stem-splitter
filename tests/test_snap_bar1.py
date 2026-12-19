"""Andy 18:41 Dec 18: Bar 1 lands on the Drums' hit when the drums play in Bar 1, else on the Tonal's hit when it plays."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import bar1 as A  # noqa: E402

MK = [[-4.0, 8.0], [0.0, 10.0], [16.0, 18.0]]  # 0.5 s a beat


def test_drums_win_when_they_play_in_bar_1():
    hits = {"drm": [9.97, 10.5, 11.0], "ton": [10.02, 11.0]}
    c = []
    out = A.snap_to_hit(MK, hits.get, c)
    assert out[1] == [0.0, 9.97] and out[0] == MK[0] and "Drums" in c[0]


def test_tonal_when_no_drums_in_bar_1():
    hits = {"drm": [30.0, 30.5], "ton": [10.03, 10.5, 11.5]}
    assert A.snap_to_hit(MK, hits.get)[1] == [0.0, 10.03]


def test_stays_without_a_close_hit_or_any_music():
    assert A.snap_to_hit(MK, {"drm": [10.2, 10.5, 11.0]}.get)[1] == [0.0, 10.0]  # 200 ms off: too far
    assert A.snap_to_hit(MK, {"ton": [10.01]}.get)[1] == [0.0, 10.0]  # one hit isn't music playing
    assert A.snap_to_hit(MK, lambda k: None) == MK


def test_bar1_moves_to_where_the_music_starts_when_nothing_plays_in_it(monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import engine as E
    beats = [0.5 * k for k in range(80)]
    hits = {"drm": [12.02, 12.5, 13.0, 13.5], "ton": [8.0, 8.5, 9.0, 10.0, 11.0]}
    monkeypatch.setattr(E, "stem_hits", lambda s, tag: hits.get(tag))
    monkeypatch.setattr(E, "first_instrument", lambda s, until, kinds=None: None)
    assert E.bar1_on_music(Path("s"), 2.0, beats) == 8.0  # the Tonal starts playing music first, at 8 s
    hits["ton"] = [8.0, 30.0]  # one stray Tonal hit isn't music: the drums start first
    assert E.bar1_on_music(Path("s"), 2.0, beats) == 12.0
    assert E.bar1_on_music(Path("s"), 12.0, beats) == 12.0  # drums play in Bar 1: stays
    monkeypatch.setattr(E, "stem_hits", lambda s, tag: None)
    assert E.bar1_on_music(Path("s"), 2.0, beats) == 2.0


def test_bar1_stays_when_a_soft_intro_plays_in_it(monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import engine as E
    beats = [0.5 * k for k in range(80)]
    monkeypatch.setattr(E, "stem_hits", lambda s, tag: {"drm": [17.4, 17.9, 18.4]}.get(tag))
    monkeypatch.setattr(E, "first_instrument", lambda s, until, kinds=None: 0.3)  # a flute, heard by level
    assert E.bar1_on_music(Path("s"), 1.0, beats) == 1.0


def _wave(tmp_path, name="a.wav", at=0.5004, amp=1.0):
    import numpy as np
    import soundfile as sf
    sr = 48000
    x = np.arange(sr) / sr
    f = tmp_path / name
    sf.write(f, np.sin(2 * np.pi * 200 * (x - at)) * amp, sr)  # crosses zero 0.4 ms after 0.5 s
    return f


def test_zero_line_moves_under_1ms_to_where_all_waves_cross_zero(tmp_path):
    f1, f2 = _wave(tmp_path), _wave(tmp_path, "b.wav", amp=0.1)
    t = A.on_zero_line(0.5, [f1, f2])
    assert abs(t - 0.5004) < 0.0001 and abs(t - 0.5) <= 0.001
    assert A.on_zero_line(0.5, [tmp_path / "nope.wav"]) == 0.5


HITS = {"drm": [0.47, 1.0, 1.5]}.get  # a drum hit 30 ms before the 1
MK1 = [[-4.0, -1.5], [0.0, 0.5], [16.0, 8.5]]


def test_a_hand_move_stays_where_he_dropped_it(tmp_path):
    """Andy's card 22:52 Dec 18: a 1 he moves (also an Option free drag) isn't snapped to a hit; only the zero line."""
    out = A.place(MK1, [_wave(tmp_path)], by_hand=True, hits_for=HITS)
    assert abs(out[1][1] - 0.5004) < 0.0001 and out[0] == MK1[0] and out[2] == MK1[2]


def test_scans_guess_snaps_to_the_hit_then_the_zero_line(tmp_path):
    c = []
    out = A.place(MK1, [_wave(tmp_path, at=0.4702)], by_hand=False, hits_for=HITS, checks=c)
    assert abs(out[1][1] - 0.4702) < 0.0001
    assert c[0].startswith("Bar 1 on the Drums hit") and c[1].startswith("Bar 1 on the zero line")


def test_no_bar1_marker_is_left_alone(tmp_path):
    mk = [[-4.0, 0.0], [4.0, 2.0]]
    assert A.place(mk, [_wave(tmp_path)], by_hand=True) is mk


def test_moving_the_one_tells_how_far_the_count_shifted():
    mk = [[-8.0, 6.0], [0.0, 10.0], [8.0, 14.0]]  # 0.5 s a beat
    out, n = A.move(mk, 11.0)  # two beats later
    assert n == 2 and out == [[-10.0, 6.0], [-2.0, 10.0], [0.0, 11.0], [6.0, 14.0]]
    assert A.move(mk, 20.0) == ([[-28.0, 6.0], [-20.0, 10.0], [-12.0, 14.0], [0.0, 20.0]], 20)  # past the last marker: counted on (Andy 23:49 Dec 18)


def test_the_nudge_listens_to_full_and_stems_that_are_not_silent(monkeypatch, tmp_path):
    import engine as E
    st = {"drm": tmp_path / "x (drm).flac", "ton": tmp_path / "Silent stems" / "x (ton).flac", "vox": None}
    monkeypatch.setattr(E, "stem_path", lambda s, k: st[k])
    assert A.files(tmp_path / "x.flac") == [tmp_path / "x.flac", st["drm"]]


def test_rack_pad_start_nudges_to_the_zero_line(tmp_path):
    import numpy as np
    import soundfile as sf
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import rack as R
    sr = 48000
    x = np.arange(sr) / sr
    f = tmp_path / "f.wav"
    sf.write(f, np.sin(2 * np.pi * 200 * (x - 0.5004)), sr)
    info = {"ful": (sr, sr, [(0.0, 0.0), (4.0, 2.0)])}  # beat 1.0 = 0.5 s
    d = R.zero_offset({"ful": f}, info, ["ful"], 1.0)
    assert abs(d - 0.0004) < 0.0001
    assert R.zero_offset({"ful": tmp_path / "no.wav"}, info, ["ful"], 1.0) == 0.0


def test_tonal_counts_once_it_keeps_time():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import engine as E
    beats = [0.5 * k for k in range(120)]
    pad = [0.3, 2.9, 7.1, 11.4]  # a soft opening: a few swells, no pulse
    pulse = [20.0 + 0.5 * k + 0.01 for k in range(30)]
    assert E.pulse_start(pad + pulse, beats) == 20.0
    assert E.pulse_start(pad, beats) is None
