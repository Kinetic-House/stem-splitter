"""Andy card 06:50 UTC Dec 23: new downloads Mixed In Key hasn't read are scanned with Keysh's key (no question);
Mixed In Key's wins once it is there."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import keys  # noqa: E402


def test_no_mik_uses_keysh_without_asking():
    d = keys.decide("", {"key": "Am", "runner_up": "C", "confidence": 0.8})
    assert d["key"] == "Am" and not d["unsure"]


def test_mik_wins_when_there():
    d = keys.decide("Am", {"key": "C", "runner_up": "Am", "confidence": 0.8})
    assert d["key"] == "Am"
