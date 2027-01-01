"""app/partsai.py: the taught parts AI's answers -> Scan's parts on Andy's bars."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import partsai as P  # noqa: E402
import relfiles  # noqa: E402
import songformer as SF  # noqa: E402
from warpmap import WarpMap  # noqa: E402

FPS = 8.333
PLAN = [("Intro", 4), ("Verse", 8), ("Pre", 4), ("Chorus", 8), ("Post", 4), ("Verse", 8), ("Chorus", 8), ("Outro", 4)]
HAB = P.learn([([(b, n) for b, n in zip(np.cumsum([0] + [m for _, m in PLAN[:-1]]), [n for n, _ in PLAN])], 48)])
W = (1.0, 0.5, 0.5)


def heard(plan, before=0.0, quiet=0.0):
    """120 BPM: a bar is 2 s. quiet: seconds of silence, then `before` seconds of music before Bar 1."""
    n = int((quiet + before + 2 * sum(m for _, m in plan)) * FPS)
    lp, st = np.full((n, 9), -6.0), np.full(n, -4.0)
    lp[:int(quiet * FPS), 8] = 3
    t = quiet + before
    for i, (name, m) in enumerate(plan):
        a, z = round((t if i else quiet) * FPS), round((t + 2 * m) * FPS)
        lp[a:z, P.NAMES.index(name)] = 0
        st[a:a + 2] = 4
        t += 2 * m
    return lp, st, FPS, WarpMap([[0, quiet + before], [4 * sum(m for _, m in plan), t]])


def got(*a, **k):
    return [(p["b"], p["name"]) for p in P.guess(*a, hab=HAB, weigh=W, **k)]


def test_finds_the_parts_it_clearly_hears():
    ps = got(*heard(PLAN))
    assert ps == [(0, "Intro"), (16, "Verse"), (48, "Pre"), (64, "Chorus"), (96, "Post"), (112, "Verse"), (144, "Chorus"), (176, "Outro")]


def test_a_pickup_gets_no_part_and_a_longer_opening_does():
    assert got(*heard(PLAN, before=1.0, quiet=3))[0] == (0, "Intro")
    ps = got(*heard([("Intro", 0)] + PLAN[1:], before=8, quiet=3))
    assert ps[0] == (-16, "Intro") and ps[1] == (0, "Verse")


def test_a_silent_file_and_places():
    n = np.full((100, 9), -6.0)
    n[:, 8] = 3
    assert P.guess(n, np.zeros(100), FPS, WarpMap([[0, 0], [24, 12]]), hab=HAB, weigh=W) == []
    ps = P.guess(*heard([("Verse", 8), ("Intro", 8), ("Chorus", 8)]), hab=HAB, weigh=W)
    assert all(p["name"] != "Intro" for p in ps[1:]) and all(p["src"] == "partsai" for p in ps)


def test_the_file_round_trip_and_scan_uses_it(tmp_path, monkeypatch):
    monkeypatch.setattr(relfiles, "STATE", tmp_path, raising=False)
    monkeypatch.setattr(P.relfiles, "path_for", lambda folder, rel: tmp_path / folder / "x.json")
    monkeypatch.setattr(P.relfiles, "find", lambda folder, rel: tmp_path / folder / "x.json")
    monkeypatch.setattr(SF, "DIR", tmp_path / "sf")
    monkeypatch.setattr(SF.nosing, "load", lambda rel: None)
    n, s, fps, wm = heard(PLAN)
    assert P.load("a.flac") is None
    with pytest.raises(ValueError):
        P.save("a.flac", {"v": "1", "fps": fps, "names": P.pack(n[:50]), "starts": P.pack(s)})
    P.save("a.flac", json.loads(json.dumps({"v": "1", "fps": fps, "names": P.pack(n), "starts": P.pack(s)})))
    back = P.load("a.flac")
    assert np.allclose(back[0], n, atol=0.01) and np.allclose(back[1], s, atol=0.01)
    ps = SF.parts_for(tmp_path / "a.flac", "a.flac", markers=[[0, 0], [192, 96]], on_screen=True)
    assert ps and ps[0]["src"] == "partsai"


def test_how_sure_it_is_of_the_sections(tmp_path, monkeypatch):
    n, s, fps, _ = heard(PLAN, quiet=3)
    wobbly = n.copy()
    wobbly[:, 1] = wobbly[:, 2] = 0  # Verse and Chorus equally likely everywhere
    assert P.how_sure(n) >= 95 and 30 <= P.how_sure(wobbly) <= 50
    assert P.how_sure(np.where(np.arange(9) == 8, 3.0, n)) is None  # no music
    monkeypatch.setattr(P.relfiles, "path_for", lambda folder, rel: tmp_path / folder / rel)
    monkeypatch.setattr(P.relfiles, "find", lambda folder, rel: p if (p := tmp_path / folder / rel).exists() else None)
    assert P.saved_sure("a") is None
    P.save("a", {"v": "1", "fps": fps, "names": P.pack(n), "starts": P.pack(s)})
    assert P.saved_sure("a") == P.how_sure(n)
    (tmp_path / "nosing").mkdir()
    (tmp_path / "nosing" / "a").write_text("{}")  # nobody sings: its parts don't come from this AI
    assert P.saved_sure("a") is None


def test_habits_in_the_app_are_whole():
    h = P.habits()
    assert h["next"].shape == (9, 9) and h["len"].shape == (8, P.LONGEST) and len(h["weigh"]) == 3
    assert np.isfinite(h["next"]).all() and np.isfinite(h["len"]).all()
