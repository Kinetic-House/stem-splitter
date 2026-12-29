"""After a rebuild the notebook's Bar 1 is the saved warp's 1 (Like a Tattoo, Dec 28 2026: 0.46 in the notebook, 0.242 in the warp)."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tests")]
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402
from test_onaudio_save import _fake_warp  # noqa: E402


def test_the_notebook_follows_the_warp(tmp_path, monkeypatch):
    root, nb, E, _ = setup(tmp_path, monkeypatch)
    s = write(root / "Motown" / "Sade - Tattoo.flac", song_audio(3))
    rel = E.path_to_rel(s)
    beats = [round(0.24 + i * 60 / 74, 4) for i in range(60)]
    E._nb().set_grid(s, beats, beats[::4], "tempo ok (74)")
    E.save_mark(s, drop=0.46)
    store = _fake_warp(E, monkeypatch, s, [[0, 0.46], [32, 26.4]])
    monkeypatch.setattr(E, "write_full_warp", lambda song, *a, **k: store.update(mk=[[-0.275, 0.0], [0, 0.24224], [32, 28.477]]))
    import train
    steps = []
    monkeypatch.setattr(train, "mark_checked", lambda rel, st: steps.append(set(st)))
    E.save_song(rel, {"tempo": 68})
    assert E.mark_of(s)["drop"] == 0.2422
    assert steps == [{0}]  # the tempo is what he changed: Bar 1 isn't counted as checked


def test_a_saved_warp_that_already_agrees_is_left(tmp_path, monkeypatch):
    root, nb, E, _ = setup(tmp_path, monkeypatch)
    s = write(root / "Motown" / "Sade - Agree.flac", song_audio(4))
    E.save_mark(s, drop=0.46)
    _fake_warp(E, monkeypatch, s, [[0, 0.4605], [32, 26.4]])
    E.save_song(E.path_to_rel(s), {"markers": [[0, 0.4605], [32, 26.4]], "draft": True, "grid_only": True})
    assert E.mark_of(s)["drop"] == 0.46
