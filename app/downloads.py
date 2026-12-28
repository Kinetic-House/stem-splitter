"""The Downloads tab (Andy's grill, Dec 23 2026, thread "Add Downloads, Library, Exports tabs").

- Soulseek's finished downloads are renamed and filed into Music Stems / Era / Genre / Artist / Album / Song by
  themselves: once when the app opens, then about 30 s after each song finishes while it runs (filing.file_songs).
- A download whose genre nobody knows (no genre tag, artist not in the library, nothing online) waits under
  "Needs a genre"; Andy's right-click pick files it at once.
- New downloads then split and scan by themselves. The older songs Scan hasn't heard with md_beat_this wait for his
  "scan" as before (they are listed here as waiting, never started).
- The tab lists every song still on its way, in the folders it sits in, with its step:
  Downloading > Downloaded > Renamed > Split > Scanned > Set. A song leaves the list when he sets it.
- The Library tab lists every song except a new download still on its way (on_its_way): Andy's card 05:25 Dec 24,
  "Library, marked unscanned". Songs Scan hasn't heard with md_beat_this show there as "Not scanned".
"""
from __future__ import annotations

import os
import threading
import re
import time
from pathlib import Path

import engine as E

FILE = E.STATE / "downloads.json"
EVERY = 15  # seconds between looks at Soulseek's folder
def genres() -> list:
    """Settings > Downloads > Genres (the catalog's list until Andy edits it)."""
    import filing
    return filing.genre_list()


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
    """Soulseek's folders. Andy 05:06 Dec 23: downloads still coming sit in Soulseek/downloading, beside complete."""
    import catalog as C
    st = E.settings()
    dd = C.downloads_dirs(st)
    if not st.get("downloadsIncomplete"):
        for name in ("downloading", "incomplete"):
            if (dd["complete"].parent / name).is_dir() and dd["complete"].parent / name != dd["complete"]:
                dd["incomplete"] = dd["complete"].parent / name
                break
    return dd


# ---------- Problems (Andy's grill 05:18 Dec 23): every problem file in one folder, a folder per reason ----------
PROBLEM_DIRS = {"not lossless": "Not lossless", "damaged": "Damaged"}  # every other reason filing gives -> "Couldn't file"
STAY = {"still downloading", "gone", "no genre"}  # these stay where they are (no genre: his right-click files it)


def problems_dir() -> Path:
    return E.app_home() / "Problems"


def to_problems(p: Path, why: str) -> Path | None:
    """Move a download that can't be filed into Stem App/Problems/<reason>/ (never deleted; the record keeps where it
    came from)."""
    sub = PROBLEM_DIRS.get(why, "Couldn't file")
    dest = problems_dir() / sub / p.name
    k = 2
    while dest.exists():
        dest = dest.with_name(f"{p.stem} ({k}){p.suffix}")
        k += 1
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        import shutil
        shutil.move(str(p), str(dest))
    except OSError as e:
        E._log(f"Downloads: couldn't move {p.name} to Problems ({e})")
        return None
    d = _read()
    d.setdefault("problems", {})[str(dest)] = {"why": why, "from": str(p), "at": time.time()}
    d["skipped"].pop(str(p), None)
    _write(d)
    E._log(f"Downloads: {p.name} -> Problems/{sub} ({why})")
    return dest


def move_old_damaged():
    """Andy 05:18 Dec 23 (card): Stem App/Damaged joins the Problems folder, as Problems/Damaged. Once; undo = move the
    folder back."""
    old, new = E.app_home() / "Damaged", problems_dir() / "Damaged"
    if old.is_dir() and not new.exists():
        try:
            new.parent.mkdir(parents=True, exist_ok=True)
            old.rename(new)
            E._log(f"Problems: moved {old} -> {new} (to undo, move it back)")
        except OSError as e:
            E._log(f"Problems: couldn't move the Damaged folder ({e})")


def auto_on() -> bool:
    """Filing by itself is a switch in the ⋯ menu. Andy set the library sorting aside on Dec 23 (04:18 UTC), so it
    starts off: until he turns it on, the tab only shows what Soulseek is downloading and what it has finished."""
    return bool(E.settings().get("autoFile"))


def set_auto(on: bool) -> dict:
    E.save_settings({"autoFile": bool(on)})
    _VIEW["at"] = 0.0
    return {"autoFile": auto_on()}


# Andy 16:20 Dec 23 ("add the switch"): splitting + scanning filed downloads is its own ⋯ switch, OFF until he turns it
# on, and it can skip Electronic ("dont do electronic"). Off = filed songs just wait (Processing) until he presses Scan.
def auto_new_on() -> bool:
    """Settings > General > "Split and scan new songs": one switch for the watched folder's new songs and filed
    downloads (Andy's grill Dec 23 merged the two; it starts Off)."""
    return scan_on() and E.settings().get("watchStart", "On") != "Off"


def set_auto_new(on: bool) -> dict:
    E.save_settings({"watchStart": "On" if on else "Off", "autoNewSet": True})
    set_scan(bool(on))
    return {"autoNew": auto_new_on()}


def migrate_settings():
    """Once: the merged switch starts Off (Andy, Dec 23: "Start Off")."""
    if not E.settings().get("autoNewSet"):
        set_auto_new(False)


def discogs_key_file() -> Path:
    return E.app_home() / "Catalog" / "discogs-token.txt"


def set_discogs_key(key: str) -> dict:
    """Settings > Downloads > Discogs key: kept only on Andy's drive (Stem App/Catalog), never in the repo or the
    settings file; the app never sends it back to the page."""
    key = (key or "").strip()
    f = discogs_key_file()
    if key:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(key + "\n")
        os.environ["DISCOGS_TOKEN"] = key
    else:
        f.unlink(missing_ok=True)
        os.environ.pop("DISCOGS_TOKEN", None)
    return {"hasKey": bool(key)}


def has_discogs_key() -> bool:
    return bool(os.environ.get("DISCOGS_TOKEN")) or discogs_key_file().exists()


def prefs() -> dict:
    """What the Settings window shows that isn't a plain setting (Andy's grill Dec 23)."""
    dd = dirs()
    return {"autoNew": auto_new_on(), "autoFile": auto_on(), "hasDiscogsKey": has_discogs_key(), "genres": genres(),
            "complete": str(dd["complete"]), "incomplete": str(dd["incomplete"]), "found": dd["complete"].is_dir(),
            "soulseek": str(dd["complete"].parent), "root": str(E.ROOT)}


def soulseek_parts(p: Path) -> dict:
    """Andy's grill Dec 24: ONE Downloads folder (Soulseek's own); the app finds "downloading" and "completed" in it.
    A folder with neither is taken as the finished-downloads folder itself."""
    done = next((p / n for n in ("complete", "completed", "Complete", "Completed") if (p / n).is_dir()), None)
    part = next((p / n for n in ("downloading", "incomplete", "Downloading", "Incomplete") if (p / n).is_dir()), None)
    if done is None:
        return {"downloads": str(p), "downloadsIncomplete": str(part) if part else ""}
    return {"downloads": str(done), "downloadsIncomplete": str(part or (p / "downloading"))}


def scan_on() -> bool:
    return bool(E.settings().get("autoScan", False))


def scan_skip() -> list:
    return list(E.settings().get("autoScanSkip", ["Electronic"]))


def set_scan(on=None, skip_electronic=None) -> dict:
    ch = {}
    if on is not None:
        ch["autoScan"] = bool(on)
    if skip_electronic is not None:
        sk = [g for g in scan_skip() if g != "Electronic"]
        ch["autoScanSkip"] = sk + (["Electronic"] if skip_electronic else [])
    if ch:
        E.save_settings(ch)
    _VIEW["at"] = 0.0
    if not scan_on():
        d = _read()
        if d["pending"]:  # nothing piles up while it's off, so turning it on later never starts a big backlog
            d["pending"] = []
            _write(d)
    return {"autoScan": scan_on(), "skipElectronic": "Electronic" in scan_skip()}


def _wants_scan(row: dict) -> bool:
    return scan_on() and (row.get("genre") or "") not in set(scan_skip())


def md_heard(x: dict | None) -> bool:
    return bool(x) and x.get("st") == "done" and str(x.get("beats_by") or "").startswith("md")


def is_set(m: dict) -> bool:
    return bool(m.get("locked") or m.get("confirmed"))


def new_rels() -> set:
    """The songs the Downloads filer brought into the library (from Soulseek)."""
    return set(_read()["songs"])


def on_its_way(rel: str, new: set | None = None) -> bool:
    """A new download stays in the Downloads tab (and out of the Library) until it is filed and split. Every other song
    is in the Library, scanned or not (Andy's card 05:25 Dec 24, which replaces his 02:55 Dec 23 "Library = songs
    md_beat_this heard": 2,188 filed and split songs were stuck in Downloads waiting for the held catch-up scan)."""
    if rel not in (new_rels() if new is None else new):
        return False
    return not _split(E.rel_to_path(rel), rel)


def in_library(rel: str, x: dict | None, m: dict, new: set | None = None) -> bool:
    return is_set(m) or not on_its_way(rel, new)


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
    import cuts
    import lossless
    import stepset  # Settings › Lossless check On/Off, and its rule (stepset.TABLE)
    for p in paths:
        p = Path(p)
        # Andy Dec 27: live versions and alternate cuts are spotted BEFORE the file check. Only marked: the song files as usual
        cut = cuts.check(p, online) if p.exists() and stepset.on("cutCheck") else None
        if p.exists() and not os.environ.get("STEMAPP_NO_LOSSLESS") and stepset.on("losslessCheck"):
            lc = lossless.check(p)
            # Settings › Lossless check › "Wall and flicker must agree" Off: a wall alone is enough
            if not lc["ok"] or (not stepset.on("lossBoth") and lc.get("cutoff")):  # a FLAC made from an MP3: its top end cut off like a wall AND flickering under it
                to = to_problems(p, "not lossless")
                if cut and to:  # the mark shows on the Problem row too: he may want another version, not another copy
                    cuts.keep(to, cut)
                rows.append({"old": str(p), "new": None, "skipped": "not lossless", "step": "skipped", "cutoff": lc["cutoff"]})
                continue
        else:
            lc = {}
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
                if lc.get("maybe"):  # a wall alone: kept, with a small mark in the Quality column (Andy 22:47 Dec 23)
                    d["songs"][rel]["maybe_mp3"] = lc.get("cutoff")
                if cut:
                    cuts.keep(Path(row["new"]), cut)
                d["skipped"].pop(row["old"], None)
                if _wants_scan(row):
                    d["pending"] = sorted(set(d["pending"]) | {rel})
                filed.append(rel)
                for was in row.get("replaced") or []:  # a better copy of a library song nobody had worked on
                    E._log(f"Downloads: {Path(row['new']).name} is a better copy of {was}; that copy is set aside")
            elif row.get("moved_to"):  # already in the library: filing set it aside (Music Stems (set aside))
                d["skipped"].pop(row["old"], None)
                E._log(f"Downloads: {Path(row['old']).name} is already in the library -> {row['moved_to']}")
            elif row["skipped"] in STAY:
                if row["skipped"] == "no genre":
                    d["skipped"][row["old"]] = {"why": row["skipped"], "mtime": _mt(Path(row["old"]))}
            else:
                _write(d)
                to_problems(Path(row["old"]), row["skipped"])
                continue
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
    """Andy 02:56 Dec 23: new downloads split and scan by themselves; the older backlog never starts here. Since 16:20
    Dec 23 only when ⋯ > "Split and scan downloads by themselves" is on (off by default)."""
    if os.environ.get("STEMAPP_NO_AUTOSCAN") == "1":
        return
    d = _read()
    if not scan_on():
        if d["pending"]:
            d["pending"] = []
            _write(d)
        return
    skip = set(scan_skip())
    todo = [r for r in d["pending"] if E.rel_to_path(r).is_file() and not _genre_of(r) in skip]
    if not todo or E.JOB["running"]:
        return
    # taken off the list BEFORE the run starts: a restart or a Stop never starts the same songs again by themselves
    d["pending"] = []
    _write(d)
    try:
        E.start_batch(E.last_answers(), only=todo)
        E._log(f"Downloads: splitting and scanning {len(todo)} new song{'s' if len(todo) > 1 else ''}")
    except RuntimeError as e:
        d = _read()
        d["pending"] = sorted(set(d["pending"]) | set(todo))  # a run started first: try again next look
        _write(d)
        E._log(f"Downloads: {e}")


def _genre_of(rel: str) -> str:
    """Music Stems/<Era>/<Genre>/...: the genre is the second folder (or, after Andy reorders the folders in
    Settings > Downloads > Renaming, whichever of the first three is a genre)."""
    parts = rel.split("/")
    g = set(genres())
    hit = next((x for x in parts[:3] if x in g), None)
    return hit or (parts[1] if len(parts) > 2 else "")


def pick_genre(path: str, genre: str) -> dict:
    """Right-click > genre on a song under "Needs a genre": it files at once with his pick."""
    if genre not in genres():
        raise ValueError(f"pick one of {', '.join(genres())}")
    d = _read()
    d["skipped"].pop(path, None)
    _write(d)
    return file_now([path], genres={path: genre})


def pick_folder(which: str = "complete") -> dict:
    """Settings > Downloads > Completed / Downloading folder: the Mac's own folder picker, for the folders Soulseek
    puts finished downloads ("complete") and downloads still coming ("incomplete") in."""
    import subprocess
    import sys
    if sys.platform != "darwin":
        raise RuntimeError("The folder picker only works on the Mac.")
    which = which if which in ("incomplete", "soulseek") else "complete"
    cur = dirs()["complete"].parent if which == "soulseek" else dirs()[which]
    what = "downloads in (the one holding downloading and completed)" if which == "soulseek" else "downloads still coming in" if which == "incomplete" else "finished downloads"
    script = f'POSIX path of (choose folder with prompt "Pick the folder Soulseek saves {what} in" default location POSIX file "{cur if cur.is_dir() else Path.home()}")'
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        return {"cancelled": True}
    p = Path(r.stdout.strip()).resolve()
    E.save_settings(soulseek_parts(p) if which == "soulseek" else {"downloads" if which == "complete" else "downloadsIncomplete": str(p)})
    _VIEW["at"] = 0.0
    threading.Thread(target=file_now, daemon=True).start()
    return {"folder": str(p)}


def step_of(rel: str, x: dict | None, m: dict) -> tuple[int, str]:
    """(step index 0 Downloading .. 5 Set, its word) for a song already in the library."""
    import catalog as C
    if is_set(m):
        return 5, "Set"
    if md_heard(x):
        return 4, "Scanned, ready to check"
    p = E.rel_to_path(rel)
    st = (x or {}).get("st")
    split = _split(p, rel)
    renamed = C.era_of_folder(Path(rel).parts[0]) if Path(rel).parts else False
    if split:
        return 3, "Scanning" if st in ("running", "queued") else "Split, waiting for scan"
    if st in ("running", "queued"):
        return (2 if renamed else 1), "Splitting stems"
    if renamed:
        return 2, "Renamed and filed"
    return 1, "Downloaded"


# Andy's words (Dec 23 05:37-05:42): Downloading > Processing > Problem. Once filed and split a new download moves to
# the Library (Andy's card 05:25 Dec 24, which dropped the "Completed" rows waiting there for a scan).
STATUS = ["Downloading", "Processing", "Problem"]




def _split_name(name: str, folder: str = "") -> tuple[str, str]:
    """("Artist", "Title") from a file name in any style the library or Soulseek uses (app/songname.py). With no
    artist in the name, an album folder named "Artist - Album" gives it."""
    import songname
    n = songname.parse(Path(name).stem)
    if n["artist"]:
        return n["artist"], n["title"]
    if " - " in folder:
        return re.sub(r"^\d{4}\s*-\s*", "", folder.split(" - ", 1)[0]).strip(), n["title"]
    return "", n["title"]


_QUAL: dict = {}  # path -> (mtime, "FLAC 24 · 96k"): the header read is quick, but ~2,200 rows on his 4TB add up


def quality(p: Path) -> str:
    """ "FLAC 16 · 44.1k" from the file's header (Andy's grill Dec 23 19:39: a Quality column on Downloads). """
    try:
        mt = p.stat().st_mtime
    except OSError:
        return ""
    k = str(p)
    if k in _QUAL and _QUAL[k][0] == mt:
        return _QUAL[k][1]
    q = ""
    try:
        import soundfile as sf
        i = sf.info(str(p))
        bits = {"PCM_16": "16", "PCM_24": "24", "PCM_32": "32", "PCM_S8": "8", "PCM_U8": "8", "FLOAT": "32f", "DOUBLE": "64f"}.get(i.subtype, "")
        sr = i.samplerate / 1000
        q = " · ".join(x for x in [f"{i.format} {bits}".strip(), f"{sr:g}k"] if x)
    except Exception:  # noqa: BLE001  (MP3s, damaged or half-written files: the type from the name)
        q = p.suffix.lstrip(".").upper()
    _QUAL[k] = (mt, q)
    return q


def _row(kind: str, status: str, name: str, where: str, **kw) -> dict:
    """One Downloads row. Andy's grill Dec 23 19:26-20:03 (thread "Unify the Downloads, Library and Exports song
    lists"): Status, Progress (why), Quality, Soulseek folder, then Song · Artist, Era, Genre, Date Modified."""
    p = Path(kw["path"]) if kw.get("path") else (E.rel_to_path(kw["rel"]) if kw.get("rel") else None)
    if p is not None:
        kw.setdefault("quality", "Not lossless" if kw.get("why") == "not lossless" or "Not lossless" in p.parts else quality(p))
        if kw.pop("maybe_mp3", None):  # a wall but no flicker: kept, marked
            kw["quality"] += " · maybe MP3"
        kw.setdefault("mtime", _mt(p))
        import cuts
        kw.setdefault("cut", cuts.mark(p))
    if kw.get("path") and str(where).startswith("Soulseek › "):
        kw.setdefault("from", where.split(" › ", 1)[1])
    artist, title = _split_name(name, kw.pop("folder", ""))
    if not artist and kw.get("rel"):  # the artist folder it's filed under (app/layout.py; Garage has none)
        import layout
        artist = layout.where(kw["rel"])["artist"] or ""
    return {"kind": kind, "status": status, "artist": artist, "title": title, "where": where, **kw}


_SPLIT: set = set()  # songs seen with stems (stems never go away by themselves: no need to look again)
_VLOCK = threading.Lock()


def view() -> dict:
    """Every song on its way, one row each, for the Downloads tab. On Andy's Mac (~2,200 rows on a 4TB drive) working
    it out takes up to ~50 s, so the tab gets the last list at once and a fresh one is worked out behind it."""
    if (_VIEW["out"] is None or time.time() - _VIEW["at"] >= EVERY) and _VLOCK.acquire(blocking=False):
        def run():
            try:
                _view_now()
            except Exception as e:  # noqa: BLE001
                E._log(f"Downloads: list failed ({e})")
            finally:
                _VLOCK.release()
        threading.Thread(target=run, daemon=True).start()
    if _VIEW["out"] is None:  # the first list after a restart takes a while on his Mac (~2 min while filing runs)
        return {"loading": True, "rows": [], "counts": {}, "statuses": STATUS, "auto": auto_on(), "scan": scan_on(),  "skipElectronic": "Electronic" in scan_skip(), "genres": genres(),
                "complete": str(dirs()["complete"]), "found": True}
    return _VIEW["out"]


def _split(p: Path, rel: str) -> bool:
    if rel in _SPLIT:
        return True
    if E.stem_path(p, "drm") or E.stem_path(p, "ton") or E.stem_path(p, "vox"):
        _SPLIT.add(rel)
        return True
    return False


def _view_now() -> dict:
    tray_sig = _mt(E.STATE / "tray.json")
    sig = (tray_sig, _mt(FILE))
    d = _read()
    dd = dirs()
    tm = E.tray_map()
    rows, sets = [], E.set_rels()
    auto = auto_on()
    def sk(p: Path, base: Path) -> str:  # "Soulseek › complete › Album folder"
        sub = p.parent.relative_to(base).parts[:1]
        return " › ".join(["Soulseek", base.name, *sub])
    if dd["incomplete"] != dd["complete"]:
        for p in _audio_files(dd["incomplete"]):
            rows.append(_row("file", "Downloading", p.name, sk(p, dd["incomplete"]), path=str(p), folder=p.parent.name))
    for p in _audio_files(dd["complete"]):
        if p.name.upper().startswith("INCOMPLETE") or not _settled(p):
            rows.append(_row("file", "Downloading", p.name, sk(p, dd["complete"]), path=str(p), folder=p.parent.name))
            continue
        s = d["skipped"].get(str(p))
        if s:
            rows.append(_row("file", "Problem", p.name, sk(p, dd["complete"]), path=str(p), folder=p.parent.name, why=s["why"], needs=s["why"] == "no genre"))
        else:
            rows.append(_row("file", "Processing", p.name, sk(p, dd["complete"]), path=str(p), folder=p.parent.name, why="filing next" if auto else "filing is off"))
    pr = d.get("problems", {})
    for sub in sorted(problems_dir().glob("*")) if problems_dir().is_dir() else []:
        for p in _audio_files(sub):
            rec = pr.get(str(p), {})
            rows.append(_row("problem", "Problem", p.name, "Problems › " + sub.name, path=str(p), why=rec.get("why") or sub.name.lower()))
    for r in sorted(d["songs"]):  # only new downloads: the rest of the library is in the Library tab
        if r not in sets and not on_its_way(r, d["songs"]):
            continue  # filed and split: in the Library now (Andy's card 05:25 Dec 24)
        x = tm.get(r)
        m = {"locked": r in sets}
        if is_set(m) or not E.rel_to_path(r).is_file():
            continue
        name = Path(r).name
        where = " › ".join(Path(r).parts[:2]) if len(Path(r).parts) > 2 else Path(r).parts[0]
        if (x or {}).get("st") == "failed":
            fl = (x.get("flags") or ["failed"])[0]
            rows.append(_row("song", "Problem", name, where, rel=r, why=("damaged" if "decode" in fl or "damaged" in fl else fl)[:80]))
            continue
        word = step_of(r, x, m)[1]
        splitting = word == "Splitting stems"
        why = "splitting" if splitting else "filed, splitting next"
        # next: what the main button does with the row (Dec 24 architecture review idea 2: the page reads this, never
        # the hover words). "split" = filed, waiting for its split and scan. Rows still downloading, filing, splitting
        # or needing Andy carry none.
        rows.append(_row("song", "Processing", name, where, rel=r, new=True, why=why, next=None if splitting else "split", maybe_mp3=(d["songs"].get(r) or {}).get("maybe_mp3")))
    counts = {k: sum(1 for x in rows if x["status"] == k) for k in STATUS}
    out = {"complete": str(dd["complete"]), "incomplete": str(dd["incomplete"]), "found": dd["complete"].is_dir(),
           "rows": rows, "counts": counts, "statuses": STATUS, "auto": auto, "scan": scan_on(),  "skipElectronic": "Electronic" in scan_skip(), "genres": genres(),
           "busy": STATE["busy"], "looked": STATE["looked"]}
    _VIEW.update(at=time.time(), sig=sig, out=out)
    return out


_WAKE = threading.Event()


def refresh() -> dict:
    """Right-click the Downloads tab > Refresh (Andy 22:41 Dec 23): look at Soulseek's folder now, not in 15 s."""
    _VIEW["at"] = 0.0
    _WAKE.set()
    view()
    return {"ok": True}


def start_loop():
    """Andy 02:48 + 02:58 Dec 23 (again in the pipeline grill, 22:41): look at Soulseek's folder when the app opens,
    then every EVERY s (a download is filed about 30 s after Soulseek finishes it), or at once on Refresh."""
    move_old_damaged()
    view()  # start working out the Downloads list now, so the tab is ready sooner

    def loop():
        while True:
            _WAKE.clear()
            STATE["busy"] = True
            try:
                if auto_on():
                    file_now()
                STATE["error"] = None
            except Exception as e:  # noqa: BLE001
                STATE["error"] = str(e)
                E._log(f"Downloads: look failed ({e})")
            STATE.update(busy=False, looked=time.time())
            _WAKE.wait(EVERY)
    threading.Thread(target=loop, daemon=True).start()
