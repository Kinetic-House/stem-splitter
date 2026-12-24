"""File new downloads into the catalog by themselves (Andy, Dec 23 2026: "rename and file on open").

    file_songs(paths)  -> {"songs": [{"old", "new", "skipped", "step"}...], "undo": stamp}
    undo(stamp)        -> {"back": n}

Runs inside the app (under E.LOCK), so the server keeps running. Each download goes to
Music Stems / Era / Genre / Artist - Album (year) / Song / "Artist - Song (ful).flac", by the same rules as the
overnight catalog job: app/placement.py decides where a song goes, app/samesong.py whether it's already there. Genre comes from the file's genre tag (a download has no
library folder yet). A download that isn't FLAC gets a FLAC copy in the library, and its original goes to
"Stem App/Originals" (never deleted). Every filing writes an undo list in Stem App/Logs/catalog.
"""
from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

import catalog as C
import engine as E
import moves as diary
import placement as P
import samesong as S
import songname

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
    import layout
    ok = set(C.GENRES) | set(genre_list()) | {"Soul"}
    for _era, gname, a in layout.artist_folders():  # Garage's song folders are not artists
        if gname not in ok:
            continue
        gname = "R&B" if gname == "Soul" else gname
        name = layout.artist_name(a.name)
        votes.setdefault(C._norm(name), {}).setdefault(gname, 0)
        votes[C._norm(name)][gname] += 1
    for rel in E.songs_under(""):
        p = E.rel_to_path(rel)
        if C.era_of_folder(Path(rel).parts[0]):
            continue
        g = C.genre_of(E.path_to_rel(p.parent))["genre"]
        a = (songname.parse(p.stem).get("artist") or "").strip()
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
    """samesong.who(artist, title) -> [rel, ...] for every full song already in Music Stems (every version: the
    Instrumental, the remix, a second take)."""
    out = {}
    for rel in E.songs_under(""):
        n = songname.parse(Path(rel).stem)
        if n.get("artist") and n.get("title"):
            out.setdefault(S.who(n["artist"], n["title"]), []).append(rel)
    return out


def _keeps_his_work(song: Path) -> bool:
    """A library copy with stems or a Scan never makes way for a better download (his answers live on it)."""
    try:
        return bool(E.song_status(song)) or bool(E._nb().grid(song))
    except Exception:  # noqa: BLE001
        return True


def already_there(p: Path, artist: str, title: str, have: dict) -> dict | None:
    """Is a download already in the library (samesong's rule)? None = file it. Else {"keeper": rel} (the download
    is the spare copy) or {"replaces": [rel...]} (the download is the better copy of library songs Andy hasn't
    worked on: those are set aside instead)."""
    rels = have.get(S.who(artist, title)) or []
    if not rels:
        return None
    items = []  # library copies first: on a tie the copy already there stays (file size alone is no better copy)
    for rel in rels:
        song = E.rel_to_path(rel)
        if not song.exists():
            continue
        n = songname.parse(song.stem)
        items.append({"item": ("lib", rel), "artist": n["artist"], "title": n["title"], "stem": song.name,
                      "length": S.length(song), "quality": S.quality(song)[:3]})
    items.append({"item": ("dl", str(p)), "artist": artist, "title": title, "stem": p.name, "length": S.length(p),
                  "quality": S.quality(p)[:3]})
    _kept, dups = S.copies(items)
    mine = next((kept for (kind, _x), kept in dups if kind == "dl"), None)
    if mine is not None:
        return {"keeper": mine[1]} if mine[0] == "lib" else None
    beaten = [rel for (kind, rel), kept in dups if kind == "lib" and kept[0] == "dl"]
    if not beaten:
        return None
    if any(_keeps_his_work(E.rel_to_path(r)) for r in beaten):  # his work stays: the download is the spare
        return {"keeper": beaten[0]}
    return {"replaces": beaten}


def genre_list(st: dict | None = None) -> list:
    """Settings > Downloads > Genres: the genres new songs file under (Andy's grill Dec 23). Until Andy edits the list
    it is the catalog's own (catalog.GENRES)."""
    st = st if st is not None else E.settings()
    g = [str(x).strip() for x in (st.get("genres") or []) if str(x).strip()]
    return g or list(C.GENRES)


def naming_of(st: dict) -> dict:
    """Settings > Downloads > Renaming, for placement.destination (new downloads only)."""
    return {"blocks": st.get("fBlocks") or ["Artist", "Song"], "folders": st.get("fFolders") or list(P.FOLDER_BLOCKS),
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
    "couldn't make a FLAC copy", "already in the library" (that copy is moved to Music Stems (set aside), its row
    says where under "moved_to"), "gone"), and its step ("filed" / "skipped"). A filed download that is a better copy
    of a library song Andy hasn't worked on says so under "replaced" (the library copy was set aside). genres = {path: genre} picked by
    Andy (right-click "Needs a genre"), which wins over every guess."""
    dirs = C.downloads_dirs(settings if settings is not None else E._read(E.STATE / "settings.json", {}))
    stamp = time.strftime("%Y%m%d-%H%M%S")
    undo_file, n = P.logs_dir() / f"filed-{stamp}.json", 1
    while undo_file.exists():  # two filings in one second must not overwrite each other's undo log
        n += 1
        stamp = f"{stamp[:15]}-{n}"
        undo_file = P.logs_dir() / f"filed-{stamp}.json"
    log = {"stamp": stamp, "kind": "downloads", "moves": [], "made": [], "originals": []}
    out, taken = [], set()
    picked = {str(Path(k)): v for k, v in (genres or {}).items()}
    lib, have = None, None
    cache = E._read(P.cache_file(), {})
    C.load_keys(E.app_home())
    st = E.settings()  # Settings > Downloads (Andy's grill Dec 23): genres, lookups, renaming
    allowed = genre_list(st)
    custom = {x.lower(): x for x in allowed if x not in C.GENRES}
    sources = P.year_sources(st)  # the year lookups in Andy's order, minus those switched off (idea 6)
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
        artist = (t.get("artist") or songname.parse(p.stem).get("artist") or "").strip()
        if str(p) in picked:
            g, gfrom = {"genre": picked[str(p)], "styles": C.genre_from_tag(t.get("genre", ""))["styles"]}, "you"
        else:
            if lib is None and not C.genre_from_tag(t.get("genre", ""))["genre"]:
                lib = library_artists()
            g, gfrom = _guess_genre(t, artist, lib or {}, online, cache)
            tag = str(t.get("genre") or "").strip().lower()
            if tag in custom:  # a genre Andy added: a file whose genre tag says it exactly
                g, gfrom = {"genre": custom[tag], "styles": g["styles"]}, "file info"
        title = (t.get("title") or songname.parse(p.stem).get("title") or "").strip()
        if have is None:
            have = library_songs()
        there = already_there(p, artist, title, have) if artist and title else None
        if there and there.get("keeper"):
            row["skipped"] = "already in the library"
            row["keeper"] = there["keeper"]
            dupes.append((p, row))  # Andy Dec 23 (card): the Soulseek copy is set aside, so complete empties
            continue
        f = P.for_download(p, t, g, online, cache, allowed, sources)
        if f.get("remix"):
            row["remix"] = f.pop("remix")
        if not f["genre"]:
            row["skipped"] = "no genre"
            continue
        if there and there.get("replaces"):
            row["replaces"] = there["replaces"]
        flac = None
        if p.suffix.lower() != ".flac":
            flac = P.logs_dir() / "making" / f"{stamp}-{len(ready)}.flac"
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
            P.move_file(p, to)
            diary.note(diary.new_op("set aside"), "set aside", p, to)
            log["moves"].append([str(p), str(to)])
            row["moved_to"] = str(to)
            E._write(undo_file, log)
        for p, row, f, gfrom, flac in ready:  # a better download: the bare library copy it beats is set aside first
            for rel in row.get("replaces") or []:
                old = E.rel_to_path(rel)
                if not p.exists() or not old.exists() or _keeps_his_work(old):
                    continue
                op = diary.new_op("set aside")
                for x in E._song_files(old):
                    to = E.set_aside_dir() / Path(rel).parent / x.name
                    if to.exists():
                        continue
                    to.parent.mkdir(parents=True, exist_ok=True)
                    P.move_file(x, to)
                    diary.note(op, "set aside", x, to, song=x == old)
                    log["moves"].append([str(x), str(to)])
                    if x == old:
                        E._nb().moved(old, to)
                row.setdefault("replaced", []).append(rel)
                for v in library_songs().values():
                    if rel in v:
                        v.remove(rel)
                E._write(undo_file, log)
        for p, row, f, gfrom, flac in ready:
            if not p.exists():
                row["skipped"] = "gone"
                if flac:
                    flac.unlink(missing_ok=True)
                continue
            dest, moves = P.destination(p, f, taken, files=[p], join=True, naming=naming)
            new = Path(moves[0][1])
            new.parent.mkdir(parents=True, exist_ok=True)
            try:
                got = p.stat().st_mtime  # when the download finished, for the song's history
            except OSError:
                got = None
            op = diary.new_op("filed")
            if flac:
                new = new.with_suffix(".flac")
                P.move_file(flac, new)
                keep = originals_dir() / dest.relative_to(E.ROOT) / p.name
                keep.parent.mkdir(parents=True, exist_ok=True)
                P.move_file(p, keep)
                log["made"].append(str(new))
                log["originals"].append([str(p), str(keep)])
                diary.note(op, "filed", p, new, got=got, orig=keep)
            else:
                P.move_file(p, new)
                log["moves"].append([str(p), str(new)])
                diary.note(op, "filed", p, new, got=got)
            C.write_info(new, P.info_fields(f))
            library_songs().setdefault(S.who(f["artist"], f["title"]), []).append(E.path_to_rel(new))
            row.update(new=str(new), step="filed", era=f["era"], genre=f["genre"], album=f["album"],
                       year=f["year"], year_from=f["year_from"], genre_from=gfrom)
            E._write(undo_file, log)
    P.save_cache(cache)
    filed = sum(1 for r in out if r["step"] == "filed")
    moved = filed + sum(1 for r in out if r.get("moved_to"))
    if moved:
        E._write(undo_file, log)
    return {"songs": out, "filed": filed, "undo": stamp if moved else None}


def undo(stamp: str) -> dict:
    """Put a filing back: each download returns to where it was, the FLAC copies made from MP3s etc. go, and the
    folders it made are removed when nothing else is in them. A song Scan renamed since ([Key BPM]) is followed to
    its name now through the move diary (architecture review Dec 24, idea 5: this used to do nothing after a rename)."""
    log = E._read(P.logs_dir() / f"filed-{stamp}.json", None)
    if not log:
        raise FileNotFoundError(f"no filing called {stamp}")
    back, made_dirs = 0, set()
    rows = diary.lines()
    with E.LOCK:
        for a, b in reversed(log["moves"]):
            op = next((r["op"] for r in rows if r["a"] == a and r["b"] == b), None)
            a, b = Path(a), diary.where(b, rows)
            if b.exists() and not a.exists():
                a.parent.mkdir(parents=True, exist_ok=True)
                P.move_file(b, a)
                E._nb().moved(b, a)
                diary.note(diary.new_op("undone"), "undone", b, a, of=op)
                back += 1
                made_dirs.add(b.parent)
        for (a, keep), made in zip(reversed(log["originals"]), reversed(log["made"])):
            op = next((r["op"] for r in rows if r["a"] == a and r["b"] == made), None)
            a, keep, made = Path(a), Path(keep), diary.where(made, rows)
            if keep.exists() and not a.exists():
                a.parent.mkdir(parents=True, exist_ok=True)
                P.move_file(keep, a)
                back += 1
                made_dirs |= {keep.parent, made.parent}
                made.unlink(missing_ok=True)  # the copy we made; the original is back
                diary.note(diary.new_op("undone"), "undone", made, a, of=op)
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
