"""Andy Dec 19 (He's Mine): Regrid built on a grid re-tracked from old marks (134 slowing to 107) instead of the
tracker's own beats (126-131), so bar 2 was already 0.13 s early. The grid now starts from the first listen."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402

DATA = Path(__file__).parent / "data" / "hes_mine_regular_beats.json"


def test_tapped_tempo_on_first_listen_beats_follows_the_song():
    d = json.loads(DATA.read_text())
    raw = np.asarray(d["raw_beats"], float)
    fb = E.tempo_beats(raw, float(d["tempo"]), d["bar1"])
    inside = raw[(raw > d["bar1"]) & (raw < raw[-1] - 2)]
    off = [float(np.min(abs(fb - x))) for x in inside]
    assert np.median(off) < 0.02 and np.percentile(off, 95) < 0.05
    bad = E.tempo_beats(np.asarray(d["saved_beats"], float), float(d["tempo"]), d["bar1"])  # what it did before
    k = int(np.argmin(abs(bad - d["bar1"])))
    assert abs(bad[k + 4] - raw[int(np.argmin(abs(raw - d["bar1"]))) + 4]) > 0.1  # bar 2 was off on the old grid


def test_andy_tempo_from_note():
    assert E.andy_tempo("tempo x0.333 by Andy (65.00; was Beat This 195)") == 65.0
    assert E.andy_tempo("Beat This 120") is None
