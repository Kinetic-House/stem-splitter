"""Move a library folder into the catalog layout (Andy's grill, Dec 23 2026; app/catalog.py has the rules).

    python tools/catalog_move.py plan  "Motown" [--offline]   # writes a plan (JSON + CSV), moves nothing
    python tools/catalog_move.py apply <plan.json>            # app server must be stopped
    python tools/catalog_move.py undo  <undo.json>

Each song goes to Music Stems / Era / Genre / Artist - Album (year) / Song / with its stems beside it, every file named
"Artist - Song (tag)", and tempo + key written into the FLAC file info without changing the file's size or date.
Everything the app keeps by file path follows the move: the notebook index, heard caches, per-folder warp ledgers,
folder presets, and every path in the app's state files (run list, tests, Check records...). Nothing is deleted.
"""
from __future__ import annotations

import argparse
import csv
import glob
import hashlib
import json
import os
import re
import shutil
import socket
import sys
import time
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "app"))

import catalog as C  # noqa: E402
import engine as E  # noqa: E402

SKIP_STATE_DIRS = {"hear", "hits", "undo", "exports", "removed", "split", "learner", "songformer", "drum-guess",
                   "train-guess", "section-features", "part-features", "teach", "scoreboard"}


def logs_dir() -> Path:
    d = E.app_home() / "Logs" / "catalog"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_cache(cache: dict):
    """Merge this process's lookups into the shared cache file (the plan and the app's filer both write it; a plain
    write let each erase the other's new answers). Locked, re-read, merged, written whole."""
    import fcntl
    f = _mb_cache_file()
    with open(f.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        disk = E._read(f, {})
        disk.update(dict(cache))  # a copy: lookup workers may be adding answers meanwhile
        E._write(f, disk)
        cache.update(disk)


def _mb_cache_file() -> Path:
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


def _facts(song: Path, online: bool, cache: dict, folder: dict | None = None, prefer_tags: bool = False) -> dict:
    """Where a song goes. Year = the EARLIEST of every year we can find (the file's original-date tag, the year its
    album first came out, MusicBrainz's first release of the recording, the file's date): a reissue's year is
    always later than the song's, so the smallest one is the song's own."""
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
    mb, ay = None, None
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
    if online and not known:
        # Andy Dec 23 15:42: "can we use something other than musicbrainz?" -> the sound (AcoustID, whose answer has
        # the release dates) and Deezer first; MusicBrainz only as a quick last try when neither gave a year.
        hit = C.cached_lookup(artist, C.lookup_title(title), t.get("musicbrainz_trackid", ""), cache)
        if hit and hit.get("year"):  # answered by MusicBrainz on an earlier run: free
            mb = hit
            years["MusicBrainz"] = hit["year"]
            if album:
                ay = cache.get(f"album|{C._norm(artist)}|{C._norm(album)}")
                years["album's first year"] = ay
        fp = None if mb else C.fingerprint(song, cache)
        if fp:
            if name_from == "file name" or C._norm(fp["artist"]) != C._norm(artist):
                if not differs and name_from == "file name":
                    name_artist, name_title, differs = artist, title, True
                artist, title, name_from = fp["artist"], fp["title"], "sound (AcoustID)"
            if fp.get("year"):
                mb = {"year": fp["year"], "album": None if fp.get("single") else fp.get("album")}
            years["AcoustID"] = fp.get("year")
            if album is None and fp.get("album"):
                album, ay = fp["album"], fp.get("album_year")
            elif album and fp.get("album") and C._norm(fp["album"]) == C._norm(album):
                ay = fp.get("album_year")
                years["album's first year"] = ay
            elif album is None and fp.get("single"):
                album = "Singles"
        if not mb:  # Discogs: original pressings (vinyl-era, white labels); counts as a real source
            dg = C.discogs_lookup(artist, C.lookup_title(title), cache)
            if dg:
                years["Discogs"] = dg["year"]
                mb = {"year": dg["year"], "album": dg["album"]}
                if album is None:
                    album = "Singles" if dg["single"] or not dg["album"] else dg["album"]
                    ay = None if album == "Singles" else dg["year"]
        dz = None if mb else C.deezer_lookup(artist, C.lookup_title(title), _secs(song), cache)
        if dz:
            years["Deezer"] = dz["year"]
            if album is None:
                album = "Singles" if dz["single"] else dz["album"]
                ay = None if dz["single"] else dz["year"]
        if not mb and not any(v for k, v in years.items() if k != "Deezer"):  # nothing but Deezer (or nothing): MusicBrainz
            got = C.lookup(artist, C.lookup_title(title), (fp or {}).get("mbid") or t.get("musicbrainz_trackid", ""), cache)
            if got:
                mb = got
                years["MusicBrainz"] = got.get("year")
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


def _in_electronic(song: Path) -> bool:
    try:
        return song.relative_to(E.ROOT).parts[0] == "Electronic"
    except ValueError:
        return False


def _artist_guess(rows: list):
    """Andy's pick for songs nothing can place: a best guess. Their artist's most common era in this plan."""
    by = {}
    for r in rows:
        if r.get("year"):
            by.setdefault(r["artist"].lower(), []).append(r["year"] // 10 * 10)
    for r in rows:
        if not r.get("year") and by.get(r["artist"].lower()):
            ds = by[r["artist"].lower()]
            r["year"], r["year_from"] = max(set(ds), key=ds.count), "artist's other songs"


def _new_name(old: Path, song: Path, base: str) -> str:
    """The file's new name: the song's base name + its own tag ("(drm).flac", "(fill16).flac.asd", ...)."""
    sidecar = old.name.startswith("._")
    name = old.name[2:] if sidecar else old.name
    if old == song or name == song.name + ".asd":
        rest = " (ful)" + name[len(song.stem):]
    else:
        rest = name[len(E.base_name(song)):]
    return ("._" if sidecar else "") + base + rest


LOCKED_ERAS = {"2010's", "2020's"}


def _top_era(song: Path) -> str | None:
    """The era folder a song already sits in, when Andy has said that folder's era is right."""
    try:
        top = Path(song).relative_to(E.ROOT).parts[0]
    except ValueError:
        return None
    return top if top in LOCKED_ERAS else None


def _same_album(facts: list):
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


def _album_home(f: dict) -> Path | None:
    """An "Artist/Album (year)" folder already in the library for this album, in any era (new downloads join it)."""
    artist, want = C.clean(f["artist"]).lower(), C.clean(f["album"]).lower()
    try:
        for era in E.ROOT.iterdir():
            g = era / f["genre"]
            if not (C.era_of_folder(era.name) and g.is_dir()):
                continue
            for a in g.iterdir():
                if a.is_dir() and a.name.lower() == artist:
                    for d in a.iterdir():
                        if d.is_dir() and re.sub(r" \(\d{4}\)$", "", d.name).lower() == want:
                            return d
    except OSError:
        return None
    return None


_KNOWN = {}


def _known_artists() -> frozenset:
    """Artists with a folder of their own in the library (Era/Genre/Artist), lower-cased."""
    if "a" not in _KNOWN:
        names = set()
        try:
            for era in E.ROOT.iterdir():
                if not (era.is_dir() and C.era_of_folder(era.name)):
                    continue
                for g in era.iterdir():
                    if g.is_dir():
                        names.update(d.name.split(" - ", 1)[0].strip().lower() for d in g.iterdir() if d.is_dir())
        except OSError:
            pass
        _KNOWN["a"] = frozenset(names)
    return _KNOWN["a"]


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


def _dest(song: Path, f: dict, taken: set, files: list | None = None, join: bool = False,
          naming: dict | None = None) -> tuple[Path, list]:
    """The song's new folder and its [old, new] file moves. A name already used gets " V2", " V3".
    naming (new downloads only): {"blocks": file name blocks, "folders": folder blocks, "clash": "V2"|"Alt 2"|"(2)",
    "plain": bool}; None = the catalog's fixed layout.
    Era: Singles by the song's own first year; an album folder by the album's year, so an album is never split
    across two eras (Thundercat's King of the Hill 2018 stays with It Is What It Is 2020)."""
    single = f["album"] == "Singles"
    fa = C.main_artist(f["artist"], _known_artists())  # Andy Dec 23 17:36: duets/features file under the main artist
    era = C.era_of(f["year"] if single else (f.get("album_year") or f["year"])) or "Unknown era"
    top = _top_era(song)
    if top:  # Andy Dec 23 16:43: "anything in 2010's is already the year of the folder name same for 2020's"
        era = top
    folders = [b for b in (naming or {}).get("folders", FOLDER_BLOCKS) if b in FOLDER_BLOCKS]
    home = None if single or not join or "Album" not in folders else _album_home({**f, "artist": fa})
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
        name = _new_name(old, song, base)
        silent = E.app_home() / "Silent stems" in old.parents
        to = (E.silent_dir(dest) if silent else dest) / name
        moves.append([str(old), str(to)])
    return dest, moves


def _stems_state(song: Path) -> str:
    """"ok", "no stems", "missing ton", or the length problem ("drm stem is 3.20 s shorter ...")."""
    have = [t for t in ("drm", "ton", "vox") if E.stem_path(song, t)]
    if not have:
        return "no stems"
    bad = E.stem_length_flags(song)
    miss = [t for t in ("drm", "ton", "vox") if t not in have]
    out = ([f"missing {','.join(miss)}"] if miss else []) + bad
    return "; ".join(out) or "ok"


def _scanned(song: Path) -> bool:
    try:
        return bool(E._nb().grid(song))
    except Exception:  # noqa: BLE001
        return False


def _removed_dir() -> Path:
    return E.set_aside_dir()  # Andy Dec 23 20:36: spare copies go to Music Stems (set aside), at their library path


def _rel_or_name(p: Path) -> str:
    try:
        return str(Path(p).relative_to(E.set_aside_dir()))  # already set aside: keep its library path
    except ValueError:
        pass
    try:
        return E.path_to_rel(p).lstrip("@")
    except ValueError:
        return p.name


def _quality(song: Path) -> tuple:
    """Higher is better: (has stems, lossless, sample rate x bits, file size)."""
    import soundfile as sf
    try:
        i = sf.info(str(song))
        bits = {"PCM_16": 16, "PCM_24": 24, "PCM_32": 32, "FLOAT": 32, "DOUBLE": 64}.get(i.subtype, 16)
        res = i.samplerate * bits
    except Exception:  # noqa: BLE001  a damaged file loses
        res = -1
    has = bool(E.song_status(song))
    return (has, song.suffix.lower() in (".flac", ".wav"), res, song.stat().st_size if song.exists() else 0)


_VERSION = re.compile(r"\b(instrumental|inst|acapella|a\s*cappella|remix|rmx|mix|live|dub|edit|extended|radio|club|vip|"
                      r"demo|bootleg|rework|refix|clean|explicit|dirty|karaoke|reprise|acoustic)\b", re.I)


def _version(title: str, song: Path) -> tuple:
    """The version words in a song's title or file name: an Instrumental is never a copy of the vocal version, even at
    the same length (Starjunk 95 "Grimestar", Dec 23: both went to Duplicates and were deleted)."""
    words = {w.lower().replace(" ", "") for w in _VERSION.findall(f"{title} {Path(song).stem}")}
    words = {"instrumental" if w == "inst" else "remix" if w == "rmx" else "acapella" if w == "acappella" else w for w in words}
    return tuple(sorted(words))


def _dedupe(facts: list) -> tuple[list, list]:
    """Andy Dec 23: the same song twice -> keep the copy that already has stems, else the higher quality one. The
    other copies go to Stem App/Removed songs/Duplicates (undo puts them back). Same song = same artist + title and
    the same length within 3 s (a version of another length, or one named "Live"/"Remix", stays: it gets V2)."""
    groups = {}
    for song, f in facts:
        k = (C._norm(f["artist"]), C._norm(f["title"]), _version(f["title"], song))
        groups.setdefault(k, []).append((song, f))
    keep, dups = [], []
    for g in groups.values():
        g.sort(key=lambda sf_: _quality(sf_[0]), reverse=True)
        kept = []  # one per length: a song within 3 s of a kept one is a copy; a longer/shorter one is another version
        for song, f in g:
            ln = _length(song)
            same = next((k for k, kl in kept if ln is not None and kl is not None and abs(ln - kl) <= 3), None)
            if same is not None:
                dups.append((song, same))
            else:
                kept.append((song, ln))
                keep.append((song, f))
    return keep, dups


def _length(song: Path):
    import soundfile as sf
    try:
        return sf.info(str(song)).duration
    except Exception:  # noqa: BLE001
        return None


def _orphan_rows(src: Path, rows: list) -> list:
    """Andy Dec 23 (card): stems with no full song are removed: Stem App/Removed songs/No full song (undo puts them
    back). A stem here = an audio file (or its .asd) that no full song in the plan claims."""
    claimed = {old for r in rows for old, _new in r.get("moves", [])}
    claimed |= {str(f) for r in rows if r.get("skip") for f in E._song_files(Path(r["song"]))}  # a skipped song's stems stay
    out = []
    for dp, dns, fns in os.walk(src):
        dns[:] = [d for d in dns if not d.startswith(".")]
        for n in fns:
            f = Path(dp) / n
            if n.startswith(".") or str(f) in claimed or E.is_full_song(f):
                continue
            audio = f.with_suffix("") if f.suffix.lower() == ".asd" else f
            if audio.suffix.lower() not in E.AUDIO:
                continue
            files = [f] + ([f.with_name("._" + n)] if f.with_name("._" + n).exists() else [])
            out.append({"song": str(f), "orphan": True, "to": str(_no_full_dir()),
                        "moves": [[str(x), str(_no_full_dir() / _rel_or_name(x))] for x in files]})
    return out


def _no_full_dir() -> Path:
    return E.set_aside_dir()  # Andy Dec 23 20:40: stems with no full song too


def plan(src_rel: str, online: bool = True) -> Path:
    C.MB_WAITS, C.MB_TIMEOUT = (0,), 8  # MusicBrainz is a quick last try here (it was timing out Dec 23)
    songs = [E.rel_to_path(r) for r in E.songs_under(src_rel)]
    cache = E._read(_mb_cache_file(), {})
    # Andy Dec 23 15:51 "any other ideas to go faster?": 4 songs at a time. Each service keeps its own pace (locks in
    # catalog), and the slow part, hearing a song for AcoustID, runs on the Mac's other cores.
    from concurrent.futures import ThreadPoolExecutor
    facts = []
    with ThreadPoolExecutor(max_workers=int(os.environ.get("CATALOG_WORKERS", "4"))) as pool:
        for i, (song, f) in enumerate(zip(songs, pool.map(lambda s: _facts(s, online, cache), songs))):
            facts.append((song, f))
            if i % 25 == 0:
                save_cache(cache)
                print(f"{i}/{len(songs)} {song.name}", flush=True)
    _artist_guess([f for _s, f in facts])
    for song, f in facts:  # Andy Dec 23 09:20-09:21: SoundCloud-style songs in Music Stems/Electronic go in 2020's
        if not f.get("year") and _in_electronic(song):
            f["year"], f["year_from"] = NO_YEAR, NO_YEAR_FROM
    _same_album([f for _s, f in facts])
    facts, dups = _dedupe(facts)
    rows, taken = [], set()
    for song, keeper in dups:
        rows.append({"song": str(song), "to": str(_removed_dir()), "duplicate_of": str(keeper),
                     "moves": [[str(old), str(_removed_dir() / _rel_or_name(old))] for old in E._song_files(song)]})
    for song, f in facts:
        if not f["genre"]:
            rows.append({"song": str(song), "skip": "no genre for this folder"})
            continue
        dest, moves = _dest(song, f, taken)
        rows.append({"song": str(song), "to": str(dest), **f, "moves": moves, "stems": _stems_state(song),
                     "scanned": _scanned(song)})
    rows += _orphan_rows(E.rel_to_path(src_rel), rows)
    save_cache(cache)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    slug = C.clean(src_rel).replace(" ", "-") or "library"
    out = logs_dir() / f"plan-{slug}-{stamp}.json"
    E._write(out, {"src": src_rel, "stamp": stamp, "rows": rows})
    with open(out.with_suffix(".csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["now", "goes to", "era", "year from", "every year found", "genre", "styles", "album", "key", "bpm", "stems", "scanned"])
        for r in rows:
            if r.get("skip"):
                w.writerow([r["song"], "SKIPPED: " + r["skip"]])
            elif r.get("orphan"):
                w.writerow([E.path_to_rel(Path(r["song"])), "NO FULL SONG -> Music Stems (set aside)"])
            elif r.get("duplicate_of"):
                w.writerow([E.path_to_rel(Path(r["song"])), "DUPLICATE -> Music Stems (set aside) (keeping " +
                            E.path_to_rel(Path(r["duplicate_of"])) + ")"])
            else:
                w.writerow([E.path_to_rel(Path(r["song"])), E.path_to_rel(Path(r["to"])) if Path(r["to"]).is_relative_to(E.ROOT) else r["to"],
                            r["era"], r["year_from"], " ".join(f"{k}={v}" for k, v in r.get("years", {}).items()), r["genre"], ";".join(r["styles"]), r["album"], r["key"], r["bpm"] or "", r["stems"], "yes" if r["scanned"] else ""])
    ok = [r for r in rows if not r.get("skip") and not r.get("duplicate_of") and not r.get("orphan")]
    eras = Counter(r.get("era") for r in ok)
    froms = Counter(r.get("year_from") for r in ok)
    stems = Counter(("ok" if r["stems"] == "ok" else "no stems" if r["stems"] == "no stems" else "needs a re-split")
                    for r in ok)
    print(json.dumps({"plan": str(out), "songs": len(rows), "skipped": sum(1 for r in rows if r.get("skip")),
                      "duplicates to Removed songs": sum(1 for r in rows if r.get("duplicate_of")),
                      "stems with no full song": sum(1 for r in rows if r.get("orphan")), "eras": eras, "year from": froms, "stems": stems,
                      "scanned": sum(1 for r in ok if r["scanned"]),
                      "by genre": Counter(r["genre"] for r in ok)}, indent=1, default=str))
    return out


# ---------- apply ----------
def _server_up(port: int = 8770) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _hear_dir() -> Path:
    return E.STATE / "hear"


def _sha(p) -> str:
    return hashlib.sha1(str(p).encode()).hexdigest()[:20]


def _state_files():
    for dp, dns, fns in os.walk(E.STATE):
        rel = Path(dp).relative_to(E.STATE)
        if rel.parts and rel.parts[0] in SKIP_STATE_DIRS:
            dns[:] = []
            continue
        for n in fns:
            if n.endswith(".json"):
                yield Path(dp) / n


def _swap(obj, m: dict):
    """Every string (and dict key) that is exactly an old path or library path becomes the new one."""
    if isinstance(obj, str):
        return m.get(obj, obj)
    if isinstance(obj, list):
        return [_swap(x, m) for x in obj]
    if isinstance(obj, dict):
        return {m.get(k, k) if isinstance(k, str) else k: _swap(v, m) for k, v in obj.items()}
    return obj


def _info_fields(r: dict) -> dict:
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


def _mv(old: Path, new: Path):
    """Rename on the same drive; copy then remove across drives (a download on the Mac going to the 4TB)."""
    try:
        os.rename(old, new)
    except OSError:
        shutil.move(str(old), str(new))


def _move_rows(rows: list, log: dict, undo: Path) -> tuple[dict, dict]:
    """Move every planned file, write tempo/key into its info, and move what the app keeps under its path
    (notebook index, heard caches). Returns ({old path or rel: new}, {old folder: {old name: new path}})."""
    nb = E._nb()
    pathmap, folders = {}, {}
    for i, r in enumerate(rows):
        for old, new in r["moves"]:
            old, new = Path(old), Path(new)
            if not old.exists():
                continue  # a ._ sidecar that already moved with its file (exFAT)
            if old == new:
                continue  # already in its place, already named right
            if new.exists():
                print(f"skip, already there: {new}")
                continue
            new.parent.mkdir(parents=True, exist_ok=True)
            _mv(old, new)
            log["moves"].append([str(old), str(new)])
            if new.name.startswith("._"):
                continue
            folders.setdefault(old.parent, {})[old.name] = new
            if new.suffix.lower() in E.AUDIO:
                pathmap[str(old)] = str(new)
                try:
                    pathmap[E.path_to_rel(old)] = E.path_to_rel(new)
                except ValueError:
                    pass
                if new.suffix.lower() == ".flac" and not r.get("duplicate_of") and not r.get("orphan"):
                    if C.write_info(new, _info_fields(r)):
                        log["info"] += 1
                    else:
                        log["no_room"] += 1
                nb.moved(old, new)
                for c in _hear_dir().glob(_sha(old) + "*"):
                    to = c.with_name(_sha(new) + c.name[20:])
                    if not to.exists():
                        os.rename(c, to)
                        log["hear"].append([str(c), str(to)])
        if i % 50 == 0:
            E._write(undo, log)
            if len(rows) > 50:
                print(f"{i}/{len(rows)} moved", flush=True)
    E._write(undo, log)
    return pathmap, folders


def _swap_state(pathmap: dict) -> int:
    import unicodedata
    # macOS hands out decomposed accents (NFD) while some records were saved composed (NFC): map both spellings, or
    # records like "Chic - Risqué" keep pointing at the old place (Dec 23 restructure: 12 state files missed).
    for old, new in list(pathmap.items()):
        for form in ("NFC", "NFD"):
            pathmap.setdefault(unicodedata.normalize(form, old), new)
    n = 0
    for f in _state_files():
        try:
            d = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        d2 = _swap(d, pathmap)
        if d2 != d:
            E._write(f, d2)
            n += 1
    return n


def _genre_rows(rows: list, genre: str | None) -> list:
    """One genre's share of a plan (Andy Dec 23: file a genre, split it, then the next). Its duplicates go with the
    genre of the copy that's kept; "Removed" takes the stems that have no full song."""
    if not genre:
        return rows
    keep_genre = {r["song"]: r.get("genre") for r in rows if r.get("genre")}
    out = []
    for r in rows:
        g = r.get("genre") or keep_genre.get(r.get("duplicate_of")) or ("Removed" if r.get("orphan") else None)
        if g == genre:
            out.append(r)
    return out


HOLD_KINDS = {"year", "who it is"}
# Andy's Q2 rule is the EARLIEST year. When that came from a real release record, a later year elsewhere is a
# reissue or compilation date, not a doubt (Motown Dec 23: 596 of 1,255 were held only for that).
FIRM_YEARS = {"file info", "Discogs", "MusicBrainz", "AcoustID", "album's first year"}


def _sure_rows(rows: list) -> tuple[list, list]:
    """(sure, held). Held = a song with a doubt about its year or who it is (Andy's morning cards), plus its duplicates.
    Andy's own rules are not doubts: an era from today's folder or the artist's other songs (Q7), a split artist (his
    folder wins), stems to re-split, V2 names."""
    import catalog_review as R
    songs = [r for r in rows if not r.get("duplicate_of") and not r.get("orphan")]
    lib = R.library_reasons(songs)
    held = set()
    for r in songs:
        if r.get("answered"):
            continue
        firm = r.get("year_from") in FIRM_YEARS  # the earliest year came from a real release record
        why = [x for x in R.reasons(r) + lib.get(r["song"], [])
               if not x.startswith(("era is a guess (today's folder", "era is a guess (artist's other songs"))
               and not (firm and x.startswith("years found disagree"))]
        if any(R.kind(x) in HOLD_KINDS for x in why):
            held.add(r["song"])
    sure = [r for r in rows if r["song"] not in held and r.get("duplicate_of") not in held]
    return sure, [r for r in rows if r not in sure]


def _use_answers(rows: list, answers: dict) -> int:
    """Andy Dec 23 16:22: unsure songs are settled by a web search where it gives a clear answer. answers =
    {song path: {"year", "album" (or "Singles"), "artist"?, "title"?, "source"}}. The row gets that year and album,
    its folder is worked out again (joining an album folder already in the library), and it counts as sure."""
    taken = {r.get("to") for r in rows if r.get("to")}
    n = 0
    for r in rows:
        a = answers.get(r["song"])
        if not a or r.get("duplicate_of") or r.get("orphan") or not a.get("year"):
            continue
        taken.discard(r.get("to"))
        f = {k: r.get(k) for k in ("artist", "title", "album", "album_year", "genre", "styles", "key", "bpm")}
        f.update({k: a[k] for k in ("artist", "title") if a.get(k)})
        f["year"], f["album"] = int(a["year"]), a.get("album") or "Singles"
        if C.compilation_album(f["album"]) and C.range_start(f["album"]):  # a box set: its range's first year
            a = {**a, "album_year": C.range_start(f["album"])}
        f["album_year"] = None if f["album"] == "Singles" else int(a.get("album_year") or a["year"])
        dest, moves = _dest(Path(r["song"]), f, taken, join=True)
        r.update(f, to=str(dest), moves=moves, era=f["era"], year_from="web search",
                 years={**(r.get("years") or {}), "web search": f["year"]}, answered=a.get("source") or True,
                 name_was=r.get("name_was") if not a.get("artist") else "")
        n += 1
    return n


def apply(plan_file: Path, force_server: bool = False, genre: str | None = None, sure_only: bool = False,
          answers: Path | None = None) -> Path:
    if _server_up() and not force_server:
        raise SystemExit("The app is running on :8770. Stop it first (launchctl), then apply.")
    P = E._read(plan_file, None)
    rows = _genre_rows([r for r in P["rows"] if not r.get("skip")], genre)
    if answers:
        print(f"settled by web search: {_use_answers(rows, json.loads(Path(answers).read_text()))}")
    if sure_only:
        rows, held = _sure_rows(rows)
        print(f"holding {len(held)} unsure songs (and their duplicates) for Andy; moving {len(rows)}")
    src = E.rel_to_path(P["src"])
    if any(d.name == "Ableton Folder Info" for d in [src, *src.rglob("Ableton Folder Info")]):
        print("note: Live browser tags in this folder are NOT carried over yet (the app writes them again at Export)")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = logs_dir() / f"state-backup-{stamp}"
    for f in _state_files():
        to = backup / f.relative_to(E.STATE)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, to)
    undo = logs_dir() / f"undo-{stamp}.json"
    log = {"plan": str(plan_file), "stamp": stamp, "backup": str(backup), "moves": [], "hear": [], "info": 0, "no_room": 0}
    pathmap, folders = _move_rows(rows, log, undo)
    E._write(undo, log)
    _carry_folder_state(folders, log)
    _carry_presets(rows, log)
    n = _swap_state(pathmap)
    log["state_files"] = n
    _settings_names(log)
    E._write(undo, log)
    print(json.dumps({"moved files": len(log["moves"]), "info written": log["info"], "no room for info": log["no_room"],
                      "state files updated": n, "undo": str(undo)}, indent=1))
    return undo


def _carry_folder_state(folders: dict, log: dict):
    """Per-folder warp records (asd-ledger.json: which .asd the app wrote; warp-stems.json: each stem's first sound)."""
    aps = E._aps()
    for old_dir, names in folders.items():
        od = aps.undo_dir(old_dir)
        led = E._read(od / "asd-ledger.json", {})
        ws = E._read(od / "warp-stems.json", [])
        by_new: dict = {}
        for oname, new in names.items():
            by_new.setdefault(new.parent, []).append((oname, new.name))
        for nd, pairs in by_new.items():
            d = aps.undo_dir(nd)
            nl = E._read(d / "asd-ledger.json", {})
            nws = E._read(d / "warp-stems.json", [])
            for oname, nname in pairs:
                if oname in led:
                    nl[nname] = led[oname]
                for e in ws:
                    if e.get("stem") == oname:
                        nws.append({**e, "stem": nname})
            if nl:
                E._write(d / "asd-ledger.json", nl)
            if nws:
                E._write(d / "warp-stems.json", nws)
            wf = E._read(od / "warp-full.json", [])
            nwf = E._read(d / "warp-full.json", [])
            for oname, nname in pairs:
                nwf += [{**e, "song": nname} for e in wf if isinstance(e, dict) and e.get("song") == oname]
                for f in (od / "grid-undo").glob(glob.escape(oname) + ".pkl"):  # Cmd+Z for the grid
                    (d / "grid-undo").mkdir(exist_ok=True)
                    shutil.copy2(f, d / "grid-undo" / (nname + ".pkl"))
                for f in (od / "asd-history").glob(glob.escape(oname) + ".*.asd"):  # earlier warps kept for undo
                    (d / "asd-history").mkdir(exist_ok=True)
                    shutil.copy2(f, d / "asd-history" / (nname + f.name[len(oname):]))
            if nwf:
                E._write(d / "warp-full.json", nwf)


def _carry_presets(rows: list, log: dict):
    """A folder's preset (Grid/Stems/Clips recipe) goes with its songs to each new song folder."""
    s = E.settings()
    ft = dict(s.get("folder_tuning") or {})
    added = 0
    for r in rows:
        try:
            old = E.path_to_rel(Path(r["song"]).parent)
            new = E.path_to_rel(Path(r["to"]))
        except ValueError:
            continue
        name = ft.get(old)
        if name and new not in ft:
            ft[new] = name
            added += 1
    if added:
        E.save_settings({"folder_tuning": ft})
    log["presets"] = added


def _settings_names(log: dict):
    """Andy's pick: plain names from now on (Export keeps tempo and key out of the name)."""
    s = E._read(E.STATE / "settings.json", {})
    if s.get("nOrder") != "Artist - Song (tag)":
        log["nOrder_was"] = s.get("nOrder")
        E.save_settings({"nOrder": "Artist - Song (tag)"})


def undo(undo_file: Path, force_server: bool = False):
    if _server_up() and not force_server:
        raise SystemExit("The app is running on :8770. Stop it first, then undo.")
    log = E._read(undo_file, None)
    nb = E._nb()
    back = 0
    for a, b in reversed(log["hear"]):
        if Path(b).exists() and not Path(a).exists():
            os.rename(b, a)
    for a, b in reversed(log["moves"]):
        a, b = Path(a), Path(b)
        if b.exists() and not a.exists():
            a.parent.mkdir(parents=True, exist_ok=True)
            _mv(b, a)
            back += 1
            if a.suffix.lower() in E.AUDIO and not a.name.startswith("._"):
                nb.moved(b, a)
    for d in sorted({Path(b).parent for _a, b in log["moves"]}, key=lambda p: -len(p.parts)):
        p = d
        while p != E.ROOT and p.exists() and not any(x for x in p.iterdir() if not x.name.startswith("._")):
            for x in p.iterdir():
                x.unlink()
            p.rmdir()
            p = p.parent
    bk = Path(log["backup"])
    for f in bk.rglob("*.json"):
        to = E.STATE / f.relative_to(bk)
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, to)
    print(json.dumps({"files back": back, "state restored from": str(bk)}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("folder"); p.add_argument("--offline", action="store_true")
    a = sub.add_parser("apply"); a.add_argument("plan"); a.add_argument("--force", action="store_true")
    a.add_argument("--genre", help="only this genre (R&B, Pop, Rock, Electronic, Hip Hop) or Removed")
    a.add_argument("--sure-only", action="store_true", help="leave songs with a year or who-it-is doubt in place")
    a.add_argument("--answers", help="JSON of web-search answers for unsure songs {song: {year, album, ...}}")
    u = sub.add_parser("undo"); u.add_argument("undo"); u.add_argument("--force", action="store_true")
    ns = ap.parse_args(argv)
    E._nb()
    C.load_keys(E.app_home())  # Andy's AcoustID key + Discogs token live only on his drive
    if ns.cmd == "plan":
        plan(ns.folder, online=not ns.offline)
    elif ns.cmd == "apply":
        apply(Path(ns.plan), ns.force, ns.genre, ns.sure_only, Path(ns.answers) if ns.answers else None)
    else:
        undo(Path(ns.undo), ns.force)


if __name__ == "__main__":
    main()
