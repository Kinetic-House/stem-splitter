"""The part-type table (app/parttypes.py, Dec 17 architecture review idea 2): every label, key and order rule."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import parttypes as PT  # noqa: E402


def test_keys_follow_the_menu_order():
    assert [(t["name"], t["key"]) for t in PT.TYPES] == [("Intro", "1"), ("Verse", "2"), ("Pre", "3"), ("Chorus", "4"),
                                                          ("Post", "5"), ("Bridge", "6"), ("Instrumental", "7"), ("Outro", "8")]


def test_labels_number_all_but_intro_and_outro():
    assert PT.labels(["Intro", "Verse", "Chorus", "", "Verse", "Chorus", "Outro"]) == ["Intro", "Verse 1", "Chorus 1", "", "Verse 2", "Chorus 2", "Outro"]


def test_intro_first_outro_last():
    assert PT.misplaced(["Intro", "Verse", "Outro"]) is None
    assert PT.misplaced(["Intro", "Verse", "Outro", ""]) is None  # a blank after the Outro is fine
    assert PT.misplaced(["Verse", "Intro"]) == "Intro"
    assert PT.misplaced(["Verse", "Outro", "Chorus"]) == "Outro"


def test_rack_pads_and_parts_finder_use_the_same_labels():
    import rack
    mark = {"parts": [{"b": -8, "name": "Intro"}, {"b": 0, "name": "Verse"}, {"b": 32, "name": "Outro"}]}
    assert [x[0] for x in rack.song_parts(mark)] == ["Intro", "Verse 1", "Outro"]  # was "Outro 1" on exported racks
    import parts
    assert parts.NAMES == PT.NAMES


def test_old_names_still_read_as_today():
    import notebook
    assert notebook.pre_name("Pre-chorus 2") == "Pre 2" and notebook.pre_name("Groove B") == "Instrumental"
    # Andy 2026-12-22: Break is an Instrumental on every song (set songs too); Post stays Post (his card)
    assert notebook.pre_name("Post") == "Post" and notebook.pre_name("Break") == "Instrumental"
    assert notebook.pre_name("Post-chorus") == "Post" and notebook.pre_name("Breakdown") == "Instrumental"
    assert notebook.normalize({"parts": [{"b": 0, "name": "Post"}, {"b": 8, "name": "Break"}]})["parts"] == [
        {"b": 0, "name": "Post"}, {"b": 8, "name": "Instrumental"}]


def test_old_rack_pads_take_the_new_names():
    import rack
    old = {"pads": [["Intro", "Outro"], ["Verse"], ["Pre"], ["Chorus"], ["Post"], ["Bridge"], ["Break", "Instrumental"], ["Fills"]]}
    assert rack.clean(old)["pads"][:8] == [["Intro", "Outro"], ["Verse"], ["Pre"], ["Chorus"], ["Post"], ["Bridge"], ["Instrumental"], ["Fills"]]
    assert rack.clean({"pads": [["Post"], ["Break"]]})["pads"][:2] == [["Post"], ["Instrumental"]]


def test_put_in_place_and_why():
    """Dec 22 architecture idea 6: one table for the place rules (page, save, Scan)."""
    assert PT.put_in_place(["Verse", "Intro", "Outro", "Chorus", "Outro"]) == ["Verse", "Instrumental", "Instrumental", "Chorus", "Outro"]
    assert PT.put_in_place(["Intro", "Outro", "Outro"]) == ["Intro", "Outro", "Outro"]  # repeats folded by the caller
    assert PT.why_misplaced(["Verse", "Intro"]) == "The Intro is always the first part"
    assert PT.why_misplaced(["Outro", "Verse"]) == "Outro is always the last part"
    assert PT.why_misplaced(["Intro", "Verse", "Outro"]) is None


def test_save_refuses_a_part_order_the_page_refuses(monkeypatch):
    import pytest
    import engine as E
    from pathlib import Path
    monkeypatch.setattr(E, "rel_to_path", lambda r: Path("/x") / r)
    import warpmap
    monkeypatch.setattr(warpmap.WarpMap, "of", staticmethod(lambda s: None))
    writes = []
    monkeypatch.setattr(E, "save_mark", lambda *a, **k: writes.append(k))
    import lanes
    monkeypatch.setattr(lanes, "set_cuts", lambda *a, **k: writes.append("cuts"))
    with pytest.raises(ValueError, match="The Intro is always the first part"):
        E._save_song("A/s.flac", {"parts": [{"b": 0, "name": "Verse"}, {"b": 16, "name": "Intro"}], "lane_cuts": {"drm": [0]}})
    assert writes == []  # nothing written, his stem bar starts included
