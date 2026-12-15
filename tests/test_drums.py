"""Drum reader (app/drums.py): cached per song with its window, fails soft without the ADTOF venv, runs only when needed."""
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
import drums  # noqa: E402

E = drums.E


@pytest.fixture
def song(tmp_path, monkeypatch):
    """One song with a drum stem and a notebook kept in memory."""
    s, drm = tmp_path / "A - 100.00 - Band - Song.flac", tmp_path / "A - 100.00 - Band - Song (drm).flac"
    s.write_bytes(b"x")
    drm.write_bytes(b"x")
    marks, logs = {}, []
    monkeypatch.setattr(E, "mark_of", lambda p: dict(marks))
    monkeypatch.setattr(E, "save_mark", lambda p, **kw: marks.update(kw))
    monkeypatch.setattr(E, "stem_path", lambda p, typ: drm if typ == "drm" else None)
    monkeypatch.setattr(E, "_log", logs.append)
    monkeypatch.setattr(drums, "window", lambda p, start=None, bars=8: (10.0, 26.0))
    monkeypatch.setattr(drums, "_warned", set())
    return s, marks, logs


def test_cache_hit_runs_nothing(song, monkeypatch):
    s, marks, _ = song
    cached = {"kick": [10.0], "snare": [10.6], "hat": [], "source": "adtof", "level_boost_db": 3.0, "window": [10.0, 26.0]}
    marks["drum_hits:adtof"] = cached
    monkeypatch.setattr(drums, "needed", lambda p: pytest.fail("a cached song isn't checked again"))
    monkeypatch.setattr(drums.subprocess, "run", lambda *a, **k: pytest.fail("a cached song isn't read again"))
    assert drums.hits(s) == cached


def test_other_window_is_read_again(song, monkeypatch):
    s, marks, _ = song
    marks["drum_hits:adtof"] = {"kick": [], "snare": [], "hat": [], "window": [50.0, 66.0]}
    monkeypatch.setattr(drums, "_adtof", lambda *a: {"kick": [9.0, 10.5, 30.0], "snare": [11.0], "hat": [], "level_boost_db": 6.04})
    got = drums.hits(s, force=True)
    assert got["kick"] == [10.5] and got["snare"] == [11.0]  # only the window's hits
    assert got["window"] == [10.0, 26.0] and got["level_boost_db"] == 6.0
    assert marks["drum_hits:adtof"] == got


def test_missing_venv_fails_soft_and_logs_once(song, monkeypatch, tmp_path):
    s, marks, logs = song
    monkeypatch.setattr(drums, "_setting", lambda k: str(tmp_path / "no-venv"))
    assert drums.hits(s, force=True) is None
    assert drums.hits(s, force=True) is None
    assert len([x for x in logs if "venv" in x]) == 1 and "drum_hits:adtof" not in marks


def test_not_needed_runs_nothing(song, monkeypatch):
    s, marks, logs = song
    monkeypatch.setattr(drums, "needed", lambda p: (False, "clear backbeat at the One"))
    monkeypatch.setattr(drums, "_adtof", lambda *a: pytest.fail("not needed: not read"))
    assert drums.hits(s) is None and "not needed" in logs[0] and not marks


def test_unknown_source(song):
    with pytest.raises(ValueError):
        drums.hits(song[0], source="magic")


def test_env_onsets_finds_the_step():
    import numpy as np
    assert drums._env_onsets(np.r_[np.full(50, 1e-4), np.ones(20), np.full(50, 1e-4)]) == [0.5]
