"""Andy 19:09-19:10 Dec 18: Scan learns only from the Check steps he walked (a Beats + Bar 1 test check counts)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import train as T  # noqa: E402


def test_checked_steps(monkeypatch, tmp_path):
    d = {"songs": {}}
    monkeypatch.setattr(T, "_read", lambda: d)
    monkeypatch.setattr(T, "_write", lambda x: None)
    T.set_step("a", 0, True, 7)
    T.set_step("a", 7, True, 2)
    assert T.checked_steps() == {"a": {0, 7}}
    for i, n in ((2, 1), (1, 4)):
        T.set_step("b", 0, True, 7); T.set_step("b", 7, True, 2); T.set_step("b", i, True, n)
    T.finish("b", "confirm")  # Set at the end of the full Check: the last step (Chords + key) counts too
    assert T.checked_steps()["b"] == {0, 7, 2, 1, 4}
    d["songs"]["c"] = {"step": 0, "done": [True] * T.NSTEPS, "confirmed_at": 1.0}  # set with the padlock: teaches nothing
    assert "c" not in T.checked_steps()
    d["songs"]["e"] = {"step": 2, "done": [True, False, False, False, False, False, False, True]}  # before the list: a warp-first test song
    assert T.checked_steps()["e"] == {0, 7}
    T.set_step("e", 2, True, 1)
    assert T.checked_steps()["e"] == {0, 7, 2}
