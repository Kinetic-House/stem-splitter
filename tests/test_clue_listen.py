"""tools/clue_listen.py on made-up sound: a kick on 1 and 3, a snare on 2 and 4, a chord that changes every bar."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import clue_listen as CL  # noqa: E402

SR = 22050


def _song():
    beats = np.arange(16) * 0.5 + 0.5
    n = int(SR * 9.5)
    t = np.arange(n) / SR
    drums, tonal = np.zeros(n, np.float32), np.zeros(n, np.float32)
    rng = np.random.default_rng(1)
    for i, b in enumerate(beats):
        a = int(b * SR)
        env = np.exp(-np.arange(int(0.12 * SR)) / (0.03 * SR)).astype(np.float32)
        if i % 2 == 0:
            drums[a:a + len(env)] += env * np.sin(2 * np.pi * 60 * np.arange(len(env)) / SR).astype(np.float32)
        else:
            drums[a:a + len(env)] += env * rng.standard_normal(len(env)).astype(np.float32) * 0.5
    for bar in range(4):  # a new chord on each 1
        a, z = int(beats[bar * 4] * SR), int((beats[bar * 4] + 2.0) * SR)
        for f in (220.0 * 2 ** (bar * 3 / 12), 330.0 * 2 ** (bar * 3 / 12)):
            tonal[a:z] += 0.3 * np.sin(2 * np.pi * f * t[a:z]).astype(np.float32)
    return beats, drums, tonal


def test_kick_snare_and_chord_fall_where_they_were_put():
    beats, drums, tonal = _song()
    c = CL.clues(beats, drums=(drums, SR), tonal=(tonal, SR))
    kick, crack, chord = np.array(c["kick"]), np.array(c["crack"]), np.array(c["chord"])
    assert kick[0::2].min() > 3 * kick[1::2].max()  # kick on 1 and 3
    assert crack[1::2].min() > 3 * crack[0::2].max()  # snare on 2 and 4
    assert chord[4::4].min() > 0.5 and chord[[1, 2, 3, 5, 6, 7]].max() < 0.1  # the chord changes on each 1
    assert len(c["bass"]) == len(c["level"]) == 16


def test_a_missing_stem_leaves_its_clues_out():
    beats, drums, _ = _song()
    c = CL.clues(beats, drums=(drums, SR))
    assert "kick" in c and "chord" not in c
