"""The timing scoreboard (tools/timing_board.py): his answers vs a listener's, by kind of song."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import timing_board as TB  # noqa: E402


def song(rel="A/x.flac", bpm=120.0, drop=2.0, drm=2.0, ton=2.0, dur=120.0, markers=None):
    b = np.arange(drop, dur, 60 / bpm)
    f = {k: v for k, v in (("drm", drm), ("ton", ton)) if v is not None}
    return {"rel": rel, "his_tempo_note": bpm, "his_drop": drop, "firsts": f, "dur": dur,
            "beats": b.tolist(), "downs": b[::4].tolist(), "scan_bar1_now": drop, "asd_markers": markers or []}


def test_right_answer_scores_everything():
    r = song()
    s = TB.score(r, r["beats"], r["downs"], r["scan_bar1_now"])
    assert s == {"tempo": "ok", "one": True, "exact": True, "f": 1.0}


def test_half_time_is_its_own_column_and_a_bar_late_is_still_a_real_one():
    r = song()
    b = np.asarray(r["beats"])
    assert TB.score(r, b[::2], b[::8], 2.0)["tempo"] == "half-double"
    late = TB.score(r, b, b[::4], 2.0 + 4 * 0.5)  # one bar after his
    assert late["one"] is True and late["exact"] is False
    off = TB.score(r, b, b[1::4], 2.0 + 0.5)  # on his beat 2
    assert off["one"] is False and off["exact"] is False


def test_his_grid_follows_his_warp_markers():
    # he pinned bar 3 (beat 8) late: the band slowed, so a 1 there is real though a straight grid says it is not
    r = song(markers=[[0, 2.0], [8, 6.4], [16, 10.4]])
    assert abs(TB.his_beat(r, 6.4) - 8) < 1e-6
    assert TB.score(r, r["beats"], r["downs"], 6.4)["one"] is True
    assert TB.score(song(), r["beats"], r["downs"], 6.4)["one"] is False


def test_kinds():
    assert TB.kind_of(song(drm=None)) == "no drums"
    assert TB.kind_of(song(), {"spill": True}) == "soft drums"
    assert TB.kind_of(song(drop=12.0, ton=1.0, drm=12.0)) == "long intro"
    assert TB.kind_of(song()) == "drums"
    r = song()
    r["downs"] = r["beats"][::3]
    assert TB.kind_of(r) == "in 3"
    r = song()
    b = np.r_[np.arange(2, 60, 0.5), np.arange(60, 120, 0.6)]
    r["beats"] = b.tolist()
    assert TB.kind_of(r) == "tempo moves"


def test_freeze_is_stable_and_spread():
    rows = [song(f"A/{i}.flac", drm=None if i % 2 else 2.0) for i in range(30)]
    a, b = TB.freeze(rows, 10), TB.freeze(list(reversed(rows)), 10)
    assert a == b and len(a) == 10
    kinds = [TB.kind_of(next(r for r in rows if r["rel"] == x)) for x in a]
    assert kinds.count("no drums") == 5 and kinds.count("drums") == 5


def test_vote_picks_the_listener_the_others_agree_with_and_folds_octaves():
    r = song()
    good = {"beats": r["beats"], "downs": r["downs"], "bar1": 2.0}
    dbl = np.sort(np.r_[r["beats"], np.asarray(r["beats"]) + 0.25])
    cands = {"full raw": {"beats": (np.asarray(r["beats"]) + 0.2).tolist(), "downs": [], "bar1": 2.2},
             "drums": good, "tonal": {"beats": dbl.tolist(), "downs": [], "bar1": 2.0}}
    v = TB.vote(cands, base="full raw")
    assert v["pick"] in ("drums", "tonal") and v["agree"] > 0.4
    assert TB.agreement({"a": good, "b": good}) == 1.0
    assert TB.agreement({"a": good, "b": cands["full raw"]}) < 0.1


def test_board_counts_by_kind_and_a_missing_answer_is_a_miss():
    rows = [song("A/1.flac"), song("A/2.flac", drm=None)]
    cands, extras = TB.candidates(rows, {"A/1.flac": {"spill": False, "drm": {"beats": rows[0]["beats"], "downs": rows[0]["downs"], "bar1": 2.0}}})
    bd = TB.board(rows, cands, extras)
    assert bd["scan"]["all"] == {"n": 2, "tempo": 2, "half_double": 0, "one": 2, "exact": 2, "f": 1.0, "first_one": 2, "why": {}}
    assert bd["drums"]["no drums"]["why"] == {"no answer": 1}
    assert bd["drums"]["all"]["n"] == 2 and bd["drums"]["all"]["one"] == 1 and bd["drums"]["no drums"]["tempo"] == 0
    assert "no drums (1 songs)" in TB.table(bd)


def test_a_bar1_before_his_in_a_loose_intro_is_judged_from_his_bar1_on():
    # he set Bar 1 at the groove (10 s) under the old rule; the intro before it runs a little slow, so a 1 at the first
    # note is not whole bars back on his straight grid, yet the listener's bar lines from 10 s on are his
    r = song(drop=10.0, ton=1.0, drm=10.0)
    intro = 10.0 - np.arange(16, 0, -1) * 0.53
    b = np.r_[intro, r["beats"]]
    s = TB.score(r, b, b[::4], float(intro[0]))
    assert s["one"] is True and s["exact"] is False
    assert TB.score(r, b, b[1::4], float(intro[1]))["one"] is False


def test_why_names_the_cause_of_a_miss():
    r = song()
    b = np.asarray(r["beats"])
    assert TB.why(r, b, b[::4], 2.0) is None
    assert TB.why(r, b, b[1::4], 2.5) == "wrong beat"
    assert TB.why(r, b[::2], b[::8], 2.0) is None  # half time: its bars still start on his 1s (tempo says the rest)
    off = np.arange(2.0, 120, 0.56)
    assert TB.why(r, off, off[::4], 2.0) == "tempo"
    assert TB.first_one(r, b, 2.0) and not TB.first_one(r, b, 2.5)


def test_a_tempo_under_the_fence_is_read_at_double_time():
    row = {"his_tempo_note": 40.0, "his_tempo_asd": 40.0, "his_drop": 1.0, "asd_markers": [[0.0, 1.0], [4.0, 7.0]]}
    got = TB.fenced(row)
    assert got["his_tempo_note"] == 80.0 and got["asd_markers"] == [[0.0, 1.0], [8.0, 7.0]]
    assert abs(TB.his_beat(got, 2.5) - 2.0) < 1e-6  # one of his old beats is two now
    assert TB.fenced({"his_tempo_note": 190.0}) == {"his_tempo_note": 190.0}  # Lazy stays
