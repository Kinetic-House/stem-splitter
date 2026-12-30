"""The set songs checklist in the Lab (Andy 01:56 UTC Dec 30 2026)."""
import sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tools")]
import set_checklist as C  # noqa: E402
from test_review_run import runs  # noqa: E402,F401
import testruns  # noqa: E402


def ps(*l):
    return [{"b": (b - 1) * 4, "name": n} for b, n in l]


def test_what_looks_off():
    clear, soft = C.look(ps((1, "Verse"), (9, "Verse"), (17, "Chorus"), (25, "Post"), (27, "Bridge"), (35, "Verse"), (43, "Bridge"), (51, "Outro"), (70, "Verse")), 240)
    assert clear == ["1 old part past the end of the song: right-click the last part to remove it", "Post at 25 is only 2 bars (a Post is 4 or more)",
                     "Bridge comes back at 43 (a Bridge is heard once)"]
    assert soft == ["Verse 1, 9 touch: one part, unless the band clearly comes in or drops out"]


def test_a_fine_song_and_a_nameless_end():
    assert C.look(ps((1, "Verse"), (9, "Chorus"), (17, "")), 80) == ([], [])
    assert C.look(ps((1, ""), (9, "Chorus")), 80)[0] == ["The part at 1 has no name"]
    assert C.look(ps((1, "Verse"), (15, "Post"), (15, "Pre"), (19, "Chorus")), 200)[0] == ["Post and Pre both sit on bar 15"]


def test_order_ticks_and_whose():
    def m(l, by=None, **k):
        return {"parts": [{**p, **({"by": by} if by else {})} for p in l], "confirmed": True, **k}
    fine, off = ps((1, "Verse"), (9, "Chorus")), ps((1, "Verse"), (9, "Post"), (10, "Outro"))
    rows = C.build([("x/B - Fine [A 90] (ful).flac", m(fine), 80), ("x/A - Mine.flac", m(fine, "andy"), 80), ("x/C - Off.flac", m(off), 80),
                    ("x/D - Done.flac", {"parts": off}, 80), ("x/E - None.flac", m([]), 80)], {"d done"}, {"b fine": "No singing heard"})
    assert [(C.song_name(r), d) for r, _, d in rows] == [("B - Fine", False), ("C - Off", False), ("E - None", False), ("A - Mine", False), ("D - Done", True)]
    assert rows[0][1] == "Scan’s guess: No singing heard" and rows[2][1] == "No sections yet" and rows[3][1] == "Nothing stands out"
    assert rows[4][1] == "You checked it already. Not marked Set in the app"
    assert C.OUT.search(".Trashes/501/x.flac") and C.OUT.search("Music Stems (set aside)/x.flac") and not C.OUT.search("Music Stems/70's/x.flac")


def test_a_round_with_look_is_a_checklist(runs):  # noqa: F811
    rid = testruns.review_run(["a", "b", "gone"], "Set songs", look={"a": "Post is short", "gone": "x"}, seen=["b", "gone"])["id"]
    v = testruns._view()["runs"][0]
    assert v["look"] == {"a": "Post is short", "b": ""} and v["done"] == ["b"]
    testruns.review_seen(rid, "a")
    testruns.review_seen(rid, "b", False)
    testruns.rename("a", "a2")
    run = testruns._read()["runs"][-1]
    assert run["seen"] == ["a2"] and run["look"]["a2"] == "Post is short" and "a" not in run["look"]
    testruns.rename("a2", "a")
    assert testruns._view()["runs"][0]["done"] == ["a"]


def test_a_song_whose_grid_may_slip_comes_first_and_starts_unticked():
    m = {"confirmed": True, "parts": [{"b": 0, "name": "Verse", "by": "andy"}]}
    rows = C.build([("a/X - One.flac", m, 64.0), ("a/X - Two.flac", m, 64.0)], {"a/X - One.flac", "a/X - Two.flac"}, {}, {"x two": "listen from 4:18"})
    assert rows[0] == ("a/X - Two.flac", "Grid: listen from 4:18. You checked its sections already", False)
    assert rows[1] == ("a/X - One.flac", "You checked it already", True)
