"""One reader for every song-name style (architecture review Dec 24 2026, app/songname.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import songname as N  # noqa: E402

CASES = [  # name -> (artist, title, key)
    ("Al Green - Love and Happiness [G#m 98] (ful)", ("Al Green", "Love and Happiness", "G#m")),
    ("Al Green - Love and Happiness [G#m 98] (drm)", ("Al Green", "Love and Happiness", "G#m")),
    ("G#m - 98 - Al Green - Tired of Being Alone", ("Al Green", "Tired of Being Alone", "G#m")),
    ("118_A#m Al Green - Belle (ful)", ("Al Green", "Belle", "A#m")),
    ("118_x Al Green - Belle", ("Al Green", "Belle", "")),
    ("Marvin Gaye - What's Going On - Ebm (ful)", ("Marvin Gaye", "What's Going On", "Ebm")),
    ("Al Green - Belle", ("Al Green", "Belle", "")),
    ("Al Green - Belle (fill16)", ("Al Green", "Belle", "")),
    # raw downloads: a track number is not an artist (Dec 24: "03 - Steely Dan - Peg" filed under artist "03")
    ("03 - Steely Dan - Peg", ("Steely Dan", "Peg", "")),
    ("03 Steely Dan - Peg", ("Steely Dan", "Peg", "")),
    ("10 - Steely Dan - Peg", ("Steely Dan", "Peg", "")),
    ("03 - Peg", ("", "Peg", "")),
    ("INCOMPLETE Steely Dan - Peg", ("Steely Dan", "Peg", "")),
    # bands named by a number keep their name
    ("112 - Cupid", ("112", "Cupid", "")),
    ("50 Cent - In Da Club", ("50 Cent", "In Da Club", "")),
    ("3 Doors Down - Kryptonite", ("3 Doors Down", "Kryptonite", "")),
    ("Peg", ("", "Peg", "")),
]


@pytest.mark.parametrize("name,want", CASES)
def test_every_style_reads_the_same(name, want):
    n = N.parse(name)
    assert (n["artist"], n["title"], n["key"]) == want


def test_today_style_round_trips():
    base = N.tagged("Al Green - Love and Happiness", "G#m", 98)
    assert base == "Al Green - Love and Happiness [G#m 98]"
    assert N.plain(base) == "Al Green - Love and Happiness"
    n = N.parse(base + " (ful)")
    assert (n["artist"], n["title"], n["key"], n["bpm_name"]) == ("Al Green", "Love and Happiness", "G#m", 98)
    assert N.tagged("Al Green - Belle", "", 98) == "Al Green - Belle"  # both or neither


def test_every_reader_uses_it():
    """The app's other name readers give the same answer (they were six copies; two missed the [Key BPM] style)."""
    import downloads as D
    import engine as E
    import export as X
    name = "Al Green - Love and Happiness [G#m 98] (ful)"
    assert D._split_name(name + ".flac") == ("Al Green", "Love and Happiness")
    assert D._split_name("03 - Peg.flac", folder="Steely Dan - Aja") == ("Steely Dan", "Peg")
    assert X._parse_full(name) == ("G#m", "Al Green", "Love and Happiness")
    assert E.parse_song_name("03 - Steely Dan - Peg")["artist"] == "Steely Dan"
    assert E.key_of(name) == "G#m"
