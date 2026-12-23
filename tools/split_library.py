#!/usr/bin/env python3
"""Split the songs of one filed genre that have no stems, or stems that don't line up (Andy Dec 23 2026: "some songs
may not have stems yet, split those too", "can we split as we organize?").

    split_library.py list  <genre>     how many songs need a split, and the rough cost
    split_library.py run   <genre>     move bad stems to Music Stems (set aside), then split (Modal, warp-first,
                                       FLAC); each song's stems land beside it in its own song folder

Only songs already in the new layout (Era / Genre / Artist - Album / Song /) are looked at. A log of what was split
and which old stems were moved aside goes to Stem App/Logs/catalog/split-<genre>-<stamp>.json.
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog as C  # noqa: E402
import catalog_move as M  # noqa: E402
import engine as E  # noqa: E402

CENTS_PER_SONG = 1.6


def songs_of(genre: str) -> list[Path]:
    out = []
    for era in sorted(d for d in E.ROOT.iterdir() if d.is_dir() and C.era_of_folder(d.name)):
        g = era / genre
        if g.is_dir():
            out += sorted(p for p in list(g.glob("*/*/*")) + list(g.glob("*/*/*/*")) if p.is_file() and E.is_full_song(p) and E.in_song_folder(p))
    return out


def needs(genre: str) -> list[tuple[Path, str]]:
    return [(s, st) for s in songs_of(genre) if (st := M._stems_state(s)) != "ok"]


def old_stems_dir() -> Path:
    return E.set_aside_dir()  # Andy Dec 23 20:40: old stems go to Music Stems (set aside), at their library path


def run(genre: str, dry: bool = False) -> dict:
    todo = needs(genre)
    info = {"genre": genre, "songs": len(todo), "cost": f"${len(todo) * CENTS_PER_SONG / 100:.2f}",
            "no stems": sum(1 for _s, st in todo if st == "no stems"), "re-split": sum(1 for _s, st in todo if st != "no stems")}
    if dry or not todo:
        print(json.dumps(info, indent=1))
        return info
    stamp = time.strftime("%Y%m%d-%H%M%S")
    log = {**info, "stamp": stamp, "moved aside": [], "split": [str(s) for s, _st in todo]}
    logf = M.logs_dir() / f"split-{genre.replace('&', 'and').replace(' ', '-')}-{stamp}.json"
    for s, st in todo:
        if st == "no stems":
            continue
        for t in ("drm", "ton", "vox"):  # stems that don't line up: kept aside, never deleted
            p = E.stem_path(s, t)
            if p:
                to = old_stems_dir() / M._rel_or_name(p)
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), to)
                log["moved aside"].append([str(p), str(to)])
                asd = p.with_name(p.name + ".asd")
                if asd.exists():
                    shutil.move(str(asd), to.with_name(to.name + ".asd"))
    E._write(logf, log)
    E._split(E.ROOT / genre, [s for s, _st in todo])
    log["still without stems"] = [str(s) for s, _st in todo if not E.song_status(s)]
    E._write(logf, log)
    print(json.dumps({**info, "still without stems": len(log["still without stems"]), "log": str(logf)}, indent=1))
    return log


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("list", "run"):
        raise SystemExit(__doc__)
    run(sys.argv[2], dry=sys.argv[1] == "list")


if __name__ == "__main__":
    main()
