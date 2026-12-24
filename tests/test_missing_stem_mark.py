"""Andy 04:21 UTC Dec 24: a "missing stem" Problem mark only when that stem would have had sound: no mark for the
vocals of an instrumental or the drums of a ballad (the splitter left them out because they were silent)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_delete_song import _world  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def _song(root, E, name, tags):
    song = write(root / "Soul" / f"{name}.flac", song_audio(1))
    st = E.stems_dir(song)
    st.mkdir(parents=True, exist_ok=True)
    for t in tags:
        write(st / f"{E.base_name(song)} ({t}).flac", song_audio(2))
    return song


def test_left_out_stems_are_no_mark_but_unsplit_songs_are(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    ballad = _song(root, E, "A - Ballad", ["ton", "vox"])
    inst = _song(root, E, "B - Groove (Instrumental)", ["drm", "ton"])
    never = _song(root, E, "C - Never Split", [])
    assert E.missing_stems(ballad) == [] and E.missing_stems(inst) == []
    assert E.missing_stems(never) == ["drm", "ton", "vox"]
    monkeypatch.setattr(E, "settings", lambda: {"missingOnlyIfSound": False})
    assert E.missing_stems(ballad) == ["drm"] and E.missing_stems(inst) == ["vox"]


def test_old_rows_lose_the_mark_when_read(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    ballad = _song(root, E, "A - Ballad", ["ton", "vox"])
    never = _song(root, E, "C - Never Split", [])
    rows = [{"rel": E.path_to_rel(ballad), "flags": ["drm stem missing"], "pile": "hard", "pile_why": ["drm stem missing"]},
            {"rel": E.path_to_rel(never), "flags": ["vox stem missing", "key: Keysh unsure (0.4)"]}]
    E._write(E.STATE / "tray.json", rows)
    got = {x["rel"]: x for x in E.tray()}
    a = got[E.path_to_rel(ballad)]
    assert a["flags"] == [] and a["pile"] == "easy"
    assert got[E.path_to_rel(never)]["flags"] == ["vox stem missing", "key: Keysh unsure (0.4)"]
