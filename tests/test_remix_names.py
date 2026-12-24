"""Andy's grill Dec 23 (23:19 + 23:59 UTC): a remix is named "Remixer - Song" with no remix marker, filed under the
remixer in Singles, in the remix's own year."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import catalog as C  # noqa: E402


def test_remixer_comes_first_without_a_marker():
    assert C.remix_of("Latch (Kaytranada Remix)") == ("Kaytranada", "Latch")
    assert C.remix_of("Latch [Kaytranada Remix]") == ("Kaytranada", "Latch")
    assert C.remix_of("Song (DJ Premier Rmx)") == ("DJ Premier", "Song")


def test_no_remixer_named_stays_as_it_is():
    for t in ("Latch (Remix)", "Song (Extended Mix)", "Song (Original Mix)", "Song (Live)", "Song"):
        assert C.remix_of(t) is None, t


def test_the_remix_year_is_the_files_own_date():
    assert C.year_of_tag({"date": "2013-05-02"}) == 2013
    assert C.year_of_tag({"year": "2019"}) == 2019
    assert C.year_of_tag({}) is None
