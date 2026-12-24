"""Andy 23:21 UTC Dec 23: a stem with no sound is deleted for good (no Trash, no Silent stems folder); the stem
column keeps its header, greyed. Old set-aside silent stems are deleted by tools/delete_silent_stems.py."""
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_delete_song import _world  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def _song(root, E):
    song = write(root / "Motown" / "A - Song - C.flac", song_audio(1))
    st = E.stems_dir(song)
    st.mkdir(parents=True, exist_ok=True)
    for t in ("drm", "ton", "vox"):
        write(st / f"{E.base_name(song)} ({t}).flac", song_audio(2))
    return song


def _quiet(monkeypatch, E, tags):
    aps = E._aps()
    monkeypatch.setattr(aps, "stem_first_sound", lambda f, song, db: None if any(f.name.endswith(f"({t}).flac") for t in tags) else 1.5)


def test_a_silent_stem_is_deleted_and_its_header_greyed(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    _quiet(monkeypatch, E, ["drm"])
    firsts = E.set_aside_silent(song)
    assert set(firsts) == {"ton", "vox"}
    assert E.stem_path(song, "drm") is None
    assert not (E.app_home() / "Silent stems").exists()  # nothing set aside, nothing in a Trash
    assert E.silent_stems(song) == ["drm"]
    assert E.mark_of(song)["silent_stems"] == ["drm"]
    info = E.song_info(E.path_to_rel(song))
    assert [s["tag"] for s in info["stems"]] == ["ton", "vox"] and info["silent_stems"] == ["drm"]
    assert E._stem_flags(song) == []  # no Problem mark for it


def test_a_silent_vocal_tags_the_song_instrumental(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    _quiet(monkeypatch, E, ["vox"])
    E.set_aside_silent(song)
    E._stem_flags(song)
    assert E.mark_of(song).get("instrumental") is True


def test_a_set_aside_stem_that_plays_comes_back(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    f = E.stem_path(song, "vox")
    old = E.stems_dir(song) / "_Silent stems to check"
    old.mkdir()
    f.rename(old / f.name)
    assert E.silent_stems(song) == ["vox"]
    _quiet(monkeypatch, E, [])
    E.set_aside_silent(song)
    assert E.stem_path(song, "vox").parent == E.stems_dir(song)
    assert E.silent_stems(song) == []


def test_a_new_split_brings_the_header_back(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    _quiet(monkeypatch, E, ["ton"])
    E.set_aside_silent(song)
    write(E.stems_dir(song) / f"{E.base_name(song)} (ton).flac", song_audio(3))
    assert E.silent_stems(song) == []


def test_the_tool_deletes_old_set_aside_stems(tmp_path, monkeypatch):
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    _quiet(monkeypatch, E, ["drm"])
    f = E.stem_path(song, "drm")
    dest = E.silent_dir(song.parent)
    dest.mkdir(parents=True)
    f.rename(dest / f.name)
    orphan = write(dest / "Gone - Song (vox).flac", song_audio(4))
    from tools import delete_silent_stems as T
    p = T.plan()
    assert [(s, t) for s, t, _ in p["songs"]] == [(song, ["drm"])] and p["unsure"] == [orphan]
    assert (dest / f.name).exists()  # the plan deletes nothing
    log = T.write(p)
    assert not (dest / f.name).exists() and orphan.exists() and log.exists()  # a stem with no sure song is kept
    assert E.silent_stems(song) == ["drm"]


def test_the_tool_finds_a_re_filed_song_and_keeps_a_stem_that_plays(tmp_path, monkeypatch):
    """Dec 24 (Janet Jackson - Outro): the library was re-filed after the stems were set aside, so the old folder is
    gone; the song is found by its name. A stem that plays at Scan's levels goes back beside its song."""
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    for t in ("drm", "vox"):
        E.stem_path(song, t).unlink()
    old = E.app_home() / "Silent stems" / "Old Folder" / "A - Song"
    silent = write(old / f"{E.base_name(song)} (drm).flac", song_audio(5))
    plays = write(old / f"{E.base_name(song)} (vox).flac", song_audio(6))
    _quiet(monkeypatch, E, ["drm"])
    from tools import delete_silent_stems as T
    p = T.plan()
    assert [(s, t) for s, t, _ in p["songs"]] == [(song, ["drm"])] and [(s, t) for s, t, _ in p["back"]] == [(song, "vox")]
    T.write(p)
    assert not silent.exists() and not plays.exists() and E.stem_path(song, "vox").exists()
    assert E.silent_stems(song) == ["drm"]


def test_the_worker_hears_first_sounds_and_the_parent_uses_them(tmp_path, monkeypatch):
    """Build order step 3 (the pipeline map's suggestion 1): the worker hears each stem's first sound; the parent
    deletes from that without listening again, and only for the very same file."""
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    _quiet(monkeypatch, E, ["drm"])
    out = {"b": [0.5 * i for i in range(16)], "d": [2.0 * i for i in range(4)], "note": ""}
    E._finish_heard(song, out)
    assert out["firsts"]["drm"]["t"] is None and out["firsts"]["ton"]["t"] == 1.5
    aps = E._aps()
    monkeypatch.setattr(aps, "stem_first_sound", lambda *a: (_ for _ in ()).throw(AssertionError("listened again")))
    firsts = E.set_aside_silent(song, out["firsts"])
    assert set(firsts) == {"ton", "vox"} and E.silent_stems(song) == ["drm"]


def test_a_stem_the_splitter_never_wrote_is_silent(tmp_path, monkeypatch):
    """Dec 24 split: the splitter writes only stems over its level ("2 stems (no vocals above threshold)")."""
    root, E, *_ = _world(tmp_path, monkeypatch)
    song = _song(root, E)
    E.stem_path(song, "vox").unlink()
    assert E.silent_stems(song) == ["vox"]
    assert E._stem_flags(song) == [] and E.mark_of(song).get("instrumental")
