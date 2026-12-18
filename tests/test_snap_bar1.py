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


def test_zero_snap_moves_under_1ms_to_where_all_waves_cross_zero(tmp_path):
    import numpy as np
    import soundfile as sf
    sr = 48000
    x = np.arange(sr) / sr
    f1, f2 = tmp_path / "a.wav", tmp_path / "b.wav"
    sf.write(f1, np.sin(2 * np.pi * 200 * (x - 0.5004)), sr)  # crosses zero 0.4 ms after 0.5 s
    sf.write(f2, np.sin(2 * np.pi * 200 * (x - 0.5004)) * 0.1, sr)
    t = A.zero_snap(0.5, [f1, f2])
    assert abs(t - 0.5004) < 0.0001 and abs(t - 0.5) <= 0.001
    assert A.zero_snap(0.5, [tmp_path / "nope.wav"]) == 0.5


def test_dragged_bar1_zero_snap_in_the_page():
    """song.js zeroSnap (the ruler drag) finds the same zero line as Scan's zero_snap, run in node."""
    import re, shutil, subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("needs node")
    src = (Path(__file__).resolve().parents[1] / "app/ui/song.js").read_text()
    fn = re.search(r"function zeroSnap\(t\) \{.*?\n\}\n", src, re.S).group(0)
    js = ("const S={};" + fn + "const sr=48000,n=sr,d=new Float32Array(n);for(let i=0;i<n;i++)d[i]=Math.sin(2*Math.PI*200*(i/sr-0.5004));"
          "S.full={ab:{sampleRate:sr,length:n,numberOfChannels:1,getChannelData:()=>d}};S.stemAudio={};console.log(zeroSnap(0.5));")
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout
    assert abs(float(out) - 0.5004) < 0.0001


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
