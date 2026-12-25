"""Dec 25 (thread "Fix every N+1 query with batching"): the app keeps no database, so its "N+1 queries" were loops
that read or wrote a whole big JSON file once per song (tray.json ~2.8 MB, settings.json ~2.3 MB), and a page that
asked the server once per undo step. These check each one now goes in one read or one write."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("STEMAPP_STATE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def _tray(monkeypatch, tmp_path, rels):
    monkeypatch.setattr(E, "STATE", tmp_path)
    (tmp_path / "tray.json").write_text(json.dumps([{"rel": r, "name": r, "st": "done", "steps": {}, "flags": []} for r in rels]))
    writes = []
    real = E._save_tray
    monkeypatch.setattr(E, "_save_tray", lambda t: (writes.append(1), real(t)))
    return writes


def test_tray_batch_writes_once(monkeypatch, tmp_path):
    rels = [f"A/s{i}.flac" for i in range(50)]
    writes = _tray(monkeypatch, tmp_path, rels)
    with E.tray_batch(every=60):
        for r in rels:
            E.tray_update(r, st="waiting", reviewed=False)
            E.tray_step(r, "grid", "ok")
    assert len(writes) == 1
    t = json.loads((tmp_path / "tray.json").read_text())
    assert all(x["st"] == "waiting" and x["reviewed"] is False and x["steps"] == {"grid": "ok"} for x in t)


def test_tray_batch_keeps_order_and_writes_on_error(monkeypatch, tmp_path):
    writes = _tray(monkeypatch, tmp_path, ["A/a.flac"])
    try:
        with E.tray_batch(every=60):
            E.tray_update("A/a.flac", st="queued")
            E.tray_update("A/a.flac", st="running")
            raise RuntimeError("stop")
    except RuntimeError:
        pass
    assert len(writes) == 1
    assert json.loads((tmp_path / "tray.json").read_text())[0]["st"] == "running"  # the later change wins, as before


def test_tray_batch_flushes_during_long_jobs(monkeypatch, tmp_path):
    writes = _tray(monkeypatch, tmp_path, ["A/a.flac", "A/b.flac"])
    with E.tray_batch(every=0):  # every change is "a second later": the page still sees a long job move
        E.tray_update("A/a.flac", st="running")
        assert json.loads((tmp_path / "tray.json").read_text())[0]["st"] == "running"
        E.tray_update("A/b.flac", st="running")
    assert len(writes) == 2


def test_tray_update_outside_a_batch_writes_at_once(monkeypatch, tmp_path):
    writes = _tray(monkeypatch, tmp_path, ["A/a.flac"])
    E.tray_update("A/a.flac", st="failed")
    assert len(writes) == 1 and json.loads((tmp_path / "tray.json").read_text())[0]["st"] == "failed"


def test_settings_parsed_once_and_copies_are_separate(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "_SETTINGS_FILE", {"sig": None, "pk": None})
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"teach": ["x"], "launch": {"ful": "Gate"}}))
    old = time.time() - 60
    os.utime(f, (old, old))  # not "just written"
    reads = []
    real = E._read
    monkeypatch.setattr(E, "_read", lambda p, d: (reads.append(Path(p).name), real(p, d))[1])
    a = E.settings()
    a["teach"].append("changed by a caller")
    a["launch"]["ful"] = "Toggle"
    b = E.settings()
    assert reads.count("settings.json") == 1
    assert b["teach"] == ["x"] and b["launch"]["ful"] == "Gate"  # one caller's change never reaches the next


def test_settings_read_again_after_a_change(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "_SETTINGS_FILE", {"sig": None, "pk": None})
    (tmp_path / "settings.json").write_text(json.dumps({"velocity": 10}))
    assert E.settings()["velocity"] == 10
    assert E.save_settings({"velocity": 20})["velocity"] == 20
    assert E.settings()["velocity"] == 20


def test_grid_undo_many_steps_in_one_go(monkeypatch, tmp_path):
    import pickle
    song = tmp_path / "s.flac"
    song.write_bytes(b"x")
    asd = song.with_name(song.name + ".asd")
    uf = tmp_path / "s.flac.pkl"
    monkeypatch.setattr(E, "rel_to_path", lambda rel: song)
    monkeypatch.setattr(E, "_undo_file", lambda s: uf)
    uf.write_bytes(pickle.dumps([{"asd": b"one"}, {"asd": b"two"}, {"asd": b"three"}]))
    asd.write_bytes(b"four")
    calls = []
    monkeypatch.setattr(E, "clips", lambda *a, **k: calls.append("clips"))
    monkeypatch.setattr(E, "folder_answers", lambda *a, **k: {})
    monkeypatch.setattr(E, "song_info", lambda rel, compute_beats=True: (calls.append("info"), {})[1])
    out = E.grid_undo("s.flac", n=2)
    assert asd.read_bytes() == b"two"  # two steps back
    assert out["undo_left"] == 1 and pickle.loads(uf.read_bytes()) == [{"asd": b"one"}]
    assert calls == ["clips", "info"]  # the stems' clips and the song read back once, not per step
    out = E.grid_undo("s.flac", n=5)  # more than are kept: all that are left
    assert asd.read_bytes() == b"one" and out["undo_left"] == 0
