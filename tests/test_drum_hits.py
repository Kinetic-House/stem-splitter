"""Andy 17:23 Dec 18: the warp strip's hit marks come from the Drums stem where it plays (engine.drum_hits)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


class _Hear:
    def __init__(self, heard, env):
        self._h, self._e = heard, env

    def heard(self, f):
        return self._h

    def env(self, f):
        return self._e


def _env():
    e = np.full(1000, 0.001)  # 10 s at 100 fps
    for t in (1.0, 2.0, 3.0, 4.0):  # four loud hits, a beat apart
        e[int(t * 100):int(t * 100) + 6] = 0.5
    return e


def test_hits_from_a_heard_drum_stem(monkeypatch):
    monkeypatch.setattr(E, "stem_path", lambda s, t: Path("/x/drm.flac"))
    monkeypatch.setattr(E, "_hear", lambda: _Hear(True, _env()))
    assert E.drum_hits(Path("s")) == [1.0, 2.0, 3.0, 4.0]


def test_none_without_a_heard_or_present_stem(monkeypatch):
    monkeypatch.setattr(E, "stem_path", lambda s, t: Path("/x/drm.flac"))
    monkeypatch.setattr(E, "_hear", lambda: _Hear(False, _env()))
    assert E.drum_hits(Path("s")) is None
    monkeypatch.setattr(E, "stem_path", lambda s, t: None)
    assert E.drum_hits(Path("s")) is None


def test_jagged_quiet_floor_gives_no_false_hits():
    from drums import _env_hits
    rng = np.random.default_rng(1)
    e = 0.003 * np.exp(rng.normal(0, 0.6, 3000))  # the 10 ms level jumps around on a noise floor
    for t in np.arange(1, 29, 0.5):
        e[int(t * 100):int(t * 100) + 8] = 0.5 * np.exp(-np.arange(8) * 0.3) + 0.003
    hits = _env_hits(e)
    assert len(hits) == 56 and abs(hits[0] - 1.0) < 0.015
