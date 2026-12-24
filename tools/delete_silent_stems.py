"""Delete the silent stems that older Scans set aside (Andy 23:21 UTC Dec 23: silent stems are deleted for good).

Scan now deletes a stem with nothing but bleed straight away. Stems set aside before that wait in
Stem App/Silent stems/<library path> (and the older "_Silent stems to check" folders). This deletes them, and saves
each song's "silent_stems" mark first so the stem column keeps that header, greyed. A silent Vocals stem also tags
the song Instrumental, as Scan does.

    python tools/delete_silent_stems.py            # dry run: counts and a list, deletes nothing
    python tools/delete_silent_stems.py --write    # delete them

Files there with no song left in the library are deleted too. The list of what went is written to
Stem App/Logs/silent-stems/deleted-<time>.csv. There is no undo: these are deleted for good, as Andy picked.
Do not run it while a split or a library move is running. Run it with the app's Python from the repo root.
"""
import csv
import os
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


def plan() -> dict:
    """{"songs": [(song, [tags], [files])], "orphans": [files]}."""
    files = set()
    for d in _old_dirs():
        for dp, _, fns in os.walk(d):
            files.update(Path(dp) / n for n in fns if n.lower().endswith(AUDIO))
    songs, claimed = [], set()
    for folder in sorted({f.parent for f in files}):
        if folder.name == "_Silent stems to check":
            home = folder.parent.parent if folder.parent.name == "Stems" else folder.parent
        else:
            try:
                home = E.rel_to_path(folder.relative_to(E.app_home() / "Silent stems").as_posix())
            except ValueError:
                continue
        if not home.is_dir():
            continue
        for s in sorted(p for p in home.iterdir() if p.is_file() and E.is_full_song(p)):
            tags, mine = [], []
            for typ in ("drm", "ton", "vox"):
                f = E.stem_path(s, typ)
                if f and f in files:
                    tags.append(typ)
                    mine.append(f)
            if tags:
                songs.append((s, tags, mine))
                claimed.update(mine)
    return {"songs": songs, "orphans": sorted(files - claimed)}


def write(p: dict) -> Path:
    log = E.app_home() / "Logs" / "silent-stems" / time.strftime("deleted-%Y%m%d-%H%M%S.csv")
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["song", "stem", "file"])
        for s, tags, mine in p["songs"]:
            had = set(E.mark_of(s).get("silent_stems") or [])
            kw = {"silent_stems": sorted(had | set(tags))}
            if "vox" in tags:
                kw["instrumental"] = True
            E.save_mark(s, **kw)  # first, so the header stays even if a delete fails
            for typ, f in zip(tags, mine):
                f.unlink()
                w.writerow([E.path_to_rel(s), typ, str(f)])
        for f in p["orphans"]:
            f.unlink()
            w.writerow(["", "", str(f)])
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
    print(f"{n} silent stems on {len(p['songs'])} songs, {len(p['orphans'])} with no song left")
    for s, tags, _ in p["songs"][:40]:
        print("  ", E.path_to_rel(s), ",".join(tags))
    if "--write" not in argv:
        print("dry run: nothing deleted (add --write)")
        return
    print("deleted; list in", write(p))


if __name__ == "__main__":
    main(sys.argv[1:])
