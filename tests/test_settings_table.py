"""Dec 24 architecture review idea 3: one Settings table (app/stepset.TABLE). Every pipeline-step control drawn in
Settings has a row with its default, the page gets the same default the step uses, and each row's reader really
reads it, so a switch that changes nothing can't hide."""
import json
import re

import pytest
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "app"
sys.path.insert(0, str(APP))
import stepset  # noqa: E402

PANELS = (APP / "ui" / "panels.js").read_text()


@pytest.fixture(autouse=True)
def _fresh_settings():
    yield
    stepset.forget()  # stepset keeps settings 2 s: never leave this file's settings for the next test file


def _page_keys() -> set:
    """Keys of the step controls drawn on the Settings pages (switches, dropdowns, step heads, rules, toggles)."""
    k = set(re.findall(r"""\b(?:sw|dd)\('[^']*',\s*'(?:[^'\\]|\\.)*',\s*'(\w+)'""", PANELS))
    k |= set(re.findall(r"""\bhead\('[^']*',\s*'[^']*',\s*'(\w+)'""", PANELS))
    k |= set(re.findall(r"""\['[^']*',\s*'(\w+)',\s*'[^']{12,}'\]""", PANELS))  # rules([[words, key, tip]]) and mark rows
    k |= set(re.findall(r"""\['[^']*',\s*'(\w+)',\s*isOn\(""", PANELS))  # Learn from toggles
    if "splitTonal" in PANELS:
        k.add("splitTonal")
    return k


# app-wide or Live settings drawn on the same pages that are not a pipeline step's (engine.DEFAULT_SETTINGS etc.)
NOT_STEPS = {"scrollSpeed", "parallel", "driftMs", "offDrumsMs", "gainWarnDb", "fClash", "fArt", "quant", "velocity",
             "fillQuant", "fillVelocity", "oneTrip", "drumModel"}


def test_every_step_control_in_settings_has_a_row():
    missing = sorted(_page_keys() - set(stepset.TABLE) - NOT_STEPS)
    assert not missing, f"Settings draws these step controls with no row in stepset.TABLE: {missing}"


def test_every_row_is_read_by_the_module_it_names():
    for key, (_, who) in stepset.TABLE.items():
        if who.startswith("waits"):
            continue
        f = ROOT / (who + ".py") if "/" in who else APP / (who + ".py")
        assert f.is_file(), (key, who)
        assert re.search(r"""["']%s["']""" % key, f.read_text()), f"{key}: {who} never reads it"


def test_switches_nobody_reads_yet_are_listed():
    # drawn in Settings but read by no step yet. Wire one up: change its row.
    assert sorted(stepset.waiting()) == []


def test_the_page_gets_the_steps_defaults(tmp_path, monkeypatch):
    import engine as E
    monkeypatch.setattr(E, "STATE", tmp_path)
    (tmp_path / "settings.json").write_text(json.dumps({"chordsOn": False}))
    stepset.forget()
    s = E.settings()
    assert s["chordsOn"] is False and s["partsOn"] is True and s["mdSteps"] == 8 and s["cloudGpu"] == "L4"
    assert stepset.val("mdSteps") == 8 and stepset.on("partsOn") and not stepset.on("chordsOn")


def test_problem_marks_match_the_table():
    import engine as E
    assert set(E.MARK_KINDS) == set(stepset.MARKS)


def test_missing_stem_only_if_it_had_sound_switch(tmp_path, monkeypatch):
    """The switch used to change nothing. On (default): a silent Drums/Tonal stem is no mark. Off: it is one."""
    import engine as E
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "silent_stems", lambda s: ["drm"])
    monkeypatch.setattr(E, "mark_of", lambda s: {})
    monkeypatch.setattr(E, "stem_path", lambda s, t: Path("x"))
    monkeypatch.setattr(E, "gain_flags", lambda s, levels=None: [])
    monkeypatch.setattr(E, "stem_length_flags", lambda s: [])
    for saved, want in (({}, []), ({"missingOnlyIfSound": False}, ["drm stem silent"])):
        (tmp_path / "settings.json").write_text(json.dumps(saved))
        stepset.forget()
        assert E._stem_flags(Path("song.flac")) == want
    assert E.split_flags(["drm stem silent"])[0] == ["drm stem silent"]  # a Missing stem mark (markMissing on)


def test_saving_one_setting_keeps_only_his_choices(tmp_path, monkeypatch):
    """A save writes his change, never a frozen copy of every default (a default changed later still reaches him)."""
    import engine as E
    monkeypatch.setattr(E, "STATE", tmp_path)
    out = E.save_settings({"chordsOn": False})
    assert json.loads((tmp_path / "settings.json").read_text()) == {"chordsOn": False}
    assert out["chordsOn"] is False and out["partsOn"] is True and out["driftMs"] == 30


def test_putting_a_reset_back_keeps_his_other_settings(tmp_path, monkeypatch):
    """Undoing a finder reset puts the old lessons back through save_settings: his other choices stay, no defaults."""
    import engine as E
    import earn
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(earn, "UNDO_DIR", tmp_path / "undo")
    monkeypatch.setattr(earn, "FILE", tmp_path / "earn.json")
    (tmp_path / "settings.json").write_text(json.dumps({"chordsOn": False, "typeLearned": {"drop": {"Funk": 1}}}))
    (tmp_path / "undo").mkdir()
    (tmp_path / "undo" / "s1.json").write_text(json.dumps({"kind": "drop", "marker": "x", "learned": [["app", "drop", "Soul", 2]]}))
    assert earn.reset_undo("s1") == {"ok": True}
    assert json.loads((tmp_path / "settings.json").read_text()) == {"chordsOn": False, "typeLearned": {"drop": {"Funk": 1, "Soul": 2}}}


def test_an_old_start_from_answer_is_left_out(tmp_path, monkeypatch):
    """Rescan, new downloads and test runs start with the last answers, minus the old "start from a preset" one."""
    import engine as E
    monkeypatch.setattr(E, "STATE", tmp_path)
    (tmp_path / "last-answers.json").write_text(json.dumps({"from": "all", "feel": "straight"}))
    assert E.last_answers() == {"feel": "straight"}
    (tmp_path / "last-answers.json").unlink()
    assert E.last_answers() == E.DEFAULT_ANSWERS
