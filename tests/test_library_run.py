"""Check reads only its test run's songs (engine.library(rel, run))."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import testruns  # noqa: E402


def test_library_run(tmp_path, monkeypatch):
    for n in ("a", "b", "c"):
        (tmp_path / f"{n}.flac").write_bytes(b"x")
    monkeypatch.setattr(E, "ROOT", tmp_path)
    monkeypatch.setattr(testruns, "_read", lambda: {"runs": [{"id": 2, "rels": ["c.flac", "a.flac", "gone.flac"]}]})
    monkeypatch.setattr(E, "songs_under", lambda rel: (_ for _ in ()).throw(AssertionError("walked the library")))
    out = E.library("", 2)
    assert [s["rel"] for s in out["songs"]] == ["c.flac", "a.flac"] and out["bytes"] is None
