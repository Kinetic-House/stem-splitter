"""Delete the silent stems that older Scans set aside (Andy 23:21 UTC Dec 23: silent stems are deleted for good).

Scan now deletes a stem with nothing but bleed straight away. Stems set aside before that wait in
Stem App/Silent stems/<library path> (and the older "_Silent stems to check" folders). This deletes them, and saves
each song's "silent_stems" mark first so the stem column keeps that header, greyed. A silent Vocals stem also tags
the song Instrumental, as Scan does.

    python tools/delete_silent_stems.py            # dry run: counts and a list, deletes nothing
    python tools/delete_silent_stems.py --write    # delete them

A stem whose song is found (at its old path, or by "Artist - Title" after the Dec 23 re-file) is checked again at Scan's levels: silent = deleted, plays = moved back. One whose song can't be found for sure is kept. The list of what went is written to
Stem App/Logs/silent-stems/deleted-<time>.csv. There is no undo: these are deleted for good, as Andy picked.
Do not run it while a split or a library move is running. Run it with the app's Python from the repo root.
"""
import csv
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

AUDIO = (".flac", ".wav", ".aif", ".aiff", ".mp3")


def _old_dirs():
    """Every folder that holds set-aside silent stems."""
    top = E.app_home() / "Silent stems"
    if top.is_dir():
        yield top
    for dp, dns, _ in os.walk(E.ROOT):
        dns[:] = [n for n in dns if not E.skip_dir(n) or n == "_Silent stems to check"]
        for n in dns:
            if n == "_Silent stems to check":
                yield Path(dp) / n


def _norm(name: str) -> str:
    """"Artist - Title" without [Key BPM], (stem), (Remastered)... for matching a set-aside stem to its song."""
    name = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", name)
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def _song_index() -> dict:
    by: dict = {}
    for dp, dns, fns in os.walk(E.ROOT):  # every full song in the library as it is now
        dns[:] = [n for n in dns if not E.skip_dir(n)]
        for n in fns:
            s = Path(dp) / n
            if not n.startswith("._") and n.lower().endswith(AUDIO) and E.is_full_song(s):
                by.setdefault(_norm(E.base_name(s)), []).append(s)
    return by


def _find(f: Path, by: dict, home: Path | None):
    """The song a set-aside stem belongs to: at its old library path if it's still there, else the one song with the
    same "Artist - Title" (the library was renamed and re-filed on Dec 23; two or more matches = unsure, kept)."""
    if home is not None and home.is_dir():
        for s in sorted(p for p in home.iterdir() if p.is_file() and E.is_full_song(p)):
            if _norm(E.base_name(s)) == _norm(f.stem):
                return s
    c = by.get(_norm(f.stem)) or []
    if len(c) > 1 and home is not None:  # same title twice: the one in a folder named like the old album
        c = [s for s in c if any(_norm(part) and _norm(part) in _norm(str(s.parent)) for part in home.parts[-2:])] or c
    return c[0] if len(c) == 1 else None


def plan() -> dict:
    """{"songs": [(song, [tags], [files])], "back": [(song, typ, file)], "unsure": [files]}. A stem whose song is
    found is checked again at Scan's levels: silent -> deleted (and the song's header greyed), plays -> moved back
    beside its song (if it has no stem of that kind). One whose song can't be found for sure is kept."""
    import tuning
    aps = E._aps()
    files = set()
    for d in _old_dirs():
        for dp, _, fns in os.walk(d):
            files.update(Path(dp) / n for n in fns if n.lower().endswith(AUDIO) and not n.startswith("._"))
    by = _song_index()
    found: dict = {}
    back, unsure = [], []
    for f in sorted(files):
        m = re.search(r"\((drm|ton|vox)\)", f.name)
        if f.parent.name == "_Silent stems to check":
            home = f.parent.parent.parent if f.parent.parent.name == "Stems" else f.parent.parent
        else:
            try:
                home = E.rel_to_path(f.parent.relative_to(E.app_home() / "Silent stems").as_posix())
            except ValueError:
                home = None
        song = _find(f, by, home) if m else None
        if song is None:
            unsure.append(f)
            continue
        typ = m.group(1)
        tp = tuning.current(song)
        db = float(tp["start"][typ]) if typ in tp.get("start", {}) else float(aps.START_DB[typ])
        try:
            plays = aps.stem_first_sound(f, song, db) is not None
        except Exception:  # noqa: BLE001  can't read it: keep it
            unsure.append(f)
            continue
        if plays:
            have = E.stem_path(song, typ)
            if have is None or "Silent stems" in str(have.parent):
                back.append((song, typ, f))
            else:
                found.setdefault(song, []).append((typ, f))  # the song has a newer stem of this kind: the old copy goes
            continue
        found.setdefault(song, []).append((typ, f))
    songs = [(s, [t for t, _ in v], [f for _, f in v]) for s, v in found.items()]
    return {"songs": songs, "back": back, "unsure": unsure}


def write(p: dict) -> Path:
    log = E.app_home() / "Logs" / "silent-stems" / time.strftime("deleted-%Y%m%d-%H%M%S.csv")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["song", "stem", "file", "what"])
        for s, tags, mine in p["songs"]:
            silent = [t for t, f in zip(tags, mine) if not (E.stem_path(s, t) and "Silent stems" not in str(E.stem_path(s, t).parent))]
            had = set(E.mark_of(s).get("silent_stems") or [])
            kw = {"silent_stems": sorted(had | set(silent))}
            if "vox" in silent:
                kw["instrumental"] = True
            if silent:
                E.save_mark(s, **kw)  # first, so the header stays even if a delete fails
            for typ, f in zip(tags, mine):
                f.unlink()
                Path(f.parent, "._" + f.name).unlink(missing_ok=True)
                w.writerow([E.path_to_rel(s), typ, str(f), "deleted"])
        for s, typ, f in p["back"]:
            home = E.stems_dir(s)
            home.mkdir(parents=True, exist_ok=True)
            dst = home / f"{E.base_name(s)} ({typ}){f.suffix}"
            f.rename(dst)
            Path(f.parent, "._" + f.name).unlink(missing_ok=True)
            w.writerow([E.path_to_rel(s), typ, str(dst), "has sound: moved back"])
        for f in p["unsure"]:
            w.writerow(["", "", str(f), "kept: song not found for sure"])
    for d in _old_dirs():  # empty folders left behind
        for dp, _, _ in sorted(os.walk(d), key=lambda x: -len(x[0])):
            try:
                Path(dp).rmdir()
            except OSError:
                pass
    return log


def main(argv):
    p = plan()
    n = sum(len(t) for _, t, _ in p["songs"])
    print(f"{n} silent stems on {len(p['songs'])} songs to delete, {len(p['back'])} that play to move back, "
          f"{len(p['unsure'])} kept (song not found for sure)")
    for f in p["unsure"][:20]:
        print("   kept:", f.name)
    for s, tags, _ in p["songs"][:40]:
        print("  ", E.path_to_rel(s), ",".join(tags))
    if "--write" not in argv:
        print("dry run: nothing deleted (add --write)")
        return
    print("deleted; list in", write(p))


if __name__ == "__main__":
    main(sys.argv[1:])
