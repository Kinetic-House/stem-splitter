"""Rename the (tonA)/(tonB) loop files to (loop1)/(loop2) (Andy 2026-12-13 05:53, "Yes, files too").

    python tools/rename_loops.py "/Volumes/Andy 4TB"            # dry run: shows the plan
    python tools/rename_loops.py "/Volumes/Andy 4TB" --go       # renames, writes an undo log
    python tools/rename_loops.py --undo <log.json>              # puts every name and state file back

Renames each loop .flac and its .asd, then the app's own records that name them (renamed.json, each folder's
asd-ledger.json and warp-stems.json). Every state file is copied first; the undo log lists every move.
"""
import json
import os
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

PAIRS = ((" (tonA)", " (loop1)"), (" (tonB)", " (loop2)"))
SKIP = ("$RECYCLE.BIN", "System Volume Information", ".Trashes", ".Spotlight-V100")


def new_name(name: str) -> str | None:
    for a, b in PAIRS:
        for ext in (".flac", ".flac.asd", ".wav", ".wav.asd"):
            if name.endswith(a + ext):
                return name[: -len(a + ext)] + b + ext
    return None


def plan(root: Path) -> list:
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP and not x.startswith(".")]
        for f in files:
            n = "._" + new_name(f[2:]) if f.startswith("._") and new_name(f[2:]) else new_name(f)  # macOS sidecars move with their file
            if n:
                out.append([str(Path(d) / f), str(Path(d) / n)])
    return sorted(out)


def state_files() -> list:
    st = Path(E.STATE)
    fs = [st / "renamed.json"] + sorted(st.glob("*/asd-ledger.json")) + sorted(st.glob("*/warp-stems.json"))
    return [f for f in fs if f.is_file()]


def fix_text(t: str) -> str:
    for a, b in PAIRS:
        t = t.replace(a, b)
    return t.replace('"tonA":', '"loop1":').replace('"tonB":', '"loop2":')


def go(root: Path):
    moves = plan(root)
    clash = [m for m in moves if Path(m[1]).exists()]
    if clash:
        sys.exit(f"stopped, nothing renamed: {len(clash)} target names already exist, e.g. {clash[0][1]}")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bdir = Path(E.STATE) / f"backup-loop-rename-{stamp}"
    bdir.mkdir()
    backups = []
    for f in state_files():
        b = bdir / (f.parent.name + "__" + f.name)
        shutil.copy2(f, b)
        backups.append([str(f), str(b)])
    log = Path(E.STATE) / f"loop-rename-{stamp}.json"
    done = []
    log.write_text(json.dumps({"moves": done, "backups": backups}, indent=1))
    for a, b in moves:
        os.rename(a, b)
        done.append([a, b])
    for f, _ in backups:
        p = Path(f)
        t = p.read_text()
        n = fix_text(t)
        if n != t:
            p.write_text(n)
    log.write_text(json.dumps({"moves": done, "backups": backups}, indent=1))
    print(f"renamed {len(done)} files; state files updated: {len(backups)}; undo log {log}")


def undo(logf: Path):
    d = json.loads(logf.read_text())
    n = 0
    for a, b in reversed(d["moves"]):
        if Path(b).exists() and not Path(a).exists():
            os.rename(b, a)
            n += 1
    for f, b in d["backups"]:
        shutil.copy2(b, f)
    logf.rename(logf.with_suffix(".undone.json"))
    print(f"put back {n} files and {len(d['backups'])} state files")


if __name__ == "__main__":
    if sys.argv[1] == "--undo":
        undo(Path(sys.argv[2]))
    elif "--go" in sys.argv:
        go(Path(sys.argv[1]))
    else:
        ms = plan(Path(sys.argv[1]))
        print(f"{len(ms)} files to rename; state files: {len(state_files())}")
        for a, b in ms[:6]:
            print(f"  {Path(a).name}  ->  {Path(b).name}")
