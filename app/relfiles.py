"""What was heard about a song outside the app, kept in one small file per song named after its library path:
STATE/<folder>/<sha1 of the path>.json = {"rel": path, ...}. songformer/ = the parts AI's answer (songformer.py),
alt-grids/ = the other beat finders' beats (engine.grids_file), nosing/ = what the music does in a song nobody sings on
(nosing.py), partsai/ = what the parts AI taught his sections heard (partsai.py).

The name follows the path, so a song that is renamed or moved must take its files along, or the app no longer finds
them. Dec 28 2026: Scan's [Key BPM] names had left about 1 parts file in 3 behind, and those songs quietly showed the
old parts finder's guesses. moved() is called by every rename (moves.rename, tools/catalog_move.py);
tools/reconnect_parts.py brings back the ones left behind before that.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from pathlib import Path

import engine as E

FOLDERS = ("songformer", "alt-grids", "nosing", "partsai")


def path_for(folder: str, rel: str) -> Path:
    return E.STATE / folder / (hashlib.sha1(rel.encode("utf-8")).hexdigest()[:20] + ".json")


def spellings(rel: str) -> list:
    """The path as written, then with accents composed and decomposed: macOS hands out either for the same file."""
    return list(dict.fromkeys([rel, unicodedata.normalize("NFC", rel), unicodedata.normalize("NFD", rel)]))


def find(folder: str, rel: str) -> Path | None:
    return next((p for p in (path_for(folder, r) for r in spellings(rel)) if p.exists()), None)


def carry(src: Path, folder: str, new_rel: str) -> Path:
    """Put one file under the song's new path (over anything there), then take the old one away."""
    d = json.loads(src.read_text())
    d["rel"] = new_rel
    dst = path_for(folder, new_rel)
    tmp = dst.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(dst)
    if src != dst:
        src.unlink()
    return dst


def moved(old_rel: str, new_rel: str):
    """A song's path changed: its files follow. A file already at the new path belongs to a song that left it (the
    move itself needed the name free), so the moved song's own file replaces it. Never stops the move itself."""
    for folder in FOLDERS:
        try:
            src = find(folder, old_rel)
            if src:
                carry(src, folder, new_rel)
        except (OSError, ValueError, TypeError) as e:
            E._log(f"{folder}: {Path(new_rel).name} lost its file in the rename ({type(e).__name__}: {e})")
