"""Andy 05:42 Dec 18: right-click a song > Delete from everywhere: files to the Trash, out of the library, tests,
Check records and Scan's answers; Undo puts it all back."""
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402


def _world(tmp_path, monkeypatch):
    root, nb, E, L = setup(tmp_path, monkeypatch)
    monkeypatch.setenv("STEMAPP_HOME", str(tmp_path / "Stem App"))
    monkeypatch.setenv("STEMAPP_TRASH", str(tmp_path / "Trash"))
    import train
    import testruns
    import rack
    monkeypatch.setattr(train, "FILE", E.STATE / "train.json")
    monkeypatch.setattr(testruns, "FILE", E.STATE / "test-runs.json")
    monkeypatch.setattr(rack, "SENT", E.STATE / "rack-sent.json")
    E._nb()
    return root, E, train, testruns, rack


def test_delete_takes_everything_and_undo_brings_it_back(tmp_path, monkeypatch):
    root, E, train, testruns, rack = _world(tmp_path, monkeypatch)
    song = write(root / "Motown" / "A - Gone - C.flac", song_audio(1))
    keep = write(root / "Motown" / "B - Stays - D.flac", song_audio(2))
    stems = E.stems_dir(song)
    stems.mkdir(parents=True, exist_ok=True)
    stem = write(stems / f"{E.base_name(song)} (drm).flac", song_audio(3))
    adg = tmp_path / "Stem Racks" / "Motown" / "A - Gone.adg"
    adg.parent.mkdir(parents=True)
    adg.write_bytes(b"rack")
    rel, krel = E.path_to_rel(song), E.path_to_rel(keep)
    E.save_mark(song, drop=1.0, rack_exported=str(adg))
    E.record_answer(rel)
    assert rel in E._nb().answers(E.path_to_rel)
    E._write(E.STATE / "tray.json", [{"rel": rel, "st": "done"}, {"rel": krel, "st": "done"}])
    train._write({"songs": {rel: {"step": 3}, krel: {"step": 1}}})
    testruns._write({"runs": [{"id": 1, "name": "AI tools test", "rels": [krel, rel]}]})
    rack._save_sent([{"rel": rel, "path": str(adg), "at": 1}])

    pv = E.remove_preview([rel])["songs"][0]
    assert pv["stems"] == 1 and pv["rack"] == 1 and pv["tests"] == ["AI tools test"] and pv["checked"]

    r = E.remove_songs([rel])
    trash = tmp_path / "Trash"
    assert not song.exists() and not stem.exists() and not adg.exists()
    assert (trash / song.name).exists() and (trash / stem.name).exists() and (trash / adg.name).exists()
    assert keep.exists()
    assert [x["rel"] for x in E.tray()] == [krel]
    assert rel not in train._read()["songs"] and krel in train._read()["songs"]
    assert testruns._read()["runs"][0]["rels"] == [krel]
    assert rack.sent() == []
    assert rel not in E._nb().answers(E.path_to_rel)

    u = E.undo_remove(r["stamp"])
    assert u["files"] == 3 and u["missing"] == 0
    assert song.exists() and stem.exists() and adg.exists()
    assert {x["rel"] for x in E.tray()} == {rel, krel}
    assert train._read()["songs"][rel] == {"step": 3}
    assert testruns._read()["runs"][0]["rels"] == [krel, rel]
    assert [x["rel"] for x in rack.sent()] == [rel]
    assert rel in E._nb().answers(E.path_to_rel)


def test_trash_is_per_drive(monkeypatch):
    monkeypatch.delenv("STEMAPP_TRASH", raising=False)
    import engine as E
    assert str(E.trash_dir(Path("/Volumes/Andy 4TB/Music Stems/x.flac"))).startswith("/Volumes/Andy 4TB/.Trashes/")
    assert E.trash_dir(Path("/tmp/x.flac")) == Path.home() / ".Trash"
