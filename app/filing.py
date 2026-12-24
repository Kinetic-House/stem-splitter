"""File new downloads into the catalog by themselves (Andy, Dec 23 2026: "rename and file on open").

    file_songs(paths)  -> {"songs": [{"old", "new", "skipped", "step"}...], "undo": stamp}
    undo(stamp)        -> {"back": n}

Runs inside the app (under E.LOCK), so the server keeps running. Each download goes to
Music Stems / Era / Genre / Artist - Album (year) / Song / "Artist - Song (ful).flac", by the same rules as the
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


def library_artists() -> dict:
    return _kept("artists", _library_artists)


def _library_artists() -> dict:
    """{artist (plain words): genre} from the songs already in the library: the new layout's Era/Genre/Artist folders,
    and the old genre folders (Motown, Old R&B...) by the artist in each song's name. Most songs wins."""
    votes = {}
    for era in (d for d in E.ROOT.iterdir() if d.is_dir() and C.era_of_folder(d.name)):
        for g in (d for d in era.iterdir() if d.is_dir() and (d.name in C.GENRES or d.name in genre_list() or d.name == "Soul")):
            for a in (d for d in g.iterdir() if d.is_dir()):
                name = a.name.split(" - ")[0] if " - " in a.name else a.name  # "Artist - Album (year)"
                gname = "R&B" if g.name == "Soul" else g.name
                votes.setdefault(C._norm(name), {}).setdefault(gname, 0)
                votes[C._norm(name)][gname] += 1
    for rel in E.songs_under(""):
        p = E.rel_to_path(rel)
        if C.era_of_folder(Path(rel).parts[0]):
            continue
        g = C.genre_of(E.path_to_rel(p.parent))["genre"]
        a = (E.parse_song_name(p.stem).get("artist") or "").strip()
        if g and a:
            votes.setdefault(C._norm(a), {}).setdefault(g, 0)
            votes[C._norm(a)][g] += 1
    return {a: max(v, key=v.get) for a, v in votes.items()}


_KEPT = {}


def _kept(name: str, build, ttl: float = 600):
    """The library walks are kept 10 minutes (the Downloads tab files one song every 15 s)."""
    hit = _KEPT.get(name)
    if hit and time.time() - hit[0] < ttl and hit[2] == str(E.ROOT):
        return hit[1]
    v = build()
    _KEPT[name] = (time.time(), v, str(E.ROOT))
    return v


def library_songs() -> dict:
    return _kept("songs", _library_songs)


def _library_songs() -> dict:
    """(artist, title) in plain words -> rel, for every full song already in Music Stems."""
    out = {}
    for rel in E.songs_under(""):
        n = E.parse_song_name(Path(rel).stem)
        if n.get("artist") and n.get("title"):
            out.setdefault((C._norm(n["artist"]), C._norm(C.lookup_title(n["title"]))), rel)
    return out


def genre_list(st: dict | None = None) -> list:
    """Settings > Downloads > Genres: the genres new songs file under (Andy's grill Dec 23). Until Andy edits the list
    it is the catalog's own (catalog.GENRES)."""
    st = st if st is not None else E.settings()
    g = [str(x).strip() for x in (st.get("genres") or []) if str(x).strip()]
    return g or list(C.GENRES)


def naming_of(st: dict) -> dict:
    """Settings > Downloads > Renaming, for catalog_move._dest (new downloads only)."""
    return {"blocks": st.get("fBlocks") or ["Artist", "Song"], "folders": st.get("fFolders") or list(M.FOLDER_BLOCKS),
            "clash": st.get("fClash") or "V2", "plain": str(st.get("fArt") or "").startswith("Plain")}


def _guess_genre(t: dict, artist: str, lib: dict, online: bool, cache: dict) -> tuple[dict, str]:
    """Andy, Dec 23: the file's genre tag; else the same artist already in the library; else MusicBrainz's genre
    for the artist. ({"genre", "styles"}, where it came from)."""
    g = C.genre_from_tag(t.get("genre", ""))
    if g["genre"]:
        return g, "file info"
    if lib.get(C._norm(artist)):
        return {"genre": lib[C._norm(artist)], "styles": g["styles"]}, "artist in the library"
    if online and artist:
        mb = C.artist_genre(artist, cache)
        if mb:
            return {"genre": mb, "styles": g["styles"]}, "MusicBrainz artist"
    return g, "none"


def file_songs(paths, online: bool = True, settings: dict | None = None, genres: dict | None = None) -> dict:
    """File each finished download. Returns one row per path: its old path, new path (None when skipped), the
    reason it was skipped ("still downloading", "not audio", "damaged", "no genre",
    "couldn't make a FLAC copy", "already in the library" (that copy is moved to Stem App/Removed songs/Duplicates/
    Soulseek, its row says where under "moved_to"), "gone"), and its step ("filed" / "skipped"). genres = {path: genre} picked by
    Andy (right-click "Needs a genre"), which wins over every guess."""
    dirs = C.downloads_dirs(settings if settings is not None else E._read(E.STATE / "settings.json", {}))
    stamp = time.strftime("%Y%m%d-%H%M%S")
    undo_file = M.logs_dir() / f"filed-{stamp}.json"
    log = {"stamp": stamp, "kind": "downloads", "moves": [], "made": [], "originals": []}
    out, taken = [], set()
    picked = {str(Path(k)): v for k, v in (genres or {}).items()}
    lib, have = None, None
    cache = E._read(M._mb_cache_file(), {})
    C.load_keys(E.app_home())
    st = E.settings()  # Settings > Downloads (Andy's grill Dec 23): genres, lookups, renaming
    allowed = genre_list(st)
    custom = {x.lower(): x for x in allowed if x not in C.GENRES}
    C.LOOKUP_OFF.clear()
    C.LOOKUP_OFF.update(k for k, sk in (("discogs", "lookDiscogs"), ("deezer", "lookDeezer")) if st.get(sk) == "Off")
    naming = naming_of(st)
    dupes = []
    ready = []  # the slow part (online lookups, FLAC copies) runs without the app's lock, so the app stays quick
    for raw in paths:
        p = Path(raw)
        row = {"old": str(p), "new": None, "skipped": _why_not(p, dirs), "step": "skipped"}
        out.append(row)
        if row["skipped"]:
            continue
        t = C.tags(p)
        artist = (t.get("artist") or E.parse_song_name(p.stem).get("artist") or "").strip()
        if str(p) in picked:
            g, gfrom = {"genre": picked[str(p)], "styles": C.genre_from_tag(t.get("genre", ""))["styles"]}, "you"
        else:
            if lib is None and not C.genre_from_tag(t.get("genre", ""))["genre"]:
                lib = library_artists()
            g, gfrom = _guess_genre(t, artist, lib or {}, online, cache)
            tag = str(t.get("genre") or "").strip().lower()
            if tag in custom:  # a genre Andy added: a file whose genre tag says it exactly
                g, gfrom = {"genre": custom[tag], "styles": g["styles"]}, "file info"
        title = (t.get("title") or E.parse_song_name(p.stem).get("title") or "").strip()
        if have is None:
            have = library_songs()
        if artist and title and (k := (C._norm(artist), C._norm(C.lookup_title(title)))) in have:
            row["skipped"] = "already in the library"
            row["keeper"] = have[k] if isinstance(have, dict) else None
            dupes.append((p, row))  # Andy Dec 23 (card): the Soulseek copy goes to Removed songs, so complete empties
            continue
        f = M._facts(p, online, cache, folder={**g, "decade": None}, prefer_tags=True)
        import stepset
        rx = C.remix_of(f.get("title") or title) if stepset.on("remixRule") else None  # Settings › Rename and file
        if rx:  # Andy's grill Dec 23: "Remixer - Song", filed under the remixer, Singles, in the remix's own year
            f["artist"], f["title"], f["album"] = rx[0], rx[1], "Singles"
            f["year"] = C.year_of_tag(t) or f["year"]
            f["era"] = C.era_of(f["year"]) or f.get("era")
            row["remix"] = {"remixer": rx[0], "song": rx[1]}
        if f["genre"] and f["genre"] not in allowed:  # a genre Andy took off the list: he picks one
            f["genre"] = None
        if not f["genre"]:
            row["skipped"] = "no genre"
            continue
        if not f["year"] and f["genre"] == "Electronic":  # Andy Dec 23 09:20: SoundCloud-style Electronic -> 2020's
            f["year"], f["year_from"] = M.NO_YEAR, M.NO_YEAR_FROM
        elif not f["year"]:
            f["year_from"] = "none"
        f["bpm"], f["key"] = t.get("bpm") or t.get("tbpm"), t.get("initialkey") or t.get("key")
        flac = None
        if p.suffix.lower() != ".flac":
            flac = M.logs_dir() / "making" / f"{stamp}-{len(ready)}.flac"
            if not _to_flac(p, flac):
                row["skipped"] = "couldn't make a FLAC copy"
                continue
        ready.append((p, row, f, gfrom, flac))
    with E.LOCK:  # only the moves and writes
        for p, row in dupes:
            if not p.exists():
                continue
            try:
                rel = p.relative_to(dirs["complete"])
            except ValueError:
                rel = Path(p.name)
            # Andy Dec 23 20:36: the spare copy goes to Music Stems (set aside), beside where the kept song lives
            keep = row.get("keeper")
            to = E.set_aside_dir() / (Path(keep).parent / p.name if keep else Path("Soulseek") / rel)
            if to.exists():
                continue
            to.parent.mkdir(parents=True, exist_ok=True)
            M._mv(p, to)
            log["moves"].append([str(p), str(to)])
            row["moved_to"] = str(to)
            E._write(undo_file, log)
        for p, row, f, gfrom, flac in ready:
            if not p.exists():
                row["skipped"] = "gone"
                if flac:
                    flac.unlink(missing_ok=True)
                continue
            dest, moves = M._dest(p, f, taken, files=[p], join=True, naming=naming)
            new = Path(moves[0][1])
            new.parent.mkdir(parents=True, exist_ok=True)
            if flac:
                new = new.with_suffix(".flac")
                M._mv(flac, new)
                keep = originals_dir() / dest.relative_to(E.ROOT) / p.name
                keep.parent.mkdir(parents=True, exist_ok=True)
                M._mv(p, keep)
                log["made"].append(str(new))
                log["originals"].append([str(p), str(keep)])
            else:
                M._mv(p, new)
                log["moves"].append([str(p), str(new)])
            C.write_info(new, M._info_fields(f))
            library_songs().setdefault((C._norm(f["artist"]), C._norm(C.lookup_title(f["title"]))), E.path_to_rel(new))
            row.update(new=str(new), step="filed", era=f["era"], genre=f["genre"], album=f["album"],
                       year=f["year"], year_from=f["year_from"], genre_from=gfrom)
            E._write(undo_file, log)
    M.save_cache(cache)
    filed = sum(1 for r in out if r["step"] == "filed")
    moved = filed + sum(1 for r in out if r.get("moved_to"))
    if moved:
        E._write(undo_file, log)
    return {"songs": out, "filed": filed, "undo": stamp if moved else None}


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
            while p not in (E.ROOT, originals_dir(), E.app_home(), E.app_home() / "Removed songs", E.set_aside_dir()) and \
                    E.app_home().parent in p.parents and p.exists() and not any(
                    x for x in p.iterdir() if not x.name.startswith("._") and x.name != ".DS_Store"):
                for x in p.iterdir():
                    x.unlink()
                p.rmdir()
                p = p.parent
    return {"back": back}
