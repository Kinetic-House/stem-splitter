"""Bar 1 on the drum, not on the riser that is cut off just before it (app/swell.py)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from swell import after_swell  # noqa: E402

SR = 44100


def song(swell=0.4, gap=0.012, kick=0.94):
    """A riser up to 1.728 s, a gap, and a kick; the finder's hit was at 1.721."""
    r = np.random.default_rng(1)
    x = 0.01 * r.uniform(-1, 1, SR * 3)
    t = np.arange(len(x)) / SR
    on = t < 1.728
    x[on] += (swell * np.clip((t - 0.8) / 0.9, 0, 1) * r.uniform(-1, 1, len(t)))[on]
    k = t - 1.728 - gap
    x += np.where(k > 0, kick * np.exp(-np.clip(k, 0, None) / 0.08) * np.sin(2 * np.pi * 60 * k + 0.6), 0)
    return x


def test_the_kick_after_the_swell():
    assert abs(after_swell(song(), SR, 1.721) - 1.740) <= 0.0015


def test_nothing_moves_without_swell_gap_and_drum():
    assert after_swell(song(swell=0.0), SR, 1.740) is None  # a plain kick
    assert after_swell(song(gap=0.0), SR, 1.721) is None  # no gap
    assert after_swell(song(kick=0.1), SR, 1.721) is None  # nothing louder follows
    assert after_swell(song() * 0.03, SR, 1.721) is None  # a nearly silent stem
    two = song(swell=0.0)
    two[int(1.700 * SR):int(1.705 * SR)] = 0.5  # one short click before
    assert after_swell(two, SR, 1.706) is None
    assert after_swell(song()[:SR], SR, 0.99) is None


def test_scan_puts_bar_1_on_the_kick(tmp_path, monkeypatch):
    import engine as E
    import soundfile as sf
    f = tmp_path / "drm.flac"
    sf.write(str(f), song().astype("float32") * 0.9, SR)
    monkeypatch.setattr(E, "drum_stem", lambda s: f)
    beats = np.arange(1.72, 60, 60 / 138)
    assert abs(E.scan_bar1(f, beats, beats[::4], {"drm": 1.72, "ton": 1.72}, hits=[1.721]) - 1.740) <= 0.0015
    assert E.off_swell(tmp_path / "x", 2.4) == 2.4
    monkeypatch.setattr(E, "drum_stem", lambda s: None)
    assert E.off_swell(f, 1.721) == 1.721
