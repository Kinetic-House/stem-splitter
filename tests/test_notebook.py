"""Song notebooks (ADR 0086): one per recording, found by sound, every change kept, carry-over only when it lines up."""
import importlib
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

APP = Path(__file__).resolve().parents[1] / "app"
TOOLS = APP.parent / "tools"
for p in (str(APP), str(TOOLS)):
    if p not in sys.path:
        sys.path.insert(0, p)

SR = 22050


def song_audio(seed=0, secs=30.0, noise=0.0):
    """A made-up song: a kick-like pulse every half second over a chord, so its loudness outline has shape."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(secs * SR)) / SR
    y = 0.2 * np.sin(2 * np.pi * (110 + 20 * seed) * t)
    for k in np.arange(0, secs, 0.5 + 0.05 * seed):
        i = int(k * SR)
        n = min(int(0.1 * SR), len(y) - i)
        y[i:i + n] += 0.6 * np.exp(-np.arange(n) / 600) * np.sin(2 * np.pi * 55 * np.arange(n) / SR)
    if noise:
        y = y + noise * rng.standard_normal(len(y))
    return np.c_[y, y].astype(np.float32) * 0.8


@pytest.fixture
def drive(tmp_path, monkeypatch):
    """A pretend 4TB: Music Stems + Stem App side by side."""
    root = tmp_path / "Music Stems"
    (root / "Motown").mkdir(parents=True)
    (tmp_path / "Stem App").mkdir()
    monkeypatch.delenv("STEMAPP_NOTEBOOKS", raising=False)
    import notebook
    importlib.reload(notebook)
    notebook.set_home(tmp_path / "Stem App" / "Notebooks")
    return root, notebook


def write(p: Path, y, **kw):
    p.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(p), y, SR, **kw)
    return p


def test_save_read_and_every_change_kept(drive):
    root, nb = drive
    s = write(root / "Motown" / "Stevie Wonder - Superstition - Ebm.flac", song_audio())
    assert nb.read(s) == {}
    nb.update(s, by="app", drop=11.2)
    nb.update(s, by="andy", drop=11.0, notes={"song": "great"})
    assert nb.read(s) == {"drop": 11.0, "notes": {"song": "great"}}
    h = nb.history(s)
    assert [e["by"] for e in h] == ["app", "andy"]
    assert h[1]["was"] == {"drop": 11.2} and h[1]["new_keys"] == ["notes"]
    nb.undo(s)  # back one step
    assert nb.read(s) == {"drop": 11.2}
    nb.undo(s, to=0)  # back to before the first change
    assert nb.read(s) == {}
    assert len(nb.history(s)) == 4  # the undos are kept too


def test_finder_move_and_rename_keep_answers(drive):
    root, nb = drive
    s = write(root / "Motown" / "Car Wash.flac", song_audio(1))
    nb.update(s, drop=47.2)
    nb.flush(force=True)
    new = root / "70s" / "Disco" / "Rose Royce - Car Wash.flac"
    new.parent.mkdir(parents=True)
    shutil.move(s, new)  # done in Finder: the app isn't told
    importlib.reload(nb)  # a fresh app start
    nb.set_home(root.parent / "Stem App" / "Notebooks")
    assert nb.read(new) == {"drop": 47.2}


def test_retagged_file_is_the_same_recording(drive):
    root, nb = drive
    w = write(root / "Motown" / "My Girl copy.wav", song_audio(2), subtype="PCM_16")
    y = sf.read(str(w), dtype="int16")[0]  # the same samples, kept as FLAC too
    s = write(root / "Motown" / "My Girl.flac", y)
    nb.update(s, drop=5.0)
    write(s, y, format="FLAC")  # rewritten in place (like a tag edit): new date, same samples
    os.utime(s, (1, 1))
    assert nb.read(s) == {"drop": 5.0}
    assert nb.id_of(w, deep=True) == nb.id_of(s)


def test_identical_copies_share_one_notebook(drive):
    root, nb = drive
    y = song_audio(3)
    a = write(root / "Motown" / "Ain't No Mountain.flac", y)
    b = root.parent / "Stem App" / "Reference songs" / "Ain't No Mountain.flac"
    b.parent.mkdir(parents=True)
    shutil.copy(a, b)
    nb.update(a, drop=2.0)
    assert nb.read(b) == {"drop": 2.0}
    nb.update(b, by="andy", drop=2.5)
    assert nb.read(a)["drop"] == 2.5


def test_new_copy_carries_over_only_when_it_lines_up(drive):
    root, nb = drive
    s = write(root / "Motown" / "Let's Get It On.flac", song_audio(4))
    nb.update(s, drop=8.0, parts=[{"name": "Pre-chorus", "at": 1}])
    assert nb.read(s)["parts"][0]["name"] == "Pre"  # old names converted on the way in
    nb.set_grid(s, [0.5, 1.0, 1.5, 2.0], [0.5], "test")
    # a fresh download of the same master: not the same samples, but the same song at the same time
    write(s, song_audio(4, noise=0.002))
    os.utime(s, (2, 2))
    assert nb.id_of(s) is not None
    nb.update(s, by="app", seen=True)  # first write on the new copy
    d = nb.doc(s)
    assert d["marks"]["drop"] == 8.0 and d.get("carried_from")
    assert nb.grid(s)[2] == "test"
    # a different edit (5 s longer): starts fresh
    s2 = write(root / "Motown" / "Sexual Healing.flac", song_audio(5))
    nb.update(s2, drop=3.0)
    write(s2, song_audio(5, secs=35))
    os.utime(s2, (3, 3))
    nb.update(s2, by="app", seen=True)
    assert "drop" not in nb.read(s2)


def test_answers_follow_the_song(drive):
    root, nb = drive
    s = write(root / "Motown" / "Signed Sealed Delivered.flac", song_audio(6))
    nb.set_answer(s, {"drop": 1.5, "source": "touched"})
    new = root / "Motown" / "Stevie Wonder - Signed Sealed Delivered.flac"
    shutil.move(s, new)
    nb.moved(s, new)
    rel = lambda p: p.relative_to(root).as_posix()  # noqa: E731
    assert nb.answers(rel) == {"Motown/Stevie Wonder - Signed Sealed Delivered.flac": {"drop": 1.5, "source": "touched"}}
    nb.keep_answer_without_audio("Test Mixed 3/Gone.flac", {"drop": 9.0})
    assert nb.answers(rel)["Test Mixed 3/Gone.flac"] == {"drop": 9.0}


def test_engine_reads_and_saves_through_the_notebook(tmp_path, monkeypatch):
    root = tmp_path / "Music Stems"
    (root / "Motown").mkdir(parents=True)
    monkeypatch.setenv("STEMAPP_ROOT", str(root))
    monkeypatch.setenv("STEMAPP_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("STEMAPP_UNDO", str(tmp_path / "undo"))
    monkeypatch.delenv("STEMAPP_NOTEBOOKS", raising=False)
    import notebook
    importlib.reload(notebook)
    import engine as E
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    s = write(root / "Motown" / "Marvin Gaye - What's Going On - E.flac", song_audio(7))
    E.save_mark(s, drop=4.0, intro="pickup", intro_time=3.5, intro_beat=-1)
    m = E.mark_of(s)
    assert m["drop"] == 4.0 and m["pickup_time"] == 3.5 and m["intro"] == "none"
    assert E.load_marks(s.parent) == {s.stem: m}
    assert (tmp_path / "Stem App" / "Notebooks").is_dir()
    E.store_beats(s, [1.0, 1.5, 2.0], [1.0], "fit")
    assert list(E.beats_for(s)[0]) == [1.0, 1.5, 2.0]
    E.forget_beats(s)
    assert E._cached_beats(s) is None
    E._WHO.v = "andy"
    E.save_mark(s, drop=4.1)
    E._WHO.v = "app"
    assert notebook.history(s)[-1]["by"] == "andy"


def test_move_over_from_the_old_files(tmp_path, monkeypatch):
    """Old marks.json / beats-cache.pkl / answer-key.json -> notebooks, including a folder moved in Finder."""
    import hashlib
    import json
    import pickle
    monkeypatch.setenv("STEMAPP_NOTEBOOKS", str(tmp_path / "x"))  # main() sets these; restored after the test
    monkeypatch.setenv("STEMAPP_ROOT", str(tmp_path / "x"))
    root = tmp_path / "Music Stems"
    a = write(root / "Motown" / "Superstition.flac", song_audio(8))
    b = write(root / "70s" / "Soul" / "Car Wash.flac", song_audio(9))  # its folder used to be "Disco"
    undo, state = tmp_path / "undo", tmp_path / "app"
    state.mkdir()

    def old(folder: Path, marks, beats):
        d = undo / (folder.name + "-" + hashlib.sha1(str(folder.resolve()).encode()).hexdigest()[:8])
        d.mkdir(parents=True)
        (d / "marks.json").write_text(json.dumps(marks))
        (d / "beats-cache.pkl").write_bytes(pickle.dumps(beats))
        (d / "grid-notes.json").write_text(json.dumps({k: "note " + k for k in beats}))

    old(root / "Motown", {"Superstition": {"drop": 11.2}, "Gone Song": {"drop": 1.0}},
        {"Superstition.flac": ([1.0, 1.5], [1.0])})
    old(tmp_path / "Music Stems" / "Test Mixed 3", {"Superstition": {"drop": 11.0, "confirmed": True, "parts": []}},
        {"Superstition.flac": ([1.01, 1.51], [1.01])})  # Andy's checked copy (folder trashed) wins over the library's
    old(tmp_path / "Music Stems" / "Disco", {"Car Wash": {"drop": 47.2, "intro": "pickup", "intro_time": 46.0}}, {})
    (state / "answer-key.json").write_text(json.dumps({"Test Mixed 3/Superstition.flac": {"drop": 11.0},
                                                       "Test Mixed 3/Gone.flac": {"drop": 3.0}}))
    import notebook_move
    importlib.reload(notebook_move)
    home = tmp_path / "Stem App" / "Notebooks"
    n = notebook_move.main(["--undo", str(undo), "--state", str(state), "--root", str(root), "--home", str(home)])
    assert n["marks"] == 2 and n["grids"] == 1 and n["rescued"] == 2 and n["not found"] == 1
    assert n["answers on disk"] == 0 and n["answers without audio"] == 2
    import notebook
    assert notebook.read(a) == {"drop": 11.0, "confirmed": True, "parts": []}  # checked answers win...
    assert list(notebook.grid(a)[0]) == [1.01, 1.51]  # ...with the grid they were placed on
    assert any(e["was"].get("drop") == 11.2 for e in notebook.history(a))  # the library's markers stay in history
    assert notebook.read(b)["pickup_time"] == 46.0  # old Pickup-in-Intro converted once
    rel = lambda p: p.relative_to(root).as_posix()  # noqa: E731
    assert set(notebook.answers(rel)) == {"Test Mixed 3/Superstition.flac", "Test Mixed 3/Gone.flac"}
    assert (undo / next(iter(sorted(p.name for p in undo.iterdir()))) / "marks.json").exists()  # old files untouched


def test_paths_of_uses_the_sound_index(drive):
    """Dec 25 indexes: paths_of looks a recording up by its sound id instead of reading every path in the index,
    and the lookup follows moves, new copies and a fresh read of index.json."""
    root, nb = drive
    a, b, c = root / "Motown" / "A.flac", root / "Motown" / "B.flac", root / "Motown" / "C.flac"
    write(a, song_audio(0)); shutil.copy(a, b); write(c, song_audio(3))
    nb.update(a, key="Am"); nb.id_of(b, deep=True); nb.update(c, key="C")
    sa, sc = nb.id_of(a), nb.id_of(c)
    assert sa != sc
    assert [p.name for p in nb.paths_of(sa)] == ["A.flac", "B.flac"]
    assert [p.name for p in nb.paths_of(sc)] == ["C.flac"]
    d = root / "Motown" / "D.flac"
    b.rename(d); nb.moved(b, d)
    assert [p.name for p in nb.paths_of(sa)] == ["A.flac", "D.flac"]
    nb.flush(force=True); nb._IDX.update(paths=None, by_size={}, by_sid={})  # what another process's write triggers
    assert [p.name for p in nb.paths_of(sa)] == ["A.flac", "D.flac"]
    assert nb.paths_of("s-nope") == []
