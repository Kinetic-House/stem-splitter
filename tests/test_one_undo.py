"""Andy's card 17:22 Dec 20 (thread "Find what in the app could be unified"): one Undo list in the footer.
Everything app-wide that can be taken back is listed, newest first, and stays until undone (no Undo button that
vanishes after a few seconds). Each entry is undone by its own kind's undo, once."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("STEMAPP_STATE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import undolog as U  # noqa: E402


def _state(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(U, "DONE", tmp_path / "undo-done.json")
    import learner
    import rack as RK
    import earn
    monkeypatch.setattr(learner, "lessons", lambda: [])
    monkeypatch.setattr(RK, "sent", lambda: [])
    monkeypatch.setattr(earn, "UNDO_DIR", tmp_path / "undo" / "tuning-reset")


def _stamp(ago_s):
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(time.time() - ago_s))


def test_list_holds_deletes_and_rescans_newest_first(monkeypatch, tmp_path):
    _state(monkeypatch, tmp_path)
    (tmp_path / "removed").mkdir()
    old, new = _stamp(3600), _stamp(60)
    (tmp_path / "removed" / f"removed-{old}.json").write_text(json.dumps({"songs": [{"rel": "R&B/a.flac"}, {"rel": "R&B/b.flac"}]}))
    rd = tmp_path / "undo" / E.RESCAN_UNDO / new
    rd.mkdir(parents=True)
    (rd / "songs.json").write_text(json.dumps([{"rel": "Music/R&B/x.flac"}, {"rel": "Music/R&B/y.flac"}, {"rel": "Music/R&B/z.flac"}]))
    rows = U.items()
    assert [r["kind"] for r in rows] == ["rescan", "remove"]
    assert rows[0]["what"] == "Rescan R&B (3 songs)"
    assert rows[1]["what"] == "Deleted 2 songs (to the Trash)"
    assert not any(r["undone"] for r in rows)


def test_old_entries_drop_off_after_30_days(monkeypatch, tmp_path):
    _state(monkeypatch, tmp_path)
    (tmp_path / "removed").mkdir()
    (tmp_path / "removed" / f"removed-{_stamp(40 * 86400)}.json").write_text(json.dumps({"songs": [{"rel": "a.flac"}]}))
    assert U.items() == []


def test_undo_runs_the_kinds_own_undo_once(monkeypatch, tmp_path):
    _state(monkeypatch, tmp_path)
    rd = tmp_path / "undo" / E.RESCAN_UNDO / _stamp(60)
    rd.mkdir(parents=True)
    (rd / "songs.json").write_text(json.dumps([{"rel": "R&B/x.flac"}]))
    calls = []
    monkeypatch.setattr(E, "undo_rescan", lambda st: calls.append(st) or {"n": 1})
    rid = U.items()[0]["id"]
    out = U.undo(rid)
    assert calls == [rd.name] and "1 song" in out["said"]
    assert U.items()[0]["undone"]
    try:
        U.undo(rid)
        raise AssertionError("a second undo must be refused")
    except ValueError:
        pass
    assert calls == [rd.name]


def test_an_undone_delete_stays_listed_greyed(monkeypatch, tmp_path):
    _state(monkeypatch, tmp_path)
    (tmp_path / "removed").mkdir()
    (tmp_path / "removed" / f"removed-{_stamp(60)}.json.undone").write_text(json.dumps({"songs": [{"rel": "R&B/He's Mine.flac"}]}))
    (r,) = U.items()
    assert r["undone"] and r["what"] == "Deleted He's Mine (to the Trash)"


def test_one_broken_kind_does_not_hide_the_others(monkeypatch, tmp_path):
    _state(monkeypatch, tmp_path)
    import rack as RK
    monkeypatch.setattr(RK, "sent", lambda: 1 / 0)
    (tmp_path / "removed").mkdir()
    (tmp_path / "removed" / f"removed-{_stamp(60)}.json").write_text(json.dumps({"songs": [{"rel": "a.flac"}]}))
    assert [r["kind"] for r in U.items()] == ["remove"]


def test_sent_rack_comes_back_out_one_at_a_time(monkeypatch, tmp_path):
    import rack as RK
    a, b = tmp_path / "a.adg", tmp_path / "b.adg"
    a.write_text("x"); b.write_text("y")
    rows = [{"rel": "R&B/a.flac", "path": str(a), "at": 1}, {"rel": "R&B/b.flac", "path": str(b), "at": 2}]
    monkeypatch.setattr(RK, "sent", lambda: [dict(x) for x in rows])
    saved = []
    monkeypatch.setattr(RK, "_save_sent", lambda r: saved.append(r))
    monkeypatch.setattr(E, "save_mark", lambda *a, **k: None)
    out = RK.undo_sent(str(a))  # the older one, not just the newest
    assert out["rel"] == "R&B/a.flac" and not a.exists() and b.exists()
    assert [x["rel"] for x in saved[-1]] == ["R&B/b.flac"]


def test_old_one_off_undo_endpoints_are_gone():
    src = (Path(__file__).resolve().parents[1] / "app" / "server.py").read_text()
    for ep in ("/api/rescan/undo", "/api/undo-export", "/api/rack/undo-sent", "/api/songs/remove/undo", "/api/tuning/undo"):
        assert f'"{ep}"' not in src, ep
    assert '"/api/undo/list"' in src and '"/api/undo/run"' in src
