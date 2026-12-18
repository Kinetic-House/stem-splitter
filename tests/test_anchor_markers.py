"""Andy 08:03 Dec 18: warp markers go wherever the music drifts off the grid, timed from the Drums stem, or from the
Tonal stem's low end when there are no drums (tools/app_steps.anchor_markers)."""
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import app_steps as aps  # noqa: E402

SR = 44100


def _clicks(times, dur, kind="drum"):
    y = np.zeros(int(dur * SR), np.float32)
    rng = np.random.default_rng(1)
    y += 0.002 * rng.standard_normal(len(y)).astype(np.float32)
    for t in times:
        i = int(t * SR)
        n = int(0.12 * SR)
        k = np.arange(min(n, len(y) - i))
        if kind == "drum":
            y[i:i + len(k)] += (0.8 * np.exp(-k / (0.01 * SR)) * rng.standard_normal(len(k))).astype(np.float32)
        else:  # a bass note: 60 Hz with a sharp start
            y[i:i + len(k)] += (0.8 * np.exp(-k / (0.08 * SR)) * np.sin(2 * np.pi * 60 * k / SR)).astype(np.float32)
    return y


def _beats(drift_s=0.0, n=160, spb=0.5, t0=1.0):
    """Played beats: a straight 120 BPM, with an optional slow drift that pushes the middle drift_s late."""
    k = np.arange(n)
    return t0 + k * spb + drift_s * np.sin(np.pi * k / (n - 1))


def _run(tmp_path, played, tracker, kind="drum"):
    dur = float(played[-1]) + 2
    f = tmp_path / f"{kind}.wav"
    sf.write(str(f), _clicks(played, dur, kind), SR)
    drm, ton = (f, None) if kind == "drum" else (None, f)
    return aps.anchor_markers(list(tracker), float(tracker[16]), drm=drm, ton=ton)


def test_steady_song_needs_few_markers(tmp_path):
    played = _beats()
    mk, label, share = _run(tmp_path, played, played)
    assert label == "drums" and share > 0.9
    assert len(mk) <= 4
    one = dict(mk)[0.0]
    assert abs(one - float(played[16])) < 0.012


def test_drift_gets_markers_on_the_drums_not_the_tracker(tmp_path):
    played = _beats(drift_s=0.25)
    tracker = played + np.random.default_rng(3).uniform(-0.03, 0.03, len(played))  # the tracker's 20 ms frames + wobble
    mk, label, _ = _run(tmp_path, played, tracker)
    assert len(mk) > 4
    pb = np.arange(len(played)) - 16
    for b, t in [m for m in mk if pb[0] <= m[0] <= pb[-1]]:  # every marker in the song sits on the drums (within 15 ms)
        assert abs(t - float(np.interp(b, pb, played))) < 0.015, (b, t)
    between = np.interp(pb, [m[0] for m in mk], [m[1] for m in mk])
    assert float(np.max(np.abs(between[::4] - played[::4]))) <= 0.035  # every bar's 1 within ~30 ms


def test_no_drums_uses_the_tonal_low_end(tmp_path):
    played = _beats(drift_s=0.2)
    mk, label, _ = _run(tmp_path, played, played + np.random.default_rng(4).uniform(-0.03, 0.03, len(played)), kind="bass")
    assert label == "tonal low end" and len(mk) > 3


def test_no_pattern_returns_none(tmp_path):
    tracker = _beats()
    f = tmp_path / "noise.wav"
    sf.write(str(f), (0.01 * np.random.default_rng(2).standard_normal(int(82 * SR))).astype(np.float32), SR)
    assert aps.anchor_markers(list(tracker), float(tracker[16]), drm=f) is None


def test_pickup_is_a_lead_in_on_the_and(monkeypatch):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import engine as E
    beats = [0.5 * i for i in range(64)]
    for first, want in ((7.75, -0.5), (7.65, -0.5), (7.55, None), (7.95, None), (7.0, None), (None, None)):
        monkeypatch.setattr(E, "first_instrument", lambda s, t, kinds=None, f=first: f)
        got = E.find_pickup(None, beats, 8.0)
        assert (got or {}).get("pickup_beat") == want, first
