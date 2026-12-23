#!/usr/bin/env python3
"""Point Andy's saved Live sets (.als) at songs the catalog move put somewhere new (Dec 23 2026).

    relink_sets.py run  <undo-*.json ...> [--root DIR ...]   copy each changed set to a backup, then rewrite its links
    relink_sets.py undo <sets-*.json>                       put every set back from its backup

A set is a gzipped XML file. Each sample is a FileRef with an absolute Path and a RelativePath (from the project
folder). Both are rewritten when they point at a file the move took somewhere else. Nothing else in the set changes,
and the set keeps its date so Live's lists don't reorder.
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402

VALUE = re.compile(r'(<(Path|RelativePath) Value=")([^"]*)(")')
SKIP = {"Music Stems", "Stem App", ".Trash", "Library"}


def _esc(v: str) -> str:
    return html.escape(v, quote=False).replace('"', "&quot;")


def mapping(undo_files: list[Path]) -> dict[str, str]:
    m = {}
    for u in undo_files:
        for old, new in json.loads(Path(u).read_text())["moves"]:
            m[os.path.normpath(old)] = os.path.normpath(new)
    return m


def default_roots() -> list[Path]:
    home = Path.home()
    return [p for p in (E.ROOT.parent, home / "Music", home / "Documents") if p.is_dir()]


def find_sets(roots: list[Path]):
    for root in roots:
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
            for f in files:
                if f.endswith(".als") and not f.startswith("._"):
                    yield Path(d) / f


def _project_dirs(als: Path) -> list[Path]:
    """Where a RelativePath starts: the folder holding "Ableton Project Info", else the set's own folder."""
    out = [als.parent]
    for p in [als.parent, *als.parent.parents][:4]:
        if (p / "Ableton Project Info").is_dir():
            out.insert(0, p)
            break
    return out


def relink_text(xml: str, als: Path, m: dict[str, str]) -> tuple[str, int]:
    bases = _project_dirs(als)
    n = 0

    def sub(mo):
        nonlocal n
        kind, raw = mo.group(2), mo.group(3)
        v = html.unescape(raw)
        if not v:
            return mo.group(0)
        if kind == "Path":
            new = m.get(os.path.normpath(v))
            if new is None:
                return mo.group(0)
            n += 1
            return mo.group(1) + _esc(new) + mo.group(4)
        for b in bases:
            new = m.get(os.path.normpath(os.path.join(b, v)))
            if new is not None:
                n += 1
                return mo.group(1) + _esc(os.path.relpath(new, b)) + mo.group(4)
        return mo.group(0)

    return VALUE.sub(sub, xml), n


def run(undo_files: list[Path], roots: list[Path] | None = None) -> Path:
    m = mapping(undo_files)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    logs = E.app_home() / "Logs" / "catalog"
    backup = logs / f"sets-backup-{stamp}"
    log = {"stamp": stamp, "from": [str(u) for u in undo_files], "sets": []}
    out = logs / f"sets-{stamp}.json"
    seen = links = 0
    for als in find_sets(roots or default_roots()):
        seen += 1
        try:
            raw = gzip.decompress(als.read_bytes())
        except (OSError, EOFError, gzip.BadGzipFile):
            continue
        xml = raw.decode("utf-8", "surrogateescape")
        new, n = relink_text(xml, als, m)
        if not n:
            continue
        st = als.stat()
        to = backup / str(als).lstrip("/")
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(als, to)
        tmp = als.with_name(als.name + ".relink-tmp")
        tmp.write_bytes(gzip.compress(new.encode("utf-8", "surrogateescape")))
        os.replace(tmp, als)
        os.utime(als, (st.st_atime, st.st_mtime))
        links += n
        log["sets"].append([str(als), str(to), n])
        E._write(out, log)
    E._write(out, log)
    print(json.dumps({"sets looked at": seen, "sets changed": len(log["sets"]), "links fixed": links,
                      "undo": str(out)}, indent=1))
    return out


def undo(log_file: Path):
    log = json.loads(Path(log_file).read_text())
    back = 0
    for als, bk, _n in log["sets"]:
        if Path(bk).exists():
            shutil.copy2(bk, als)
            back += 1
    print(json.dumps({"sets put back": back}))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run"); r.add_argument("undo", nargs="+"); r.add_argument("--root", action="append")
    u = sub.add_parser("undo"); u.add_argument("log")
    ns = ap.parse_args()
    if ns.cmd == "run":
        run([Path(x) for x in ns.undo], [Path(x) for x in ns.root] if ns.root else None)
    else:
        undo(Path(ns.log))


if __name__ == "__main__":
    main()
