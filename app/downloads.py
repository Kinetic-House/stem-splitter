"""The Downloads tab (Andy's grill, Dec 23 2026, thread "Add Downloads, Library, Exports tabs").

- Soulseek's finished downloads are renamed and filed into Music Stems / Era / Genre / Artist / Album / Song by
  themselves: once when the app opens, then about 30 s after each song finishes while it runs (filing.file_songs).
- A download whose genre nobody knows (no genre tag, artist not in the library, nothing online) waits under
  "Needs a genre"; Andy's right-click pick files it at once.
- New downloads then split and scan by themselves. The older songs Scan hasn't heard with md_beat_this wait for his
  "scan" as before (they are listed here as waiting, never started).
- The tab lists every song still on its way, in the folders it sits in, with its step:
  Downloading > Downloaded > Renamed > Split > Scanned > Set. A song leaves the list when he sets it.
- The Library tab lists only the songs Scan heard with md_beat_this, plus anything he set (in_library).
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import engine as E

FILE = E.STATE / "downloads.json"
EVERY = 15  # seconds between looks at Soulseek's folder
STEPS = ["Downloading", "Downloaded", "Renamed", "Split", "Scanned", "Set"]
GENRES = ["Soul", "R&B", "Pop", "Rock", "Electronic", "Hip Hop"]
AUDIO = {".flac", ".wav", ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".aif", ".aiff", ".wma", ".alac"}
STATE = {"looked": 0.0, "busy": False, "last": None, "error": None}
_VIEW: dict = {"at": 0.0, "sig": None, "out": None}


def _read() -> dict:
    d = E._read(FILE, {})
    d.setdefault("songs", {})  # library rel -> {"at", "from", "genre_from"}: songs that came in through Downloads
    d.setdefault("skipped", {})  # download path -> {"why", "mtime"}: not filed yet, and why
    d.setdefault("pending", [])  # filed songs still to start splitting and scanning (a run was going)
    return d


def _write(d: dict):
    E._write(FILE, d)


def dirs() -> dict:
    import catalog as C
    return C.downloads_dirs(E.settings())


def auto_on() -> bool:
    """Filing by itself is a switch in the ⋯ menu. Andy set the library sorting aside on Dec 23 (04:18 UTC), so it
    starts off: until he turns it on, the tab only shows what Soulseek is downloading and what it has finished."""
    return bool(E.settings().get("autoFile"))


def set_auto(on: bool) -> dict:
    E.save_settings({"autoFile": bool(on)})
    _VIEW["at"] = 0.0
    return {"autoFile": auto_on()}


def md_heard(x: dict | None) -> bool:
    return bool(x) and x.get("st") == "done" and str(x.get("beats_by") or "").startswith("md")


def is_set(m: dict) -> bool:
    return bool(m.get("locked") or m.get("confirmed"))


def in_library(rel: str, x: dict | None, m: dict) -> bool:
    """Andy 02:55 Dec 23: the Library is every song the app has scanned with (md_)Beat This. A song he set stays too."""
    return md_heard(x) or is_set(m)


def _audio_files(root: Path) -> list[Path]:
    out = []
    if not root.is_dir():
        return out
    for dp, dns, fns in os.walk(root):
        dns[:] = [n for n in dns if not n.startswith((".", "@"))]  # Finder/NAS litter (.DS_Store, @eaDir)
        for n in fns:
            if not n.startswith(".") and Path(n).suffix.lower() in AUDIO:
                out.append(Path(dp) / n)
    return sorted(out)


def _settled(p: Path) -> bool:
    try:
        import filing
        return time.time() - p.stat().st_mtime >= filing.SETTLE_S
    except OSError:
        return False


def file_now(paths=None, genres: dict | None = None) -> dict:
    """File the finished downloads (all of them, or these paths), one song at a time so the app stays free between
    songs (the online lookups take a few seconds each). Filed songs start splitting and scanning."""
    import filing
    d = _read()
    dd = dirs()
    if paths is None:
        paths = [p for p in _audio_files(dd["complete"]) if _settled(p)]
        # a song skipped before is tried again only when its file changed (no online lookups every 15 s)
        paths = [p for p in paths if not (d["skipped"].get(str(p), {}).get("mtime") == _mt(p))]
    filed, rows = [], []
    online = os.environ.get("STEMAPP_FILING_OFFLINE") != "1"
    for p in paths:
        try:
            r = filing.file_songs([str(p)], online=online, genres=genres)
        except Exception as e:  # noqa: BLE001
            E._log(f"Downloads: couldn't file {Path(p).name} ({e})")
            continue
        for row in r["songs"]:
            rows.append(row)
            d = _read()
            if row["step"] == "filed":
                rel = E.path_to_rel(Path(row["new"]))
                d["songs"][rel] = {"at": time.time(), "from": row["old"], "genre_from": row.get("genre_from"),
                                   "undo": r.get("undo")}
                d["skipped"].pop(row["old"], None)
                d["pending"] = sorted(set(d["pending"]) | {rel})
                filed.append(rel)
            elif row["skipped"] != "still downloading":
                d["skipped"][row["old"]] = {"why": row["skipped"], "mtime": _mt(Path(row["old"]))}
            _write(d)
    if filed:
        E._log(f"Downloads: filed {len(filed)} new song{'s' if len(filed) > 1 else ''}")
        _VIEW["at"] = 0.0
    start_pending()
    return {"filed": filed, "songs": rows}


def _mt(p: Path):
    try:
        return p.stat().st_mtime_ns
    except OSError:
        return None


def start_pending():
    """Andy 02:56 Dec 23: new downloads split and scan by themselves; the older backlog never starts here."""
    if os.environ.get("STEMAPP_NO_AUTOSCAN") == "1":
        return
    d = _read()
    todo = [r for r in d["pending"] if E.rel_to_path(r).is_file()]
    if not todo or E.JOB["running"]:
        return
    try:
        E.start_batch(E._read(E.STATE / "last-answers.json", E.DEFAULT_ANSWERS), only=todo)
        E._log(f"Downloads: splitting and scanning {len(todo)} new song{'s' if len(todo) > 1 else ''}")
        d = _read()
        d["pending"] = [r for r in d["pending"] if r not in set(todo)]
        _write(d)
    except RuntimeError as e:
        E._log(f"Downloads: {e}")


def pick_genre(path: str, genre: str) -> dict:
    """Right-click > genre on a song under "Needs a genre": it files at once with his pick."""
    if genre not in GENRES:
        raise ValueError(f"pick one of {', '.join(GENRES)}")
    d = _read()
    d["skipped"].pop(path, None)
    _write(d)
    return file_now([path], genres={path: genre})


def pick_folder() -> dict:
    """⋯ > Soulseek folder: the Mac's own folder picker, for the folder Soulseek puts finished downloads in."""
    import subprocess
    import sys
    if sys.platform != "darwin":
        raise RuntimeError("The folder picker only works on the Mac.")
    cur = dirs()["complete"]
    script = f'POSIX path of (choose folder with prompt "Pick the folder Soulseek saves finished downloads in" default location POSIX file "{cur if cur.is_dir() else Path.home()}")'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        return {"cancelled": True}
    p = Path(r.stdout.strip()).resolve()
    E.save_settings({"downloads": str(p)})
    _VIEW["at"] = 0.0
    threading.Thread(target=file_now, daemon=True).start()
    return {"folder": str(p)}


def step_of(rel: str, x: dict | None, m: dict) -> tuple[int, str]:
    """(step index into STEPS, its word) for a song already in the library."""
    import catalog as C
    if is_set(m):
        return 5, "Set"
    if md_heard(x):
        return 4, "Scanned, ready to check"
    p = E.rel_to_path(rel)
    st = (x or {}).get("st")
    split = bool(E.stem_path(p, "drm") or E.stem_path(p, "ton") or E.stem_path(p, "vox"))
    renamed = C.era_of_folder(Path(rel).parts[0]) if Path(rel).parts else False
    if split:
        return 3, "Scanning" if st in ("running", "queued") else "Split, waiting for scan"
    if st in ("running", "queued"):
        return (2 if renamed else 1), "Splitting stems"
    if renamed:
        return 2, "Renamed and filed"
    return 1, "Downloaded"


def view() -> dict:
    """Everything still on its way, for the Downloads tab. Kept 15 s (it walks the whole library)."""
    tray_sig = _mt(E.STATE / "tray.json")
    sig = (E._nb().stamp(), tray_sig, _mt(FILE))
    if _VIEW["out"] is not None and _VIEW["sig"] == sig and time.time() - _VIEW["at"] < EVERY:
        return _VIEW["out"]
    d = _read()
    dd = dirs()
    tm = E.tray_map()
    songs, sets = [], E.set_rels()
    for r in E.songs_under(""):
        x = tm.get(r)
        new = r in d["songs"]
        if md_heard(x) and not new:
            continue  # in the Library, done here
        m = E.mark_of(E.rel_to_path(r)) if new else {"locked": r in sets}  # every notebook read is slow: kept list
        if is_set(m):
            continue  # Andy 02:55 Dec 23: a song leaves Downloads when he sets it
        i, word = step_of(r, x, m)
        songs.append({"rel": r, "step": i, "word": word, "new": new, "running": (x or {}).get("st") == "running"})
    coming, needs, cant, got = [], [], [], []
    auto = auto_on()
    if dd["incomplete"] != dd["complete"]:
        for p in _audio_files(dd["incomplete"]):
            coming.append({"path": str(p), "name": p.name})
    for p in _audio_files(dd["complete"]):
        if p.name.upper().startswith("INCOMPLETE"):
            coming.append({"path": str(p), "name": p.name})
            continue
        if not auto:  # Andy 04:24 Dec 23: Downloading = what Soulseek is getting now, Downloaded = what it finished
            if _settled(p):
                got.append({"path": str(p), "name": p.name, "rel": str(p.relative_to(dd["complete"]))})
            else:
                coming.append({"path": str(p), "name": p.name})
            continue
        s = d["skipped"].get(str(p))
        if not _settled(p) or not s:
            if not _settled(p):
                coming.append({"path": str(p), "name": p.name})
            elif not s:
                coming.append({"path": str(p), "name": p.name, "filing": True})  # done downloading, filing next
            continue
        (needs if s["why"] == "no genre" else cant).append({"path": str(p), "name": p.name, "why": s["why"]})
    out = {"complete": str(dd["complete"]), "incomplete": str(dd["incomplete"]), "found": dd["complete"].is_dir(),
           "coming": coming, "needs": needs, "cant": cant, "got": got, "auto": auto, "songs": songs, "steps": STEPS, "genres": GENRES,
           "busy": STATE["busy"], "looked": STATE["looked"]}
    _VIEW.update(at=time.time(), sig=sig, out=out)
    return out


def start_loop():
    """Andy 02:48 + 02:58 Dec 23: file on open, then each download about 30 s after Soulseek finishes it."""
    def loop():
        while True:
            STATE["busy"] = True
            try:
                if auto_on():
                    file_now()
                STATE["error"] = None
            except Exception as e:  # noqa: BLE001
                STATE["error"] = str(e)
                E._log(f"Downloads: look failed ({e})")
            STATE.update(busy=False, looked=time.time())
            time.sleep(EVERY)
    threading.Thread(target=loop, daemon=True).start()
