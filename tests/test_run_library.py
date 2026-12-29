"""The library run (tools/library_run.py): only untouched songs, notebook only, inside its time, and undone in one step."""
import json
import sys
from pathlib import Path

import pytest

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R / "app"), str(R / "tests"), str(R / "tools")]
import library_run as LR  # noqa: E402
from test_learner import setup  # noqa: E402
from test_notebook import song_audio, write  # noqa: E402

BEATS = [round(0.5 + 0.5 * i, 4) for i in range(80)]
SURE = {"sure": {"sure": True, "agree": 0.95, "why": None, "moved": 0}, "bar1": 2.5, "errors": [], "secs": {}, "chords": True,
        "warp": {"bar1": 2.5, "bpm": 120.0, "trust": 0.97, "markers": [[-5, 0.0], [0, 2.5], [70, 37.5]], "beats": [80, 0.5, 40.0]}}
UNSURE = {"sure": {"sure": False, "agree": 0.3, "why": "two tempos", "moved": 0}, "bar1": 1.0, "errors": [], "secs": {}}


@pytest.fixture
def lib(tmp_path, monkeypatch):
    root, nb, E, _ = setup(tmp_path, monkeypatch)
    monkeypatch.setattr(LR, "E", E)
    rels = []
    for i in range(6):
        s = write(root / "Motown" / f"Artist - Song {i}.flac", song_audio(i + 1))
        for t in ("drm", "ton"):
            write(root / "Motown" / f"{t} {i}.flac", song_audio(20 + i))
        rels.append(E.path_to_rel(s))
        E._nb().set_grid(s, BEATS, BEATS[::4], "tempo ok (120)", model="md_beat_this run1")
        E.save_mark(s, drop=1.0, notes="kept")
    E._save_tray([{"rel": r, "name": r, "st": "done", "flags": [], "steps": {}} for r in rels])
    monkeypatch.setattr(E, "songs_under", lambda *a, **k: rels)
    monkeypatch.setattr(E, "stem_path", lambda s, t: Path(s).with_name(f"{t} {Path(s).stem[-1]}.flac") if t != "vox" else None)
    monkeypatch.setattr(E, "silent_stems", lambda s: [])
    monkeypatch.setattr(LR, "free_memory", lambda: 60)
    monkeypatch.setattr(LR, "idle_seconds", lambda: 9999)
    import testruns
    import train
    monkeypatch.setattr(train, "_read", lambda: {"songs": {}})
    monkeypatch.setattr(testruns, "_read", lambda: {"runs": []})
    return E, rels, tmp_path / "run"


def marks(E, r):
    return E.mark_of(E.rel_to_path(r))


def test_only_untouched_songs(lib, monkeypatch):
    E, rels, _ = lib
    p = [E.rel_to_path(r) for r in rels]
    E.save_mark(p[0], locked=True, confirmed=True)
    monkeypatch.setattr(E, "_checked", lambda: {rels[1]: {0}})
    E._nb().update(p[2], by="andy", why="notes", notes="his")
    E._nb().set_grid(p[3], BEATS, BEATS[::4], "TEMPO JUMP: the beat changes", model="md_beat_this run1")
    import testruns
    monkeypatch.setattr(testruns, "_read", lambda: {"runs": [{"id": 1, "rels": [rels[4]]}]})
    got, left = LR.choose(rels, LR.Hands())
    assert got == [rels[5]]
    assert left == {"Andy's": 3, "hard: tempo jump or odd tempo": 1, "in a Check round": 1}


def test_pressing_scan_is_not_an_edit(lib):
    E, rels, _ = lib
    p = E.rel_to_path(rels[0])
    E._nb().forget_grid(p, by="andy")
    E._nb().set_grid(p, BEATS, BEATS[::4], "tempo ok (120)", by="andy", why="rescan", model="md_beat_this run1")
    assert LR.Hands().why_not(rels[0]) is None
    E._nb().update(p, by="andy", why="chord_sum", chord_sum="x")
    assert LR.Hands().why_not(rels[0]) == "Andy's"


def test_a_saved_warp_is_left_alone(lib, monkeypatch):
    E, rels, _ = lib
    monkeypatch.setattr(E, "has_warp", lambda s: s == E.rel_to_path(rels[0]))
    assert rels[0] not in LR.choose(rels, LR.Hands())[0]


def test_writes_undoes_and_touches_nothing_else(lib):
    E, rels, folder = lib
    before = {r: marks(E, r) for r in rels}
    ans = {rels[0]: SURE, rels[1]: UNSURE, rels[2]: {**SURE, "warp": {**SURE["warp"], "markers": []}}}
    rep = LR.run(rels[:3], LR.Hands(), folder, None, None, True, listen=ans.get, say=lambda s: None)
    assert (rep["sure"], rep["unsure"], rep["no markers"], rep["errors"], rep["other notebooks changed"]) == (1, 1, 1, [], [])
    a, b, c = (marks(E, r) for r in rels[:3])
    assert a["scan_warp"] == SURE["warp"] and a["drop"] == 2.5 and a["scan_sure"]["sure"] and a["notes"] == "kept" and not a.get("locked")
    assert E.unsure_word(a) is None and E.unsure_word(b) == "two tempos" and "no warp markers" in E.unsure_word(c)
    assert b["drop"] == 1.0 and "scan_warp" not in b
    assert not list(E.ROOT.rglob("*.asd"))
    assert [marks(E, r) for r in rels[3:]] == [before[r] for r in rels[3:]]
    assert not set(LR.choose(rels, LR.Hands())[0]) & set(rels[:3])  # not taken twice
    E._nb().update(E.rel_to_path(rels[2]), by="andy", why="notes", notes="his")  # he works on one of them
    assert LR.undo(folder, write=True, say=lambda s: None) == {"back": [rels[1], rels[0]], "left": [rels[2]]}
    assert [marks(E, r) for r in rels[:2]] == [before[r] for r in rels[:2]] and marks(E, rels[2])["notes"] == "his"


def test_close_calls_of_the_first_run_are_heard_once_more(lib):
    E, rels, folder = lib
    for r, why in zip(rels, ("two listens heard two tempos (100 and 103)", "two listens heard two tempos (88 and 176)", "two listens put the 1 on different beats")):
        E._nb().update(E.rel_to_path(r), by="app", why="library run", scan_sure={"sure": False, "agree": 0.9, "why": why, "run": 1})
    h = LR.Hands()
    assert [h.why_not(r) for r in rels[:4]] == [None, "done by a run", "done by a run", None]
    second = {"cut": 15.0, "beats": [15.0, 15.5], "downs": [15.0]}
    LR.run(rels[:1], h, folder, None, None, True, say=lambda s: None,
           listen=lambda r: {**UNSURE, "sure": {**UNSURE["sure"], "why": "two listens heard two tempos (100 and 104)"}, "second": second})
    assert LR.Hands().why_not(rels[0]) == "done by a run"  # once, not every night
    assert json.loads((folder / "second.jsonl").read_text()) == {"rel": rels[0], **second}


def test_a_new_grid_is_undone_too(lib):
    E, rels, folder = lib
    twice = [x / 2 for x in range(160)]
    LR.run(rels[:1], LR.Hands(), folder, None, None, True, listen=lambda r: {**SURE, "grid": {"b": twice, "d": twice[::4], "note": "doubled"}}, say=lambda s: None)
    assert len(E._nb().grid(E.rel_to_path(rels[0]))[0]) == 160
    LR.undo(folder, write=True, say=lambda s: None)
    assert E._nb().grid(E.rel_to_path(rels[0]))[0].tolist() == BEATS


def test_he_opens_it_while_it_is_heard(lib):
    E, rels, folder = lib

    def listen(r):
        E._nb().update(E.rel_to_path(r), by="andy", why="notes", notes="his")
        return SURE
    rep = LR.run(rels[:1], LR.Hands(), folder, None, None, True, listen=listen, say=lambda s: None)
    assert rep["songs"] == 0 and rep["left alone"] == {"Andy's": 1} and "scan_warp" not in marks(E, rels[0])


def test_dry_run_writes_nothing(lib):
    E, rels, folder = lib
    before = [marks(E, r) for r in rels]
    assert LR.run(rels, LR.Hands(), folder, None, 2, False, listen=lambda r: SURE, say=lambda s: None)["songs"] == 2
    assert [marks(E, r) for r in rels] == before


def test_ends_inside_its_time(lib, monkeypatch):
    E, rels, folder = lib
    now = [1000.0]
    monkeypatch.setattr(LR.time, "time", lambda: now[0])

    def listen(r):
        now[0] += 50
        return UNSURE
    rep = LR.run(rels, LR.Hands(), folder, 3, None, False, listen=listen, say=lambda s: None)
    assert rep["ended"] == "time is up" and rep["songs"] == 3 and now[0] - 1000 <= 180


def test_stops(lib, monkeypatch):
    E, rels, folder = lib

    def listen(r):
        (folder / "STOP").touch()
        return SURE
    assert LR.run(rels, LR.Hands(), folder, None, None, False, listen=listen, say=lambda s: None)["ended"] == "stopped by hand"
    (folder / "STOP").unlink()
    monkeypatch.setattr(LR, "free_memory", lambda: 15)
    assert "15% of the memory" in LR.run(rels, LR.Hands(), folder, None, None, False, listen=listen, say=lambda s: None)["ended"]


def test_waits_while_he_uses_the_mac(lib, monkeypatch):
    _, _, folder = lib
    idle, said = iter([5, 5, 500]), []
    monkeypatch.setattr(LR, "idle_seconds", lambda: next(idle))
    monkeypatch.setattr(LR.time, "sleep", lambda s: None)
    assert LR.wait_or_stop(folder, None, said.append) is None and said == ["waiting: the Mac is in use"]


def test_a_bad_song_does_not_end_the_run(lib):
    E, rels, folder = lib

    def listen(r):
        if r == rels[0]:
            raise RuntimeError("no listener")
        return UNSURE
    rep = LR.run(rels[:3], LR.Hands(), folder, None, None, True, listen=listen, say=lambda s: None)
    assert rep["songs"] == 2 and rep["errors"] == [[rels[0], "RuntimeError: no listener"]]
    assert json.loads((folder / "report.json").read_text())["songs"] == 2


def test_hear_puts_scans_own_pieces_together(lib, monkeypatch):
    """hear() on real click audio; only the two trained listeners (second listen, chords) are stood in for."""
    import numpy as np
    import soundfile as sf
    E, rels, folder = lib
    song, sr = E.rel_to_path(rels[0]), 44100
    y = np.zeros(int(sr * 41.0), "float32")
    n = np.exp(-np.arange(2000) / 200) * np.random.default_rng(1).normal(size=2000) * 0.5
    for t in BEATS[1:]:
        y[int(t * sr):int(t * sr) + 2000] += n[:max(0, len(y) - int(t * sr))].astype("float32")
    for f in (song, E.stem_path(song, "drm"), E.stem_path(song, "ton")):
        sf.write(f, np.stack([y, y], 1), sr)
    E._nb().set_grid(song, BEATS, BEATS[::4], "tempo ok (120)", model="md_beat_this run1")
    monkeypatch.setattr(E, "sure_listen", lambda s, b, firsts=None: {"second": {"beats": BEATS[30:], "downs": BEATS[32::4], "cut": 15.0}})
    monkeypatch.setattr(E, "_chord_frames", lambda *a, **k: None)
    got = LR.hear(rels[0])
    assert got["errors"] == [] and got["sure"]["sure"], got
    assert got["second"] == {"cut": 15.0, "beats": BEATS[30:], "downs": BEATS[32::4]}
    w = got["warp"]
    assert abs(w["bpm"] - 120) < 0.1 and w["trust"] > 0.9 and w["beats"] == [80, 0.5, 40.0]
    from warpmap import WarpMap
    m = WarpMap(w["markers"])
    at = [m.beat(t) for t in BEATS if t >= w["bar1"]]
    assert max(abs(x - round(x)) for x in at) < 0.05 and round(at[-1]) - round(at[0]) == len(at) - 1
    monkeypatch.setattr(E, "sure_listen", lambda s, b, firsts=None: {"second_error": "no model"})
    with pytest.raises(RuntimeError):
        LR.hear(rels[0])
