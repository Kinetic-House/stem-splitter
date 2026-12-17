"""One rule for "did Scan get this part right?" (app/partscore.py, Dec 17 architecture review idea 1).
Results, the pads, Scores, test runs and earn all read it, so these cases are the whole rule."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import partscore as PS  # noqa: E402


def A(b, name):  # a part Andy set
    return {"b": b, "name": name, "by": "andy"}


def G(b, name):  # a part Scan guessed
    return {"b": b, "name": name}


SONG = [A(-8, "Intro"), A(0, "Verse"), A(32, "Chorus"), A(64, "Verse"), A(96, "Chorus")]
RIGHT = [G(-8, "Intro"), G(0, "Verse"), G(32, "Chorus"), G(64, "Verse"), G(96, "Chorus")]


def kinds(r):
    return [(b["b"], b["kind"]) for b in r["boxes"]]


def test_all_right():
    r = PS.compare(SONG, RIGHT)
    assert (r["right"], r["of"], r["all_right"]) == (5, 5, True)


@pytest.mark.parametrize("guess, want, tip", [
    ([G(-8, "Intro"), G(0, "Verse"), G(32, "Bridge"), G(64, "Verse"), G(96, "Chorus")], (32, "renamed"), "Bar 9: Bridge → Chorus"),
    ([G(-8, "Intro"), G(0, "Verse"), G(36, "Chorus"), G(64, "Verse"), G(96, "Chorus")], (32, "moved"), "Chorus: moved bar 10 → 9"),
    ([G(-8, "Intro"), G(0, "Verse"), G(64, "Verse"), G(96, "Chorus")], (32, "added"), "Chorus: added at bar 9"),
    (RIGHT + [G(16, "Verse")], (16, "extra"), "Bar 5: Scan added a Verse, you took it out"),  # Andy 19:19 Dec 17: counts as a miss
])
def test_one_fix(guess, want, tip):
    r = PS.compare(SONG, guess)
    assert want in kinds(r) and not r["all_right"]
    assert (r["right"], r["of"]) == ((5, 6) if want[1] == "extra" else (4, 5))
    assert next(b["tip"] for b in r["boxes"] if (b["b"], b["kind"]) == want) == tip


def test_a_moved_part_is_not_also_an_extra():
    r = PS.compare(SONG, [G(-8, "Intro"), G(0, "Verse"), G(36, "Chorus"), G(64, "Verse"), G(96, "Chorus")])
    assert [k for _, k in kinds(r)].count("extra") == 0


def test_guesses_where_he_marked_nothing_dont_count():
    parts = [A(0, "Verse"), {"b": 32, "name": "Chorus", "by": "app"}, A(64, "Verse")]  # he left Scan's Chorus alone
    r = PS.compare(parts, [G(0, "Verse"), G(32, "Chorus"), G(40, "Bridge"), G(64, "Verse")])
    assert (r["right"], r["of"], r["all_right"]) == (2, 2, True)


def test_old_ending_left_out_everywhere():  # Andy 19:03 Dec 17 (card): neither right nor wrong
    guess = RIGHT[:-1] + [G(96, "Outro")]
    r = PS.compare(SONG, guess, old_ending=True)
    assert (r["right"], r["of"], r["all_right"]) == (4, 4, True)
    assert r["boxes"][-1]["s"] == "todo" and "may be an Outro" in r["boxes"][-1]["tip"]
    assert not PS.compare(SONG, guess, old_ending=False)["all_right"]
    assert PS.compare(SONG[:-1] + [A(96, "Bridge")], RIGHT[:-1] + [G(96, "Bridge")], old_ending=True)["of"] == 5  # only Chorus/Instrumental endings


def test_set_before_outro():
    at = lambda t: [{"by": "andy", "at": t, "new_keys": ["parts"]}]  # noqa: E731
    assert PS.set_before_outro(at("2026-12-16 09:00:00"))
    assert not PS.set_before_outro(at("2026-12-17 13:00:00"))
    assert PS.set_before_outro([])


def test_engine_and_scoreboard_use_the_same_rule():
    import engine as E
    import scoreboard as S
    guess = RIGHT + [G(16, "Verse")]
    assert not E.parts_match(guess, SONG)  # the extra part he took out
    his, skip, _ = PS.marked(SONG)
    assert S.score_song("parts", {"parts": his, "parts_skip": skip}, guess, None, 4) == (5, 5, 5, 1)
