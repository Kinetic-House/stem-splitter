"""Andy 01:41 Dec 25: "Cache data that rarely changes (settings, menus, lists) and invalidate it when it's edited".
settings.json (2.3 MB on his Mac) is read once until it changes, a save is seen at once, callers can't spoil the kept
copy, the page's settings leave out the old folder presets, and the run list is read once until it's written."""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def _fresh(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "path_to_rel", lambda p: str(Path(p).name))
    E.forget_settings()
    E._TRAY_KEPT.update(k=None, t=None, m=None)
    reads = []
    real = E._read
    monkeypatch.setattr(E, "_read", lambda p, d: (reads.append(Path(p).name)) or real(p, d))
    return reads


def _touch_later(f: Path):
    t = time.time() + 5
    os.utime(f, (t, t))


def test_settings_read_once_until_the_file_changes(monkeypatch, tmp_path):
    reads = _fresh(monkeypatch, tmp_path)
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"autoFile": True, "folder_tuning": {"Motown": "tight"}, "tunings": {"tight": {"settings": {}}}}))
    for _ in range(50):
        assert E.settings()["autoFile"] is True
        E.settings(tmp_path / "Motown")
    assert reads.count("settings.json") == 1
    f.write_text(json.dumps({"autoFile": False}))  # another program (or a hand edit) changes the file
    _touch_later(f)
    assert E.settings()["autoFile"] is False
    assert reads.count("settings.json") == 2


def test_a_save_is_seen_at_once(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    (tmp_path / "settings.json").write_text(json.dumps({"keyNames": True}))
    assert E.settings()["keyNames"] is True
    E.save_settings({"keyNames": False})
    assert E.settings()["keyNames"] is False
    assert E.settings_for_page()["keyNames"] is False


def test_changing_an_answer_does_not_change_the_kept_one(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    (tmp_path / "settings.json").write_text(json.dumps({"tag_words": {"mood": ["warm"]}, "folder_tuning": {"A": "x"}}))
    s = E.settings()
    s["tag_words"]["mood"].append("cold")
    s["folder_tuning"]["B"] = "y"
    s["launch"]["ful"] = "Gate"  # a default (DEFAULT_SETTINGS) must not be changed either
    t = E.settings()
    assert t["tag_words"]["mood"] == ["warm"]
    assert "B" not in t["folder_tuning"]
    assert t["launch"]["ful"] == "Trigger"
    assert E.DEFAULT_SETTINGS["launch"]["ful"] == "Trigger"


def test_page_settings_leave_out_the_old_presets(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    (tmp_path / "settings.json").write_text(json.dumps({"autoFile": True, "folder_tuning": {"A": "x"}, "tunings": {"x": {}}}))
    page = E.settings_for_page()
    assert page["autoFile"] is True and "folder_tuning" not in page and "tunings" not in page
    assert E.settings()["folder_tuning"] == {"A": "x"}  # still there for the code that reads them


def test_a_half_written_file_is_not_kept(monkeypatch, tmp_path):
    _fresh(monkeypatch, tmp_path)
    f = tmp_path / "settings.json"
    f.write_text('{"autoFile": tr')
    assert "autoFile" not in E.settings() or E.settings()["autoFile"] is not True
    f.write_text(json.dumps({"autoFile": True}))  # same second, so only the size tells them apart; not kept anyway
    assert E.settings()["autoFile"] is True


def test_run_list_read_once_until_written(monkeypatch, tmp_path):
    reads = _fresh(monkeypatch, tmp_path)
    monkeypatch.setattr(E, "_set_aside_rel", lambda rel: False)
    E._save_tray([{"rel": "a/one.flac", "st": "done"}])
    for _ in range(20):
        assert E.tray_map()["a/one.flac"]["st"] == "done"
    assert reads.count("tray.json") == 1
    E._save_tray([{"rel": "a/one.flac", "st": "waiting"}, {"rel": "a/two.flac", "st": "done"}])
    assert E.tray_map()["a/one.flac"]["st"] == "waiting" and "a/two.flac" in E.tray_map()
    assert reads.count("tray.json") == 2
