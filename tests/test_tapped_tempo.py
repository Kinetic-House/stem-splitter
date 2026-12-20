"""Andy 23:24 Dec 20: "instead of using the bpm in filename can we tap in what the tempo is?" A tempo he set by hand
(the grid note "tempo x… by Andy (N; …)") outranks the file name's BPM for picking Beat This's half/double time."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "tools"))
import engine as E  # noqa: E402


class _NB:
    def __init__(self, note):
        self.note = note

    def grid(self, song):
        return (np.arange(10.0), np.arange(0, 10.0, 4), self.note) if self.note is not None else None


def _with(note, fn, monkeypatch):
    monkeypatch.setattr(E, "_nb", lambda: _NB(note))
    return fn()


def test_his_tempo_outranks_the_name(monkeypatch):
    s = Path("/x/Em - 132.54 - The Who - Behind Blue Eyes.flac")
    assert _with("tempo x2 by Andy (137.00; was tempo ok)", lambda: E.song_bpm(s), monkeypatch) == 137.0


def test_name_when_he_set_none(monkeypatch):
    s = Path("/x/Em - 132.54 - The Who - Behind Blue Eyes.flac")
    assert _with("tempo ok (66.2, name 132.54)", lambda: E.song_bpm(s), monkeypatch) == 132.54
    assert _with(None, lambda: E.song_bpm(Path("/x/118_A#m Artist - Song.flac")), monkeypatch) == 118.0
    assert _with(None, lambda: E.song_bpm(Path("/x/Artist - Song.flac")), monkeypatch) is None


def test_beat_this_octave_pick_hears_his_tempo(monkeypatch):
    fp = E._fp()
    s = "/x/Em - 132.54 - The Who - Behind Blue Eyes.flac"
    monkeypatch.setattr(E, "_nb", lambda: _NB("tempo x0.5 by Andy (66.00; was tempo ok)"))
    assert fp.name_bpm(s) == 66.0
    monkeypatch.setattr(E, "_nb", lambda: _NB(None))
    assert fp.name_bpm(s) == 132.54
