"""Andy 2026-12-26 "add-on + top 2": a small layer on Keysh's scores fixes major vs minor, clears Unsure only when it
is 90%+ sure of the key in use, and Check's key options lead with its top 2."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
keysh = pytest.importorskip("keysh")
import keys  # noqa: E402
import keysh_addon  # noqa: E402

FX = Path(__file__).resolve().parents[1] / "tools" / "keysh_addon" / "keysh_addon_fixture.json"


def test_predict_matches_the_fitted_model():
    for f in json.loads(FX.read_text()):
        p = keysh_addon.predict(f["song"], f["open"], f["close"], f.get("notes"))
        assert abs(p.sum() - 1) < 1e-9
        assert np.abs(p - np.array(f["expected"])).max() < 1e-7
        assert keysh.SHORT[int(p.argmax())] == f["pick"]


def test_addon_fixes_major_vs_minor():
    d = keys.decide("", {"key": "C", "conf": 0.42, "runner_up": "G", "addon": {"key": "Am", "p": 0.6, "runner_up": "C", "runner_up_p": 0.3}})
    assert d["key"] == "Am" and d["unsure"]
    assert [o["key"] for o in d["options"][:2]] == ["Am", "C"]
    assert d["why"].startswith("Keysh unsure (0.42): Am or C?")


def test_addon_never_moves_a_fifth():
    d = keys.decide("", {"key": "C", "conf": 0.7, "runner_up": "G", "addon": {"key": "G", "p": 0.95, "runner_up": "C", "runner_up_p": 0.03}})
    assert d["key"] == "C" and not d["unsure"]
    assert d["options"][0]["key"] == "C"


def test_addon_clears_unsure_only_when_90_sure_of_the_key_in_use():
    sure = keys.decide("", {"key": "C", "conf": 0.3, "runner_up": "G", "addon": {"key": "C", "p": 0.93, "runner_up": "Am", "runner_up_p": 0.04}})
    assert sure["key"] == "C" and not sure["unsure"]
    shaky = keys.decide("", {"key": "C", "conf": 0.3, "runner_up": "G", "addon": {"key": "C", "p": 0.85, "runner_up": "Am", "runner_up_p": 0.1}})
    assert shaky["unsure"]
    other = keys.decide("", {"key": "C", "conf": 0.3, "runner_up": "G", "addon": {"key": "G", "p": 0.95, "runner_up": "C", "runner_up_p": 0.03}})
    assert other["key"] == "C" and other["unsure"]  # a sure add-on on another key doesn't clear Keysh's key


def test_without_the_addon_nothing_changes():
    d = keys.decide("C", {"key": "C", "conf": 0.42, "runner_up": "G"})
    assert d["key"] == "C" and d["unsure"] and d["options"][0]["label"] == "Keysh"
