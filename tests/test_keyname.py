"""Andy Dec 23 23:04-23:05: a song the app has a key and tempo for is named "Artist - Song [Key BPM] (stem)"; new
downloads get it right after their Scan. The app's records follow the full song; stems follow by name."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_catalog_move import _flac, _world  # noqa: E402


def _song(root):
    d = root / "70's" / "R&B" / "Al Green" / "Singles" / "Love and Happiness"
    song = _flac(d / "Al Green - Love and Happiness (ful).flac", 1)
    stem = _flac(d / "Al Green - Love and Happiness (drm).flac", 2)
    (d / (stem.name + ".asd")).write_bytes(b"asd")
    return d, song


def test_scanned_song_gets_key_and_tempo_in_its_names(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import keyname as K
    d, song = _song(root)
    E.save_mark(song, key="G#m")
    E.store_beats(song, [i * 60 / 98 for i in range(40)], [i * 240 / 98 for i in range(10)], "test")
    rel = E.path_to_rel(song)
    E._write(E.STATE / "tray.json", [{"rel": rel, "st": "done"}])
    assert K.tagged_base(song) == "Al Green - Love and Happiness [G#m 98]"
    new = K.after_scan(song)
    assert new == d / "Al Green - Love and Happiness [G#m 98] (ful).flac" and new.exists() and not song.exists()
    assert (d / "Al Green - Love and Happiness [G#m 98] (drm).flac").exists()
    assert (d / "Al Green - Love and Happiness [G#m 98] (drm).flac.asd").exists()
    assert E.mark_of(new).get("key") == "G#m"  # the notebook follows the song
    assert E.tray()[0]["rel"] == E.path_to_rel(new)
    assert E.stem_path(new, "drm") is not None
    assert K.plan(new) == []  # named once


def test_no_key_or_tempo_keeps_the_plain_name_and_set_songs_stay(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import keyname as K
    d, song = _song(root)
    assert K.after_scan(song) is None and song.exists()  # nothing heard yet
    E.save_mark(song, key="Am", confirmed=True)
    E.store_beats(song, [i * 0.5 for i in range(40)], [i * 2.0 for i in range(10)], "test")
    assert K.after_scan(song) is None and song.exists()  # a set song is never renamed by Scan


def test_library_tool_names_and_undoes(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    sys.path.insert(0, str(APP.parent / "tools"))
    import key_names as T
    d, song = _song(root)
    E.save_mark(song, key="G#m")
    E.store_beats(song, [i * 60 / 98 for i in range(40)], [i * 240 / 98 for i in range(10)], "test")
    T.main(["apply"])
    new = d / "Al Green - Love and Happiness [G#m 98] (ful).flac"
    assert new.exists() and not song.exists()
    undo = sorted((E.app_home() / "Logs" / "key-names").glob("undo-*.json"))[-1]
    T.main(["undo", str(undo)])
    assert song.exists() and (d / "Al Green - Love and Happiness (drm).flac.asd").exists() and not new.exists()
    assert E.mark_of(song).get("key") == "G#m"


def test_names_with_key_and_tempo_still_read_right(tmp_path, monkeypatch):
    root, E, M = _world(tmp_path, monkeypatch)
    import export as X
    n = E.parse_song_name("Led Zeppelin - Black Dog [Am 163] (ful)")
    assert (n["artist"], n["title"], n["key"], n["bpm_name"]) == ("Led Zeppelin", "Black Dog", "Am", 163.0)
    assert E.key_of("Led Zeppelin - Black Dog [Am 163]") == "Am"
    assert X._parse_full("Led Zeppelin - Black Dog [Am 163] (ful)") == ("Am", "Led Zeppelin", "Black Dog")
    assert E.parse_song_name("Ariana Grande - Right There (Ralphi Rosario Radio)")["title"] == "Right There (Ralphi Rosario Radio)"
