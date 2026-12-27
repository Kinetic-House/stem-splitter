"""Andy's card 22:58 UTC Dec 26: every beat test shows as ONE Check test; the Parts test stays apart."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import testruns  # noqa: E402


def _run(i, rels, done=(), bar1=(), kind=None, sc=(0, 0)):
    r = {"id": i, "name": f"T{i}", "rels": list(rels), "done": list(done), "bar1": list(bar1),
         "score": {"beats": list(sc), "one": list(sc)}, "marks": {x: {"one": "ok"} for x in done}}
    if kind:
        r["kind"] = kind
    return r


def test_beat_tests_merge_newest_first_parts_apart(monkeypatch):
    monkeypatch.setattr(testruns, "_here", lambda r: True)  # these stand-in songs aren't on a drive
    out = [_run(3, ["c1", "c2"], done=["c1"], sc=(1, 1)), _run(2, ["p1", "a1"], kind="parts"),
           _run(1, ["a1", "a2", "c2"], bar1=["a2"], sc=(2, 3))]
    got = testruns._one_test(out)
    assert [r["id"] for r in got] == [3, 2]
    one = got[0]
    assert one["name"] == testruns.ONE_NAME
    assert one["rels"] == ["c1", "c2", "a1", "a2"]  # newest run first, no song twice
    assert set(one["done"]) == {"c1", "a2"}  # set or Beats + Bar 1 checked
    assert one["score"]["beats"] == [3, 4]
    assert one["runs"] == [3, 1] and "c1" in one["marks"]
    # Check's top line names the round the open song comes from (Andy 17:57 UTC Dec 27)
    assert one["rounds"] == [{"name": "T3", "rels": ["c1", "c2"]}, {"name": "T1", "rels": ["a1", "a2", "c2"]}]


def test_rels_of_merged_id(tmp_path, monkeypatch):
    monkeypatch.setattr(testruns, "_here", lambda r: True)
    monkeypatch.setattr(testruns, "_read", lambda: {"runs": [
        {"id": 1, "name": "a", "rels": ["x", "y"]}, {"id": 2, "name": "p", "kind": "parts", "rels": ["x"]},
        {"id": 3, "name": "b", "rels": ["z", "x"]}]})
    assert testruns.rels_of(3) == ["z", "x", "y"]
    assert testruns.rels_of(2) == ["x"]
