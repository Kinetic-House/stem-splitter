"""How Music Stems is laid out: the one reader of a library path (architecture review Dec 24 2026, idea 4).

    is_era(name)          -> True for an era folder ("70's", "2000's", "Unknown era")
    is_set_aside(path)    -> True for anything in "Music Stems (set aside)" (never listed, scanned or split)
    where(rel)            -> {"era", "genre", "artist", "album", "song"} for a song file or folder in the library
    in_song_folder(rel)   -> True when the file sits in its own song folder (its stems go beside it)
    artist_folders()      -> [(era, genre, artist folder Path)] for every Era/Genre/Artist folder

Andy's layout (Dec 23): Era / Genre / Artist / Album (year) / Song / files; songs not on an album:
Era / Genre / Artist / Singles / Song / files. FLAT genres have no artist or album level: Era / Garage / Song / files
(Andy 20:03-20:04). Before 17:57 albums were one "Artist - Album (year)" folder: Era / Genre / Artist - Album / Song.
Settings > Downloads > Renaming can put Genre before Era, so the era is whichever of the first two folders is one.
Older genre folders (Motown, Old R&B...) have no era: where() gives genre from catalog.genre_of and nothing else.
"""
from __future__ import annotations

import re
from pathlib import Path

SET_ASIDE = "Music Stems (set aside)"
UNKNOWN_ERA = "Unknown era"
FLAT_GENRES = ("Garage",)
_ERA = re.compile(r"\d0's|\d{3}0's")


def is_era(name: str) -> bool:
    return name == UNKNOWN_ERA or bool(_ERA.fullmatch(name or ""))


def _parts(rel) -> tuple:
    """A library rel ("70's/R&B/...") or a path under Music Stems, as its parts."""
    p = Path(rel)
    if p.is_absolute():
        import engine as E
        try:
            p = p.relative_to(E.ROOT)
        except ValueError:
            return ()
    return p.parts


def is_set_aside(rel) -> bool:
    if isinstance(rel, str) and not rel:
        return False
    if isinstance(rel, str) and not Path(rel).is_absolute():
        return rel == SET_ASIDE or rel.startswith(SET_ASIDE + "/")
    return SET_ASIDE in Path(rel).parts


def _folders(rel) -> tuple:
    """The folder parts of a song file's rel (a rel ending in an audio or .asd file drops it), else all parts."""
    parts = _parts(rel)
    if parts and re.search(r"\.(flac|wav|aiff?|mp3|m4a|asd)$", parts[-1], re.I):
        return parts[:-1]
    return parts


def where(rel) -> dict:
    """{"era", "genre", "artist", "album", "song"} (each None when the path doesn't say)."""
    out = {"era": None, "genre": None, "artist": None, "album": None, "song": None}
    parts = _folders(rel)
    if parts and parts[0] == SET_ASIDE:  # set aside "at its library path"
        parts = parts[1:]
    if not parts:
        return out
    if is_era(parts[0]):
        out["era"], rest = parts[0], list(parts[1:])
        out["genre"] = rest.pop(0) if rest else None
    elif len(parts) > 1 and is_era(parts[1]):  # Settings put Genre first
        out["genre"], out["era"], rest = parts[0], parts[1], list(parts[2:])
    else:
        import catalog as C
        out["genre"] = C.genre_of("/".join(parts))["genre"]
        return out
    if out["genre"] in FLAT_GENRES:  # Era/Garage/"Artist - Song"/
        out["song"] = rest[0] if rest else None
        if out["song"] and " - " in out["song"]:
            out["artist"] = out["song"].split(" - ", 1)[0].strip()
        return out
    if not rest:
        return out
    if " - " in rest[0] and len(rest) <= 2:  # the earlier "Artist - Album (year)" folder
        out["artist"], out["album"] = (x.strip() for x in rest[0].split(" - ", 1))
        out["song"] = rest[1] if len(rest) > 1 else None
        return out
    out["artist"] = rest[0]
    out["album"] = rest[1] if len(rest) > 1 else None
    out["song"] = rest[2] if len(rest) > 2 else None
    return out


def in_song_folder(rel) -> bool:
    """A song file in its own song folder of the new layout (the folder holds ful/drm/ton/vox)."""
    parts = _parts(rel)
    if not parts or not is_era(parts[0]):
        return False
    if len(parts) == 4 and parts[1] in FLAT_GENRES:
        return True
    return len(parts) in (5, 6) and parts[1] not in FLAT_GENRES


def artist_folders() -> list:
    """[(era name, genre name, artist folder)] for every Era/Genre/Artist folder (flat genres have none)."""
    import engine as E
    out = []
    try:
        for era in sorted(E.ROOT.iterdir()):
            if not (era.is_dir() and is_era(era.name)):
                continue
            for g in sorted(era.iterdir()):
                if not g.is_dir() or g.name in FLAT_GENRES or g.name.startswith((".", "_")):
                    continue
                out += [(era.name, g.name, a) for a in sorted(g.iterdir()) if a.is_dir() and not a.name.startswith(".")]
    except OSError:
        pass
    return out


def artist_name(folder: str) -> str:
    """An artist folder's artist ("Al Green", or the older "Al Green - Call Me (1973)")."""
    return folder.split(" - ", 1)[0].strip() if " - " in folder else folder
