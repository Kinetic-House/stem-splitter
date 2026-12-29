"""Scan's parts for songs nobody sings on (app/nosing.py). The two real songs are Andy's own parts, Dec 28 2026: a rule
change that moves either of them breaks what he said."""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import nosing  # noqa: E402
import relfiles  # noqa: E402
import songformer as SF  # noqa: E402
from warpmap import WarpMap  # noqa: E402

REAL = json.loads(gzip.decompress((Path(__file__).parent / "data" / "nosing_songs.json.gz").read_bytes()))
GRID = WarpMap([[0, 0.0], [400, 200.0]])  # 120 BPM: a bar is 2 s, 8 curve values


def parts_of(name):
    s = REAL[name]
    wm = WarpMap(s["markers"])
    return [(p["b"], p["name"]) for p in nosing.guess(s["curves"], s["chords"], wm.time, wm.beat)]


def song(*blocks):
    """Curves for [(bars, loudness, drums, sound)], sound picking which notes and layers play."""
    ful, drm, mel, chroma = [], [], [], []
    for bars, db, drums, sound in blocks:
        n = bars * 8
        ful += [db] * n
        drm += [drums] * n
        m, c = np.full(24, -40.0), np.full(12, -30.0)
        m[sound * 4:sound * 4 + 8] = 0
        c[sound * 3:sound * 3 + 3] = 0
        mel += [m] * n
        chroma += [c] * n
    return {"ful_db": ful, "drm_db": drm, "ton_mel": np.array(mel).T.tolist(), "ton_chroma": np.array(chroma).T.tolist()}


def guess(blocks, chords=(), grid=GRID):
    return [(p["b"] / 4, p["name"]) for p in nosing.guess(song(*blocks), chords, grid.time, grid.beat)]


def test_the_beginning_is_as_andy_set_it():
    bars = [(1, "Verse"), (17, "Chorus"), (41, "Verse"), (57, "Chorus"), (73, "Bridge"), (81, "Chorus"), (97, "Outro")]
    assert parts_of("The Beginning") == [((b - 1) * 4.0, n) for b, n in bars]


def test_weight_off_is_as_andy_set_it():
    assert parts_of("WEIGHT OFF") == [(-16.0, "Intro"), (0.0, "Verse"), (80.0, "Pre"), (128.0, "Chorus"), (176.0, "Outro")]


def test_an_equally_loud_song_is_split_by_its_chords():
    ps = parts_of("Date Stamp")
    assert [n for _, n in ps].count("Instrumental") >= 3
    s = REAL["Date Stamp"]
    wm = WarpMap(s["markers"])
    without = nosing.guess(s["curves"], [], wm.time, wm.beat)
    assert len(without) < len(ps)


def test_a_song_that_opens_on_its_main_riff_starts_with_a_verse():
    """Andy's own parts, Dec 29. Only the Post is off: he has it at 65."""
    named = lambda *x: [((b - 1) * 4.0, n) for b, n in x]  # noqa: E731
    assert parts_of("Edge of Memory") == named((1, "Verse"), (22, "Bridge"), (34, "Chorus"))
    assert parts_of("Missing Pieces") == named((1, "Verse"), (41, "Bridge"), (49, "Chorus"), (67, "Post"), (70, "Verse"))


def test_other_chords_before_the_chorus_are_a_bridge_without_drums():
    """Andy 02:10 UTC Dec 29: "With no drums, the different chord progression part before the Chorus is now a Bridge"."""
    new, same = [[0, 48, "C"], [48, 72, "F:min"], [72, 120, "C"]], [[0, 120, "C"]]
    for drums, chords, name in ((-60, new, "Bridge"), (-60, same, "Pre"), (-14, new, "Pre")):
        ps = guess([(24, -13, drums, 0), (12, -18, -60, 0), (24, -10, drums, 3)], chords)
        assert [n for _, n in ps] == ["Verse", name, "Chorus"]


def test_a_full_opening_with_drums_is_a_chorus():
    """Andy's names on The Widow and Speed of Life (check round, Dec 29); a softer opening stays an Intro."""
    assert guess([(8, -11, -14, 0), (24, -14, -17, 0), (24, -11, -14, 3)])[0] == (0, "Chorus")
    assert guess([(8, -15, -18, 0), (24, -11, -14, 0), (24, -14, -17, 3)])[0] == (0, "Intro")


def test_new_notes_over_the_same_energy_dont_split_a_part():
    a = [(8, -20, -60, 0), (16, -10, -14, 1), (16, -10, -14, 2), (16, -18, -60, 0), (16, -10, -14, 1)]
    assert 24 not in [b for b, _ in guess(a)]


def test_the_outro_starts_where_the_drums_leave():
    ps = guess([(8, -20, -60, 0), (24, -10, -14, 1), (12, -18, -60, 0), (24, -10, -14, 3), (8, -10, -60, 3)])
    assert ps[-1] == (68.0, "Outro")


def test_music_before_bar_1():
    blocks = [(4, -14, -60, 0), (24, -10, -14, 1), (16, -18, -40, 0), (24, -10, -14, 3)]
    assert guess(blocks, grid=WarpMap([[0, 8.0], [400, 208.0]]))[:2] == [(-4.0, "Intro"), (0.0, "Verse")]
    # a bar or less is a pickup: no part before Bar 1
    assert guess([(1, -14, -60, 0)] + blocks[1:], grid=WarpMap([[0, 2.0], [400, 202.0]]))[0][0] == 0.0


@pytest.mark.parametrize("blocks", [[(1, -10, -14, 0)], [(3, -10, -60, 0)], [(9, -10, -14, 0)], [(40, -10, -14, 0)], [(20, -120, -120, 0)]])
def test_short_flat_and_silent_songs_dont_break(blocks):
    ps = nosing.guess(song(*blocks), [], GRID.time, GRID.beat)
    assert ps and ps[0]["b"] == 0.0 and all(p["name"] and p["src"] == "energy" for p in ps)


def test_only_songs_with_a_file_get_these_parts(tmp_path, monkeypatch):
    import engine as E
    monkeypatch.setattr(relfiles.E, "STATE", tmp_path)
    monkeypatch.setattr(SF, "DIR", tmp_path / "songformer")
    monkeypatch.setattr(WarpMap, "of", classmethod(lambda cls, s: None))
    monkeypatch.setattr(E, "beats_for", lambda s: ([0.5 * i for i in range(600)], [], ""))
    monkeypatch.setattr(E, "bar_len", lambda s: 4)
    grid = [[0, 0.0], [400, 200.0]]
    for rel in ("A/sung.flac", "A/unsung.flac"):
        SF.save(rel, [(0, 40, "verse"), (40, 100, "chorus")])
    nosing.save("A/unsung.flac", song((8, -20, -60, 0), (24, -10, -14, 1), (16, -18, -60, 0), (24, -10, -14, 1)))
    src = lambda rel: {p["src"] for p in SF.parts_for(Path(rel), rel, markers=grid)}  # noqa: E731
    assert src("A/sung.flac") == {"songformer"} and src("A/unsung.flac") == {"energy"}
    assert SF.parts_for(Path("A/unsung.flac"), "A/unsung.flac") is None  # no warp and no grid: nothing to place them on
    relfiles.moved("A/unsung.flac", "B/new name.flac")  # a renamed song keeps them
    assert nosing.load("B/new name.flac") and nosing.load("A/unsung.flac") is None
