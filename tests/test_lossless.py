"""Andy's grill Dec 23 2026: a FLAC made from an MP3 goes to Problems/Not lossless; real recordings never do.
Checked on 14 of his real Soulseek FLACs (all pass) and the same song through MP3 at 128/192/320 (all fail)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import lossless  # noqa: E402


def _noise(cut=None, tilt=0.0, sr=44100, secs=8):
    x = np.random.default_rng(3).standard_normal(sr * secs)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / sr)
    X /= np.maximum(f, 20) ** 0.5  # pink
    if tilt:
        X *= 10 ** (-tilt * np.maximum(f - 4000, 0) / 1000 / 20)  # an old recording's gentle roll-off (dB per kHz)
    if cut:
        X[f > cut] *= 1e-4
    y = np.fft.irfft(X, len(x))
    y = y / np.abs(y).max() * 0.5
    return (y + np.random.default_rng(4).standard_normal(len(y)) * 2e-5).astype("float32")  # 16-bit dither


def test_real_recordings_pass():
    assert lossless.check_samples(_noise(), 44100)["ok"]
    assert lossless.check_samples(_noise(tilt=2.5), 44100)["ok"]


def _flicker(y, cut, sr=44100, share=0.3, seed=5):
    """An MP3's top band: the 3 kHz under the cutoff switched off in random short frames (as the encoder does)."""
    rng = np.random.default_rng(seed)
    out = y.copy()
    w = 1152
    f = np.fft.rfftfreq(w, 1 / sr)
    for i in range(0, len(y) - w, w):
        if rng.random() < share:
            X = np.fft.rfft(out[i:i + w])
            X[(f > cut - 3000) & (f < cut)] = 0
            out[i:i + w] = np.fft.irfft(X, w)
    return out.astype("float32")


def test_a_wall_alone_keeps_the_song_with_a_mark():
    """Andy 22:47 Dec 23: wall and flicker must agree; a wall alone (a mastering filter, an old tape) is kept."""
    for cut in (16000, 18500, 19800):
        r = lossless.check_samples(_noise(cut=cut), 44100)
        assert r["ok"] and r["maybe"] and abs(r["cutoff"] - cut) < 800, (cut, r)


def test_wall_plus_flicker_fails():
    for cut in (16000, 18500, 19800):
        r = lossless.check_samples(_flicker(_noise(cut=cut), cut), 44100)
        assert not r["ok"] and r["flicker"] >= 1.0, (cut, r)


def test_real_lame_mp3s_fail_when_lame_is_here(tmp_path):
    """The same check on real LAME output (skipped where ffmpeg has no MP3 encoder)."""
    import shutil
    import subprocess
    import pytest
    import soundfile as sf
    if not shutil.which("ffmpeg") or "libmp3lame" not in subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout:
        pytest.skip("no MP3 encoder")
    x = _noise(tilt=0.8, secs=12)
    sf.write(tmp_path / "real.flac", x, 44100, subtype="PCM_16")
    assert lossless.check(tmp_path / "real.flac")["ok"]
    for b in ("128k", "192k"):
        subprocess.run(["ffmpeg", "-loglevel", "quiet", "-y", "-i", str(tmp_path / "real.flac"), "-b:a", b, str(tmp_path / "x.mp3")], check=True)
        subprocess.run(["ffmpeg", "-loglevel", "quiet", "-y", "-i", str(tmp_path / "x.mp3"), str(tmp_path / "f.flac")], check=True)
        r = lossless.check(tmp_path / "f.flac")
        assert not r["ok"], (b, r)


def test_non_lossless_types_pass(tmp_path):
    p = tmp_path / "a.mp3"
    p.write_bytes(b"x")
    assert lossless.check(p)["ok"]
