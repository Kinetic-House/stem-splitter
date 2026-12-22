"""The part-type table (app/parttypes.py, Dec 17 architecture review idea 2): every label, key and order rule."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import parttypes as PT  # noqa: E402


def test_keys_follow_the_menu_order():
    assert [(t["name"], t["key"]) for t in PT.TYPES] == [("Intro", "`"), ("Verse", "2"), ("Pre", "3"), ("Chorus", "4"),
                                                          ("Bridge", "5"), ("Instrumental", "6"), ("Outro", "7"), ("Post", "8")]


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
