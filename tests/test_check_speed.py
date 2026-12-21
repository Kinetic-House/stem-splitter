"""Andy 18:14 Dec 21 ("when opening a song it's taking too long ... make that feel more zippy"): .asd reads and the run
list are remembered until their files change, and the open test's songs get their beat grids found ahead."""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402


class FakeFP:
    def __init__(self):
        self.reads = 0

    def tool(self, cmd, asd):
        self.reads += 1
        mk = json.loads(Path(asd).read_text())
        return {"markers": mk, "warp": {"Mode": 0}, "clip": {"LoopStart": 0, "LoopEnd": 8, "LoopOn": False}, "default_clip_saved": True}


def _old(f: Path, secs: float = 60):
    t = time.time() - secs
    os.utime(f, (t, t))


def test_asd_read_once_until_it_changes(monkeypatch, tmp_path):
    fp = FakeFP()
    monkeypatch.setattr(E, "_fp", lambda: fp)
    monkeypatch.setattr(E, "_ASD_READ", {})
    song = tmp_path / "A.flac"
    asd = tmp_path / "A.flac.asd"
    asd.write_text(json.dumps([[0, 1.0], [4, 3.0]]))
    _old(asd)
    a = E.read_asd(song)
    a["markers"].append([9, 9])  # a caller changing its copy changes nothing kept
    b = E.read_asd(song)
    assert fp.reads == 1 and b["markers"] == [[0, 1.0], [4, 3.0]]
    asd.write_text(json.dumps([[0, 1.5], [4, 3.5], [8, 5.5]]))  # Live or the app rewrote it
    _old(asd, 30)
    assert E.read_asd(song)["markers"] == [[0, 1.5], [4, 3.5], [8, 5.5]] and fp.reads == 2
    asd.unlink()
    assert E.read_asd(song) is None


def test_asd_written_just_now_is_read_fresh(monkeypatch, tmp_path):
    fp = FakeFP()
    monkeypatch.setattr(E, "_fp", lambda: fp)
    monkeypatch.setattr(E, "_ASD_READ", {})
    song = tmp_path / "A.flac"
    (tmp_path / "A.flac.asd").write_text(json.dumps([[0, 1.0], [4, 3.0]]))
    E.read_asd(song)
    E.read_asd(song)
    assert fp.reads == 2  # under 2 s old: a rewrite in the same clock step would look the same


def test_tray_row_parsed_once(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "STATE", tmp_path)
    monkeypatch.setattr(E, "_TRAY_ROWS", {"sig": None, "by": {}})
    f = tmp_path / "tray.json"
    f.write_text(json.dumps([{"rel": "a", "st": "done"}, {"rel": "b", "st": "waiting"}, {"rel": "a", "st": "late"}]))
    _old(f)
    reads = []
    real = E.tray
    monkeypatch.setattr(E, "tray", lambda: reads.append(1) or real())
    assert E.tray_row("a")["st"] == "done"  # the first row, as before
    row = E.tray_row("b")
    row["st"] = "changed"
    assert E.tray_row("b")["st"] == "waiting" and E.tray_row("zz", {}) == {}
    assert len(reads) == 1
    f.write_text(json.dumps([{"rel": "b", "st": "running"}]))
    _old(f, 30)
    assert E.tray_row("b")["st"] == "running" and len(reads) == 2


def test_grids_ahead_queue(monkeypatch):
    started = []

    class T:
        def __init__(self, target, daemon):
            pass

        def start(self):
            started.append(1)

    monkeypatch.setattr(E.threading, "Thread", T)
    monkeypatch.setattr(E, "_AHEAD", {"q": [], "busy": set(), "t": None, "have": {"done1"}})
    E.grids_ahead(["a", "b", "done1", "c"])
    assert E._AHEAD["q"] == ["a", "b", "c"] and len(started) == 1  # a song already looked at is skipped
    E.grids_ahead(["c"], first=True)  # the next Check song jumps the queue
    assert E._AHEAD["q"] == ["c", "a", "b"] and len(started) == 1
    E.grids_ahead(["a", "b"])
    assert E._AHEAD["q"] == ["c", "a", "b"]  # nothing twice
