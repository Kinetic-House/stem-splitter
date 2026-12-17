"""The one starts-list rule shared by Full's parts and the stem bars (app/starts.py)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import starts  # noqa: E402


def test_one_per_beat_named_wins():
    out = starts.tidy([{"b": 16, "name": "Chorus"}, {"b": 0, "name": "Verse"}, {"b": 16, "name": "", "by": "andy"}])
    assert [(p["b"], p["name"]) for p in out] == [(0, "Verse"), (16, "Chorus")]


def test_his_wins_over_the_apps_then_later():
    out = starts.tidy([{"b": 8, "n": "Funk", "by": "andy"}, {"b": 8.001, "n": "Disco", "by": "app"}], "n")
    assert out[0]["n"] == "Funk"
    out = starts.tidy([{"b": 8, "n": "Funk", "by": "andy"}, {"b": 8, "n": "Disco", "by": "andy"}], "n")
    assert out[0]["n"] == "Disco"


def test_two_blanks_at_the_end_keep_the_first():
    out = starts.tidy([{"b": 0, "n": "Male"}, {"b": 16, "n": ""}, {"b": 20, "n": ""}], "n")
    assert [c["b"] for c in out] == [0, 16]


def test_spans_run_to_the_next_start_and_the_last_to_the_end():
    cuts = [{"b": 0, "n": "A"}, {"b": 8, "n": ""}, {"b": 12, "n": "B"}]
    assert [(b0, b1) for _, b0, b1 in starts.spans(cuts, 40, "n")] == [(0, 8), (12, 40)]
    assert [(b0, b1) for _, b0, b1 in starts.spans([{"b": 50, "n": "C"}], 40, "n", 4)] == [(50, 54)]
