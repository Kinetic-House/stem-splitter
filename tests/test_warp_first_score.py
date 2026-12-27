"""Andy 16:33 Dec 18 (warp first): a test song whose Bar 1 step is done counts for Bar 1 before it is set."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import train  # noqa: E402


def test_bar1_checked_counts_only_bar1(monkeypatch, tmp_path):
    marks = {"a": {"drop": 1.0, "app_guess": {"drop": 1.05, "intro": 0.0, "parts": []}, "parts": []},
             "b": {"drop": 1.0, "app_guess": {"drop": 3.0}}, "c": {"drop": 1.0, "app_guess": {"drop": 1.0}}}
    monkeypatch.setattr(E, "rel_to_path", lambda r: tmp_path / r)
    monkeypatch.setattr(E, "mark_of", lambda s: marks[s.name])
    done7 = [True] + [False] * 6 + [True]
    sc = train.score({"a": {"done": done7}, "b": {"done": done7}, "c": {"done": [True] + [False] * 7}})
    assert sc["one"] == [1, 2] and sc["intro"] == [0, 0] and sc["parts"] == [0, 0]


def test_bar1_right_when_on_a_real_one(monkeypatch, tmp_path):
    """Andy 04:21 UTC Dec 27: a Bar 1 guess whole bars from his counts as right; a beat off does not."""
    import numpy as np
    import notebook as nb
    beats = np.arange(0, 60, 0.5)
    marks = {"bars": {"drop": 1.0, "app_guess": {"drop": 9.0}},     # 4 bars later: on a real 1
             "beat": {"drop": 1.0, "app_guess": {"drop": 9.5}},     # a beat later: wrong
             "half": {"drop": 1.0, "app_guess": {"drop": 9.25}}}    # between beats: wrong
    monkeypatch.setattr(E, "rel_to_path", lambda r: tmp_path / r)
    monkeypatch.setattr(E, "mark_of", lambda s: marks[s.name])
    monkeypatch.setattr(nb, "grid", lambda s: (beats, beats[::4], ""))
    done7 = [True] + [False] * 6 + [True]
    sc = train.score({k: {"done": done7} for k in marks})
    assert sc["one"] == [1, 3]
    assert train.on_a_one(tmp_path / "x", 3.0, 1.0) and not train.on_a_one(tmp_path / "x", 2.5, 1.0)
