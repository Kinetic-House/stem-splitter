"""Andy's card 07:25 Dec 20 (thread "Find what in the app could be unified"): one smart Rescan.
- Rescan redoes only what's out of date: not scanned yet, scanned by an older Scan, or with other Scan settings.
- One keep-rule for every redo: set, answered, or Beats / Bar 1 checked never changes.
- The old redo paths (Update to today's Bar 1, Re-run N unset songs, Keep finished songs: Off) are gone."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("STEMAPP_STATE", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import bakeoff as B  # noqa: E402
import engine as E  # noqa: E402
import train as T  # noqa: E402
import tuning as TU  # noqa: E402

GUESS = {"tempo": 98.0, "feel": "straight"}


def _setup(monkeypatch, tmp_path, rows, marks, checked=None, ans=None, sig="s1"):
    for x in rows:
        (tmp_path / x["rel"]).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / x["rel"]).write_bytes(b"x")
    monkeypatch.setattr(E, "tray", lambda: [dict(x) for x in rows])
    monkeypatch.setattr(E, "rel_to_path", lambda r: tmp_path / r)
    monkeypatch.setattr(E, "mark_of", lambda p: dict(marks.get(p.name, {})))
    monkeypatch.setattr(E, "answer_key", lambda: dict(ans or {}))
    monkeypatch.setattr(T, "checked_steps", lambda: dict(checked or {}))
    monkeypatch.setattr(E, "scan_sig", lambda p: sig)


def test_plan_sorts_songs_by_what_rescan_does(monkeypatch, tmp_path):
    v = E.SCAN_VERSION
    rows = [
        {"rel": "R&B/new.flac", "st": "waiting"},
        {"rel": "R&B/old.flac", "st": "done"},  # no scan_v and no beat guess: scanned before Scan kept its guesses
        {"rel": "R&B/oldv.flac", "st": "done", "scan_v": v - 1, "scan_sig": "s1"},
        {"rel": "R&B/off.flac", "st": "done", "scan_v": v, "scan_sig": "s1", "saved_off": 1.5},
        {"rel": "R&B/sett.flac", "st": "done", "scan_v": v, "scan_sig": "s0"},
        {"rel": "R&B/fresh.flac", "st": "done", "scan_v": v, "scan_sig": "s1"},
        {"rel": "R&B/guessed.flac", "st": "done"},  # scanned since the beat guesses, before scan_v: up to date
        {"rel": "R&B/set.flac", "st": "done"},
        {"rel": "R&B/checked.flac", "st": "done"},
        {"rel": "R&B/answered.flac", "st": "done"},
        {"rel": "Motown/other.flac", "st": "done"},
        {"rel": "R&B/busy.flac", "st": "running"},
    ]
    marks = {"guessed.flac": {"app_guess": GUESS}, "set.flac": {"locked": True}, "fresh.flac": {"app_guess": GUESS},
             "sett.flac": {"app_guess": GUESS}, "off.flac": {"app_guess": GUESS}}
    _setup(monkeypatch, tmp_path, rows, marks, checked={"R&B/checked.flac": {7}}, ans={"R&B/answered.flac": {}})
    p = E.rescan_plan("R&B")
    assert p["new"] == ["R&B/new.flac"]
    assert sorted(p["older"]) == ["R&B/off.flac", "R&B/old.flac", "R&B/oldv.flac"]
    assert p["settings"] == ["R&B/sett.flac"]
    assert sorted(p["fresh"]) == ["R&B/fresh.flac", "R&B/guessed.flac"]
    assert p["kept"] == 3  # set, Bar 1 checked, answered


def test_checked_beats_or_bar1_are_kept_by_rescan_start(monkeypatch, tmp_path):
    rows = [{"rel": "F/a.flac", "st": "done"}, {"rel": "F/b.flac", "st": "done"}]
    _setup(monkeypatch, tmp_path, rows, {}, checked={"F/a.flac": {0}})
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    done = []
    monkeypatch.setattr(E, "_nb", lambda: type("NB", (), {"grid": lambda self, p: None, "put": lambda self, *a, **k: None})())
    monkeypatch.setattr(E, "forget_beats", lambda p: None)
    monkeypatch.setattr(E, "stem_path", lambda p, t: None)
    monkeypatch.setattr(E, "tray_update", lambda r, **k: done.append(r))
    assert E.rescan_start(["F/a.flac", "F/b.flac"])
    assert done == ["F/b.flac"]  # Beats checked: never changes (one keep-rule, Dec 20)


def test_old_redo_paths_are_gone():
    assert not hasattr(B, "replace_unconfirmed")
    assert not hasattr(TU, "preset_rerun") and not hasattr(TU, "rerun_rels")
    assert not hasattr(E, "redo_done")
    assert "keepDone" not in E.DEFAULT_SETTINGS


def test_rescan_moves_the_stems_scan_made_warps_too(monkeypatch, tmp_path):
    """Andy 23:56 Dec 22 (What the World Needs Now): Scan writes no warps since Dec 21, so a Rescan that left the stems'
    old Scan-made .asd files kept showing the old grid. They move to the undo folder with the song's; a Live-saved one stays."""
    rows = [{"rel": "F/a.flac", "st": "done"}]
    _setup(monkeypatch, tmp_path, rows, {})
    monkeypatch.setattr(E, "STATE", tmp_path / "state")
    monkeypatch.setattr(E, "_nb", lambda: type("NB", (), {"grid": lambda self, p: None, "put": lambda self, *a, **k: None})())
    monkeypatch.setattr(E, "forget_beats", lambda p: None)
    monkeypatch.setattr(E, "tray_update", lambda r, **k: None)
    song = tmp_path / "F/a.flac"
    stems = {t: tmp_path / f"F/a ({t}).flac" for t in ("drm", "ton", "vox")}
    for f in [song, *stems.values()]:
        f.write_bytes(b"x")
        f.with_name(f.name + ".asd").write_bytes(b"warp")
    monkeypatch.setattr(E, "stem_path", lambda p, t: stems[t])
    monkeypatch.setattr(E, "_scan_made", lambda p, a: "(vox)" not in a.name)  # the vocal warp was re-saved in Live
    stamp = E.rescan_start(["F/a.flac"])
    assert stamp
    assert not song.with_name(song.name + ".asd").exists()
    assert not stems["drm"].with_name(stems["drm"].name + ".asd").exists()
    assert not stems["ton"].with_name(stems["ton"].name + ".asd").exists()
    assert stems["vox"].with_name(stems["vox"].name + ".asd").exists()  # Live-saved: kept
    assert len(list((tmp_path / "state").rglob("*.asd"))) == 4  # all four copied to the undo folder
