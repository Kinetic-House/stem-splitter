"""Where a song goes in the catalog: the one rulebook for the overnight catalog job (tools/catalog_move.py) and for
Downloads filing new songs (app/filing.py). Architecture review Dec 24 2026, idea 1; the rules are Andy's (grill
"Organize and catalog the music library", Dec 23, and app/catalog.py).

    facts(song, online, cache, ...)        -> what's known about a song: artist, title, year (+ where it came from),
                                             album, album year, genre, styles, key, tempo
    for_download(path, tags, genre, ...)   -> facts for a new download, with the Downloads-only rules (a remix files
                                             under its remixer, Electronic with no year -> 2020's)
    same_album(facts list)                 -> one album year for every song of an album
    destination(song, facts, taken, ...)   -> Music Stems / Era / Genre / Artist / Album (year) / Song / and the moves
    info_fields(facts)                     -> what goes in the FLAC's file info

The lookups (file tags > saved answers > album-mates > AcoustID > Discogs > Deezer > MusicBrainz) live in catalog.py;
this module decides with what they return. The two callers differ only in how they move files and keep undo logs.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import catalog as C
import engine as E


def logs_dir() -> Path:
    d = E.app_home() / "Logs" / "catalog"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_cache(cache: dict):
    """Merge this process's lookups into the shared cache file (the plan and the app's filer both write it; a plain
    write let each erase the other's new answers). Locked, re-read, merged, written whole."""
    import fcntl
    f = cache_file()
    with open(f.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        disk = E._read(f, {})
        disk.update(dict(cache))  # a copy: lookup workers may be adding answers meanwhile
        E._write(f, disk)
        cache.update(disk)


def cache_file() -> Path:
    d = E.app_home() / "Catalog"
    d.mkdir(parents=True, exist_ok=True)
    return d / "musicbrainz.json"


def _song_tags(song: Path) -> dict:
    t = C.tags(song)
    if t:
        return t
    for typ in ("ton", "drm", "vox"):  # a WAV full song: its stems may carry the info
        f = E.stem_path(song, typ)
        if f and C.tags(f):
            return C.tags(f)
    return {}


def _tempo(song: Path):
    """The song's tempo: the one set in its warp (.asd), else the one in its name or file info."""
    try:
        import export as X
        b = X._bpm(song)
        if b:
            return round(float(b), 2)
    except Exception:  # noqa: BLE001
        pass
    return E.name_bpm(song)


def _secs(song: Path) -> float | None:
    try:
        from mutagen import File as MF
        m = MF(str(song))
        return float(m.info.length) if m and m.info else None
    except Exception:  # noqa: BLE001
        return None


# ---- year sources (architecture review Dec 24, idea 6; Andy "build 6"). The online lookups, in Andy's Dec 23 order:
# saved answers > the sound (AcoustID) > Discogs > Deezer > MusicBrainz as a last try. Each one reads and fills the
# same notes (c: artist, title, album, ay = album's year, mb = a real source's answer, years = every year found).
# The file's own info and album-mates (before these) need no lookup. Settings › Downloads switches take one off the
# list; adding a source is one function and one line in YEAR_SOURCES.

def _saved(c: dict):
    """Answers MusicBrainz gave on an earlier run: free."""
    hit = C.cached_lookup(c["artist"], C.lookup_title(c["title"]), c["t"].get("musicbrainz_trackid", ""), c["cache"])
    if hit and hit.get("year"):
        c["mb"] = hit
        c["years"]["MusicBrainz"] = hit["year"]
        if c["album"]:
            c["ay"] = c["cache"].get(f"album|{C._norm(c['artist'])}|{C._norm(c['album'])}")
            c["years"]["album's first year"] = c["ay"]


def _acoustid(c: dict):
    """Who the recording is by its sound, and when it first came out (quietly nothing without fpcalc and a key)."""
    fp = None if c["mb"] else C.fingerprint(c["song"], c["cache"])
    c["fp"] = fp
    if not fp:
        return
    if c["name_from"] == "file name" or C._norm(fp["artist"]) != C._norm(c["artist"]):
        if not c["differs"] and c["name_from"] == "file name":
            c["name_artist"], c["name_title"], c["differs"] = c["artist"], c["title"], True
        c["artist"], c["title"], c["name_from"] = fp["artist"], fp["title"], "sound (AcoustID)"
    if fp.get("year"):
        c["mb"] = {"year": fp["year"], "album": None if fp.get("single") else fp.get("album")}
    c["years"]["AcoustID"] = fp.get("year")
    if c["album"] is None and fp.get("album"):
        c["album"], c["ay"] = fp["album"], fp.get("album_year")
    elif c["album"] and fp.get("album") and C._norm(fp["album"]) == C._norm(c["album"]):
        c["ay"] = fp.get("album_year")
        c["years"]["album's first year"] = c["ay"]
    elif c["album"] is None and fp.get("single"):
        c["album"] = "Singles"


def _discogs(c: dict):
    """Original pressings (vinyl-era, white labels); counts as a real source."""
    if c["mb"]:
        return
    dg = C.discogs_lookup(c["artist"], C.lookup_title(c["title"]), c["cache"])
    if dg:
        c["years"]["Discogs"] = dg["year"]
        c["mb"] = {"year": dg["year"], "album": dg["album"]}
        if c["album"] is None:
            c["album"] = "Singles" if dg["single"] or not dg["album"] else dg["album"]
            c["ay"] = None if c["album"] == "Singles" else dg["year"]


def _deezer(c: dict):
    if c["mb"]:
        return
    dz = C.deezer_lookup(c["artist"], C.lookup_title(c["title"]), _secs(c["song"]), c["cache"])
    if dz:
        c["years"]["Deezer"] = dz["year"]
        if c["album"] is None:
            c["album"] = "Singles" if dz["single"] else dz["album"]
            c["ay"] = None if dz["single"] else dz["year"]


def _musicbrainz(c: dict):
    """Only when nothing but Deezer (or nothing) knew a year (Andy Dec 23 15:48: MusicBrainz is slow)."""
    if c["mb"] or any(v for k, v in c["years"].items() if k != "Deezer"):
        return
    got = C.lookup(c["artist"], C.lookup_title(c["title"]), (c["fp"] or {}).get("mbid") or c["t"].get("musicbrainz_trackid", ""), c["cache"])
    if got:
        c["mb"] = got
        c["years"]["MusicBrainz"] = got.get("year")


# (name, Settings switch or None, look): walked top to bottom
YEAR_SOURCES = [("saved answers", None, _saved), ("AcoustID", None, _acoustid), ("Discogs", "lookDiscogs", _discogs),
                ("Deezer", "lookDeezer", _deezer), ("MusicBrainz", None, _musicbrainz)]


def year_sources(settings: dict | None = None) -> list:
    """The year sources in order, minus the ones switched Off in Settings › Downloads (settings=None: the tools'
    own off list, catalog.LOOKUP_OFF)."""
    if settings is None:
        return [s for s in YEAR_SOURCES if s[0].lower() not in C.LOOKUP_OFF]
    return [s for s in YEAR_SOURCES if not (s[1] and settings.get(s[1]) == "Off")]


def facts(song: Path, online: bool, cache: dict, folder: dict | None = None, prefer_tags: bool = False,
          sources: list | None = None) -> dict:
    """Where a song goes. Year = the EARLIEST of every year we can find (the file's original-date tag, the year its
    album first came out, MusicBrainz's first release of the recording, the file's date): a reissue's year is
    always later than the song's, so the smallest one is the song's own. The online lookups are the year sources
    list (year_sources(), in Andy's order); sources=None walks all of them that aren't switched off."""
    name = E.parse_song_name(song.stem)
    artist, title = (name.get("artist") or "").strip(), (name.get("title") or song.stem).strip()
    t = C.tags(song) if prefer_tags else _song_tags(song)
    name_artist, name_title = artist, title
    # Andy, Dec 23: names can be garbled (a find-and-replace ate "am": "Country Grmar", Eminem -> "Shady"), and raw
    # downloads are "01 - Title". The file's own info wins whenever it has both artist and title.
    name_from = "file name"
    if t.get("artist") and t.get("title") and not re.match(r"(?i)various|unknown|track\s*\d", t["artist"]):
        artist, title, name_from = t["artist"].strip(), C.clean_title(t["title"]), "file info"
    differs = name_from == "file info" and bool(name_title) and not prefer_tags and (
        C._norm(C.lookup_title(name_title)) != C._norm(C.lookup_title(title))
        or (name_artist and C._norm(name_artist) != C._norm(artist)))
    if not artist:
        artist = (t.get("artist") or t.get("albumartist") or "Unknown Artist").strip()
    comp = C.looks_compilation(t)
    album = None if comp else (C.clean_album(t.get("album") or "") or None)
    years = {"file info": C.first_year_tag(t)}
    if not comp:
        years["file date"] = C._year(t.get("date") or t.get("year"))
    ay = None
    # Andy's Q2 rule (Dec 23): the file's ORIGINAL-date tag first, MusicBrainz only when it's missing. Songs whose
    # file already has its original year and album skip the slow lookups (MusicBrainz is 1 request a second).
    known = bool(years["file info"]) and bool(album) and name_from == "file info"
    # Andy Dec 23 15:50: once one song of an album is found, its album-mates reuse the answer (the album folder's era
    # is the album's year anyway). Only for tagged, non-compilation albums, keyed by artist + album.
    akey = f"albumyr|{C._norm(artist)}|{C._norm(album)}" if album and name_from == "file info" else None
    if akey and not known and cache.get(akey):
        ay = cache[akey]
        years["album's first year"] = ay
        known = True
    c = {"song": song, "t": t, "cache": cache, "artist": artist, "title": title, "name_from": name_from,
         "name_artist": name_artist, "name_title": name_title, "differs": differs, "album": album, "ay": ay,
         "mb": None, "fp": None, "years": years}
    if online and not known:
        for _name, _setting, look in (year_sources() if sources is None else sources):
            look(c)
    artist, title, name_from, album, ay, mb = c["artist"], c["title"], c["name_from"], c["album"], c["ay"], c["mb"]
    name_artist, name_title, differs = c["name_artist"], c["name_title"], c["differs"]
    if akey and ay and not cache.get(akey):
        cache[akey] = ay
    found = {k: v for k, v in years.items() if v}
    year = min(found.values()) if found else None
    src = min(found, key=found.get) if found else "none"
    if album is None and mb and mb.get("album"):
        album = mb["album"]
    comp_album = C.compilation_album(album)
    if comp_album:  # Andy Dec 23 17:22: a box set stays one folder, in the era of its range's first year (or its
        ay = C.range_start(album)  # earliest song), never the box set's own release year
    album = album or "Singles"
    album_year = None if album == "Singles" else (ay or year)
    folder = folder or C.genre_of(E.path_to_rel(song.parent))
    if year is None and folder["decade"]:
        year, src = folder["decade"], "today's folder"
    return {"artist": artist, "title": title, "name_from": name_from,
            "name_was": f"{name_artist} - {name_title}" if differs else "", "mb_found": bool(mb), "year": year, "year_from": src, "years": found, "album": album,
            "album_year": album_year, "album_year_from": "album" if ay else "song", "comp_album": comp_album, "genre": folder["genre"], "styles": folder["styles"],
            "key": E.key_used(song), "bpm": _tempo(song)}


NO_YEAR, NO_YEAR_FROM = 2020, "no source knows it (2020's rule)"


def in_electronic(song: Path) -> bool:
    try:
        return song.relative_to(E.ROOT).parts[0] == "Electronic"
    except ValueError:
        return False




def new_name(old: Path, song: Path, base: str) -> str:
    """The file's new name: the song's base name + its own tag ("(drm).flac", "(fill16).flac.asd", ...)."""
    sidecar = old.name.startswith("._")
    name = old.name[2:] if sidecar else old.name
    if old == song or name == song.name + ".asd":
        rest = " (ful)" + name[len(song.stem):]
    else:
        rest = name[len(E.base_name(song)):]
    return ("._" if sidecar else "") + base + rest


LOCKED_ERAS = {"2010's", "2020's"}


def top_era(song: Path) -> str | None:
    """The era folder a song already sits in, when Andy has said that folder's era is right."""
    try:
        top = Path(song).relative_to(E.ROOT).parts[0]
    except ValueError:
        return None
    return top if top in LOCKED_ERAS else None


def same_album(facts: list):
    """Every song of one album gets one album year: the album's own first year when MusicBrainz knows it, else the
    latest song year (singles come out before their album)."""
    by = {}
    for f in facts:
        if f.get("album") and f["album"] != "Singles":
            by.setdefault((f["artist"].lower(), f["album"].lower()), []).append(f)
    for fs in by.values():
        known = [f["album_year"] for f in fs if f.get("album_year_from") == "album" and f.get("album_year")]
        ys = known or [f["album_year"] for f in fs if f.get("album_year")]
        if any(f.get("comp_album") for f in fs):  # a compilation: its range's first year, else its earliest song
            ys = known or [f["year"] for f in fs if f.get("year")]
            if ys:
                for f in fs:
                    f["album_year"] = min(ys)
            continue
        if ys:
            y = min(known) if known else max(ys)
            for f in fs:
                f["album_year"] = y


def album_home(f: dict) -> Path | None:
    """An "Artist/Album (year)" folder already in the library for this album, in any era (new downloads join it)."""
    import layout
    artist, want = C.clean(f["artist"]).lower(), C.clean(f["album"]).lower()
    try:
        for _era, g, a in layout.artist_folders():
            if g == f["genre"] and a.name.lower() == artist:
                for d in a.iterdir():
                    if d.is_dir() and re.sub(r" \(\d{4}\)$", "", d.name).lower() == want:
                        return d
    except OSError:
        return None
    return None


KNOWN = {}


def known_artists() -> frozenset:
    """Artists with a folder of their own in the library (Era/Genre/Artist), lower-cased."""
    if "a" not in KNOWN:
        import layout
        KNOWN["a"] = frozenset(layout.artist_name(a.name).lower() for _e, _g, a in layout.artist_folders())
    return KNOWN["a"]


# Settings > Downloads > Renaming (Andy's grill Dec 23): the blocks a new download's file name and folders are built
# from, in his order. The song's own folder always comes last (its stems sit beside it).
FOLDER_BLOCKS = ("Era", "Genre", "Artist", "Album")
NAME_BLOCKS = ("Artist", "Song", "Tempo", "Key", "Year", "Album")


def clash_word(style: str, n: int) -> str:
    """The second copy of a name: "V2" (default), "Alt 2" or "(2)"."""
    return {"Alt 2": f"Alt {n}", "(2)": f"({n})"}.get(style or "V2", f"V{n}")


def name_base(blocks, f: dict, title: str, plain: bool = False) -> str:
    """A file's name from the blocks, joined by " - " ("Al Green - Love and Happiness"); empty blocks are left out
    (a download has a tempo or key only when its file info carries one)."""
    from stemsplit import naming
    artist = f.get("artist") or ""
    if plain and artist:
        artist = naming.plain_part(artist, artist=True)
    tempo = f.get("bpm")
    try:
        tempo = str(int(round(float(tempo)))) if tempo not in (None, "") else ""
    except (TypeError, ValueError):
        tempo = ""
    val = {"Artist": artist, "Song": title, "Tempo": tempo, "Key": str(f.get("key") or "").strip(),
           "Year": str(f.get("year") or ""), "Album": "" if f.get("album") in (None, "Singles") else f["album"]}
    got = [val[b] for b in blocks if b in val and val[b]]
    if "Song" not in blocks:
        got.append(title)  # a file always says which song it is
    return C.clean(" - ".join(got))


def destination(song: Path, f: dict, taken: set, files: list | None = None, join: bool = False,
          naming: dict | None = None) -> tuple[Path, list]:
    """The song's new folder and its [old, new] file moves. A name already used gets " V2", " V3".
    naming (new downloads only): {"blocks": file name blocks, "folders": folder blocks, "clash": "V2"|"Alt 2"|"(2)",
    "plain": bool}; None = the catalog's fixed layout.
    Era: Singles by the song's own first year; an album folder by the album's year, so an album is never split
    across two eras (Thundercat's King of the Hill 2018 stays with It Is What It Is 2020)."""
    single = f["album"] == "Singles"
    fa = C.main_artist(f["artist"], known_artists())  # Andy Dec 23 17:36: duets/features file under the main artist
    era = C.era_of(f["year"] if single else (f.get("album_year") or f["year"])) or "Unknown era"
    top = top_era(song)
    if top:  # Andy Dec 23 16:43: "anything in 2010's is already the year of the folder name same for 2020's"
        era = top
    folders = [b for b in (naming or {}).get("folders", FOLDER_BLOCKS) if b in FOLDER_BLOCKS]
    import layout
    if f["genre"] in layout.FLAT_GENRES:  # Andy Dec 23 20:04: Era / Garage / Song, no artist or album level
        folders = [b for b in folders if b not in ("Artist", "Album")]
    home = None if single or not join or "Album" not in folders else album_home({**f, "artist": fa})
    # Andy Dec 23 17:57: Era / Genre / Artist / "Album (year)" / Song; songs not on an album: Artist / Singles / Song
    if f["album"] == "Singles":
        albumf = "Singles"
    else:
        albumf = C.clean(f["album"] + (f" ({f['album_year']})" if f["album_year"] else ""))
    title = C.clean(f["title"])
    base_title, n = title, 1
    part = {"Era": era, "Genre": f["genre"], "Artist": C.clean(fa), "Album": albumf}
    dest = E.ROOT.joinpath(*[part[b] for b in folders]) / title
    if home is not None and top and home.relative_to(E.ROOT).parts[0] != top:
        home = None  # a 2010's/2020's song never joins an album folder in another era (Ariana, Dec 23)
    if home is not None:
        era, dest = home.relative_to(E.ROOT).parts[0], home / title
    while str(dest) in taken or (dest != song.parent and dest.exists() and any(dest.iterdir())):  # its own folder is fine
        n += 1
        title = f"{base_title} {clash_word((naming or {}).get('clash'), n)}"
        dest = dest.parent / title
    taken.add(str(dest))
    f["era"] = era
    if naming:
        base = name_base(naming.get("blocks") or ("Artist", "Song"), f, title, bool(naming.get("plain")))
    else:
        base = C.clean(f"{f['artist']} - {title}")
    moves = []
    for old in (files if files is not None else E._song_files(song)):
        name = new_name(old, song, base)
        silent = E.app_home() / "Silent stems" in old.parents
        to = (E.silent_dir(dest) if silent else dest) / name
        moves.append([str(old), str(to)])
    return dest, moves


def info_fields(r: dict) -> dict:
    out = {"GENRE": r["genre"]}
    if r["key"]:
        out["INITIALKEY"] = r["key"]
    if r["bpm"]:
        out["BPM"] = f"{float(r['bpm']):.2f}".rstrip("0").rstrip(".")
    if r["year"]:
        out["ORIGINALYEAR"] = str(r["year"])
    if r["styles"]:
        out["STYLE"] = r["styles"]
    return out


def move_file(old: Path, new: Path):
    """Rename on the same drive; copy then remove across drives (a download on the Mac going to the 4TB)."""
    try:
        os.rename(old, new)
    except OSError:
        shutil.move(str(old), str(new))


NO_YEAR_ELECTRONIC = "Electronic"


def no_year_rule(f: dict, electronic: bool):
    """Andy Dec 23 09:20-09:21: an Electronic song nothing knows the year of (SoundCloud-style) goes in 2020's."""
    if not f.get("year") and electronic:
        f["year"], f["year_from"] = NO_YEAR, NO_YEAR_FROM
    elif not f.get("year"):
        f["year_from"] = "none"
    return f


def for_download(p: Path, t: dict, genre: dict, online: bool, cache: dict, allowed=None, sources: list | None = None) -> dict:
    """The facts for a new download (Downloads filing), genre already picked ({"genre", "styles"}). Its file info
    wins over its name. Remix: "Remixer - Song", filed under the remixer, Singles, in the remix's own year (Andy's
    grill Dec 23). A genre Andy took off his list leaves "genre" empty (he picks one). Tempo and key come from the
    file info only (a download has no warp yet)."""
    f = facts(p, online, cache, folder={**genre, "decade": None}, prefer_tags=True, sources=sources)
    import stepset
    rx = C.remix_of(f.get("title") or t.get("title") or "") if stepset.on("remixRule") else None  # Settings › Rename and file
    if rx:
        f["artist"], f["title"], f["album"] = rx[0], rx[1], "Singles"
        f["year"] = C.year_of_tag(t) or f["year"]
        f["era"] = C.era_of(f["year"]) or f.get("era")
        f["remix"] = {"remixer": rx[0], "song": rx[1]}
    if f["genre"] and allowed is not None and f["genre"] not in allowed:
        f["genre"] = None
    no_year_rule(f, f["genre"] == NO_YEAR_ELECTRONIC)
    if f.get("album") and f["album"] != "Singles" and album_count(p, f) < ALBUM_MIN:
        f["album"], f["album_year"] = "Singles", None  # Andy Dec 23 23:04: an album folder only for 4+ of its songs
    f["bpm"], f["key"] = t.get("bpm") or t.get("tbpm"), t.get("initialkey") or t.get("key")
    return f


ALBUM_MIN = 4  # Andy Dec 23 23:04: "Album (year)" folder only if MORE than 3 songs of that album are in the library
_SONG_EXT = {".flac", ".wav", ".mp3", ".m4a", ".aif", ".aiff", ".ogg", ".opus", ".wma", ".alac"}


def album_count(p: Path, f: dict) -> int:
    """How many songs of f's album the library will hold once this download is filed: the songs already in its
    "Artist/Album (year)" folder, plus the downloads waiting beside this one with the same album in their file info
    (this one included), so a whole album downloaded at once gets its folder from the first song on."""
    want = C.clean(f["album"]).lower()
    n = 0
    home = album_home({**f, "artist": C.main_artist(f["artist"], known_artists())})
    if home is not None:
        try:
            n += sum(1 for d in home.iterdir() if d.is_dir() and not d.name.startswith("."))
        except OSError:
            pass
    try:
        for q in p.parent.iterdir():
            if q.suffix.lower() in _SONG_EXT and not q.name.startswith(".") and not q.name.upper().startswith("INCOMPLETE"):
                a = q == p or C.clean((C.tags(q) or {}).get("album") or "").lower() == want
                n += bool(a)
    except OSError:
        n += 1
    return n
