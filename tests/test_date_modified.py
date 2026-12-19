"""Andy 21:35 Dec 19: Date Modified = the song's last scan, Set or change; opening a song never moves it."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from test_notebook import drive, song_audio, write  # noqa: E402,F401
import engine as E  # noqa: E402


def _at(nb, s, i, when):
    d = nb._load(nb.id_of(s))
    d["history"][i]["at"] = when


def test_last_change_drives_the_date(drive, monkeypatch):
    root, nb = drive
    monkeypatch.setattr(E, "_nb", lambda: nb)
    s = write(root / "Motown" / "Song.flac", song_audio())
    os.utime(s, (1_000_000_000, 1_000_000_000))
    assert E.last_change(s) == (1_000_000_000, "Added")  # nothing done yet: the file's own date
    nb.update(s, by="app", parts=[[0, 8, "Verse"]])
    _at(nb, s, 0, "2026-12-18 10:00:00")
    t, why = E.last_change(s)
    assert why == "Parts by Scan" and t == int(__import__("time").mktime((2026, 12, 18, 10, 0, 0, 0, 0, -1)))
    nb.update(s, by="andy", locked=True, confirmed=True)
    _at(nb, s, 1, "2026-12-19 15:12:00")
    t2, why = E.last_change(s)
    assert why == "Set by you" and t2 > t
    nb.update(s, by="app", why="parts: app guess on open", parts=[[0, 4, "Intro"]])  # tidy-up on open
    nb.update(s, by="app", relearned=True)  # bookkeeping only
    assert E.last_change(s) == (t2, "Set by you")
