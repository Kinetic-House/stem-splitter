"""Andy 17:23 Dec 18: the warp strip's hit marks come from the Drums stem where it plays (engine.drum_hits)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def test_hits_found_once_and_saved(monkeypatch, tmp_path):
    f = tmp_path / "x (drm).flac"
    f.write_bytes(b"x")
    calls = []
    import drums
    monkeypatch.setattr(E, "stem_path", lambda s, t: f)
    monkeypatch.setenv("STEMAPP_STATE", str(tmp_path / "state"))
    monkeypatch.setattr(drums, "flux_hits", lambda p: calls.append(p) or [1.0, 2.0])
    assert E.drum_hits(Path("s")) == [1.0, 2.0]
    assert E.drum_hits(Path("s")) == [1.0, 2.0] and len(calls) == 1


def test_none_without_a_drum_stem(monkeypatch):
    monkeypatch.setattr(E, "stem_path", lambda s, t: None)
    assert E.drum_hits(Path("s")) is None


def test_flux_sees_a_hihat_over_a_bed_of_hats(tmp_path):
    import soundfile as sf
    from drums import flux_hits
    sr, rng = 44100, np.random.default_rng(0)
    x = np.zeros(sr * 10, np.float32)

    def burst(t, amp):
        i, m = int(t * sr), int(0.03 * sr)
        x[i:i + m] += (amp * np.diff(rng.normal(0, 1, m) * np.exp(-np.arange(m) / (m / 4)), prepend=0)).astype(np.float32)
    for t in np.arange(0.5, 9.5, 0.125):
        burst(t, 0.05)
    for t in np.arange(0.5, 9.5, 0.5):
        burst(t, 0.12)
    sf.write(str(tmp_path / "d.wav"), x, sr)
    h = np.array(flux_hits(tmp_path / "d.wav"))
    off = [abs(h[np.abs(h - t).argmin()] - t) for t in np.arange(0.5, 9.5, 0.5)]
    assert max(off) < 0.02
