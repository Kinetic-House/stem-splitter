"""SongFormer's segments -> Scan's parts on Andy's bars (app/songformer.py, Andy's parts grill 2026-12-22)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import songformer as SF  # noqa: E402

BEAT = lambda t: (t - 10.0) / 0.5  # noqa: E731  120 BPM, Bar 1 at 10 s


def names(ps):
    return [(p["b"], p["name"]) for p in ps]


def test_starts_snap_to_bars_and_names_map():
    segs = [(10.1, 26, "verse"), (26.2, 42, "pre-chorus"), (41.9, 58, "chorus"), (58, 60, "silence"), (60.4, 80, "inst")]
    ps = SF.to_parts(segs, BEAT)
    assert names(ps) == [(0.0, "Verse"), (32.0, "Pre"), (64.0, "Chorus"), (100.0, "Instrumental")]
    assert all(p["src"] == "songformer" for p in ps) and not any(p["unsure"] for p in ps)


def test_far_from_a_one_is_unsure():
    ps = SF.to_parts([(10, 20, "verse"), (20.9, 40, "chorus")], BEAT)  # 21.8 beats: 1.8 beats from bar line 20 or 24
    assert ps[1]["b"] == 20.0 and ps[1]["unsure"]


def test_short_lead_in_is_a_pickup():
    # 3 beats before Bar 1: no part, the verse playing across Bar 1 starts on it
    ps = SF.to_parts([(8.5, 10.3, "intro"), (10.3, 30, "verse"), (30, 50, "chorus")], BEAT)
    assert names(ps) == [(0.0, "Verse"), (40.0, "Chorus")]
    ps = SF.to_parts([(8.6, 30, "verse"), (30, 50, "chorus")], BEAT)
    assert names(ps) == [(0.0, "Verse"), (40.0, "Chorus")]


def test_lead_in_over_four_beats_is_an_intro():
    # Andy 02:28 UTC Dec 26: music before Bar 1 longer than 4 beats is an Intro (1.5 bars here; was a pickup up to 2 bars)
    ps = SF.to_parts([(7.0, 10.3, "intro"), (10.3, 30, "verse"), (30, 50, "chorus")], BEAT)
    assert names(ps) == [(-4.0, "Intro"), (0.0, "Verse"), (40.0, "Chorus")]


def test_long_lead_in_is_an_intro_on_the_first_one():
    # music 9.5 beats before Bar 1: the Intro starts on the 1 at -8 (the 1.5 beats before it are its pickup)
    ps = SF.to_parts([(5.25, 10, "intro"), (10, 30, "verse")], BEAT)
    assert names(ps) == [(-8.0, "Intro"), (0.0, "Verse")]
    # a first hit just late of a bar line still starts on it
    ps = SF.to_parts([(4.1, 10, "verse"), (10, 30, "chorus")], BEAT)  # -11.8 beats
    assert names(ps) == [(-12.0, "Intro"), (0.0, "Chorus")]


def test_place_rules_intro_first_outro_last():
    ps = SF.to_parts([(10, 30, "verse"), (30, 40, "intro"), (40, 60, "outro"), (60, 80, "chorus"), (80, 90, "outro"), (90, 95, "outro")], BEAT)
    assert names(ps) == [(0.0, "Verse"), (40.0, "Instrumental"), (60.0, "Instrumental"), (100.0, "Chorus"), (140.0, "Outro")]


def test_two_starts_on_one_bar_keep_the_closer():
    ps = SF.to_parts([(10, 20, "verse"), (20.2, 20.9, "inst"), (20.9, 40, "chorus")], BEAT)  # 20.4 and 21.8 -> 20
    assert names(ps) == [(0.0, "Verse"), (20.0, "Instrumental")]


def test_file_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(SF, "DIR", tmp_path)
    SF.save("A/b.flac", [(0, 10.5, "verse")])
    assert SF.load("A/b.flac") == [(0.0, 10.5, "verse")] and SF.load("A/c.flac") is None


def test_parts_run_takes_checked_songs_not_set_or_his_parts(monkeypatch, tmp_path):
    import engine as E
    import testruns
    monkeypatch.setattr(testruns, "FILE", tmp_path / "runs.json")
    testruns._write({"runs": [{"id": 3, "name": "Test 3", "rels": ["A/free", "A/set", "A/mine", "A/walked"]}]})
    monkeypatch.setattr(testruns.train, "_read", lambda: {"songs": {"A/walked": {"done": [1, 0, 1]}}})
    monkeypatch.setattr(testruns, "view", lambda: {})
    monkeypatch.setattr(E, "rel_to_path", lambda r: r)
    marks = {"A/free": {}, "A/set": {"locked": True}, "A/mine": {"parts_by_andy": True}, "A/walked": {}}
    monkeypatch.setattr(E, "mark_of", lambda p: marks[p])
    out = testruns.parts_run([3])
    assert out["rels"] == ["A/free"] and testruns._read()["runs"][-1]["kind"] == "parts"


def test_parts_score_counts_each_line_same_bar_same_name():
    import partscore
    his = [{"b": 0, "name": "Verse", "by": "andy"}, {"b": 32, "name": "Chorus", "by": "andy"}, {"b": 64, "name": "Verse", "by": "andy"}]
    scan = [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Pre"}, {"b": 68, "name": "Verse"}]
    c = partscore.compare(his, scan)
    assert (c["right"], c["of"]) == (1, 3)


def test_verses_that_touch_are_one():
    # Andy's card 05:57 UTC Dec 28: one long Verse; a repeated Chorus keeps its lines
    ps = SF.to_parts([(10, 26, "verse"), (26, 42, "verse"), (42, 58, "chorus"), (58, 74, "chorus"), (74, 90, "verse")], BEAT)
    assert names(ps) == [(0.0, "Verse"), (64.0, "Chorus"), (96.0, "Chorus"), (128.0, "Verse")]


def test_a_new_bar_1_keeps_scans_parts_on_their_music(tmp_path, monkeypatch):
    """train.redo after a Tempo or Bar 1 answer: Scan's parts on the grid on screen, not the old finder's, even when
    another grid is saved on the song."""
    import train
    import warpmap
    monkeypatch.setattr(SF.E, "STATE", tmp_path)
    monkeypatch.setattr(SF.E, "rel_to_path", lambda r: tmp_path / r)
    monkeypatch.setattr(SF.E, "beats_for", lambda s: ([i * 0.5 for i in range(200)], [], None))
    monkeypatch.setattr(SF.E, "bar_len", lambda s: 4)
    monkeypatch.setattr(SF.E, "stem_path", lambda s, k: None)
    saved = warpmap.WarpMap([[0, 0.0], [200, 100.0]])
    monkeypatch.setattr(warpmap.WarpMap, "of", classmethod(lambda cls, s: saved))
    SF.save("x.flac", [(0, 8, "intro"), (8, 24, "verse"), (24, 40, "chorus")])
    screen = [[0, 8.0], [184, 100.0]]  # Bar 1 moved from 0 s to 8 s
    out = train.redo("x.flac", {"drop": 8.0, "markers": screen})["parts"]
    assert [(p["b"], p["name"]) for p in out if p["b"] >= 0] == [(0, "Verse"), (32, "Chorus")]
    assert [p["name"] for p in SF.parts_for(tmp_path / "x.flac", "x.flac", markers=screen)][0] == "Intro"  # the saved grid otherwise
