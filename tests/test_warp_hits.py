"""Andy 20:50 Dec 20 (Behind Blue Eyes): no drums for the first 73 bars, a musical intro he wants auto warp to follow.
The drift markers follow the Drums stem where it plays and the low end of the Tonal stem where it doesn't."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import warpmap as WM  # noqa: E402


def test_fill_quiet_uses_extra_only_where_main_is_silent():
    drums = [20 + 0.5 * i for i in range(40)]  # drums from 20 s
    tonal = [0.5 * i for i in range(80)]       # tonal plays from 0 s
    got = WM.fill_quiet(drums, tonal)
    assert [h for h in got if h < 17.5] == [h for h in tonal if h < 17.5]  # intro: the tonal hits
    assert [h for h in got if h >= 22.5] == [h for h in drums if h >= 22.5]  # with drums: drums only
    assert got == sorted(got)


def test_fill_quiet_a_stray_bleed_hit_is_not_the_drums():
    tonal = [0.5 * i for i in range(40)]
    got = WM.fill_quiet([5.03], tonal)
    assert all(h in got for h in tonal)


def test_drift_bars_follows_tonal_in_a_drumless_intro():
    # grid at 120 BPM, but the intro is played 50 ms late from bar 3 on; only the low Tonal hits say so
    mk = [[0, 0.0], [64, 32.0]]
    tonal = [0.5 * i + (0.05 if i >= 8 else 0) for i in range(32)]
    add = WM.drift_bars(mk, WM.fill_quiet([], tonal), 0.03, 4)
    assert add and add[0][0] == 8 and abs(add[0][1] - 4.05) < 0.005


def test_low_band_flux_hits_finds_bass_notes(tmp_path):
    import soundfile as sf
    from drums import flux_hits
    sr = 22050
    x = np.zeros(sr * 4, np.float32)
    t = np.arange(int(0.3 * sr)) / sr
    for k in range(8):  # a 80 Hz note every half second, with a soft high bed all the time
        i = int(k * 0.5 * sr)
        x[i:i + len(t)] += 0.5 * np.sin(2 * np.pi * 80 * t) * np.exp(-t * 6)
    x += 0.05 * np.sin(2 * np.pi * 3000 * np.arange(len(x)) / sr)
    sf.write(tmp_path / "t.wav", x, sr)
    h = np.array(flux_hits(tmp_path / "t.wav", band=(40, 300, 8)))
    want = np.arange(8) * 0.5
    assert len(h) >= 6
    assert np.median([np.min(np.abs(h - w)) for w in want]) < 0.03


def test_drift_bars_also_before_bar1():
    # Behind Blue Eyes: the music before Bar 1 drifts too; markers there count from Bar 1's bar lines
    mk = [[-32, 0.0], [32, 32.0]]
    tonal = [0.5 * i + (0.05 if 8 <= i < 24 else 0) for i in range(64)]
    add = WM.drift_bars(mk, tonal, 0.03, 4)
    assert add and add[0][0] == -24 and abs(add[0][1] - 4.05) < 0.005


def test_fill_half_stretches_fills_a_half_speed_intro():
    # 132 BPM song: 40 beats tracked at half speed (an acoustic intro), then 40 at the right speed
    P = 60 / 132
    intro = [2 * P * i for i in range(40)]
    rest = [intro[-1] + P * (i + 1) for i in range(40)]
    b = intro + rest
    d = b[0:40:4] + rest[3::4]
    low = [P * i for i in range(80)]  # strums on every real beat
    nb, nd, runs = WM.fill_half_stretches(b, d, P, low)
    assert runs and len(nb) == len(b) + 39
    assert max(np.diff(nb)) < 1.1 * P
    assert len(nd) > len(d)


def test_fill_half_stretches_leaves_a_slow_part_without_hits_alone():
    P = 0.5
    b = [1.0 * i for i in range(20)] + [19 + 0.5 * i for i in range(1, 20)]
    low = [1.0 * i for i in range(20)]  # nothing between the slow beats
    nb, nd, runs = WM.fill_half_stretches(b, [], P, low)
    assert runs == [] and nb == sorted(b)
