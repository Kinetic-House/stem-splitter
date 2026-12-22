"""What he did to one song, by step name (Dec 22 architecture review idea 3, app/hiswork.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from hiswork import Work  # noqa: E402


def test_old_beats_tick_is_not_bar1():
    """Andy's card 21:03 Dec 22: only a real Bar 1 check (or Set) marks Bar 1 done."""
    old = Work({}, {"done": [True] + [False] * 7})
    assert old.done("beats") and not old.done("bar1")
    assert Work({}, {"checked": [7]}).done("bar1")
    assert Work({"locked": True}, {}).done("bar1")  # a Set song: every step done


def test_set_is_confirmed_or_locked():
    assert Work({"confirmed": True}).set and Work({"locked": True}).set and not Work({}).set


def test_drums_tick_lives_in_slot_6():
    assert Work({}, {"done": [False] * 6 + [True, False]}).ticked("drums")
    assert Work({}, {"checked": [1]}).walked("drums")


def test_keeps_his_work_and_checked_beats_or_bar1():
    assert Work({"fill_checked": True}).keeps
    assert Work({}, None, {"reviewed": True}).keeps
    assert Work({}, answered=True).keeps
    assert Work({}, {"checked": {0}}).keeps and Work({}, {"checked": {7}}).keeps
    assert not Work({}, {"checked": {2}}).keeps  # a Parts walk alone doesn't keep Scan's beats from a redo
