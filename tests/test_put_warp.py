"""A corrected warp goes in through a real save: Bar 1, tempo, parts and his state stay; anything odd is put back."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tests"), str(R / "tools")]
import put_warp as P  # noqa: E402
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402
from test_onaudio_save import _fake_warp  # noqa: E402

OLD = [[-4, 0.0], [0, 2.4], [7, 6.71], [32, 21.6], [41, 26.4]]
FIX = [[-4, 0.0], [0, 2.4], [16, 12.0], [40, 26.4]]


def song(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    rel = "Motown/Am - 100 - Artist - Song.flac"
    s = root / rel
    write(s, song_audio(1))
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    store = _fake_warp(E, monkeypatch, s, [list(m) for m in OLD])
    b = [0.6 * i for i in range(45)]
    E.store_beats(s, b, b[::4], "tempo x1 by Andy (100.00; was tracked)")
    E.save_mark(s, drop=2.4, my_markers=[6.71], parts=[{"b": 0, "name": "Verse", "by": "andy"}], parts_by_andy=True)
    return E, rel, s, store


def test_put(tmp_path, monkeypatch):
    E, rel, s, store = song(tmp_path, monkeypatch)
    row = {"rel": rel, "was": OLD, "fix": FIX}
    assert P.put(E, row, E.save_song, tmp_path / "b") == []
    m = E.mark_of(s)
    assert P.same(store["mk"], FIX) and m["drop"] == 2.4 and not m.get("locked") and m["my_markers"] == []
    assert E.andy_tempo(E.beats_for(s)[2]) == 100.0
    assert "changed since" in P.put(E, row, E.save_song, tmp_path / "c")[0]  # his warp isn't the one the fix was made for
    P.undo(E, tmp_path / "b")
    assert E.mark_of(s)["my_markers"] == [6.71]


def test_a_save_that_does_something_else_is_undone(tmp_path, monkeypatch):
    E, rel, s, store = song(tmp_path, monkeypatch)
    bad = P.put(E, {"rel": rel, "was": OLD, "fix": FIX}, lambda r, e: E.save_song(r, {**e, "draft": False, "grid_only": False}), tmp_path / "b")
    assert bad and not E.mark_of(s).get("locked")


def test_a_steady_song_gets_one_tempo_and_no_markers(tmp_path, monkeypatch):
    E, rel, s, store = song(tmp_path, monkeypatch)
    hits = [2.4 + i * 30 / 98.0 for i in range(75)]
    f, row = P.straight({"rel": rel, "was": OLD, "bar1": 2.4}, hits, 26.4, 98.5)
    assert abs(f["bpm"] - 98) < 0.05 and f["near"] > 0.95 and len(row["fix"]) == 3
    assert P.put(E, row, E.save_song, tmp_path / "b") == []
    assert E.andy_tempo(E.beats_for(s)[2]) == row["bpm_to"] and P.same(store["mk"], row["fix"])


def test_a_set_song_stays_set(tmp_path, monkeypatch):
    E, rel, s, store = song(tmp_path, monkeypatch)
    E.save_mark(s, locked=True, confirmed=True, train=True)
    assert P.put(E, {"rel": rel, "was": OLD, "fix": FIX, "bpm_to": 98.0}, E.save_song, tmp_path / "b") == []
    assert P.same(store["mk"], FIX) and E.mark_of(s)["locked"] and E.andy_tempo(E.beats_for(s)[2]) == 98.0
