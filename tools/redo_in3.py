"""Redo Scan's guess on songs heard in 3s (Andy's grill, Dec 23 2026: "Redo the unset ones").

Scan now tells a slow 12/8 ballad (counted at its big beat, a third of the pulse) from a waltz (kept at its real
tempo, 3/4) - app/meter.py. Songs scanned before that still have bars of 4 at the pulse. This finds every song whose
saved grid is heard in 3s and puts Scan's new guess on it. A song Andy set, checked (Beats or Bar 1) or worked on is
never touched (engine.keeps). Only the notebook changes: mark time_scan, and a ballad's grid at its big beat. The audio
never changes speed.

    python tools/redo_in3.py              # dry run: the list, writes nothing
    python tools/redo_in3.py --write      # redo them (no restart needed; reopen a song to see it)
    python tools/redo_in3.py undo <file>  # put every song back as it was

Each --write keeps where each song's notebook history stood in STATE/undo/redo-in3/<time>.json. Run it with the app's
Python from the repo root.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402
import meter  # noqa: E402


def undo_dir() -> Path:
    d = E.STATE / "undo" / "redo-in3"
    d.mkdir(parents=True, exist_ok=True)
    return d


def songs_in_3s():
    nb = E._nb()
    for k in sorted(nb._index()):
        p = nb._unkey(k)
        if not p.exists():
            continue
        g = nb.grid(p)
        if g is None or meter.threes(g[0], g[1]) <= meter.THREES:
            continue
        yield p, g


def main(write: bool):
    ans, ck = E.answer_key(), E._checked()
    rows, log = [], []
    for p, (b, d, _) in songs_in_3s():
        rel = E.path_to_rel(p)
        m = E.mark_of(p)
        if E.keeps(rel, m, E.tray_row(rel, {}) or {}, ans, ck) or m.get("time"):
            rows.append((rel, "kept (his work)", ""))
            continue
        k = meter.guess(p, b, d)
        if not write:
            rows.append((rel, k, ""))
            continue
        pos = E._nb().position(p)
        r = meter.apply(p, b, d, by="scan")
        if r:
            log.append({"rel": rel, "history": pos})
            rows.append((rel, r["time"], f"{r['bpm_was']:g} -> {r['bpm']:g} BPM"))
    if write and log:
        f = undo_dir() / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
        f.write_text(json.dumps(log, indent=1))
        print(f"undo: python tools/redo_in3.py undo \"{f}\"")
    for rel, k, note in rows:
        print(f"{k or '-':16} {note:20} {rel}")
    n = {}
    for _, k, _ in rows:
        n[k] = n.get(k, 0) + 1
    print("totals:", n)


def undo(f: str):
    for e in json.loads(Path(f).read_text()):
        p = E.rel_to_path(e["rel"])
        E._nb().undo(p, to=int(e["history"]), by="andy")
        print("back:", e["rel"])


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "undo":
        undo(sys.argv[2])
    else:
        main("--write" in sys.argv)
