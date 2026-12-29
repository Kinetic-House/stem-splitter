"""The old part finder counts bars on Scan's beats; its parts are saved in beats of the song's warp (Dec 29: Have It All and
Share had parts past the end of the song)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import parts as PT  # noqa: E402
import warpmap  # noqa: E402

WM = warpmap.WarpMap([[-4, 0.0], [0, 2.0], [200, 102.0]])  # 0.5 s a beat, Bar 1 at 2 s, 104 s in all


def found(*rows):
    return [{"rel_bar": r, "t": t, "name": n} for r, t, n in rows]


def test_beats_heard_at_double_time_stay_inside_the_song():
    P = found((-2, 0.0, "Intro"), (0, 2.0, "Verse"), (16, 18.0, "Chorus"), (90, 92.0, "Outro"))  # 0.25 s a beat heard
    out = E.parts_on_warp(P, WM, 4)
    assert [(p["b"], p["name"]) for p in out] == [(-4, "Intro"), (0, "Verse"), (32, "Chorus"), (180, "Outro")]
    assert WM.time(out[-1]["b"]) == 92.0  # counted straight across it was beat 360, 182 s


def test_same_beats_change_nothing_and_no_warp_counts_bars():
    P = found((0, 2.0, "Verse"), (8, 18.0, "Chorus"))
    assert [p["b"] for p in E.parts_on_warp(P, WM, 4)] == [p["b"] for p in E.parts_on_warp(P, None, 4)] == [0, 32]


def test_two_starts_on_one_bar_keep_the_first():
    assert [p["name"] for p in E.parts_on_warp(found((0, 2.0, "Verse"), (2, 6.0, "Pre"), (3, 6.6, "Chorus")), WM, 4)] == ["Verse", "Pre"]


def test_guess_goes_by_time_also_after_a_long_intro(monkeypatch):
    monkeypatch.setattr(E, "beats_for", lambda s: ([], [], ""))
    monkeypatch.setattr(E, "bar_len", lambda s: 4)
    monkeypatch.setattr(warpmap.WarpMap, "of", classmethod(lambda c, s: WM))
    monkeypatch.setattr(PT, "find", lambda *a, **k: found((-8, 2.0, "Intro"), (0, 18.0, "Verse"), (16, 34.0, "Chorus")))
    out = E._guess_parts(Path("x.flac"), {"drop": 2.0, "groove_at": 18.0})
    assert [(p["b"], p["name"]) for p in out] == [(0, "Intro"), (32, "Verse"), (64, "Chorus")]
