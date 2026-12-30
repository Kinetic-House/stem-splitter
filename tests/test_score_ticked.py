"""tools/score_ticked.py: the counting behind "right bar" and "bar + name"."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "tools"), str(Path(__file__).resolve().parents[1] / "app")]
import score_ticked as T  # noqa: E402


def test_bar_and_name_are_counted_apart():
    his = T.join([{"b": 0, "name": "Verse"}, {"b": 16, "name": "Verse"}, {"b": 32, "name": "Pre"}, {"b": 48, "name": "Chorus"}, {"b": 80, "name": "Post"}])
    scan = T.join([{"b": 0, "name": "Verse"}, {"b": 32, "name": "Chorus"}, {"b": 52, "name": "Bridge"}, {"b": 81, "name": "Post"}])
    r = T.compare(his, scan)
    assert (r["n"], r["bar"], r["both"]) == (4, 3, 2)
    assert r["by"]["Pre"] == {"Chorus": 1} and r["by"]["Chorus"] == {"missed": 1}


def test_a_second_copy_is_left_out():
    a, b, c = "x/Al Green - Love and Happiness.flac", "y/Al Green - Love and Happiness - G#m.flac", "z/Al Green - Tired [Am 98] (ful).flac"
    assert T.one_copy([a, b, c]) == ([a, c], [b])
