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
