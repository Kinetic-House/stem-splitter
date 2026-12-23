"""File new downloads into the catalog by themselves (Andy, Dec 23 2026: "rename and file on open").

    file_songs(paths)  -> {"songs": [{"old", "new", "skipped", "step"}...], "undo": stamp}
    undo(stamp)        -> {"back": n}

Runs inside the app (under E.LOCK), so the server keeps running. Each download goes to
Music Stems / Era / Genre / Artist / Album (year) / Song / "Artist - Song (ful).flac", by the same rules as the
library move (app/catalog.py, tools/catalog_move.py). Genre comes from the file's genre tag (a download has no
library folder yet). A download that isn't FLAC gets a FLAC copy in the library, and its original goes to
"Stem App/Originals" (never deleted). Every filing writes an undo list in Stem App/Logs/catalog.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

import catalog as C
import engine as E

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import catalog_move as M  # noqa: E402

AUDIO_IN = {".flac", ".wav"} | C.LOSSY
SETTLE_S = 30  # a file still being written to in the last 30 s counts as still downloading


def originals_dir() -> Path:
    return E.app_home() / "Originals"


def _why_not(p: Path, dirs: dict) -> str | None:
    """Why a download can't be filed yet, in plain words (None = it can)."""
    if not p.exists():
        return "gone"
    if p.name.startswith(".") or p.suffix.lower() not in AUDIO_IN:
        return "not audio"
    inc = dirs.get("incomplete")
    if inc and (inc == p or Path(inc) in p.parents):
        return "still downloading"
    if time.time() - p.stat().st_mtime < SETTLE_S:
        return "still downloading"
    try:
        import mutagen
        f = mutagen.File(str(p))
        if f is None or not getattr(f.info, "length", 0):
            return "damaged"
    except Exception:  # noqa: BLE001
        return "damaged"
    return None


def _to_flac(src: Path, dest: Path) -> bool:
    """A FLAC copy of a download (MP3, M4A...). ffmpeg first (reads everything), soundfile if there's no ffmpeg."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    ff = shutil.which("ffmpeg") or next((x for x in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg")
                                         if Path(x).exists()), None)
    try:
        if ff:
            subprocess.run([ff, "-nostdin", "-v", "error", "-y", "-i", str(src), "-map", "0:a:0",
                            "-map_metadata", "0", "-c:a", "flac", "-f", "flac", str(tmp)], check=True, timeout=600)
        else:
            import soundfile as sf
            data, sr = sf.read(str(src), always_2d=True)
            sf.write(str(tmp), data, sr, format="FLAC")
        tmp.rename(dest)
        return True
    except Exception:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        return False


def file_songs(paths, online: bool = True, settings: dict | None = None) -> dict:
    """File each finished download. Returns one row per path: its old path, new path (None when skipped), the
    reason it was skipped ("still downloading", "not audio", "damaged", "no genre in its file info",
    "couldn't make a FLAC copy", "gone"), and its step ("filed" / "skipped")."""
    dirs = C.downloads_dirs(settings if settings is not None else E._read(E.STATE / "settings.json", {}))
    stamp = time.strftime("%Y%m%d-%H%M%S")
    undo_file = M.logs_dir() / f"filed-{stamp}.json"
    log = {"stamp": stamp, "kind": "downloads", "moves": [], "made": [], "originals": []}
    out, taken = [], set()
    cache = E._read(M._mb_cache_file(), {})
    with E.LOCK:
        for raw in paths:
            p = Path(raw)
            row = {"old": str(p), "new": None, "skipped": _why_not(p, dirs), "step": "skipped"}
            out.append(row)
            if row["skipped"]:
                continue
            t = C.tags(p)
            f = M._facts(p, online, cache, folder={**C.genre_from_tag(t.get("genre", "")), "decade": None},
                         prefer_tags=True)
            if not f["genre"]:
                row["skipped"] = "no genre in its file info"
                continue
            if not f["year"]:
                f["year_from"] = "none"
            dest, moves = M._dest(p, f, taken, files=[p])
            new = Path(moves[0][1])
            if p.suffix.lower() != ".flac":
                new = new.with_suffix(".flac")
                if not _to_flac(p, new):
                    row["skipped"] = "couldn't make a FLAC copy"
                    continue
                keep = originals_dir() / dest.relative_to(E.ROOT) / p.name
                keep.parent.mkdir(parents=True, exist_ok=True)
                M._mv(p, keep)
                log["made"].append(str(new))
                log["originals"].append([str(p), str(keep)])
            else:
                new.parent.mkdir(parents=True, exist_ok=True)
                M._mv(p, new)
                log["moves"].append([str(p), str(new)])
            C.write_info(new, M._info_fields(f))
            row.update(new=str(new), step="filed", era=f["era"], genre=f["genre"], album=f["album"],
                       year=f["year"], year_from=f["year_from"])
            E._write(undo_file, log)
    E._write(M._mb_cache_file(), cache)
    filed = sum(1 for r in out if r["step"] == "filed")
    if filed:
        E._write(undo_file, log)
    return {"songs": out, "filed": filed, "undo": stamp if filed else None}


def undo(stamp: str) -> dict:
    """Put a filing back: each download returns to where it was, the FLAC copies made from MP3s etc. go, and the
    folders it made are removed when nothing else is in them."""
    log = E._read(M.logs_dir() / f"filed-{stamp}.json", None)
    if not log:
        raise FileNotFoundError(f"no filing called {stamp}")
    back, made_dirs = 0, set()
    with E.LOCK:
        for a, b in reversed(log["moves"]):
            a, b = Path(a), Path(b)
            if b.exists() and not a.exists():
                a.parent.mkdir(parents=True, exist_ok=True)
                M._mv(b, a)
                back += 1
                made_dirs.add(b.parent)
        for (a, keep), made in zip(reversed(log["originals"]), reversed(log["made"])):
            a, keep, made = Path(a), Path(keep), Path(made)
            if keep.exists() and not a.exists():
                a.parent.mkdir(parents=True, exist_ok=True)
                M._mv(keep, a)
                back += 1
                made_dirs |= {keep.parent, made.parent}
                made.unlink(missing_ok=True)  # the copy we made; the original is back
        for d in sorted(made_dirs, key=lambda p: -len(p.parts)):
            p = d
            while p not in (E.ROOT, originals_dir()) and p.exists() and not any(
                    x for x in p.iterdir() if not x.name.startswith("._") and x.name != ".DS_Store"):
                for x in p.iterdir():
                    x.unlink()
                p.rmdir()
                p = p.parent
    return {"back": back}
