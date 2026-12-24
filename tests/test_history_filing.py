"""Walkthrough Dec 24 #2 (Andy): songs filed from Downloads show in History > Whole app, one line per run, with Undo.
A song split since it was filed stays in the library."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_filing import _song  # noqa: E402


def _setup(tmp_path, monkeypatch):
    import engine as E
    root, home = tmp_path / "Music Stems", tmp_path / "Stem App"
    root.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: home)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    dl = tmp_path / "dl" / "complete"
    return dl, {"downloads": str(dl), "downloadsIncomplete": str(tmp_path / "dl" / "incomplete")}


def test_filing_shows_in_history_and_undo_puts_it_back(tmp_path, monkeypatch):
    import filing as F
    import undolog as U
    dl, s = _setup(tmp_path, monkeypatch)
    a, b = dl / "Al Green" / "01 - Love and Happiness.flac", dl / "Marvin" / "05 - Mercy Mercy Me.flac"
    _song(a, artist="Al Green", title="Love and Happiness", album="X", date="1972", genre="Soul")
    _song(b, artist="Marvin Gaye", title="Mercy Mercy Me", album="Y", date="1971", genre="Soul")
    F.file_songs([a], online=False, settings=s)
    F.file_songs([b], online=False, settings=s)  # minutes apart in real life: one run
    rows = [r for r in U.items() if r["kind"] == "filed"]
    assert len(rows) == 1 and rows[0]["what"] == "Filed 2 downloads" and not rows[0]["undone"], rows
    r = U.undo(rows[0]["id"])
    assert r["said"] == "Put back 2 downloads", r
    assert a.exists() and b.exists()
    assert [x for x in U.items() if x["kind"] == "filed"][0]["undone"]


def test_a_split_song_stays_when_its_filing_is_undone(tmp_path, monkeypatch):
    import filing as F
    import undolog as U
    dl, s = _setup(tmp_path, monkeypatch)
    a, b = dl / "Al Green" / "01 - Love and Happiness.flac", dl / "Marvin" / "05 - Mercy Mercy Me.flac"
    _song(a, artist="Al Green", title="Love and Happiness", album="X", date="1972", genre="Soul")
    _song(b, artist="Marvin Gaye", title="Mercy Mercy Me", album="Y", date="1971", genre="Soul")
    r = F.file_songs([a, b], online=False, settings=s)
    split = Path(next(x["new"] for x in r["songs"] if "Mercy" in x["old"]))
    stem = split.with_name(split.name.replace("(ful)", "(drm)"))
    stem.write_bytes(split.read_bytes())
    row = [x for x in U.items() if x["kind"] == "filed"][0]
    out = U.undo(row["id"])
    assert out["said"] == "Put back 1 download; 1 stayed (split or set already)", out
    assert a.exists() and split.exists() and not b.exists()
