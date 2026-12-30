"""A re-track from Bar 1 and a later 1 never lands on a quarter of the song's tempo (Love and Happiness, a Set song, Dec 30
2026: 100 BPM became 21.8 at Set, and 60 markers became 17)."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import feel  # noqa: E402


@pytest.mark.parametrize("new, kept", [(100, True), (50, True), (200, True), (95, True), (21.8, False), (400, False)])
def test_only_a_believable_tempo_is_stored(monkeypatch, new, kept):
    old, got = np.arange(0, 60, 0.6), []
    monkeypatch.setattr(E, "beats_for", lambda s: (old, old[::4], "x"))
    monkeypatch.setattr(E, "stem_path", lambda s, t: None)
    monkeypatch.setattr(E, "_log", lambda *a: None)
    monkeypatch.setattr(E, "store_beats", lambda *a: got.append(a))
    b = np.arange(0, 60, 60 / new)
    monkeypatch.setattr(feel, "fit_marks", lambda *a, **k: (b, b[::4], "re-tracked"))
    out = E.refit_from_anchor(Path("x.flac"), 0.6, [32, 19.8])
    assert (out == "re-tracked", len(got) == 1) == (kept, kept)
