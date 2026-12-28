"""Andy Dec 23 (Lightning AI): beats and chords heard on a cloud GPU stand in for the Mac's models, only for the exact
file that went up; every rule after the model still runs on the Mac."""
import json
import os
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
import cloud  # noqa: E402
import chords  # noqa: E402
import format_proof as fp  # noqa: E402


@pytest.fixture
def song(tmp_path, monkeypatch):
    monkeypatch.setenv("STEMAPP_CLOUD_DIR", str(tmp_path / "cloud"))
    monkeypatch.delenv("STEMAPP_CLOUD", raising=False)
    f = tmp_path / "Artist - Song.flac"
    f.write_bytes(b"x" * 100)
    os.utime(f, (1_700_000_000, 1_700_000_000))
    return f


def test_result_kept_and_found(song):
    cloud.put(song, "md_beats", {"beats": [0.5, 1.0], "downs": [0.5], "model": "md_beat_this run1"}, cloud.sig(song))
    assert cloud.beats(song) == ([0.5, 1.0], [0.5], "md_beat_this run1")


def test_changed_file_has_no_result(song):
    cloud.put(song, "md_beats", {"beats": [0.5], "downs": [], "model": "m"}, cloud.sig(song))
    song.write_bytes(b"y" * 101)  # re-saved after it went up
    assert cloud.beats(song) is None


def test_refuses_result_for_other_audio(song):
    made = cloud.sig(song)
    made["size"] += 1
    with pytest.raises(ValueError):
        cloud.put(song, "lv_segs", {"segs": []}, made)


def test_switch_off(song, monkeypatch):
    cloud.put(song, "lv_segs", {"v": chords.VERSION, "segs": [[0.0, 1.5, "A:min7"]]}, cloud.sig(song))
    assert cloud.segs(song) == [(0.0, 1.5, "A:min7")]
    monkeypatch.setenv("STEMAPP_CLOUD", "off")
    assert cloud.segs(song) is None


def test_song_beats_uses_cloud_model_output(song, monkeypatch):
    monkeypatch.setattr(fp, "CLOUD_BEATS", lambda p: ([0.5, 1.0, 1.5], [0.5], "md_beat_this run1"))
    monkeypatch.setattr(fp, "_beat_this", lambda: pytest.fail("the Mac's model must not run"))
    monkeypatch.setattr(fp, "FEEL", None)
    b, d, note = fp.song_beats(song)
    assert list(b) == [0.5, 1.0, 1.5] and list(d) == [0.5] and fp.BEAT_MODEL == "md_beat_this run1"


def test_song_beats_runs_model_without_cloud(song, monkeypatch):
    monkeypatch.setattr(fp, "CLOUD_BEATS", lambda p: None)
    monkeypatch.setattr(fp, "_BT", lambda p: (np.array([1.0, 2.0]), np.array([1.0])))
    monkeypatch.setattr(fp, "_BT_NAME", "md_beat_this run1")
    monkeypatch.setattr(fp, "_beat_this", lambda: fp._BT)
    monkeypatch.setattr(fp, "FEEL", None)
    b, _, _ = fp.song_beats(song)
    assert list(b) == [1.0, 2.0] and fp.BEAT_MODEL == "md_beat_this run1"


def test_chords_use_cloud_segments(song, monkeypatch):
    cloud.put(song, "lv_segs", {"v": chords.VERSION, "segs": [[0.0, 1.0, "C:maj"], [1.0, 2.0, "A:min7"]]}, cloud.sig(song))
    monkeypatch.setattr(chords, "CLOUD_SEGS", cloud.segs)
    monkeypatch.setattr(chords, "_lv_models", lambda: pytest.fail("the Mac's model must not run"))
    ch, t = chords.read_lv(song)
    assert ch[0] == "C" and ch[int(1.5 / chords.HOP_S)] == "Am7"


def test_saved_json_names_the_file(song):
    p = cloud.put(song, "md_beats", {"beats": [], "downs": [], "model": "m"}, cloud.sig(song))
    assert json.loads(p.read_text())["file"] == str(song)


def test_chords_heard_an_older_way_do_not_count(song):
    cloud.put(song, "lv_segs", {"segs": [[0.0, 1.5, "A:min7"]]}, cloud.sig(song))
    assert cloud.segs(song) is None
