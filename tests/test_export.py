"""Export (ADR 0088): the guard, a whole export (stems renamed, full song to (ful), tray and renamed.json kept in step)
and undo_export putting every file back, on a pretend library."""
import importlib
import os
import sys
import time
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_notebook import song_audio, write  # noqa: E402


@pytest.fixture
def lib(tmp_path, monkeypatch):
    root = tmp_path / "Music Stems"
    folder = root / "Motown"
    monkeypatch.setenv("STEMAPP_ROOT", str(root))
    monkeypatch.setenv("STEMAPP_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("STEMAPP_UNDO", str(tmp_path / "undo"))
    monkeypatch.delenv("STEMAPP_NOTEBOOKS", raising=False)
    import notebook
    importlib.reload(notebook)
    import engine as E
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    import app_steps
    monkeypatch.setattr(app_steps, "STATE", tmp_path / "undo")
    import export
    importlib.reload(export)
    import testruns
    import train
    monkeypatch.setattr(train, "FILE", tmp_path / "state" / "train.json")
    monkeypatch.setattr(testruns, "FILE", tmp_path / "state" / "test-runs.json")
    songs = []
    for i, name in enumerate(("Marvin Gaye - What's Going On - E", "Al Green - Love and Happiness - G#m")):
        s = write(folder / f"{name}.flac", song_audio(i, secs=4))
        for tag in ("drm", "ton", "vox"):
            write(folder / "Stems" / f"{name} ({tag}).flac", song_audio(i + 5, secs=4))
        songs.append(s)
    rels = [E.path_to_rel(s) for s in songs]
    E._write(E.STATE / "tray.json", [{"rel": r, "name": Path(r).name, "st": "done", "steps": {}} for r in rels])
    E._write(E.STATE / "test-runs.json", {"runs": [{"id": 1, "name": "Run", "rels": list(rels)}]})
    E._write(E.STATE / "train.json", {"songs": {r: {"step": 2} for r in rels}})
    return E, export, folder, rels


def files(folder):
    return sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())


def test_export_refuses_without_songs(lib):
    E, X, folder, rels = lib
    before = files(folder)
    for empty in (None, []):
        with pytest.raises(ValueError, match="nothing was renamed"):
            X.start_export({}, empty)
    assert files(folder) == before


def run(E, X, rels, answers=None):
    X.start_export(answers or {}, rels)
    for _ in range(200):
        if not E.JOB["running"]:
            break
        time.sleep(0.05)
    assert not E.JOB["running"] and not E.JOB["error"], E.JOB["error"]


def test_export_then_undo_puts_everything_back(lib):
    E, X, folder, rels = lib
    before = files(folder)
    plan = X.export_plan(rels[:1], {})
    # plain names by default since the catalog (Andy, Dec 23): tempo and key live in the file info
    assert {Path(p["to"]).name for p in plan} == {f"Marvin Gaye - What's Going On ({t}).flac" for t in ("drm", "ton", "vox")}
    run(E, X, rels[:1])  # only the song handed in
    after = files(folder)
    assert "Motown/Marvin Gaye - What's Going On - E (ful).flac" not in after  # rel is under the root
    assert "Marvin Gaye - What's Going On - E (ful).flac" in after
    assert "Al Green - Love and Happiness - G#m.flac" in after and "Stems/Al Green - Love and Happiness - G#m (drm).flac" in after
    t = {x["rel"]: x for x in E.tray()}
    ful_rel = rels[0].replace(" - E.flac", " - E (ful).flac")
    assert t[ful_rel]["exported"] and not t[rels[1]].get("exported")
    assert E.tray_row(ful_rel)["exported"] and E.tray_row(rels[0]) is None
    assert E._read(E.STATE / "test-runs.json", {})["runs"][0]["rels"] == [ful_rel, rels[1]]  # keeps its place in the run
    assert set(E._read(E.STATE / "train.json", {})["songs"]) == {ful_rel, rels[1]}  # and its Learn progress
    stamp = sorted((E.STATE / "exports").glob("export-*.json"))[0].stem.split("-", 1)[1][:15]
    r = X.undo_export(stamp)
    assert r == {"full_songs": 1, "files": 3}
    assert files(folder) == before
    assert E.renamed() == {}
    assert E._read(E.STATE / "test-runs.json", {})["runs"][0]["rels"] == rels  # undo puts the names back too
    assert set(E._read(E.STATE / "train.json", {})["songs"]) == set(rels)


def test_export_writes_drum_midi_and_undo_removes_it(lib, monkeypatch):
    """Andy 20:10 UTC Dec 17: each song's drums saved as MIDI next to the drum stem; undo takes it away again."""
    E, X, folder, rels = lib
    import drummidi
    monkeypatch.setattr(X, "DRUM_MIDI", True)  # off for now (Andy 21:54 Dec 17); the switch still works
    monkeypatch.setattr(drummidi, "song_midi", lambda rel: (drummidi.midi_bytes([(0, "kick")], 120, [(0, "Bar 1")]), 1))
    before = files(folder)
    run(E, X, rels[:1])
    mids = [f for f in files(folder) if f.endswith(".mid")]
    assert mids == ["Stems/Marvin Gaye - What's Going On (drm).mid"]
    stamp = sorted((E.STATE / "exports").glob("export-*.json"))[0].stem.split("-", 1)[1][:15]
    X.undo_export(stamp)
    assert files(folder) == before


def test_export_writes_no_drum_midi_for_now(lib):
    """Andy 21:54 UTC Dec 17: "lets not build exporting midi yet"."""
    E, X, folder, rels = lib
    run(E, X, rels[:1])
    assert not [f for f in files(folder) if f.endswith(".mid")]


def test_groove_tags_one_per_rhythm(monkeypatch):
    import export as X
    import lanes
    monkeypatch.setattr(lanes, "lane", lambda rel, stem: {"blocks": [{"name": "Rock"}, {"name": "Funk"}, {"name": "Rock"}, {"name": ""}]})
    assert X.groove_tags("x") == ["Groove|Rock", "Groove|Funk"]


def test_rhythm_tags_time_groove_tempo(monkeypatch):
    """Andy 20:28 UTC Dec 17: Time + Tempo on every stem; every Groove too on the drums and the full song. Andy's
    grill Dec 23: no Feel tag any more (the triplet is the Time, a shuffle is a Groove name)."""
    import export as X
    import rack
    import lanes
    marks = {"meter": "12/8"}
    monkeypatch.setattr(E_mod(), "rel_to_path", lambda r: Path("/x/Band - Song.flac"))
    monkeypatch.setattr(E_mod(), "mark_of", lambda p: dict(marks))
    monkeypatch.setattr(E_mod(), "tray_row", lambda rel, d=None: {"feel": "slow128"})
    monkeypatch.setattr(rack, "_tempo", lambda rel: 64.4)
    monkeypatch.setattr(lanes, "lane", lambda rel, stem: {"blocks": [{"name": "Shuffle"}, {"name": "Half-time shuffle"}]})
    stems, drums = X.rhythm_tags("x")
    assert stems == ["Time|12/8", "Tempo|60-69"]
    assert drums == ["Time|12/8", "Tempo|60-69", "Groove|Shuffle", "Groove|Half-time shuffle"]
    marks["time"] = "6/8"  # his pick wins
    assert X.rhythm_tags("x")[0][0] == "Time|6/8"


def E_mod():
    import engine
    return engine


def test_old_shuffle_feel_becomes_a_groove(monkeypatch):
    """Andy's grill Dec 23: a song he once called Shuffle (Feel box) with no swinging Groove named gets Groove|Shuffle."""
    import export as X
    import rack
    import lanes
    monkeypatch.setattr(E_mod(), "rel_to_path", lambda r: Path("/x/Band - Song.flac"))
    monkeypatch.setattr(E_mod(), "mark_of", lambda p: {"feel": "swung"})
    monkeypatch.setattr(E_mod(), "tray_row", lambda rel, d=None: {})
    monkeypatch.setattr(rack, "_tempo", lambda rel: 98)
    monkeypatch.setattr(lanes, "lane", lambda rel, stem: {"blocks": [{"name": "Motown"}]})
    assert X.rhythm_tags("x")[1] == ["Time|4/4", "Tempo|90-99", "Groove|Shuffle", "Groove|Motown"]
    monkeypatch.setattr(lanes, "lane", lambda rel, stem: {"blocks": [{"name": "Swing"}]})
    assert X.rhythm_tags("x")[1] == ["Time|4/4", "Tempo|90-99", "Groove|Swing"]


def test_scan_time_guess_tags(monkeypatch):
    """Scan's guess for a song heard in 3s (mark time_scan) is its Time until he picks one."""
    import grooves as G
    assert G.time_sig({"time_scan": "3/4"}) == "3/4"
    assert G.time_sig({"time_scan": "3/4", "time": "12/8"}) == "12/8"
    assert G.time_sig({}) == "4/4"
