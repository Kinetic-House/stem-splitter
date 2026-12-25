"""Song notebooks (Andy 2026-12-14, thread "Give each song one notebook", ADR 0086).

Everything the app knows about one song lives in ONE notebook, and every part of the app reads and saves a
song's facts through this module only:

- marks: The One / Intro / Pickup / Section, parts, fills, loops, starts/ends, notes, tags, feel, key, type, answers...
- grid: the song's beats and downbeats (Beat This, or the grid rebuilt from Andy's marks) and the tempo note
- answer: the copy kept for tuning when Andy touched the song (was answer-key.json, keyed by path)
- history: every change with its date and what it replaced, so any save can be undone

Andy's rules (grill, 2026-12-14 04:17-04:19 UTC):
1. Notebooks live on the 4TB in "Stem App/Notebooks", not on a Mac, so they travel with the drive.
2. A song is found by its SOUND, not its name or folder: moving or renaming a file in Finder keeps its answers.
3. The exact same recording in two places shares one notebook.
4. Every change is kept, with its date.
5. A new copy of a song (say a fresh download of a damaged file) takes the old answers only if it lines up with
   the old one (same length, same loudness outline at the same time); otherwise it starts fresh.

How a song is found, cheapest first (resolving paths and decoding on the 4TB is slow):
  1. the index says this path had this size and date before -> its sound id
  2. another known file has the same size and the same number of samples (moved or renamed in Finder) -> that id
  3. decode 20 s from the middle and hash the samples (only when a notebook must be written, or deep=True).
     Same samples = same recording, whatever the file is called, FLAC or WAV.
A path the index has never seen, with no size match, has no notebook yet: reads return {} without decoding.
"""
from __future__ import annotations

import re
import base64
import copy
import hashlib
import json
import os
import threading
import time
from pathlib import Path

AUDIO = {".flac", ".wav", ".aif", ".aiff"}
V = 1
_LOCK = threading.RLock()
_HOME: list = [Path(os.environ["STEMAPP_NOTEBOOKS"])] if os.environ.get("STEMAPP_NOTEBOOKS") else [None]
_IDX: dict = {"paths": None, "by_size": {}, "by_sid": {}, "dirty": 0, "flushed": 0.0, "checked": {}, "prev": {}, "gone": set()}
_DOCS: dict = {}  # id -> doc, this process's copy; dropped whenever another process writes (the stamp moves)
_STAMP: dict = {"seen": None, "t": 0.0}
CARRY = True  # rule 5 on; the move-over turns it off (it writes each song's own answers)
OUTLINE_HZ = 50  # loudness outline used to check that a new copy lines up with the old one (20 ms steps)


# ---------- where ----------
def set_home(p):
    """Stem App/Notebooks on the 4TB. The engine sets it; tests point it at a temp folder."""
    if os.environ.get("STEMAPP_NOTEBOOKS"):
        p = os.environ["STEMAPP_NOTEBOOKS"]
    p = Path(p)
    with _LOCK:
        if _HOME[0] != p:
            _HOME[0] = p
            _IDX.update(paths=None, by_size={}, by_sid={}, dirty=0, checked={})
            _DOCS.clear()
            _STAMP.update(seen=None, t=0.0)


def home() -> Path:
    if _HOME[0] is None:
        raise RuntimeError("notebook home not set")
    return _HOME[0]


def _drive_root() -> Path:
    return home().parent.parent  # <drive>/Stem App/Notebooks -> <drive>


def _key(p: Path) -> str:
    """Path as stored: relative to the drive (Music Stems/..., Stem App/...), so another Mac with the 4TB matches."""
    p = Path(os.path.abspath(p))
    try:
        return p.relative_to(_drive_root()).as_posix()
    except ValueError:
        return p.as_posix()


def _unkey(k: str) -> Path:
    return Path(k) if k.startswith("/") else _drive_root() / k


def _doc_file(sid: str) -> Path:
    return home() / "songs" / sid[:2] / (sid + ".json")


def _write_json(f: Path, obj):
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    tmp.replace(f)


def _read_json(f: Path, default):
    try:
        return json.loads(f.read_text())
    except (OSError, ValueError):
        return default


# ---------- the stamp: one small file that moves on every write, so caches know when to look again ----------
def stamp() -> float:
    try:
        return (home() / "stamp").stat().st_mtime_ns
    except OSError:
        return 0


def _touch():
    f = home() / "stamp"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(f"{os.getpid()} {time.time()}")
    _STAMP.update(seen=stamp(), t=time.time())


def _fresh():
    """Drop this process's copies if anyone else wrote since (checked at most once a second)."""
    now = time.time()
    if now - _STAMP["t"] < 1.0:
        return
    s = stamp()
    if _STAMP["seen"] is not None and s != _STAMP["seen"]:
        flush(force=True)  # keep what this process found before re-reading what the others wrote
        _DOCS.clear()
        _IDX.update(paths=None, by_size={}, by_sid={}, checked={})
    _STAMP.update(seen=s, t=now)


# ---------- the index: path -> (size, date, sound id) ----------
def _index() -> dict:
    if _IDX["paths"] is None:
        _IDX["paths"] = _read_json(home() / "index.json", {}).get("paths", {})
        bs: dict = {}
        bsid: dict = {}  # sound id -> its paths (Dec 25 indexes: paths_of read every path in the index)
        for k, (size, _mt, sid, *rest) in _IDX["paths"].items():
            bs.setdefault(size, {})[sid] = rest[0] if rest else None
            bsid.setdefault(sid, {})[k] = None  # a dict keeps the index order (answers() takes the newest path)
        _IDX["by_size"] = bs
        _IDX["by_sid"] = bsid
    return _IDX["paths"]


def flush(force: bool = False):
    """Write the index (batched: finding thousands of songs shouldn't rewrite it thousands of times)."""
    with _LOCK:
        if _IDX["paths"] is None or not _IDX["dirty"]:
            return
        if force or _IDX["dirty"] >= 50 or time.time() - _IDX["flushed"] > 5:
            on_disk = _read_json(home() / "index.json", {}).get("paths", {})
            on_disk.update(_IDX["paths"])  # another process may have added songs meanwhile
            for k in list(on_disk):
                if k in _IDX.get("gone", set()):
                    on_disk.pop(k)
            _write_json(home() / "index.json", {"v": V, "paths": on_disk})
            _IDX.update(dirty=0, flushed=time.time())


import atexit  # noqa: E402

atexit.register(lambda: _HOME[0] is not None and flush(force=True))


def _remember(p: Path, size: int, mt: int, sid: str, frames):
    idx, k = _index(), _key(p)
    old = idx.get(k)
    if old and old[2] != sid:
        _IDX["by_sid"].get(old[2], {}).pop(k, None)
    idx[k] = [size, mt, sid, frames]
    _IDX["by_sid"].setdefault(sid, {})[k] = None
    _IDX["by_size"].setdefault(size, {})[sid] = frames
    _IDX["dirty"] += 1
    flush()


def _frames(p: Path):
    try:
        import soundfile as sf
        return int(sf.info(str(p)).frames)
    except Exception:  # noqa: BLE001
        return None


def sound_id(p: Path) -> str:
    """The recording's id: a hash of 20 s of samples from the middle plus its length. Damaged files that can't be
    decoded get an id from their bytes instead (they can't be compared by sound)."""
    try:
        import soundfile as sf
        with sf.SoundFile(str(p)) as f:
            n, sr = f.frames, f.samplerate
            w = min(n, 20 * sr)
            f.seek(max(0, (n - w) // 2))
            y = f.read(w, dtype="int16", always_2d=True)
        h = hashlib.sha1(f"{n}:{sr}:{y.shape[1]}".encode())
        h.update(y.tobytes())
        return "s" + h.hexdigest()[:24]
    except Exception:  # noqa: BLE001
        h = hashlib.sha1(str(p.stat().st_size).encode())
        with open(p, "rb") as f:
            h.update(f.read(1 << 20))
        return "b" + h.hexdigest()[:24]


def id_of(song: Path, deep: bool = False) -> str | None:
    """The sound id of a song file, or None when it has never been seen and deep is False."""
    song = Path(song)
    with _LOCK:
        _fresh()
        idx = _index()
        k = _key(song)
        hit = idx.get(k)
        now = time.time()
        if hit and not deep and now - _IDX["checked"].get(k, 0) < 10:  # checked a moment ago (writes always look)
            return hit[2]
        try:
            st = song.stat()
        except OSError:
            return hit[2] if hit else None
        size, mt = st.st_size, st.st_mtime_ns
        if hit and hit[0] == size and hit[1] == mt:
            _IDX["checked"][k] = now
            return hit[2]
        same = _IDX["by_size"].get(size) or {}
        if same:  # moved or renamed in Finder: same bytes on disk
            fr = _frames(song)
            for sid, f2 in same.items():
                if f2 is None or f2 == fr:
                    _remember(song, size, mt, sid, fr)
                    _IDX["checked"][k] = now
                    return sid
        if not (deep or hit):
            return None
        sid = sound_id(song)  # tags edited (Mixed In Key), a new copy, or a first write: listen
        if hit and hit[2] != sid:
            _IDX.setdefault("prev", {})[k] = hit[2]  # a new copy in the old one's place (rule 5 looks here)
        _remember(song, size, mt, sid, _frames(song))
        _IDX["checked"][k] = now
        return sid


def paths_of(sid: str) -> list[Path]:
    """Every file known to be this recording, the ones still on disk first."""
    with _LOCK:
        _index()
        ks = list(_IDX["by_sid"].get(sid, ()))
    ps = [_unkey(k) for k in ks]
    return sorted(ps, key=lambda p: not p.exists())


# ---------- notebooks ----------
def _blank(sid: str) -> dict:
    return {"v": V, "id": sid, "marks": {}, "grid": None, "answer": None, "length": None, "outline": None,
            "history": []}


def _load(sid: str) -> dict:
    d = _DOCS.get(sid)
    if d is None:
        d = _read_json(_doc_file(sid), None) or _blank(sid)
        _DOCS[sid] = d
    return d


def _save(doc: dict):
    _write_json(_doc_file(doc["id"]), doc)
    _DOCS[doc["id"]] = doc
    _touch()


def exists(song: Path) -> bool:
    sid = id_of(song)
    return bool(sid) and _doc_file(sid).exists()


def read(song: Path) -> dict:
    """The song's marks (a copy: changing it changes nothing until update/put)."""
    sid = id_of(song)
    if not sid:
        return {}
    with _LOCK:
        return normalize(copy.deepcopy(_load(sid)["marks"]))  # old names read the new way (nothing on disk changes)


def doc(song: Path) -> dict | None:
    sid = id_of(song)
    if not sid:
        return None
    with _LOCK:
        if not (_doc_file(sid).exists() or sid in _DOCS):
            return None
        d = copy.deepcopy(_load(sid))
        d["marks"] = normalize(d.get("marks") or {})
        return d


def _open_for_write(song: Path) -> dict:
    sid = id_of(song, deep=True)
    d = _load(sid)
    if not _doc_file(sid).exists() and not d["history"]:
        _first_sight(song, d)
    k = _key(song)
    seen = d.setdefault("seen", [])
    if k in seen:
        seen.remove(k)
    seen.append(k)  # last = where it was last saved from
    return d


def _log(d: dict, by: str, why: str, was: dict, new_keys: list, grid_was="__same__", answer_was="__same__"):
    e = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "by": by, "why": why, "was": was, "new_keys": new_keys}
    if grid_was != "__same__":
        e["grid_was"] = grid_was
    if answer_was != "__same__":
        e["answer_was"] = answer_was
    d["history"].append(e)


def update(song: Path, by: str = "app", why: str = "", **fields) -> dict:
    """Change some of the song's marks; every change is kept in its history."""
    with _LOCK:
        d = _open_for_write(song)
        new = copy.deepcopy(d["marks"])
        new.update(copy.deepcopy(fields))
        return _replace(d, normalize(new), by, why)


def _replace(d: dict, marks: dict, by: str, why: str) -> dict:
    old = d["marks"]
    was = {k: v for k, v in old.items() if marks.get(k, "__gone__") != v}
    new = [k for k in marks if k not in old]
    if was or new:
        d["marks"] = marks
        _log(d, by, why, was, new)
        _save(d)
    return copy.deepcopy(marks)


def put(song: Path, marks: dict | None, by: str = "app", why: str = "") -> dict:
    """Replace the song's marks as a whole (None or {} empties them, which is also kept in the history)."""
    with _LOCK:
        return _replace(_open_for_write(song), normalize(copy.deepcopy(marks or {})), by, why)


# ---------- the grid ----------
def grid(song: Path):
    """(beats, downbeats, note) or None."""
    sid = id_of(song)
    if not sid:
        return None
    with _LOCK:
        g = _load(sid).get("grid")
    if not g:
        return None
    import numpy as np
    return np.asarray(g["beats"], float), np.asarray(g["downs"], float), g.get("note", "")


def grid_model(song: Path) -> str | None:
    """The beat tracker that heard the song's current grid (None for grids kept before Dec 21)."""
    sid = id_of(song)
    if not sid:
        return None
    with _LOCK:
        g = _load(sid).get("grid")
    return (g or {}).get("model")


def first_grid(song: Path):
    """The grid as the beat tracker first heard it (the oldest one in the history, else today's): (beats, downs, note)
    or None. Andy Dec 19 (He's Mine): a regrid must start from the song, not from a grid re-tracked from old marks."""
    sid = id_of(song)
    if not sid:
        return None
    with _LOCK:
        d = _load(sid)
    g = next((e["grid_was"] for e in d.get("history") or [] if e.get("grid_was")), None) or d.get("grid")
    if not g:
        return None
    import numpy as np
    return np.asarray(g["beats"], float), np.asarray(g["downs"], float), g.get("note", "")


def set_grid(song: Path, beats, downs, note: str = "", by: str = "app", why: str = "", model: str | None = None):
    g = {"beats": [round(float(x), 5) for x in beats], "downs": [round(float(x), 5) for x in downs], "note": note or ""}
    if model:  # which beat tracker heard it (Dec 21: tests and Check use only songs md_beat_this heard)
        g["model"] = model
    with _LOCK:
        d = _open_for_write(song)
        if d.get("grid") == g:
            return
        _log(d, by, why, {}, [], grid_was=d.get("grid"))
        d["grid"] = g
        _save(d)


def forget_grid(song: Path, by: str = "app", why: str = "track the beats again"):
    sid = id_of(song)
    if not sid:
        return
    with _LOCK:
        d = _load(sid)
        if d.get("grid") is None:
            return
        _log(d, by, why, {}, [], grid_was=d["grid"])
        d["grid"] = None
        _save(d)


def folder_grids(songs) -> dict:
    """{file name: (beats, downbeats)} for the songs that have a grid (the library's BPM column)."""
    out = {}
    for s in songs:
        g = grid(s)
        if g is not None:
            out[Path(s).name] = (g[0], g[1])
    return out


# ---------- answers kept for tuning ----------
def set_answer(song: Path, answer: dict | None, by: str = "andy"):
    with _LOCK:
        d = _open_for_write(song)
        if d.get("answer") == answer:
            return
        _log(d, by, "answer for tuning", {}, [], answer_was=d.get("answer"))
        d["answer"] = answer
        _save(d)
        a = _read_json(home() / "answers.json", {})
        if answer is None:
            a.pop(d["id"], None)
        else:
            a[d["id"]] = {**answer, "_path": _key(song)}
        _write_json(home() / "answers.json", a)


def answers(to_rel=None) -> dict:
    """All answers, by the song's CURRENT path (wherever it has moved to). to_rel turns a path into the app's rel.
    A song no longer on disk (its folder was trashed) keeps its answer under the last path it had, because the
    learning still uses it from the saved listening."""
    out = {}
    for sid, a in _read_json(home() / "answers.json", {}).items():
        ps = [p for p in paths_of(sid) if p.exists()]
        a = dict(a)
        last, rel = a.pop("_path", None), a.pop("_rel", None)
        if ps:
            where = ps[-1]
        elif rel:
            out[rel] = a
            continue
        elif last:
            where = _unkey(last)
        else:
            continue
        try:
            out[to_rel(where) if to_rel else str(where)] = a
        except Exception:  # noqa: BLE001  outside the library
            continue
    return out


def keep_answer_without_audio(rel: str, answer: dict):
    """For the move-over: an answer whose song file is gone (trashed test folders) is kept under its old rel."""
    with _LOCK:
        a = _read_json(home() / "answers.json", {})
        a["r" + hashlib.sha1(rel.encode()).hexdigest()[:24]] = {**answer, "_rel": rel}
        _write_json(home() / "answers.json", a)


# ---------- history and undo ----------
def history(song: Path) -> list:
    d = doc(song)
    return d["history"] if d else []


def last_change(song: Path, skip=None) -> dict | None:
    """The newest change in the song's history that skip(entry) doesn't pass over (no copy of the whole history:
    the song list asks this for every song). None when the song has no notebook or no such change."""
    sid = id_of(song)
    if not sid:
        return None
    with _LOCK:
        if not (_doc_file(sid).exists() or sid in _DOCS):
            return None
        for e in reversed(_load(sid)["history"]):
            if not (skip and skip(e)):
                return copy.deepcopy(e)
    return None


def undo(song: Path, to: int | None = None, by: str = "andy") -> dict:
    """Step back. to=None undoes the last change; to=N puts the song back as it was before change N
    (history index), undoing every change after it too. The undo itself is kept in the history."""
    with _LOCK:
        d = _open_for_write(song)
        h = d["history"]
        if not h:
            raise ValueError("nothing to undo")
        start = len(h) - 1 if to is None else int(to)
        if not 0 <= start < len(h):
            raise ValueError("no such change")
        m, g, a = copy.deepcopy(d["marks"]), copy.deepcopy(d.get("grid")), copy.deepcopy(d.get("answer"))
        for e in reversed(h[start:]):
            for k in e.get("new_keys", []):
                m.pop(k, None)
            m.update(copy.deepcopy(e.get("was", {})))
            if "grid_was" in e:
                g = copy.deepcopy(e["grid_was"])
            if "answer_was" in e:
                a = copy.deepcopy(e["answer_was"])
        was = {k: v for k, v in d["marks"].items() if m.get(k, "__gone__") != v}
        new = [k for k in m if k not in d["marks"]]
        _log(d, by, f"undo to before change {start + 1} ({h[start]['at']})", was, new,
             grid_was=d.get("grid") if g != d.get("grid") else "__same__",
             answer_was=d.get("answer") if a != d.get("answer") else "__same__")
        d["marks"], d["grid"] = m, g
        _save(d)
    if a != d.get("answer"):
        set_answer(song, a, by=by)
    return copy.deepcopy(m)


def position(song: Path) -> int:
    """How many changes the song has had (undo(song, to=position) goes back to this moment)."""
    return len(history(song))


# ---------- moves, copies and new copies ----------
def moved(old: Path, new: Path):
    """The app renamed or moved a file itself: point the index at the new path straight away."""
    with _LOCK:
        idx = _index()
        hit = idx.pop(_key(old), None)
        if hit:
            _IDX["by_sid"].get(hit[2], {}).pop(_key(old), None)
        _IDX.setdefault("gone", set()).add(_key(old))
        if hit:
            try:
                st = Path(new).stat()
                _remember(Path(new), st.st_size, st.st_mtime_ns, hit[2], hit[3] if len(hit) > 3 else None)
            except OSError:
                pass
        flush(force=True)


def outline(p: Path):
    """Loudness outline at 50 steps a second (one byte each), to check a new copy lines up with the old one."""
    try:
        import numpy as np
        import soundfile as sf
        y, sr = sf.read(str(p), dtype="float32", always_2d=True)
        y = np.abs(y).mean(axis=1)
        hop = max(1, sr // OUTLINE_HZ)
        n = len(y) // hop
        e = np.sqrt(np.square(y[:n * hop]).reshape(n, hop).mean(axis=1))
        e = np.sqrt(e / (e.max() or 1.0))
        return base64.b64encode((e * 255).astype(np.uint8).tobytes()).decode(), len(y) / sr
    except Exception:  # noqa: BLE001
        return None, None


def lines_up(old_b64: str, old_len: float, new_b64: str, new_len: float) -> bool:
    """Same length (within half a second) and the loudness peaks fall at the same time (within one 20 ms step)."""
    if not (old_b64 and new_b64 and old_len and new_len) or abs(old_len - new_len) > 0.5:
        return False
    import numpy as np
    a = np.frombuffer(base64.b64decode(old_b64), np.uint8).astype(float)
    b = np.frombuffer(base64.b64decode(new_b64), np.uint8).astype(float)
    n = min(len(a), len(b))
    if n < OUTLINE_HZ * 5:
        return False
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    best, lag_at = -2.0, 0
    for lag in range(-25, 26):  # up to half a second either way
        x, y = (a[lag:], b[:n - lag]) if lag >= 0 else (a[:n + lag], b[-lag:])
        den = float(np.sqrt((x * x).sum() * (y * y).sum())) or 1.0
        c = float((x * y).sum()) / den
        if c > best:
            best, lag_at = c, lag
    return abs(lag_at) <= 1 and best >= 0.9


def _first_sight(song: Path, d: dict):
    """A notebook is about to be written for a recording that has none. Keep its outline, and if an older copy of
    the same song (same place, or same file name) has answers and lines up, carry them over (rule 5)."""
    d["outline"], d["length"] = outline(song)
    if not CARRY:
        return
    k = _key(song)
    name = Path(song).name.lower()
    cands = [_IDX.get("prev", {}).get(k)] if _IDX.get("prev", {}).get(k) else []
    for k2, v in list(_index().items()):
        if v[2] != d["id"] and (k2 == k or Path(k2).name.lower() == name):
            cands.append(v[2])
    for sid in dict.fromkeys(cands):
        f = _doc_file(sid)
        if not f.exists():
            continue
        old = _read_json(f, None)
        if not old or not (old.get("marks") or old.get("grid")):
            continue
        if lines_up(old.get("outline"), old.get("length"), d["outline"], d["length"]):
            d["marks"], d["grid"] = copy.deepcopy(old.get("marks") or {}), copy.deepcopy(old.get("grid"))
            d["carried_from"] = sid
            _log(d, "app", f"carried over from an older copy ({sid}): same length, lines up", {},
                 list(d["marks"]), grid_was=None)
            return
        d.setdefault("not_carried", []).append(sid)


# ---------- old answers read the new way (each rule change is converted here, once) ----------
# Andy 2026-12-14 00:19 local: 8 part types (Intro, Verse, Pre, Chorus, Post, Bridge, Instrumental, Break); Andy 2026-12-17: Outro is
# back as a 9th, so an Outro reads as Outro again.
from parttypes import OLD_NAMES as OLD_PART_NAMES  # noqa: E402  (the part-type table, parttypes.py)


def pre_name(v):
    """Andy 2026-12-13 23:21: "Pre-chorus" is called "Pre" across the whole app (old saved names read as Pre).
    2026-12-14: Build-up reads as Pre, Groove A/B/C as Instrumental. 2026-12-22 (SongFormer's 7 names + Post, his card):
    Post-chorus reads as Post, Break and Breakdown as Instrumental."""
    if not isinstance(v, str):
        return v
    for a, b in OLD_PART_NAMES:
        v = re.sub(r"(?<![\w-])" + re.escape(a) + r"(?![\w-])", b, v)
    return v


def normalize(e: dict) -> dict:
    if not isinstance(e, dict):
        return e
    for p in (e.get("parts") or []) + (e.get("loops") or []):
        if isinstance(p, dict):
            for k in ("name", "part"):
                if k in p:
                    p[k] = pre_name(p[k])
    if isinstance(e.get("from"), dict):
        e["from"] = {k: pre_name(v) for k, v in e["from"].items()}
    # ADR 0083: the Intro and the Pickup have their own slots. Old marks kept a Pickup in the Intro's slot.
    if e.get("intro") == "pickup":
        if e.get("pickup_time") is None:
            e["pickup_time"], e["pickup_beat"], e["pickup_how"] = e.get("intro_time"), e.get("intro_beat"), e.get("intro_how")
        e["intro"], e["intro_time"], e["intro_beat"] = "none", None, None
        e.pop("intro_how", None)
    return e
