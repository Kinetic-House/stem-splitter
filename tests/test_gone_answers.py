"""Andy's answers on songs whose audio is gone (trashed test folders) are still scored, from saved listening."""
import importlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def _world(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_UNDO", str(tmp_path / "undo"))
    root, nb, E, L = setup(tmp_path, monkeypatch)
    for m in ("app_steps", "hear", "scoreboard"):
        if m in sys.modules:
            importlib.reload(sys.modules[m])
    import hear
    import scoreboard as SB
    SB.GHOSTS.clear()
    E._nb()  # sets where the notebooks are
    return root, nb, E, SB, hear


def _heard_stem(hear, f: Path):
    """Saved listening for a stem path, as the app leaves it (the file itself need not exist any more)."""
    cf = hear._cache_file(f)
    cf.parent.mkdir(parents=True, exist_ok=True)
    n = 4000
    np.savez(cf, version=np.int64(hear.VERSION), size=np.int64(1), mtime=np.int64(1), sr=np.float64(22050),
             full=np.cumsum(np.ones(n)), edges=np.arange(n, dtype=np.int64) * 100)


def _old_state(SB, song: Path, marks=None):
    d = SB._old_dir(song)
    d.mkdir(parents=True, exist_ok=True)
    b = [0.5 * i for i in range(64)]
    cf, mf = d / "beats-cache.pkl", d / "marks.json"
    cache = pickle.loads(cf.read_bytes()) if cf.exists() else {}
    cf.write_bytes(pickle.dumps({**cache, song.name: (b, b[::4])}))
    old = json.loads(mf.read_text()) if mf.exists() else {}
    mf.write_text(json.dumps({**old, song.stem: marks or {"drop": 2.0}}))


def test_a_gone_song_with_saved_listening_is_scored(tmp_path, monkeypatch):
    root, nb, E, SB, hear = _world(tmp_path, monkeypatch)
    here = write(root / "Motown" / "A - Here - C.flac", song_audio(1))
    E.save_mark(here, drop=1.0)
    E.record_answer(E.path_to_rel(here))
    gone = root / "Test Mixed 3" / "B - Gone - C.flac"
    deaf = root / "Test Mixed 3" / "C - Never Heard - C.flac"
    copy_ = root / "Test Mixed 3" / "A - Here - C.flac"  # a test copy of a song that is still in the library
    for s in (gone, deaf, copy_):
        nb.keep_answer_without_audio(f"Test Mixed 3/{s.name}", {"drop": 2.0, "section": 18.0, "bpm": 120.0, "at": "2026-12-13 08:00"})
        _old_state(SB, s, {"drop": 2.0, "meter": "3"})
    for s in (gone, copy_):
        _heard_stem(hear, s.parent / "Stems" / f"{s.stem} (drm).flac")
    rows = {t["rel"]: t for t in SB.truths()}
    assert set(rows) == {"Motown/A - Here - C.flac", "Test Mixed 3/B - Gone - C.flac"}  # never heard: left out; the copy: one answer per song
    t = rows["Test Mixed 3/B - Gone - C.flac"]
    assert t["gone"] and t["one"] == 2.0 and t["next"] == 18.0
    assert SB.wants(t, "one") and SB.wants(t, "next") and SB.wants(t, "intro")
    assert not SB.wants(t, "tempo")  # its first-tracked grid is not kept
    with SB.ghosts():  # the finders read its old grid, marks and heard stems; other songs read as ever
        b, d, _ = E.beats_for(gone)
        assert len(b) == 64 and E.mark_of(gone).get("meter") == "3" and E.bar_len(gone) == 4  # its old marks are read; bars are always 4 now (Dec 15)
        assert E.stem_path(gone, "drm").name == "B - Gone - C (drm).flac" and E.stem_path(gone, "vox") is None
        assert float(hear.levels(E.stem_path(gone, "drm"), [0.0, 0.1])[0]) >= 0
        assert E.mark_of(here)["drop"] == 1.0
    assert E.mark_of(gone) == {}  # and nothing is left switched afterwards


def test_older_answers_do_not_count_for_intro_and_pickup(tmp_path, monkeypatch):
    root, nb, E, SB, hear = _world(tmp_path, monkeypatch)
    s = root / "Test Motown 20" / "B - Gone - C.flac"
    nb.keep_answer_without_audio(f"Test Motown 20/{s.name}", {"drop": 2.0, "at": "2026-12-12 20:00"})
    _old_state(SB, s)
    _heard_stem(hear, s.parent / "Stems" / f"{s.stem} (drm).flac")
    (t,) = SB.truths()
    assert SB.wants(t, "one") and not SB.wants(t, "intro") and not SB.wants(t, "pickup")


def test_a_stem_gone_from_disk_reads_what_was_heard(tmp_path, monkeypatch):
    root, nb, E, SB, hear = _world(tmp_path, monkeypatch)
    f = root / "Gone" / "Stems" / "X (drm).flac"
    _heard_stem(hear, f)
    assert hear.heard(f) and "full" in hear._load(f)
    import pytest
    with pytest.raises(FileNotFoundError):
        hear._load(f, (20, 150))  # a band never heard cannot be listened to now
    with pytest.raises(FileNotFoundError):
        hear._load(root / "Gone" / "Stems" / "Y (drm).flac")


def test_a_finder_that_needs_unheard_audio_is_not_scored_on_a_gone_song(tmp_path, monkeypatch):
    root, nb, E, SB, hear = _world(tmp_path, monkeypatch)
    s = root / "Test Mixed 3" / "B - Gone - C.flac"
    nb.keep_answer_without_audio(f"Test Mixed 3/{s.name}", {"drop": 2.0, "section": 18.0, "at": "2026-12-13 08:00"})
    _old_state(SB, s)
    _heard_stem(hear, s.parent / "Stems" / f"{s.stem} (drm).flac")
    monkeypatch.setattr(SB, "check", SB.check)
    monkeypatch.setattr(E, "_fp", lambda: type("F", (), {"ASDTOOL": __file__})())

    def needs_audio(s, b, d, t):
        raise hear.NotHeard("B - Gone - C (vox).flac: not on disk, singing in these bars never measured")
    monkeypatch.setitem(SB.FINDERS, "next", needs_audio)
    monkeypatch.setitem(SB.FINDERS, "one", lambda s, b, d, t: {"today": 2.0})
    board = SB.check(markers=("one", "next"))
    assert SB.summary(board)["one"]["right"] == 1
    assert SB.summary(board)["next"]["of"] == 0  # not a miss: not scored
    assert list(board["unheard"].values()) == [{"next": "B - Gone - C (vox).flac: not on disk, singing in these bars never measured"}]
    assert board["errors"] == {}
