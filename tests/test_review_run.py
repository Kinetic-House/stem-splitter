"""A review round (Andy 00:17 UTC Dec 28, "can i go through these on my own"): his finished songs walked again, their answers left alone."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import pytest  # noqa: E402
import testruns  # noqa: E402
import train  # noqa: E402


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(testruns, "FILE", tmp_path / "test-runs.json")
    monkeypatch.setattr(train, "FILE", tmp_path / "train.json")
    monkeypatch.setattr(testruns, "_here", lambda r: r != "gone")
    train.FILE.write_text(json.dumps({"songs": {"a": {"test": 1, "done": [True] * 8, "step": 0}}}))
    testruns.FILE.write_text(json.dumps({"runs": [{"id": 1, "name": "T1", "for": "x", "rels": ["a", "b"]}]}))
    monkeypatch.setattr(testruns.E, "tray_view", lambda: [{"rel": r, "st": "done"} for r in "ab"])
    return tmp_path


def test_review_leaves_records_and_old_runs_alone(runs):
    was = train.FILE.read_bytes()
    r = testruns.review_run(["a", "gone", "a", "b"], "Scan disagrees")
    assert r["rels"] == ["a", "b"] and train.FILE.read_bytes() == was
    v = testruns._view()
    assert v["current"] == r["id"] and v["runs"][0]["name"] == "Scan disagrees" and v["runs"][0]["done"] == []
    one = next(x for x in v["runs"] if x["name"] == testruns.ONE_NAME)
    assert one["runs"] == [1]  # never merged into the Check test
    assert testruns.rels_of(r["id"]) == ["a", "b"] and testruns.rels_of(1) == ["a", "b"]


def test_seen_ends_the_round(runs):
    rid = testruns.review_run(["a", "b"], "Scan disagrees")["id"]
    testruns.review_seen(rid, "a")
    testruns.review_seen(rid, "a")
    testruns.rename("a", "a2")
    assert testruns._read()["runs"][-1]["seen"] == ["a2"]
    testruns.rename("a2", "a")
    testruns.review_seen(rid, "b")
    v = testruns._view()
    assert v["runs"][-1]["id"] == rid and v["current"] != rid
    with pytest.raises(ValueError):
        testruns.review_seen(rid, "zz")
    with pytest.raises(ValueError):
        testruns.review_seen(1, "a")


def test_a_round_of_named_songs_goes_first_and_refuses_his_work(runs, monkeypatch):
    monkeypatch.setattr(testruns.E, "rel_to_path", lambda r: r)
    monkeypatch.setattr(testruns.E, "mark_of", lambda s: {"locked": True} if s == "set" else {"drop": 1.0})
    monkeypatch.setattr(testruns.E, "tray_view", lambda: [{"rel": r, "st": "done"} for r in ("a", "b", "new1", "new2")])
    for bad in ("a", "set", "gone"):  # in a round already, Set, not on the drive
        with pytest.raises(ValueError):
            testruns.list_run(["new1", bad], "8 fresh")
    assert len(testruns._read()["runs"]) == 1
    r = testruns.list_run(["new1", "new2"], "8 fresh", "why")
    v = testruns._view()
    one = next(x for x in v["runs"] if x["name"] == testruns.ONE_NAME)
    assert v["current"] == one["id"] == r["id"] and one["rels"][:2] == ["new1", "new2"] and one["rounds"][0]["name"] == "8 fresh"
    assert json.loads(train.FILE.read_text())["songs"]["new1"]["test"] == r["id"]
