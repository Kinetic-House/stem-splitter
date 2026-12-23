"""The Downloads tab (Andy's grill Dec 23 2026): downloads file themselves, wait under "Needs a genre" when nobody
knows the genre, his pick files them, filed songs queue for split + scan, and the view lists each song's step."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_filing import _song  # noqa: E402


def _setup(tmp_path, monkeypatch):
    import engine as E
    import downloads as D
    root, state = tmp_path / "Music Stems", tmp_path / "state"
    root.mkdir()
    state.mkdir()
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "app_home", lambda: tmp_path / "Stem App")
    monkeypatch.setattr(E, "STATE", state)
    monkeypatch.setattr(D, "FILE", state / "downloads.json")
    monkeypatch.setenv("STEMAPP_FILING_OFFLINE", "1")
    dl = tmp_path / "dl" / "complete"
    (state / "settings.json").write_text(json.dumps({"downloads": str(dl), "downloadsIncomplete": str(tmp_path / "dl" / "incomplete"),
                                                       "autoFile": True}))
    started = []
    monkeypatch.setattr(E, "start_batch", lambda a, only=None, rescan=False: started.append(list(only or [])))
    monkeypatch.setattr(E, "set_rels", lambda: set())
    D._VIEW.update(at=0.0, sig=None, out=None)
    return E, D, dl, started


def test_files_queues_and_lists(tmp_path, monkeypatch):
    E, D, dl, started = _setup(tmp_path, monkeypatch)
    _song(dl / "u" / "01 - Love and Happiness.flac", artist="Al Green", title="Love and Happiness",
          album="I'm Still in Love with You", date="1972", genre="Soul")
    _song(dl / "u" / "02 - Thing.flac", artist="Zzyzx Nobody", title="Thing", date="1974")
    r = D.file_now()
    assert len(r["filed"]) == 1 and r["filed"][0].startswith("70's/Soul/Al Green/")
    assert started == [r["filed"]]  # new downloads split and scan by themselves
    v = D.view()
    assert [x["name"] for x in v["needs"]] == ["02 - Thing.flac"]
    song = next(s for s in v["songs"] if s["rel"] == r["filed"][0])
    assert song["new"] and song["step"] == 2 and song["word"] == "Renamed and filed"
    # a skipped song isn't tried again every look (no online lookups every 15 s)
    assert D.file_now()["songs"] == []
    # his genre pick files it at once
    r2 = D.pick_genre(v["needs"][0]["path"], "Rock")
    assert r2["filed"] and r2["filed"][0].startswith("70's/Rock/")


def test_library_is_md_heard_or_set():
    import downloads as D
    assert D.in_library("a", {"st": "done", "beats_by": "md_beat_this"}, {})
    assert not D.in_library("a", {"st": "done", "beats_by": "beat_this"}, {})
    assert D.in_library("a", {"st": "waiting"}, {"locked": True})


def test_filing_off_lists_soulseek_files(tmp_path, monkeypatch):
    """Andy 04:24 Dec 23 (filing set aside): Downloading = what Soulseek is getting now, Downloaded = what it
    finished, in its own folders. Nothing moves."""
    import os
    import time
    E, D, dl, started = _setup(tmp_path, monkeypatch)
    E.save_settings({"autoFile": False})
    a = dl / "user" / "Album (1972)" / "01 - Song.flac"
    _song(a, artist="Al Green", title="Song", genre="Soul")
    old = time.time() - 120
    os.utime(a, (old, old))
    b = dl / "02 - Still Coming.flac"
    _song(b, artist="X", title="Y")
    os.utime(b, None)  # written just now: still coming in
    (dl / "@eaDir").mkdir()
    (dl / "@eaDir" / "x.flac").write_bytes(b"0")
    v = D.view()
    assert not v["auto"]
    assert [g["rel"] for g in v["got"]] == ["user/Album (1972)/01 - Song.flac"]
    assert [c["name"] for c in v["coming"]] == ["02 - Still Coming.flac"]
    assert a.exists() and not started
