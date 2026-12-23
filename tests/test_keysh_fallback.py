"""Andy Dec 23 20:28 UTC ("ok lets just use Keysh"): Keysh is the only key finder. Mixed In Key's key no longer
wins or raises a question; only a shaky Keysh (under 0.5) asks Andy."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import keys  # noqa: E402


def test_no_mik_uses_keysh_without_asking():
    d = keys.decide("", {"key": "Am", "runner_up": "C", "conf": 0.8})
    assert d["key"] == "Am" and not d["unsure"]


def test_keysh_wins_over_mik():
    d = keys.decide("Am", {"key": "F#m", "runner_up": "Am", "conf": 0.8})
    assert d["key"] == "F#m" and not d["unsure"]


def test_clash_with_mik_no_longer_asks():
    d = keys.decide("A", {"key": "Am", "runner_up": "C", "conf": 0.9})
    assert d["key"] == "Am" and not d["unsure"]


def test_low_confidence_asks():
    d = keys.decide("F#m", {"key": "C", "runner_up": "G", "conf": 0.42})
    assert d["key"] == "C" and d["unsure"]
    assert keys.flag(d)[0].startswith("key: Keysh unsure (0.42): C or G?")
    labels = [o["label"] for o in d["options"]]
    assert labels[0] == "Keysh" and "old Mixed In Key" in labels


def test_old_confidence_name_still_read():
    assert keys.decide("", {"key": "C", "runner_up": "G", "confidence": 0.3})["unsure"]


def test_key_used_prefers_mark_then_name(monkeypatch):
    import engine as E
    monkeypatch.setattr(E, "song_key", lambda s: "Am")
    assert E.key_used(Path("x.flac"), {"key": "F#m"}) == "F#m"  # Keysh's (or Andy's pick) wins
    assert E.key_used(Path("x.flac"), {}) == "Am"  # old name key only until Keysh reads the song


def test_keysh_flats_spelled_sharp():
    d = keys.decide("", {"key": "Bb", "runner_up": "Ebm", "conf": 0.3})
    assert d["key"] == "A#" and "A# or D#m?" in d["why"]
