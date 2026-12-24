"""Andy 17:54 Dec 20: switching song lists is fast; the song list is kept and only changed songs are rebuilt."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from test_notebook import drive, song_audio, write  # noqa: E402,F401
import engine as E  # noqa: E402


def test_list_kept_until_a_song_changes(drive, monkeypatch, tmp_path):
    root, nb = drive
    monkeypatch.setattr(E, "_nb", lambda: nb)
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "_LIB_ROWS", {})
    monkeypatch.setattr(E, "_LIB_ALL", {})
    monkeypatch.setattr(E, "_FOLDER_BYTES", {"": (9e18, 123)})

    class Heard(dict):  # every song heard by md_beat_this: the Library lists it (Andy Dec 23)
        def get(self, k, d=None):
            return {"st": "done", "beats_by": "md_beat_this", "scan_v": E.SCAN_VERSION}  # by today's Scan (else: Old scan)
    monkeypatch.setattr(E, "tray_map", lambda: Heard())
    a = write(root / "Motown" / "A - One.flac", song_audio(0))
    b = write(root / "Motown" / "B - Two.flac", song_audio(1))
    nb.update(a, by="app", vocals="Male")
    nb.update(b, by="app", vocals="Female")
    built = []
    real = E.mark_of
    monkeypatch.setattr(E, "mark_of", lambda p: built.append(Path(p).name) or real(p))
    first = E.library("")
    assert sorted(built) == ["A - One.flac", "B - Two.flac"] and first["bytes"] == 123
    built.clear()
    again = E.library("")
    assert built == [] and again["songs"] == first["songs"]  # nothing written: the same list, nothing rebuilt
    import time
    time.sleep(0.01)
    nb.update(b, by="andy", vocals="Group")  # one song changes
    nb._IDX["checked"].clear()
    third = E.library("")
    assert built == ["B - Two.flac"]  # only that song is rebuilt
    assert [s["vocals"] for s in third["songs"]] == ["Male", "Group"]
    write(root / "Motown" / "C - Three.flac", song_audio(2))  # a new file shows up
    assert [s["title"] for s in E.library("")["songs"]] == ["One", "Two", "Three"]


def test_folder_size_never_waits(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "ROOT", tmp_path)
    monkeypatch.setattr(E, "_FOLDER_BYTES", {})
    (tmp_path / "x.flac").write_bytes(b"12345")
    assert E.folder_bytes("") is None  # first time: walked behind the list
    import time
    for _ in range(100):
        if E._FOLDER_BYTES[""][1] is not None:
            break
        time.sleep(0.02)
    assert E.folder_bytes("") == 5


def test_library_lists_all_but_new_downloads_on_their_way(drive, monkeypatch):
    """Andy's card 05:25 Dec 24 ("Library, marked unscanned", replaces 02:55 Dec 23): every song is in the Library,
    marked Not scanned until md_beat_this hears it, except a new download not split yet (it waits in Downloads)."""
    import downloads as D
    root, nb = drive
    monkeypatch.setattr(E, "_nb", lambda: nb)
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "_LIB_ROWS", {})
    monkeypatch.setattr(E, "_LIB_ALL", {})
    monkeypatch.setattr(E, "_FOLDER_BYTES", {"": (9e18, 1)})
    a = write(root / "Soul" / "A - One.flac", song_audio(0))
    b = write(root / "Soul" / "B - Two.flac", song_audio(1))
    c = write(root / "Soul" / "C - Three.flac", song_audio(2))
    write(root / "Soul" / "D - Four.flac", song_audio(3))
    nb.update(c, by="andy", locked=True)
    monkeypatch.setattr(D, "new_rels", lambda: {"Soul/D - Four.flac"})
    monkeypatch.setattr(E, "tray_map", lambda: {"Soul/A - One.flac": {"st": "done", "beats_by": "md_beat_this", "scan_v": E.SCAN_VERSION},
                                                 "Soul/B - Two.flac": {"st": "done", "beats_by": "beat_this"}})
    out = E.library("")
    assert [s["name"] for s in out["songs"]] == ["A - One.flac", "B - Two.flac", "C - Three.flac"] and out["waiting"] == 1
    assert [s["unscanned"] for s in out["songs"]] == [False, True, True]


def test_not_scanned_means_scan_will_take_it(drive, monkeypatch):
    """Dec 24 architecture review idea 1: the Library's "Not scanned" and Scan's own pick are one rule (scan_takes).
    A song the old Beat This heard that he answered or checked is his work: Scan never redoes it, so it says Ready, not
    Not scanned (it used to say Not scanned forever, and the main button offered "Scan 1 song" that scanned nothing)."""
    import downloads as D
    root, nb = drive
    monkeypatch.setattr(E, "_nb", lambda: nb)
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "_LIB_ROWS", {})
    monkeypatch.setattr(E, "_LIB_ALL", {})
    monkeypatch.setattr(E, "_FOLDER_BYTES", {"": (9e18, 1)})
    for i, n in enumerate(["A - Old.flac", "B - Mine.flac", "C - New.flac", "D - Failed.flac"]):
        write(root / "Soul" / n, song_audio(i))
    tm = {"Soul/A - Old.flac": {"rel": "Soul/A - Old.flac", "st": "done", "beats_by": "beat_this"},
          "Soul/B - Mine.flac": {"rel": "Soul/B - Mine.flac", "st": "done", "beats_by": "beat_this", "reviewed": True},
          "Soul/D - Failed.flac": {"rel": "Soul/D - Failed.flac", "st": "failed"}}
    monkeypatch.setattr(D, "new_rels", lambda: set())
    monkeypatch.setattr(E, "tray_map", lambda: tm)
    monkeypatch.setattr(E, "tray", lambda: list(tm.values()))
    monkeypatch.setattr(E, "answer_key", lambda: {})
    monkeypatch.setattr(E, "_checked", lambda: {})
    out = E.library("")
    got = {s["name"]: s["unscanned"] for s in out["songs"]}
    assert got == {"A - Old.flac": True, "B - Mine.flac": False, "C - New.flac": True, "D - Failed.flac": True}
    picked = []
    monkeypatch.setattr(E, "JOB", {"running": False})
    monkeypatch.setattr(E, "rescan_start", lambda rels, md_redo=False: "stamp")
    monkeypatch.setattr(E, "start_batch", lambda a, rels: picked.extend(rels))
    every = [s["rel"] for s in out["songs"]]
    assert E.scan_songs(every)["n"] == 3
    assert sorted(picked) == sorted(r for r in every if got[r.split("/")[-1]])  # Scan takes exactly the Not scanned songs


def test_old_scan_rows(tmp_path, monkeypatch):
    """Andy's card Dec 24 17:15 (unify idea 2): a song an older Scan heard says Old scan and Scan takes it; one heard by
    today's Scan does not; his work never does."""
    monkeypatch.setattr(E, "md_redo_rels", lambda: [])
    monkeypatch.setattr(E, "rel_to_path", lambda r: tmp_path / r)
    for n in ("A - One.flac", "B - Two.flac", "C - Three.flac"):
        (tmp_path / n).write_bytes(b"x")
    tr = {"A - One.flac": {"st": "done", "beats_by": "md_beat_this", "scan_v": E.SCAN_VERSION},
          "B - Two.flac": {"st": "done", "beats_by": "md_beat_this", "scan_v": E.SCAN_VERSION - 1},
          "C - Three.flac": {"st": "done", "beats_by": "md_beat_this", "scan_v": E.SCAN_VERSION - 1}}
    monkeypatch.setattr(E, "tray_map", lambda: tr)
    monkeypatch.setattr(E, "mark_of", lambda p: {"locked": True} if p.name.startswith("C") else {})
    monkeypatch.setattr(E, "keeps", lambda r, m, x, a, c: bool(m.get("locked")))
    monkeypatch.setattr(E, "answer_key", lambda: {})
    monkeypatch.setattr(E, "_checked", lambda: {})
    takes, old = E.scan_takes(list(tr), with_redo=True)
    assert old == {"B - Two.flac"} and takes == {"B - Two.flac"}


def test_list_follows_a_scan_setting_change(drive, monkeypatch):
    """Bug scan Dec 24 evening #1: the kept list watched the songs but not settings.json, so a Preferences > Scan change
    (or putting it back) left every song on its old status: "Old scan" stuck, or Ready when it should say Old scan."""
    root, nb = drive
    monkeypatch.setattr(E, "_nb", lambda: nb)
    monkeypatch.setattr(E, "ROOT", root)
    monkeypatch.setattr(E, "_LIB_ROWS", {})
    monkeypatch.setattr(E, "_LIB_ALL", {})
    monkeypatch.setattr(E, "_FOLDER_BYTES", {"": (9e18, 1)})
    a = write(root / "Soul" / "A - One.flac", song_audio(0))
    nb.update(a, by="app", vocals="Male")
    E.STATE.mkdir(parents=True, exist_ok=True)
    (E.STATE / "settings.json").write_text("{}")
    sig = E.scan_sig(a)
    row = {"rel": "Soul/A - One.flac", "st": "done", "beats_by": "md_beat_this", "scan_v": E.SCAN_VERSION, "scan_sig": sig}
    monkeypatch.setattr(E, "tray_map", lambda: {row["rel"]: row})
    monkeypatch.setattr(E, "tray", lambda: [row])
    assert [s["oldscan"] for s in E.library("")["songs"]] == [False]
    import time
    time.sleep(0.01)
    (E.STATE / "settings.json").write_text('{"driftMs": 45}')  # a Scan setting changes: the song is out of date
    assert [s["oldscan"] for s in E.library("")["songs"]] == [True]
    time.sleep(0.01)
    (E.STATE / "settings.json").write_text('{"driftMs": 30}')  # put back: up to date again
    assert [s["oldscan"] for s in E.library("")["songs"]] == [False]
