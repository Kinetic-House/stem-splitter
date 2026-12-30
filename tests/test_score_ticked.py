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


def test_a_renamed_song_is_found_by_length_and_words():
    s = lambda d: [(0.0, d, "verse")]  # noqa: E731
    saved = [("Am - 120.00 - Alina Baraz - Say You Know.flac", s(200.4)), ("Barry White - All Because of You - C (ful).flac", s(300)),
             ("Barry White - Share - Am (ful).flac", s(300.2)), ("118_A#m The Rolling Stones - Beast of Burden (ful).flac", s(265)), ("Al Green - Tired (ful).flac", s(100))]
    find = lambda r, d: (T.same_song(r, d, saved) or (0, None))[1]  # noqa: E731
    assert find("x/Alina Baraz - Say You Know [Am 59] (ful).flac", 200) == saved[0][0]
    assert find("x/Barry White - Because of You [C 94] (ful).flac", 300.1) == saved[1][0]
    assert find("x/Stones - Beast of Burden [E 100] (ful).flac", 265) == saved[3][0]
    assert find("x/Al Green - Tired [Am 98] (ful).flac", 140) is None
