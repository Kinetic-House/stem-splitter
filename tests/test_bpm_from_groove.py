import sys, pathlib
import numpy as np
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import engine as E
import format_proof as fp


def test_free_intro_does_not_change_the_tempo():
    intro = np.cumsum(np.full(16, 0.8))  # a free intro at 75
    groove = intro[-1] + 0.5 + np.arange(64) * 0.5  # the Groove at 120
    b = np.r_[intro, groove]
    assert abs(fp.fit_tempo(E.from_groove(b, drop=groove[0])) - 120) < 0.01
    assert abs(fp.fit_tempo(b) - 120) > 0.5  # the old way: the intro pulled it
    nb, nd = E.from_groove(b, groove[::4], drop=groove[0])
    assert nb[0] == groove[0] and len(nd) == 16
    assert len(E.from_groove(b, drop=None)) == len(b)
