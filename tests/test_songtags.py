"""Andy's grill Dec 24: Instruments, Vocals and Mood set in the Tags pop-up become Live tags."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import songtags as T  # noqa: E402


def test_live_tags_in_order():
    mk = {"instruments": ["Horns", "Bass"], "vocals": ["Female"], "mood": ["Dreamy"]}
    assert T.live_tags(mk) == ["Instrument|Horns", "Instrument|Bass", "Vocals|Female", "Mood|Dreamy"]


def test_old_marks_still_read():
    assert T.as_list("Male") == ["Male"]
    assert T.as_list([["Keys", "Electric piano"], ["Bass", "Synth bass"]]) == ["Electric piano", "Synth bass"]
    assert T.live_tags({"vocals": "Group"}) == ["Vocals|Group"]


def test_clean_drops_pipes_and_repeats():
    assert T._clean(["horns", "Horns", " a|b ", ""]) == ["Horns", "A b"]
