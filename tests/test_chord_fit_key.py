"""Andy 23:23 UTC Dec 23: Keysh unsure + chords that don't fit its key -> the key the chords fit; his picks never change."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import keys  # noqa: E402

G_BARS = ["G", "C", "D", "G", "Em", "C", "D", "G"] * 3  # a plain G major song


def _d(key, conf):
    return keys.decide("", {"key": key, "conf": conf, "runner_up": "G"})


def test_unsure_keysh_with_chords_that_dont_fit_switches():
    d = keys.chord_fit(_d("F", 0.41), G_BARS)
    assert d["key"] == "G" and d["unsure"] is False and d["keysh_key"] == "F"
    assert d["fit"]["chords"] >= keys.FIT_GOOD and "chords fit G" in d["why"]


def test_a_sure_keysh_or_fitting_chords_stay():
    sure = _d("F", 0.8)
    assert keys.chord_fit(sure, G_BARS) is sure
    fits = _d("G", 0.4)
    assert keys.chord_fit(fits, G_BARS) is fits and fits["unsure"]  # still unsure: Andy picks
    few = _d("F", 0.4)
    assert keys.chord_fit(few, G_BARS[:5]) is few  # too few chords to say
