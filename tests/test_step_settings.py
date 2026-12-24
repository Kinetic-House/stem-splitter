"""Andy's grill Dec 24 (thread "Unify settings with the pipeline steps"): one Settings page per pipeline step. Every
switch is On by default, the same settings count for every song (a folder's old preset only keeps its lessons), and
the old presets are copied once to Stem App/Old presets."""
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))


def _state(tmp_path, monkeypatch, s: dict):
    import engine as E
    import stepset
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "app_home", lambda: tmp_path / "Stem App")
    (tmp_path / "settings.json").write_text(json.dumps(s))
    stepset.forget()
    return E, stepset


def test_switches_are_on_until_turned_off(tmp_path, monkeypatch):
    E, st = _state(tmp_path, monkeypatch, {"chordsOn": False, "losslessCheck": "Off", "mdModels": "3"})
    assert st.on("partsOn") and st.on("remixRule")
    assert not st.on("chordsOn") and not st.on("losslessCheck")
    assert st.val("mdModels", 1) == 3 and st.val("mdSteps", 8) == 8


def test_problem_mark_turned_off_becomes_a_note(tmp_path, monkeypatch):
    E, st = _state(tmp_path, monkeypatch, {"markKey": False})
    probs, notes = E.split_flags(["key: Keysh unsure (0.41)", "vox stem missing"])
    assert probs == ["vox stem missing"] and notes == ["key: Keysh unsure (0.41)"]
    E.save_settings({"markKey": True})
    assert E.split_flags(["key: Keysh unsure (0.41)"])[0] == ["key: Keysh unsure (0.41)"]


def test_a_folder_preset_no_longer_changes_settings_only_its_lessons(tmp_path, monkeypatch):
    E, st = _state(tmp_path, monkeypatch, {"driftMs": 30, "folder_tuning": {"Soul": "Folder: Soul"},
                                           "tunings": {"Folder: Soul": {"settings": {"driftMs": 60, "typeLearned": {"x": {"a": 1}}}}}})
    monkeypatch.setattr(E, "path_to_rel", lambda p: "Soul")
    s = E.settings(tmp_path / "Soul")
    assert s["driftMs"] == 30 and s["typeLearned"]["x"] == {"a": 1}


def test_old_presets_are_copied_once(tmp_path, monkeypatch):
    E, st = _state(tmp_path, monkeypatch, {"folder_tuning": {"Soul": "Folder: Soul"}, "tunings": {"Folder: Soul": {"settings": {"driftMs": 60}}}})
    f = E.copy_old_presets()
    assert f and f.parent.name == "Old presets" and json.loads(f.read_text())["folder_tuning"] == {"Soul": "Folder: Soul"}
    assert E.copy_old_presets() is None


def test_one_soulseek_folder_finds_its_two_folders(tmp_path):
    import downloads
    (tmp_path / "complete").mkdir(); (tmp_path / "downloading").mkdir()
    assert downloads.soulseek_parts(tmp_path) == {"downloads": str(tmp_path / "complete"), "downloadsIncomplete": str(tmp_path / "downloading")}
