"""Andy 17:40 Dec 24 ("its still taking long"): the Library list asked scan_sig for every finished song, and each one
read and parsed the 2.3 MB settings.json twice (77 of 145 s on his Mac). Now it's worked out once per folder preset
until settings.json changes, and still changes when the settings do."""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


def test_scan_sig_reads_settings_once_and_follows_changes(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "path_to_rel", lambda p: str(p.name))
    E._SCAN_SIG.clear()
    f = tmp_path / "settings.json"
    f.write_text(json.dumps({"markerEvery": 2}))
    reads = []
    real = E._read
    monkeypatch.setattr(E, "_read", lambda p, d: (reads.append(p) if Path(p).name == "settings.json" else None) or real(p, d))
    songs = [tmp_path / f"Album {i % 40}" / f"song {i}.flac" for i in range(400)]
    sigs = {E.scan_sig(p) for p in songs}
    assert len(sigs) == 1
    assert len(reads) <= 4  # not 800
    f.write_text(json.dumps({"markerEvery": 4, "pad": "x" * 10}))
    t = time.time() + 5
    os.utime(f, (t, t))
    assert E.scan_sig(songs[0]) not in sigs  # a changed setting gives a new signature


def test_folder_preset_still_counts(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "path_to_rel", lambda p: str(p.name))
    E._SCAN_SIG.clear()
    (tmp_path / "settings.json").write_text(json.dumps({"folder_tuning": {"Motown": "tight"}, "tunings": {"tight": {"onsetW": 3}}}))
    a = E.scan_sig(tmp_path / "Motown" / "a.flac")
    b = E.scan_sig(tmp_path / "Disco" / "b.flac")
    assert a != b and E.scan_sig(tmp_path / "Motown" / "c.flac") == a
