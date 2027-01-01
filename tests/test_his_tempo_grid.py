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
