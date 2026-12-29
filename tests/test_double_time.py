"""Double time through a real save (Andy 04:12 UTC Dec 28): markers stay on their audio, beats double, nothing else changes."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tests"), str(R / "tools")]
import double_time as D  # noqa: E402
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402
from test_onaudio_save import _fake_warp  # noqa: E402


def test_markers_keep_their_audio(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    rel = "Motown/Am - 100 - Artist - Song.flac"
    s = root / rel
    write(s, song_audio(1))
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    old = [[-4, 0.0], [0, 2.4], [7, 6.71], [32, 21.6], [40, 26.4]]  # his 7 on a hit that drags
    store = _fake_warp(E, monkeypatch, s, [list(m) for m in old])
    b = [0.6 * i for i in range(45)]
    E.store_beats(s, b, b[::4], "tracked")
    E.save_mark(s, drop=2.4, my_markers=[6.71], parts=[{"b": 0, "name": "Verse", "by": "andy"}, {"b": 8, "name": "Chorus", "by": "andy"}], parts_by_andy=True)
    m0 = E.mark_of(s)
    E.save_song(rel, D.edit_for(old, 200.0, 26.4))
    m1 = E.mark_of(s)
    assert D.problems(old, store["mk"], m0, m1, 200.0, E.andy_tempo(E.beats_for(s)[2])) == []
    assert store["mk"] == [[2 * b, t] for b, t in old]
    assert [p["b"] for p in m1["parts"]] == [0, 16] and not m1.get("locked")
    assert D.problems(old, old, m0, m1, 200.0, 200.0)  # a warp that wasn't doubled is caught


def test_restore_after_a_wrong_double(tmp_path, monkeypatch):
    """What happened 22:13 Dec 27: a double + regrid Set the song and dropped his warp; restore undoes all of it."""
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    rel = "Motown/Am - 100 - Artist - Song.flac"
    s = root / rel
    write(s, song_audio(1))
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    old = [[0, 2.4], [7, 6.71], [40, 26.4]]
    store = _fake_warp(E, monkeypatch, s, [list(m) for m in old])
    b = [0.6 * i for i in range(45)]
    E.store_beats(s, b, b[::4], "tracked")
    E.save_mark(s, drop=2.4, my_markers=[6.71])
    asd, copy = s.with_name(s.name + ".asd"), tmp_path / "copy" / "Song"
    copy.mkdir(parents=True)
    asd.write_bytes(b"his warp")
    (copy / asd.name).write_bytes(b"his warp")
    import train as TR
    monkeypatch.setattr(TR, "FILE", tmp_path / "train.json")
    TR._write({"songs": {rel: {"done": [True] * 7 + [False], "checked": [0, 7]}}})
    (tmp_path / "old-train.json").write_text(TR.FILE.read_text())
    m0, g0, n = E.mark_of(s), E.beats_for(s), E._nb().position(s)
    for e in (d := E._nb()._load(E._nb().id_of(s)))["history"]:
        e["at"] = "2026-12-27 20:00:00"
    E._nb()._save(d)
    E.save_mark(s, confirmed=True, locked=True, train=True, parts=[{"b": 0, "name": "Verse"}])
    E.store_beats(s, [0.3 * i for i in range(90)], b[::4], "tempo x2")
    E.record_answer(rel)
    asd.write_bytes(b"regridded")
    assert E._nb().position(s) > n and TR._read()["songs"][rel]["done"][7]
    D.restore(E, rel, tmp_path / "copy", "2026-12-27 22:13", None, tmp_path / "old-train.json", True, tmp_path / "back")
    assert E.mark_of(s) == m0 and list(E.beats_for(s)[0]) == list(g0[0]) and E.beats_for(s)[2] == g0[2]
    assert asd.read_bytes() == b"his warp" and (tmp_path / "back" / asd.name).read_bytes() == b"regridded"
    assert not E._nb().doc(s).get("answer") and TR._read()["songs"][rel]["done"][7] is False
    assert E.tray()[0]["reviewed"] is False


def test_half_keeps_the_marker_times_and_the_parts():
    old = [[-4, 0.0], [0, 1.0], [7, 4.5], [64, 30.0]]
    e = D.edit_for(old, 66, 30.0, 0.5)
    assert e["markers"] == [[-2, 0.0], [0, 1.0], [3.5, 4.5], [32, 30.0]] and e["draft"] and e["grid_only"]
    m0 = {"drop": 1.0, "locked": True, "parts": [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Chorus"}]}
    m1 = {**m0, "parts": [{"b": 0, "name": "Verse"}, {"b": 16, "name": "Chorus"}]}
    assert D.problems(old, e["markers"], m0, m1, 66, 66, 0.5) == []
    assert D.problems(old, e["markers"], m0, m0, 66, 66, 0.5) == ["a part moved off its music"]
    assert D.problems(old, e["markers"], m0, {**m1, "my_markers": []}, 66, 66, 0.5) == []  # Brain Damage had no list at all
    assert D.problems(old, e["markers"], m0, {**m1, "drop": None}, 66, 66, 0.5) != []


def test_half_through_a_real_save_on_a_set_song(tmp_path, monkeypatch):
    root, notebook, E, L = setup(tmp_path, monkeypatch)
    rel = "Motown/Am - 100 - Artist - Song.flac"
    s = root / rel
    write(s, song_audio(1))
    E._save_tray([{"rel": rel, "name": s.name, "st": "done", "flags": [], "steps": {}}])
    old = [[-4, 0.0], [0, 2.4], [7, 6.71], [32, 21.6], [40, 26.4]]
    store = _fake_warp(E, monkeypatch, s, [list(m) for m in old])
    b = [0.6 * i for i in range(45)]
    E.store_beats(s, b, b[::4], "tracked")
    E.save_mark(s, drop=2.4, my_markers=[6.71], confirmed=True, locked=True, parts_by_andy=True,
                parts=[{"b": -4, "name": "Intro", "by": "andy"}, {"b": 0, "name": "Verse", "by": "andy"}, {"b": 32, "name": "Chorus", "by": "andy"}])
    m0 = E.mark_of(s)
    E.save_song(rel, D.edit_for(old, 50.0, 26.4, 0.5))
    m1 = E.mark_of(s)
    assert D.problems(old, store["mk"], m0, m1, 50.0, E.andy_tempo(E.beats_for(s)[2]), 0.5) == []
    assert store["mk"] == [[b / 2, t] for b, t in old]
    assert [p["b"] for p in m1["parts"]] == [-2, 0, 16] and m1["locked"] and m1["confirmed"]
