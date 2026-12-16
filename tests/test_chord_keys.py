"""Chord reader helpers (app/chords.py) and the chord key vote in app/keys.py (Andy 19:14-19:38 UTC Dec 16)."""
import sys
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
if str(APP) not in sys.path:
    sys.path.insert(0, str(APP))
import chords as CH  # noqa: E402
import keys  # noqa: E402


def frames(spec, step=0.1):
    """[(chord, seconds), ...] -> (labels, times) at `step` seconds a frame."""
    ch, t, x = [], [], 0.0
    for c, d in spec:
        for _ in range(int(round(d / step))):
            ch.append(c)
            t.append(round(x, 3))
            x += step
    return ch, t


def test_parse_and_names():
    assert CH.parse("Bbm7") == (10, "m7")
    assert CH.triad("Bbm7") == (10, "min")
    assert CH.triad("G7") == (7, "maj")
    assert CH.triad("N") is None
    assert CH.key_name(9, "min") == "Am"
    assert CH.pretty("Bbmaj7") == "A#maj7"


def test_vote_counts_every_part_start_and_the_last_chord():
    ch, t = frames([("Am", 8), ("F", 8), ("Am", 8), ("F", 8), ("Am", 4)])
    v = CH.vote(ch, t, [0, 16], 2.0)
    assert CH.key_name(*v["home"]) == "Am"
    assert v["n"] == 2 + CH.LAST_W and v["last"] == "Am"


def test_numbers_and_families():
    assert CH.numbers(["Am", "F", "C", "G"], "C") == ["6", "4", "1", "5"]
    assert CH.family(["6", "4", "1", "5"]) == "Pop four (1-5-6-4)"
    assert CH.family(["2", "5", "2", "5"]) == "2-5 vamp"
    assert CH.part_progression(["Am", "Am", "Dm", "Dm"] * 2, "Am")["family"] == "Minor 1-4 vamp"
    assert CH.part_progression(["C", "F"] * 2, "C")["family"] == "1-4 vamp"
    p = CH.part_progression(["Am", "F", "N", "C", "G"] * 2, "C")
    assert p["letters"][:4] == ["Am", "F", "C", "G"] and p["numbers"] == "6-4-1-5"


KS = {"key": "C", "runner_up": "G"}


def vote(key, n=5, share=0.8, margin=3, clear=True):
    return {"key": key, "n": n, "share": share, "margin": margin, "clear": clear, "votes": {key: n}}


def test_relative_clear_vote_switches_major_minor():
    d = keys.with_chords(keys.decide("C", KS), "C", KS, switch=True, v=vote("Am"))
    assert d["key"] == "Am" and not d["unsure"]


def test_relative_close_vote_flags():
    d = keys.with_chords(keys.decide("C", KS), "C", KS, switch=True, v=vote("Am", clear=False))
    assert d["key"] == "C" and d["unsure"] and any(o["key"] == "Am" for o in d["options"])


def test_fifth_apart_keeps_mik_and_agreement_is_noted():
    d = keys.with_chords(keys.decide("C", KS), "C", KS, switch=True, v=vote("G"))
    assert d["key"] == "C" and not d["unsure"]
    d = keys.with_chords(keys.decide("C", KS), "C", KS, switch=True, v=vote("C"))
    assert d["key"] == "C" and "chords agree" in d["why"]


def test_clear_vote_settles_a_clash_but_only_for_an_option():
    ks = {"key": "E", "runner_up": "Em"}
    d0 = keys.decide("C", ks)
    assert d0["unsure"]
    assert keys.with_chords(d0, "C", ks, switch=True, v=vote("E"))["key"] == "E"
    assert not keys.with_chords(d0, "C", ks, switch=True, v=vote("E"))["unsure"]
    assert keys.with_chords(d0, "C", ks, switch=True, v=vote("F#"))["unsure"]  # not one of the options: Andy still picks
    assert keys.with_chords(d0, "C", ks, switch=True, v=vote("E", clear=False))["unsure"]


def test_no_vote_changes_nothing():
    d0 = keys.decide("C", KS)
    assert keys.with_chords(d0, "C", KS, None) == d0


@pytest.fixture
def lib(tmp_path, monkeypatch):
    E = keys.E
    marks = {}
    s = tmp_path / "C - 100 - Band - Song.flac"
    monkeypatch.setattr(E, "mark_of", lambda p: dict(marks.get(str(p), {})))
    monkeypatch.setattr(E, "save_mark", lambda p, **kw: marks.setdefault(str(p), {}).update(kw))
    monkeypatch.setattr(E, "rel_to_path", lambda r: s)
    monkeypatch.setattr(E, "key_of", lambda name: "C")
    monkeypatch.setattr(E, "base_name", lambda p: p.name)
    monkeypatch.setattr(E, "tray", lambda: [{"rel": "Band - Song", "flags": []}])
    monkeypatch.setattr(E, "tray_update", lambda rel, **kw: None)
    monkeypatch.setattr(keys, "chord_vote", lambda p: vote("Am"))
    monkeypatch.setattr(keys, "SWITCH", True)
    return s, marks


def test_check_switches_lists_undoes_and_never_touches_andys_pick(lib):
    s, marks = lib
    d = keys.check(s, dict(KS, sure=0.9))
    assert d["key"] == "Am" and marks[str(s)]["key"] == "Am"
    assert [c["to"] for c in keys.changes()] == ["Am"]
    keys.undo("Band - Song")
    assert marks[str(s)]["key"] is None and keys.changes() == []
    keys.check(s, dict(KS, sure=0.9))  # an undone song stays on MIK's key when checked again
    assert marks[str(s)]["key"] is None
    keys.pick("Band - Song", "C")
    keys.check(s, dict(KS, sure=0.9))
    assert marks[str(s)]["key"] == "C" and keys.changes() == []


def test_accept_makes_the_switch_andys_pick(lib):
    s, marks = lib
    keys.check(s, dict(KS, sure=0.9))
    assert keys.accept(["Band - Song"]) == 1
    assert marks[str(s)]["key"] == "Am" and marks[str(s)]["key_by_andy"]


def test_vote_is_only_noted_while_switching_is_off():
    assert keys.SWITCH is False
    d = keys.with_chords(keys.decide("C", KS), "C", KS, vote("Am"))
    assert d["key"] == "C" and not d["unsure"] and "chords say Am" in d["why"]


@pytest.fixture
def song_lib(tmp_path, monkeypatch):
    """A song in C at 120 BPM (2 s bars) with a Verse (Am F C G) and a Bridge in D (D G A D)."""
    E = keys.E
    s, ton = tmp_path / "C - 120 - Band - Song.flac", tmp_path / "C - 120 - Band - Song (ton).flac"
    s.write_bytes(b"x")
    ton.write_bytes(b"x")
    marks = {"parts": [{"b": 0, "name": "Verse"}, {"b": 32, "name": "Bridge"}]}
    monkeypatch.setattr(E, "mark_of", lambda p: dict(marks))
    monkeypatch.setattr(E, "save_mark", lambda p, **kw: marks.update(kw))
    monkeypatch.setattr(E, "rel_to_path", lambda r: s)
    monkeypatch.setattr(E, "stem_path", lambda p, t: ton if t == "ton" else None)
    monkeypatch.setattr(E, "read_asd", lambda p: {"markers": [[0, 0.0], [64, 32.0]]})
    ch, t = frames([("Am", 2), ("F", 2), ("C", 2), ("G", 2)] * 2 + [("D", 2), ("G", 2), ("A", 2), ("D", 2)] * 2)
    monkeypatch.setattr(E, "_chord_frames", lambda p: (ch, t))
    E._SONG_CHORDS.clear()
    return marks


def test_song_chords_per_part_with_a_part_key_and_tags(song_lib):
    E = keys.E
    sc = E.song_chords("Band - Song")
    v, br = sc["parts"]
    assert v["letters"] == ["Am", "F", "C", "G"] and v["numbers"] == "6-4-1-5" and v["family"] == "Pop four (1-5-6-4)"
    assert br["key"] == "D" and br["numbers"] == "1-4-5" and br["family"] == "1-4-5"
    assert sc["keys"] == ["C", "D"]
    tags = E.chord_tags("Band - Song")
    assert "Chords|6-4-1-5" in tags and "Chord family|Pop four (1-5-6-4)" in tags and "Key|D" in tags


def test_typed_chords_win_and_bad_chords_are_refused(song_lib):
    E = keys.E
    sc = E.set_part_chords("Band - Song", 0, "Dm7, G7 Cmaj7")
    assert sc["parts"][0]["letters"] == ["Dm7", "G7", "Cmaj7"] and sc["parts"][0]["by"] == "andy"
    assert sc["parts"][0]["family"] == "2-5-1"
    with pytest.raises(ValueError):
        E.set_part_chords("Band - Song", 0, "Am Hx")
    assert E.set_part_chords("Band - Song", 0, "")["parts"][0]["by"] == "app"


def test_the_reader_never_names_6ths():
    labs, _ = CH._templates()
    assert not any(l.endswith("6") for l in labs)
    assert CH.parse("D6") == (2, "6")  # typed 6ths still count
