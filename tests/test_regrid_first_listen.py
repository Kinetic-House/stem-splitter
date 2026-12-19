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


def test_recount_keeps_the_section_on_its_moment():
    old = np.arange(0, 60, 0.5)  # 120 BPM
    new = np.arange(0, 60, 1.5)  # a third as fast
    f = {}
    E.recount_beats(f, {"section": [-6.0, 6.0], "intro_beat": -12.0, "intro_time": 3.0}, old, new, 9.0)
    assert f["section"] == [-2.0, 6.0] and f["intro_beat"] == -4.0
    g = {}
    E.recount_beats(g, {"section": [-6.0, 6.0]}, old, old, 9.0)
    assert g["section"] == [-6.0, 6.0]  # same beats: nothing slips, however often


def test_a_doubled_or_app_set_tempo_is_kept():
    first = np.arange(0, 100, 60 / 71)
    assert abs(E.kept_ratio_tempo(np.arange(0, 100, 60 / 143), first, 5.0) - 143) < 0.5
    assert E.kept_ratio_tempo(np.arange(0, 100, 60 / 134), np.arange(0, 100, 60 / 126), 5.0) is None  # He's Mine: drifted, not kept
    assert E.andy_tempo("tempo ×2 by Andy (250.00; was Beat This 125)") == 250.0


def test_double_splits_every_tracked_beat():
    d = json.loads(DATA.read_text())
    raw = np.asarray(d["raw_beats"], float)
    q = E.faster_ratio(raw, 2 * 127.5, d["bar1"])
    assert q == 2
    fb = E.ratio_beats(raw, q, d["bar1"])
    assert max(float(np.min(abs(fb - x))) for x in raw[1:]) < 0.06  # every first-listen beat sits on a grid line (Bar 1 is 30 ms off its beat)
    assert E.faster_ratio(raw, 65, d["bar1"]) is None  # slower: the walk (tempo_beats) as before
