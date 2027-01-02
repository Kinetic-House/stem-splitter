"""The double check (tools/double_check.py): what looks ready is locked, a clear fault is fixed only when the hits agree, and
Andy's songs are asked about again right before each save."""
import numpy as np
import pytest

from test_run_library import BEATS, LR, lib, marks  # noqa: F401
import double_check as DC
import drift_run as DR

AGREE = {"second": {"beats": BEATS[30:], "downs": BEATS[32::4], "cut": 15.0}}
OTHER = {"second": {"beats": BEATS[30:], "downs": BEATS[33::4], "cut": 15.0}}
OLD = {"sure": True, "agree": 0.95, "why": "", "run": 2}
WARP = {"bar1": 0.5, "bpm": 120.0, "trust": 0.9, "markers": [[0, 0.5], [70, 35.5]], "beats": [80, 0.5, 40.0]}


@pytest.fixture
def dc(lib, monkeypatch):  # noqa: F811
    E, rels, folder = lib
    monkeypatch.setattr(DC, "E", E)
    for r in rels:
        E.save_mark(E.rel_to_path(r), drop=0.5)
    return E, rels, folder


def app(E, r, **kw):
    E._nb().update(E.rel_to_path(r), by="app", why="library run", **kw)


def heard(monkeypatch, E, second, hits=BEATS):
    """Stand in for the listening: the second listen, and a band that plays on `hits`."""
    import hits as H
    import scan_score
    h = [float(x) for x in hits]
    monkeypatch.setattr(E, "sure_listen", lambda *a, **k: dict(second))
    monkeypatch.setattr(scan_score, "firsts_of", lambda *a: {"drm": h[0], "ton": h[0]})
    monkeypatch.setattr(H, "song_hits", lambda *a, **k: {"ful": h, "drm": h, "ton": h, "vox": []})
    monkeypatch.setattr(H, "for_warp", lambda song, sh: (sh, h))
    monkeypatch.setattr(DR, "kicks_and_snares", lambda song: h)
    monkeypatch.setattr(DR, "hear", lambda rel, one, grid: {"b": [float(x) for x in grid[0]], "hits": {"ful": h, "drm": h, "ton": h, "vox": []},
                                                           "bar1": one, "dur": 41.0, "fills": [], "loose": False, "drm_all": h})


def test_what_is_taken_and_what_is_locked(dc, monkeypatch):
    E, rels, _ = dc
    app(E, rels[0], scan_sure=OLD, scan_warp=WARP)                 # ready
    app(E, rels[1], scan_sure=OLD, scan_warp=WARP, drop=0.1)       # Romeo's fault
    app(E, rels[2], scan_warp=WARP)                                # warped, never heard twice
    E.save_mark(E.rel_to_path(rels[3]), locked=True, confirmed=True)
    import testruns
    monkeypatch.setattr(testruns, "_read", lambda: {"runs": [{"id": 1, "rels": [rels[4]]}]})  # an old round he never worked on
    hands = DC.Hands(hold=[rels[5]])
    take, locked = DC.sorted_songs(rels, hands)
    assert take == {rels[1]: "move", rels[4]: "full", rels[2]: "number", rels[5]: "number"} and list(take)[0] == rels[1]
    assert locked == {"had its second listen": 1, "Andy's": 1}
    assert DC.Hands(skip=[E.rel_to_path(rels[1]).stem]).why_not(rels[1]) == "left out by name"


def test_a_song_in_three_is_locked_even_with_the_fault(dc):
    E, rels, _ = dc
    app(E, rels[0], scan_sure=OLD, drop=0.1, time_scan="3/4")
    assert DC.Hands().why_not(rels[0]) == "hard: in 3"


def test_bar_1_moves_onto_the_first_counted_bar(dc, monkeypatch):
    E, rels, folder = dc
    app(E, rels[0], scan_sure=OLD, scan_warp=WARP, drop=0.1)
    before = marks(E, rels[0])
    heard(monkeypatch, E, AGREE)
    hands = DC.Hands()
    rep = LR.run(rels[:1], hands, folder, None, None, True, listen=lambda r: DC.hear(r, "move"), say=lambda s: None)
    m = marks(E, rels[0])
    assert rep["errors"] == [] and m["drop"] == 0.5 and m["scan_warp"]["bar1"] == 0.5 and m["scan_warp"]["markers"] == []
    assert E.unsure_word(m) == DC.MOVED and not m.get("locked")
    LR.undo(folder, write=True, say=lambda s: None)
    assert marks(E, rels[0]) == before


def test_bar_1_stays_when_nothing_sounds_there(dc, monkeypatch):
    E, rels, folder = dc
    app(E, rels[0], scan_sure=OLD, scan_warp=WARP, drop=0.1)
    before = marks(E, rels[0])
    heard(monkeypatch, E, AGREE, hits=[b + 0.2 for b in BEATS])
    LR.run(rels[:1], DC.Hands(), folder, None, None, True, listen=lambda r: DC.hear(r, "move"), say=lambda s: None)
    assert marks(E, rels[0]) == before


def test_a_number_changes_nothing_else(dc, monkeypatch):
    E, rels, folder = dc
    app(E, rels[0], scan_warp=WARP)
    before = marks(E, rels[0])
    heard(monkeypatch, E, AGREE)
    LR.run(rels[:1], DC.Hands(), folder, None, None, True, listen=lambda r: DC.hear(r, "number"), say=lambda s: None)
    m = marks(E, rels[0])
    assert m.pop("scan_sure")["agree"] == 1.0 and m == before and E.unsure_word({**m, "scan_sure": {"sure": False, "why": DR.MOVES}})


def test_a_steady_song_gets_its_percent_and_keeps_its_bar_1(dc, monkeypatch):
    E, rels, _ = dc
    heard(monkeypatch, E, AGREE)
    got = DC.hear(rels[0], "full")
    assert got["sure"]["sure"] and "drop" not in got["fields"] and got["fields"]["scan_warp"]["markers"] == []
    heard(monkeypatch, E, OTHER)
    got = DC.hear(rels[0], "full")
    assert not got["sure"]["sure"] and "different beats" in got["sure"]["why"] and "drop" not in got["fields"]


def test_two_tempos_change_nothing_but_the_mark(dc, monkeypatch):
    E, rels, _ = dc
    slow = list(np.arange(15, 40, 0.75))
    heard(monkeypatch, E, {"second": {"beats": slow, "downs": slow[::4], "cut": 15.0}})
    assert list(DC.hear(rels[0], "full")["fields"]) == ["scan_sure"]


def test_a_song_he_sets_meanwhile_is_his(dc, monkeypatch):
    E, rels, folder = dc
    heard(monkeypatch, E, AGREE)
    hands = DC.Hands()

    def listen(r):
        got = DC.hear(r, "full")
        E._nb().update(E.rel_to_path(r), by="andy", why="set", locked=True, confirmed=True, drop=1.5)
        return got
    rep = LR.run(rels[:1], hands, folder, None, None, True, listen=listen, say=lambda s: None)
    assert rep["left alone"] == {"Andy's": 1} and marks(E, rels[0])["drop"] == 1.5 and "scan_sure" not in marks(E, rels[0])


def test_a_warp_file_that_cant_be_read_locks_the_song(dc, monkeypatch):
    E, rels, _ = dc
    assert DC.Hands().sort(rels[0])[0] == "full"
    monkeypatch.setattr(E, "read_asd", lambda p: {"error": "asdtool missing"})
    assert DC.Hands().sort(rels[0]) == (None, "its warp file can't be read")


def test_an_old_undo_alone_can_be_opened_by_name(dc, monkeypatch):
    E, rels, _ = dc
    r, log = rels[0], [{"by": "andy", "at": "2026-12-14T10:00:00", "why": "undo to before change 3 (x)"}]
    nb, real = E._nb(), E._nb().history
    monkeypatch.setattr(nb, "history", lambda song: log if song == E.rel_to_path(r) else real(song))
    assert DC.Hands().sort(r) == (None, "Andy's")                  # not named: locked
    assert DC.Hands(also=[r]).sort(r)[0] == "full"
    for new in ({"why": "undo to before change 9 (x)"}, {"why": "my_markers"}):  # he worked on it since
        log.append({"by": "andy", "at": "2027-01-02T01:00:00", **new})
        assert DC.Hands(also=[r]).sort(r) == (None, "Andy's")
        log.pop()
    E.save_mark(E.rel_to_path(r), confirmed=True)
    assert DC.Hands(also=[r]).sort(r) == (None, "Andy's")


def test_writing_refuses_the_bar_1_moves(dc):
    with pytest.raises(SystemExit):
        DC.main(["run", "--write"])


def test_only_takes_several_modes(dc, monkeypatch, capsys):
    E, rels, _ = dc
    monkeypatch.setattr(DC.Hands, "sort", lambda self, r: (("move", "full", "number")[rels.index(r) % 3], None))
    monkeypatch.setattr(E, "songs_under", lambda *_: rels)
    DC.main(["plan", "--only", "full", "number"])
    out = capsys.readouterr().out
    assert '"full"' in out and '"number"' in out and '"move"' not in out
