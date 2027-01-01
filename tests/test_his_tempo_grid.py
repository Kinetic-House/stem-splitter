"""The Beach (UMO), Jan 1 2027: the listener heard the tempo jump (0.76 s a beat, then 0.50), Andy set 120 by hand, and the
beats were saved at 180 while his own warp was at 120."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

WARP = [[-32, 0.0522], [0, 16.1925], [48, 40.3731], [136, 84.8844], [275, 153.98], [362, 196.9435]]


def _saved(monkeypatch, heard, bpm, markers):
    got = {}
    monkeypatch.setattr(E, "_nb", lambda: type("N", (), {"first_grid": staticmethod(lambda s: (heard, heard[::4], "TEMPO JUMP"))}))
    monkeypatch.setattr(E, "fill_half", lambda s, b, d, n: (b, d, n))
    monkeypatch.setattr(E, "recount_beats", lambda *a: None)
    monkeypatch.setattr(E, "store_beats", lambda s, b, d, n: got.update(b=np.asarray(b), d=np.asarray(d), n=n))
    E.his_tempo_grid(Path("x.flac"), bpm, {}, {}, np.asarray(heard), 16.1925, markers)
    return got


def test_beats_that_cant_reach_his_tempo_come_from_his_warp(monkeypatch):
    heard = list(np.arange(0.57, 28.0, 0.76)) + list(np.arange(28.4, 197.0, 0.50))
    without = _saved(monkeypatch, heard, 120.0, None)
    got = _saved(monkeypatch, heard, 120.0, WARP)
    bpm = lambda g: 60 / np.median(np.diff(g["b"]))
    assert abs(bpm(without) - 180) < 5  # the fault
    assert abs(bpm(got) - 120) < 2 and got["n"].startswith("tempo x") and "(120.00;" in got["n"]
    assert min(abs(got["d"] - 16.1925)) < 1e-6  # a bar line on his Bar 1


def test_beats_that_fit_his_tempo_stay_the_listeners(monkeypatch):
    heard = list(np.arange(0.19, 197.0, 0.5))
    assert np.allclose(_saved(monkeypatch, heard, 120.0, WARP)["b"], _saved(monkeypatch, heard, 120.0, None)["b"])


def test_a_half_speed_stretch_gives_way_to_his_warp(monkeypatch):
    """Stand Still: right tempo on the whole, but a stretch counted at half speed."""
    heard = np.concatenate([np.arange(0, 60, 0.5), np.arange(60, 100, 1.0), np.arange(100, 200, 0.5)])
    warp = [[-40, 0.0], [360, 200.0]]
    got = {}
    monkeypatch.setattr(E, "beats_for", lambda s: (heard, heard[::4], "one beat level"))
    monkeypatch.setattr(E, "recount_beats", lambda *a: None)
    monkeypatch.setattr(E, "store_beats", lambda s, b, d, n: got.update(b=b, d=d, n=n))
    assert E.beats_from_his_warp(Path("x.flac"), warp, {"drop": 20.0}, {}, 200.0)
    assert np.allclose(np.diff(got["b"]), 0.5) and 20.0 in np.round(got["d"], 6)
    assert E.andy_tempo(got["n"]) is None
    got.clear()
    assert not E.beats_from_his_warp(Path("x.flac"), [[0, 0.0], [120, 60.0]], {"drop": 0.0}, {}, 200.0) and not got


def test_his_warps_beats_run_on_past_its_markers():
    b, d = E.warp_beats([[0, 10.0], [20, 20.0], [20.03125, 20.015625]], 30.0)
    assert abs(b[0]) < 1e-6 and abs(b[-1] - 30) < 1e-6 and len(b) == 61 and 10.0 in np.round(d, 6)


def test_a_left_out_intro_is_no_slip():
    assert not E.lost_count(np.arange(20, 190, 0.5), [[-40, 0.0], [360, 200.0]])
