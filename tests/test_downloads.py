"""The Downloads tab (Andy's grill Dec 23 2026): downloads file themselves, wait under "Needs a genre" when nobody
knows the genre, his pick files them, filed songs queue for split + scan, and the view lists each song's step."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_filing import _song  # noqa: E402


def _setup(tmp_path, monkeypatch, scan=True):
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
                                                       "autoFile": True, "autoScan": scan}))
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
    assert len(r["filed"]) == 1 and r["filed"][0].startswith("70's/R&B/Al Green/")
    assert started == [r["filed"]]  # new downloads split and scan by themselves
    v = D._view_now()
    needs = [x for x in v["rows"] if x.get("needs")]
    assert [x["title"] for x in needs] == ["Thing"] and needs[0]["status"] == "Problem"
    song = next(s for s in v["rows"] if s.get("rel") == r["filed"][0])
    assert song["new"] and song["status"] == "Processing" and song["artist"] == "Al Green"
    # a skipped song isn't tried again every look (no online lookups every 15 s)
    assert D.file_now()["songs"] == []
    # his genre pick files it at once
    r2 = D.pick_genre(needs[0]["path"], "Rock")
    assert r2["filed"] and r2["filed"][0].startswith("70's/Rock/")


def test_library_is_every_song_but_a_new_download_on_its_way(monkeypatch):
    """Andy's card 05:25 Dec 24: filed and split songs are in the Library, scanned or not."""
    import downloads as D
    monkeypatch.setattr(D, "_split", lambda p, rel: rel == "new split")
    new = {"new unsplit", "new split"}
    assert D.in_library("old, never scanned", {"st": "waiting"}, {}, new)
    assert D.in_library("new split", None, {}, new)
    assert not D.in_library("new unsplit", None, {}, new)
    assert D.in_library("new unsplit", None, {"locked": True}, new)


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
    v = D._view_now()
    assert not v["auto"]
    got = [x for x in v["rows"] if x["status"] == "Processing"]
    assert [(g["title"], g["where"], g["why"]) for g in got] == [("Song", "Soulseek › complete › user", "filing is off")]
    assert [c["title"] for c in v["rows"] if c["status"] == "Downloading"] == ["Still Coming"]
    assert a.exists() and not started


def test_downloading_folder_and_problems(tmp_path, monkeypatch):
    """Andy 05:06-05:18 Dec 23: Soulseek/downloading holds what's coming; a FLAC made from an MP3 goes to
    Stem App/Problems/Not lossless; anything else filing can't take goes to Problems/Couldn't file."""
    import numpy as np
    import soundfile as sf
    E, D, dl, started = _setup(tmp_path, monkeypatch)
    E.save_settings({"downloadsIncomplete": None})
    dl.mkdir(parents=True, exist_ok=True)
    (dl.parent / "downloading").mkdir()
    (dl.parent / "downloading" / "07 - Coming.flac").write_bytes(b"0" * 100)
    sr, n = 44100, 44100 * 10
    x = np.random.default_rng(1).standard_normal(n)
    X = np.fft.rfft(x)
    X[np.fft.rfftfreq(n, 1 / sr) > 16000] = 0
    y = np.fft.irfft(X, n)
    rng, f = np.random.default_rng(2), np.fft.rfftfreq(1152, 1 / sr)
    for i in range(0, n - 1152, 1152):  # an MP3's flicker under the wall: the top band off in some frames
        if rng.random() < 0.3:
            Y = np.fft.rfft(y[i:i + 1152])
            Y[(f > 13000) & (f < 16000)] = 0
            y[i:i + 1152] = np.fft.irfft(Y, 1152)
    fake = dl / "01 - Fake Band - Fake.flac"
    sf.write(str(fake), (y * 0.05).astype("float32"), sr)
    import os
    import time
    old = time.time() - 120
    os.utime(fake, (old, old))
    (tmp_path / "Stem App" / "Damaged").mkdir(parents=True)
    D.move_old_damaged()
    assert (tmp_path / "Stem App" / "Problems" / "Damaged").is_dir()
    D.file_now()
    assert not fake.exists() and (tmp_path / "Stem App" / "Problems" / "Not lossless" / fake.name).exists()
    D._VIEW.update(at=0.0, sig=None, out=None)
    v = D._view_now()
    st = {(r["title"], r["status"]) for r in v["rows"]}
    assert ("Coming", "Downloading") in st and ("Fake", "Problem") in st
    pr = next(r for r in v["rows"] if r["title"] == "Fake")
    assert pr["where"] == "Problems › Not lossless" and pr["why"] == "not lossless"


def test_scan_switch_off_by_default_and_skips_electronic(tmp_path, monkeypatch):
    """Andy 16:20 Dec 23 "add the switch": split + scan of filed downloads is off until he turns it on; Electronic
    can be skipped; nothing piles up while it's off; a run's songs never start again by themselves."""
    E, D, dl, started = _setup(tmp_path, monkeypatch)
    st = json.loads((E.STATE / "settings.json").read_text())
    st.pop("autoScan")
    (E.STATE / "settings.json").write_text(json.dumps(st))
    assert D.scan_on() is False and D.scan_skip() == ["Electronic"]
    _song(dl / "a.flac", artist="Al Green", title="Love and Happiness", album="I'm Still in Love with You", date="1972",
          genre="Soul")
    r = D.file_now()
    assert r["filed"] and started == [] and D._read()["pending"] == []  # filed, waits for Scan
    assert D.set_scan(on=True) == {"autoScan": True, "skipElectronic": True}
    _song(dl / "b.flac", artist="Burial", title="Archangel", album="Untrue", date="2007", genre="Electronic")
    _song(dl / "c.flac", artist="Bill Withers", title="Grandma's Hands", album="Just As I Am", date="1971", genre="Soul")
    r = D.file_now()
    assert len(r["filed"]) == 2
    assert len(started) == 1 and len(started[0]) == 1 and "/R&B/" in started[0][0]  # Electronic skipped
    assert D._read()["pending"] == []
    D.start_pending()  # e.g. after a restart: the same songs never start again
    assert len(started) == 1
    # a run already going: the songs wait on the list and start on the next look
    D.set_scan(skip_electronic=False)
    E.JOB["running"] = True
    try:
        _song(dl / "d.flac", artist="Four Tet", title="Baby", album="Sixteen Oceans", date="2020", genre="Electronic")
        D.file_now()
        assert len(D._read()["pending"]) == 1 and len(started) == 1
    finally:
        E.JOB["running"] = False
    D.start_pending()
    assert len(started) == 2 and D._read()["pending"] == []
    # turning it off clears anything waiting to start
    d = D._read(); d["pending"] = ["x/y/z.flac"]; D._write(d)
    D.set_scan(on=False)
    assert D._read()["pending"] == []
