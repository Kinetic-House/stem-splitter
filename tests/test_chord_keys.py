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


def test_chord_blocks_every_change_with_guesses_and_fix(song_lib):
    import lanes
    E = keys.E
    bl = lanes.lane("Band - Song", "ton")["blocks"]
    assert [x["chord"] for x in bl[:4]] == ["Am", "F", "C", "G"]
    assert (bl[0]["b0"], bl[0]["b1"]) == (0, 4) and bl[1]["b0"] == 4  # 2 s = 4 beats at 120 BPM
    assert bl[0]["guesses"][0] == "Am" and "C" in bl[0]["guesses"]  # the relative is offered
    bl2 = E.set_chord_block("Band - Song", 4, "Dm7")["blocks"]
    assert bl2[1]["chord"] == "Dm7" and bl2[1]["by"] == "andy"
    assert E.set_chord_block("Band - Song", 4, None)["blocks"][1]["chord"] == "F"


def _pat(steps):
    import numpy as np
    v = np.zeros(16)
    v[list(steps)] = 1.0
    return v


def test_groove_names_from_patterns():
    import lanes
    hats8 = _pat(range(0, 16, 2))
    assert lanes.groove_name(_pat([0, 8]), _pat([4, 12]), hats8, 110, False) == "Backbeat"
    assert lanes.groove_name(_pat([0, 4, 8, 12]), _pat([4, 12]), _pat([2, 6, 10, 14]), 120, False) == "Disco"
    assert lanes.groove_name(_pat([0, 4, 8, 12]), _pat([4, 12]), hats8, 124, False) == "Four on the floor"
    assert lanes.groove_name(_pat([0]), _pat([8]), hats8, 80, False) == "Half-time"
    assert lanes.groove_name(_pat([8]), _pat([8]), hats8, 75, False) == "One drop"
    assert lanes.groove_name(_pat([0, 8]), _pat([0, 4, 8, 12]), hats8, 120, False) == "Motown"
    assert lanes.groove_name(_pat([0, 8]), _pat([4, 12]), hats8, 96, True) == "Shuffle"
    assert lanes.groove_name(_pat([0, 3, 6, 10]), _pat([4, 7, 9, 12, 15]), hats8, 105, False) == "Funk"


def test_letters_and_voice_kinds():
    import numpy as np
    import lanes
    a, b = np.r_[_pat([0, 8]), _pat([4, 12])], np.r_[_pat([0, 6, 10]), _pat([4, 12])]
    bl = [{"name": "Backbeat", "vec": a}, {"name": "Backbeat", "vec": b}, {"name": "Backbeat", "vec": a}, {"name": "Funk", "vec": b}]
    lanes._letters(bl)
    assert [x["letter"] for x in bl] == ["A", "B", "A", "A"]
    assert lanes.voice_kind(np.array([150.0, 180, 200]), 0.1) == "Male"
    assert lanes.voice_kind(np.array([330.0, 400, 440]), 0.1) == "Female"
    assert lanes.voice_kind(np.array([200.0]), 0.6) == "Group"


# ---- Chordonomicon chart hint (Andy 00:13 UTC Dec 17) ------------------------------------------------------------
CHART = "<intro_1> Amin <verse_1> Amin F C G <chorus_1> F G Amin <outro_1> Amin"


def test_chart_triads_and_key():
    assert CH.chart_triads("<verse_1> Fs7 Bbmin C/E Cmaj7")[:3] == [(6, "maj"), (10, "min"), (0, "maj")]
    assert CH.chart_key(CHART) == "Am"
    assert CH.chart_key(CHART, 2) == "Bm"  # written for a capo: shifted to what's heard


def test_chart_fit_finds_the_capo_shift():
    ch, _ = frames([("Bm", 4), ("G", 4), ("D", 4), ("A", 4)])
    k, o = CH.chart_fit(CHART, ch)
    assert k == 2 and o > 0.8


def test_chart_bonus_favours_chart_chords_and_skips_a_poor_fit():
    ch, _ = frames([("Am", 4), ("F", 4), ("C", 4), ("G", 4)])
    b, info = CH.chart_bonus(CHART, ch)
    labs = CH.labels()
    assert info["used"] and b[labs.index("Am")] == 1 + CH.CHART_W and b[labs.index("Am7")] == 1 + CH.CHART_W
    assert b[labs.index("Bb")] == 1.0 and b[-1] == 1.0
    b2, info2 = CH.chart_bonus(CHART, frames([("E", 4), ("B7", 4)])[0])
    assert b2 is None and not info2["used"]


def test_chart_key_is_only_a_note():
    v = vote("C")
    v["chart"] = "Am"
    d = keys.with_chords(keys.decide("C", KS), "C", KS, v=v)
    assert d["key"] == "C" and "chart says Am" in d["why"]
    d2 = keys.with_chords(keys.decide("C", KS), "C", KS, v={"key": None, "chart": "Am", "clear": False, "votes": {}, "n": 0})
    assert d2["key"] == "C" and "chart says Am" in d2["why"]
