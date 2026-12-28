"""Give renamed songs back what was heard about them (Dec 28 2026): the parts AI's answers and the other beat finders'
beats are files named after the song's path (app/relfiles.py), and until now a rename left them behind. This follows
each stranded file through the move diary (and the Dec 23 catalog moves' undo files) to the song's name today.

    python tools/reconnect_parts.py                  # dry run: counts + Stem App/Logs/reconnect-parts/plan-<time>.csv
    python tools/reconnect_parts.py --write          # move them (each file is backed up first)
    python tools/reconnect_parts.py --write --skip "<path in the library>"   # leave a song alone (one he has open)
    python tools/reconnect_parts.py undo <folder>    # take one run back

No model runs and no song, mark or notebook (its index included) is written. A file is moved only when its song is really there, has nothing
of its own yet, and is as long as the file says. Songs that are Set or have parts Andy set are left alone.
"""
import bisect
import csv
import json
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402
import relfiles as RF  # noqa: E402

LENGTH_SLACK = 3.0  # seconds: SongFormer's last part ends within this of the song's end


def steps() -> dict:
    """Every move the app made, {old path: [(order, new path)]}: catalog moves first (they came before the diary)."""
    import moves
    import placement
    pairs = []
    for f in sorted(placement.logs_dir().glob("undo-*.json")):
        d = E._read(f, None)
        pairs += [tuple(x) for x in (d or {}).get("moves") or []] if isinstance(d, dict) else []
    pairs += [(r["a"], r["b"]) for r in moves.lines()]
    out = defaultdict(list)
    for i, (a, b) in enumerate(pairs):
        for k in RF.spellings(a):
            out[k].append((i, b))
    return out


def follow(path: str, nxt: dict) -> str:
    """Where a file is now: each later move of it, in order."""
    pos = -1
    while True:
        rows = nxt.get(path, [])
        i = bisect.bisect_right(rows, pos, key=lambda r: r[0])
        if i == len(rows):
            return path
        pos, path = rows[i]


def heard_length(d: dict) -> float | None:
    """How long the song was when it was heard: the end of its last part (parts files only)."""
    segs = d.get("segments") or []
    return max(float(s[1]) for s in segs) if segs else None


def check(f: Path, folder: str, nxt: dict) -> dict | None:
    """One file: None when it sits under its song's name today, else {file, folder, rel, to, why}: why None = move it."""
    d = json.loads(f.read_text())
    rel = d.get("rel")
    if not rel:
        return None
    if any(E.rel_to_path(r).is_file() for r in RF.spellings(rel)):
        return None
    row = {"file": str(f), "folder": folder, "rel": rel, "to": "", "why": None}
    now = Path(follow(str(E.ROOT / rel), nxt))
    if str(now) == str(E.ROOT / rel):
        return {**row, "why": "no record of where the song went"}
    if not now.is_file():
        return {**row, "why": "the song is gone"}
    try:
        row["to"] = E.path_to_rel(now)
    except ValueError:
        return {**row, "why": "the song left the library"}
    if RF.find(folder, row["to"]):
        return {**row, "why": "the song has its own already"}
    m = E.mark_of(now)
    if m.get("confirmed") or m.get("parts_by_andy"):
        return {**row, "why": "Set, or has parts Andy set"}
    want = heard_length(d)
    if want is not None:
        import soundfile as sf
        got = float(sf.info(str(now)).duration)
        if abs(got - want) > LENGTH_SLACK:
            return {**row, "why": f"length differs ({want:.0f} s heard, {got:.0f} s now)"}
    return row


def plan(log=print) -> list:
    nxt, rows = steps(), []
    for folder in RF.FOLDERS:
        files = sorted((E.STATE / folder).glob("*.json"), key=lambda p: -p.stat().st_mtime)  # newest first
        taken = set()
        for i, f in enumerate(files):
            try:
                r = check(f, folder, nxt)
            except Exception as e:  # noqa: BLE001  one bad file never stops the list
                r = {"file": str(f), "folder": folder, "rel": "", "to": "", "why": f"not read ({type(e).__name__}: {e})"}
            if r and not r["why"]:
                if r["to"] in taken:
                    r["why"] = "a newer file goes to the same song"
                taken.add(r["to"])
            if r:
                rows.append(r)
            if i % 500 == 499:
                log(f"  {folder}: {i + 1} of {len(files)} looked at")
        log(f"{folder}: {len(files)} files, {len(taken)} to move")
    return rows


def write(rows: list) -> Path:
    """Move them, keeping a copy of each file and a list for undo."""
    back = E.STATE / "undo" / "reconnect-parts" / time.strftime("%Y%m%d-%H%M%S")
    todo = [r for r in rows if not r["why"]]
    for r in todo:
        keep = back / r["folder"] / Path(r["file"]).name
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(r["file"], keep)
    back.mkdir(parents=True, exist_ok=True)
    E._write(back / "moved.json", [{**r, "new": str(RF.path_for(r["folder"], r["to"]))} for r in todo])
    for r in todo:
        if RF.find(r["folder"], r["to"]) or not Path(r["file"]).exists():
            continue  # the app heard or renamed the song since the list was made
        RF.carry(Path(r["file"]), r["folder"], r["to"])
    return back


def undo(back: Path) -> int:
    """Put every file back under its old name; one that changed or moved on since is left."""
    n = 0
    for r in E._read(back / "moved.json", []):
        old, new = Path(r["file"]), Path(r["new"])
        was = json.loads((back / r["folder"] / old.name).read_text())
        if old.exists() or not new.exists() or json.loads(new.read_text()) != {**was, "rel": r["to"]}:
            continue
        shutil.copy2(back / r["folder"] / old.name, old)
        new.unlink()
        n += 1
    return n


def main(argv):
    E._nb().flush = lambda *a, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    if argv[:1] == ["undo"]:
        print("put back", undo(Path(argv[1])))
        return
    rows = plan()
    skip = {s for i, a in enumerate(argv[:-1]) if a == "--skip" for s in RF.spellings(argv[i + 1])}
    if "--skip" in argv and not all(any(r["to"] in RF.spellings(a) for r in rows) for a in skip):
        print("note: a skipped song isn't in the list anyway")
    for r in rows:
        if r["to"] in skip:
            r["why"] = r["why"] or "skipped"
    out = E.app_home() / "Logs" / "reconnect-parts"
    out.mkdir(parents=True, exist_ok=True)
    f = out / time.strftime("plan-%Y%m%d-%H%M%S.csv")
    with open(f, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["what", "old name", "name now", "left alone because"])
        w.writerows([r["folder"], r["rel"], r["to"], r["why"] or ""] for r in rows)
    for why, n in Counter((r["why"] or "MOVE").split(" (")[0] for r in rows).most_common():
        print(f"{n:5d}  {why}")
    print("list:", f)
    print("moved; undo folder: " + str(write(rows)) if "--write" in argv else "dry run: nothing changed (add --write)")


if __name__ == "__main__":
    main(sys.argv[1:])
