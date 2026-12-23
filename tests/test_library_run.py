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


def test_set_aside_songs_are_never_listed(tmp_path, monkeypatch):
    """Andy Dec 23 20:36: Music Stems/"Music Stems (set aside)" keeps the library's layout but the app skips it."""
    keep = tmp_path / "70's" / "R&B" / "Al Green" / "Singles" / "Al Green - Love"
    aside = tmp_path / E.SET_ASIDE / "70's" / "R&B" / "Al Green" / "Singles" / "Al Green - Love"
    for d in (keep, aside):
        d.mkdir(parents=True)
        (d / "Al Green - Love (ful).flac").write_bytes(b"x")
    monkeypatch.setattr(E, "ROOT", tmp_path)
    assert E.songs_under("") == [E.path_to_rel(keep / "Al Green - Love (ful).flac")]
    assert not E.in_song_folder(aside / "Al Green - Love (ful).flac")


def test_set_aside_songs_leave_the_run_list(tmp_path, monkeypatch):
    import json
    aside = tmp_path / E.SET_ASIDE / "70's" / "R&B" / "A" / "Singles" / "A - B"
    aside.mkdir(parents=True)
    (aside / "A - B (ful).flac").write_bytes(b"x")
    rel = f"{E.SET_ASIDE}/70's/R&B/A/Singles/A - B/A - B (ful).flac"
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "tray.json").write_text(json.dumps([{"rel": rel, "st": "waiting"}, {"rel": "x.flac", "st": "done"}]))
    monkeypatch.setattr(E, "ROOT", tmp_path)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    assert [x["rel"] for x in E.tray()] == ["x.flac"]
