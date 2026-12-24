"""One reader of the library's layout (architecture review Dec 24 2026, app/layout.py)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

import layout as L  # noqa: E402

W = lambda era, genre, artist, album, song: {"era": era, "genre": genre, "artist": artist, "album": album, "song": song}  # noqa: E731

CASES = [
    ("70's/R&B/Al Green/Call Me (1973)/Belle/Al Green - Belle (ful).flac", W("70's", "R&B", "Al Green", "Call Me (1973)", "Belle")),
    ("70's/R&B/Al Green/Singles/Belle/Al Green - Belle (ful).flac", W("70's", "R&B", "Al Green", "Singles", "Belle")),
    # the earlier "Artist - Album (year)" folders
    ("70's/R&B/Al Green - Call Me (1973)/Belle/Al Green - Belle (ful).flac", W("70's", "R&B", "Al Green", "Call Me (1973)", "Belle")),
    # Garage: no artist or album level (Andy Dec 23 20:04); its song folders are not artists
    ("2020's/Garage/Flowers/Sweet Female Attitude - Flowers (ful).flac", W("2020's", "Garage", None, None, "Flowers")),
    # ...but a Garage song folder named "Artist - Song" (Andy Dec 23 20:06) still says who it is
    ("2020's/Garage/Soul Mass Transit System - Babylon/x (ful).flac",
     W("2020's", "Garage", "Soul Mass Transit System", None, "Soul Mass Transit System - Babylon")),
    ("Unknown era/Pop/Belle/Singles/Song/Belle - Song (ful).flac", W("Unknown era", "Pop", "Belle", "Singles", "Song")),
    # Settings > Renaming put Genre first
    ("R&B/70's/Al Green/Belle/Al Green - Belle (ful).flac", W("70's", "R&B", "Al Green", "Belle", None)),
    # set aside at its library path
    ("Music Stems (set aside)/70's/R&B/Al Green/Singles/Belle/Al Green - Belle (ful).flac", W("70's", "R&B", "Al Green", "Singles", "Belle")),
    # an old genre folder: genre only
    ("Motown/Al Green - Belle - G#m.flac", W(None, "R&B", None, None, None)),
]


@pytest.mark.parametrize("rel,want", CASES)
def test_where(rel, want):
    assert L.where(rel) == want


def test_eras_and_set_aside():
    assert all(L.is_era(x) for x in ("50's", "70's", "2000's", "2020's", "Unknown era"))
    assert not any(L.is_era(x) for x in ("Motown", "Unknown", "1970", "R&B"))
    assert L.is_set_aside("Music Stems (set aside)/70's/x.flac") and L.is_set_aside("Music Stems (set aside)")
    assert not L.is_set_aside("70's/R&B/x.flac")


def test_song_folder():
    assert L.in_song_folder("70's/R&B/Al Green/Singles/Belle/Al Green - Belle (ful).flac")
    assert L.in_song_folder("2020's/Garage/Flowers/Flowers (ful).flac")
    assert L.in_song_folder("Unknown era/Garage/Flowers/Flowers (ful).flac")
    assert not L.in_song_folder("Motown/Al Green - Belle - G#m.flac")


def test_garage_files_flat_and_its_songs_are_not_artists(tmp_path, monkeypatch):
    import engine as E
    import placement as P
    root = tmp_path / "Music Stems"
    (root / "2020's" / "Garage" / "Flowers").mkdir(parents=True)
    (root / "70's" / "R&B" / "Al Green" / "Singles").mkdir(parents=True)
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: tmp_path / "Stem App")
    P.KNOWN.clear()
    assert [a.name for _e, _g, a in L.artist_folders()] == ["Al Green"]
    f = {"artist": "Sweet Female Attitude", "title": "Flowers 2", "album": "Singles", "album_year": None, "year": 2000,
         "genre": "Garage", "styles": [], "key": "", "bpm": None}
    dest, _moves = P.destination(root / "x.flac", f, set(), files=[])
    assert dest.relative_to(root).parts == ("2000's", "Garage", "Flowers 2")
    P.KNOWN.clear()


def test_downloads_row_artist_from_folder():
    import downloads as D
    assert D._row("lib", "", "Flowers (ful).flac", "", rel="2020's/Garage/Flowers/Flowers (ful).flac")["artist"] == ""
    assert D._row("lib", "", "Belle (ful).flac", "",
                  rel="Unknown era/Pop/Belle/Singles/Song/Song (ful).flac")["artist"] == "Belle"
