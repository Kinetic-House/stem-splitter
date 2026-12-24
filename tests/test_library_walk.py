"""Andy 03:41 UTC Dec 24 ("why is library just stuck loading?"): the library walk remembers each folder until it
changes, so a Library load doesn't read 7,015 folders again."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_delete_song import _world  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def test_walk_is_remembered_and_sees_changes(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    a = write(root / "R&B" / "A - One.flac", song_audio(1))
    write(root / "R&B" / "Stems" / "A - One (drm).flac", song_audio(2))
    write(root / "Rock" / "Band" / "B - Two (ful).flac", song_audio(3))
    first = E.songs_under("")
    assert first == ["R&B/A - One.flac", "Rock/Band/B - Two (ful).flac"]
    calls = []
    real = E.os.scandir
    monkeypatch.setattr(E.os, "scandir", lambda d: calls.append(d) or real(d))
    assert E.songs_under("") == first and calls == []  # nothing changed: no folder read again
    write(root / "Rock" / "Band" / "C - Three.flac", song_audio(4))
    a.rename(a.with_name("A - Uno.flac"))
    assert E.songs_under("") == ["R&B/A - Uno.flac", "Rock/Band/B - Two (ful).flac", "Rock/Band/C - Three.flac"]
    assert len(calls) == 2  # only the two folders that changed
    assert E.songs_under("Rock") == ["Rock/Band/B - Two (ful).flac", "Rock/Band/C - Three.flac"]
