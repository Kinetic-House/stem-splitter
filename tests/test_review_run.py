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


def test_a_round_can_ask_parts_after_bar_1_and_wait_behind_another(runs, monkeypatch):
    monkeypatch.setattr(testruns.E, "rel_to_path", lambda r: r)
    monkeypatch.setattr(testruns.E, "mark_of", lambda s: {"drop": 1.0})
    monkeypatch.setattr(testruns.E, "tray_view", lambda: [{"rel": r, "st": "done"} for r in ("a", "b", "n1", "p1", "p2")])
    first = testruns.list_run(["n1"], "8 fresh")["id"]
    rid = testruns.list_run(["p1", "p2"], "No singing: parts", parts=True, behind=first)["id"]
    one = next(x for x in testruns._view()["runs"] if x["name"] == testruns.ONE_NAME)
    assert one["rels"][:3] == ["n1", "p1", "p2"] and one["parts"] == ["p1", "p2"] and one["id"] == first != rid
    assert testruns.rels_of(one["id"]) == one["rels"]
    train.set_step("p1", 7, True)  # Bar 1 alone doesn't finish it, its parts do
    train.set_step("n1", 7, True)
    done = lambda: next(x for x in testruns._view()["runs"] if x["name"] == testruns.ONE_NAME)["done"]  # noqa: E731
    assert "n1" in done() and "p1" not in done()
    train.set_step("p1", 2, True)
    assert "p1" in done()


def test_a_chords_round_asks_only_chords_on_songs_whose_parts_he_checked(runs, monkeypatch):
    """Andy 04:20 UTC Dec 29 ("what songs should i check for chords? can you make me a test?")."""
    monkeypatch.setattr(testruns.E, "rel_to_path", lambda r: r)
    locked = {"set"}
    monkeypatch.setattr(testruns.E, "mark_of", lambda s: {"locked": s in locked})
    train.FILE.write_text(json.dumps({"songs": {r: {"done": [True, False, True, False, r == "a", False, False, True], "step": 2} for r in ("a", "b", "set")}}))
    was = train.FILE.read_bytes()
    for bad in ("set", "gone", "never"):  # Set, not on the drive, parts not checked
        with pytest.raises(ValueError):
            testruns.chords_run(["a", bad])
    rid = testruns.chords_run(["a", "b", "a"], "Chords")["id"]
    assert train.FILE.read_bytes() == was
    v = testruns._view()
    assert v["current"] == rid and v["runs"][0]["kind"] == "chords" and v["runs"][0]["rels"] == ["a", "b"]
    assert v["runs"][0]["done"] == []  # an old tick on the Chords step doesn't count: he has to walk it here
    assert next(x for x in v["runs"] if x["name"] == testruns.ONE_NAME)["runs"] == [1]  # never merged into the Check test
    testruns.review_seen(rid, "a")
    assert testruns._view()["runs"][0]["done"] == ["a"]
    locked.add("b")  # set meanwhile
    assert testruns._view()["current"] != rid


def test_a_parts_only_round_keeps_a_copy_of_his_parts(runs, monkeypatch):
    """Andy 07:25 UTC Dec 29: a check of the parts he set on songs with singing."""
    marks = {"a": {"parts": [{"b": 0, "name": "Verse", "by": "andy"}], "parts_by_andy": True, "locked": True, "drop": 1.0}, "b": {"parts": []}}
    monkeypatch.setattr(testruns.E, "rel_to_path", lambda r: r)
    monkeypatch.setattr(testruns.E, "mark_of", lambda s: marks[s])
    monkeypatch.setattr(testruns.E, "STATE", runs)
    r = testruns.review_run(["a", "b"], "Your parts", asks="parts")
    kept = json.loads((runs / "undo" / f"parts-round-{r['id']}.json").read_text())
    assert kept == {"a": {"parts": marks["a"]["parts"], "parts_by_andy": True}, "b": {"parts": []}}
    v = testruns._view()["runs"][0]
    assert v["kind"] == testruns.REVIEW and v["asks"] == "parts" and v["done"] == []
    assert testruns.review_run(["a"], "All") and testruns._view()["runs"][0]["asks"] == ""
    with pytest.raises(ValueError):
        testruns.review_run(["a"], "x", asks="chords")


def test_saving_only_the_parts_writes_nothing_else(monkeypatch):
    m = {"parts": [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Verse"}], "parts_by_andy": True, "locked": True, "drop": 1.0, "section": [32, 9.0]}
    wrote = []
    monkeypatch.setattr(testruns.E, "rel_to_path", lambda r: r)
    monkeypatch.setattr(testruns.E, "mark_of", lambda s: m)
    monkeypatch.setattr(testruns.E, "save_mark", lambda s, **k: wrote.append(k) or {**m, **k})
    out = testruns.E.save_parts("a", [{"b": 64, "name": "Outro", "by": "andy"}, {"b": 0, "name": "Verse", "by": "andy"}])
    assert [p["b"] for p in out["parts"]] == [0, 64]
    assert [set(k) for k in wrote] == [{"parts", "parts_by_andy", "parts_kept"}]
    for bad in ([], [{"b": 0, "name": "Outro"}, {"b": 8, "name": "Verse"}]):
        with pytest.raises(ValueError):
            testruns.E.save_parts("a", bad)
    assert len(wrote) == 1
