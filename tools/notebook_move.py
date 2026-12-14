"""Move every song's saved answers into song notebooks (ADR 0086). Old files are never changed or deleted.

Reads, from the Mac's app state:
  state/undo/<folder>-<hash>/marks.json        markers, parts, notes, tags... per song name
  state/undo/<folder>-<hash>/beats-cache.pkl   each song's grid (beats, downbeats)
  state/undo/<folder>-<hash>/grid-notes.json   the tempo note per song
  state/app/answer-key.json                    answers kept for tuning, by library path
and writes one notebook per recording into --home (Stem App/Notebooks on the 4TB, or a test folder).

Each old folder of answers is matched to its library folder by the old name+hash; folders moved or renamed in
Finder since (the hash no longer matches) are rescued song by song by file name, when exactly one file in the
library has that name. Where two sources give the same song different answers, the one from its own folder wins,
then the confirmed one, then the one with more answers; every such case is listed in the report.

  python tools/notebook_move.py --home "/tmp/Notebooks test"          # a test run into a scratch folder
  python tools/notebook_move.py --home "/Volumes/Andy 4TB/Stem App/Notebooks"   # the real move-over
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "app"), str(HERE)]

AUDIO = (".flac", ".wav", ".aif", ".aiff")


def is_full_song(p: Path) -> bool:
    import engine as E
    return E.is_full_song(p)


def folder_key(folder: Path) -> str:
    folder = Path(folder).resolve()
    return folder.name + "-" + hashlib.sha1(str(folder).encode()).hexdigest()[:8]


def walk_library(roots):
    """Every full song under the roots, with the old answers-folder name each song folder would have."""
    by_key, by_name = {}, {}
    for r in roots:
        if not r.is_dir():
            continue
        for p in r.rglob("*"):
            if p.suffix.lower() not in AUDIO or p.name.startswith(".") or not is_full_song(p):
                continue
            by_key.setdefault(folder_key(p.parent), p.parent)
            by_name.setdefault(p.stem.lower(), []).append(p)
    return by_key, by_name


def read_old(d: Path):
    def js(f):
        try:
            return json.loads(f.read_text())
        except (OSError, ValueError):
            return {}
    marks = js(d / "marks.json")
    notes = js(d / "grid-notes.json")
    try:
        beats = pickle.loads((d / "beats-cache.pkl").read_bytes())
    except Exception:  # noqa: BLE001
        beats = {}
    return marks, beats, notes


def score(c):
    return (c["rank"], bool((c["marks"] or {}).get("confirmed")), len(c["marks"] or {}), c["grid"] is not None)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    st = Path.home() / "Documents" / "Stem Extractor" / "state"
    ap.add_argument("--undo", default=str(st / "undo"), help="old per-folder answers (state/undo)")
    ap.add_argument("--state", default=str(st / "app"), help="app state (for answer-key.json)")
    ap.add_argument("--root", default="/Volumes/Andy 4TB/Music Stems", help="the library")
    ap.add_argument("--home", required=True, help="where the notebooks go")
    ap.add_argument("--report", default=None, help="report CSV (default: next to --home)")
    a = ap.parse_args(argv)

    import os
    os.environ["STEMAPP_ROOT"] = a.root
    os.environ["STEMAPP_NOTEBOOKS"] = a.home
    import notebook as nb
    nb.set_home(a.home)
    nb.CARRY = False  # the move-over writes each song's own answers; no guessing from look-alikes
    root = Path(a.root)
    ref = root.parent / "Stem App" / "Reference songs"
    t0 = time.time()
    print("Listing the library...", flush=True)
    by_key, by_name = walk_library([root, ref])
    print(f"  {sum(len(v) for v in by_name.values())} songs in {len(by_key)} folders ({time.time() - t0:.0f} s)", flush=True)

    rows, cands = [], {}  # cands: song path -> [candidate]
    for d in sorted(Path(a.undo).iterdir()):
        if not d.is_dir():
            continue
        marks, beats, notes = read_old(d)
        if not (marks or beats):
            continue
        folder = by_key.get(d.name)
        names = set(marks) | {Path(n).stem for n in beats}
        for stem in sorted(names):
            m = marks.get(stem)
            bn = next((n for n in beats if Path(n).stem == stem), None)
            g = beats.get(bn) if bn else None
            grid = (list(map(float, g[0])), list(map(float, g[1])), notes.get(bn, "")) if g is not None else None
            path, how = None, ""
            if folder is not None:
                path = next((folder / (stem + x) for x in AUDIO if (folder / (stem + x)).exists()), None)
                how = "own folder"
            if path is None:
                hits = by_name.get(stem.lower(), [])
                if len(hits) == 1:
                    path, how = hits[0], "found by name (folder moved or renamed)"
                else:
                    rows.append([d.name, stem, "not found" if not hits else f"{len(hits)} files with this name", "", bool(m), g is not None])
                    continue
            cands.setdefault(path, []).append({"rank": 2 if how == "own folder" else 1, "marks": m, "grid": grid,
                                               "src": d.name, "how": how, "stem": stem})

    print(f"Listening to {len(cands)} songs to find each recording...", flush=True)
    by_id = {}
    for i, (p, cs) in enumerate(cands.items()):
        sid = nb.id_of(p, deep=True)
        for c in cs:
            c["path"] = p
        by_id.setdefault(sid, []).extend(cs)
        if i % 200 == 0:
            print(f"  {i}/{len(cands)} ({time.time() - t0:.0f} s)", flush=True)
    nb.flush(force=True)

    n = {"songs": 0, "marks": 0, "grids": 0, "rescued": 0, "conflicts": 0, "not found": len(rows)}
    for sid, cs in by_id.items():
        cs.sort(key=score, reverse=True)
        best = cs[0]
        mk = next((c for c in cs if c["marks"]), None)
        gr = next((c for c in cs if c["grid"]), None)
        if mk is not None and mk is not best and best["marks"] is None:
            best = mk
        differ = [c for c in cs[1:] if c["marks"] and c["marks"] != best["marks"]]
        if best["marks"]:
            nb.put(best["path"], best["marks"], by="app", why=f"moved over from {best['src']}/marks.json")
            n["marks"] += 1
        if gr is not None:
            nb.set_grid(best["path"], *gr["grid"], by="app", why=f"moved over from {gr['src']}/beats-cache.pkl")
            n["grids"] += 1
        n["songs"] += 1
        n["rescued"] += any(c["rank"] == 1 for c in cs)
        for c in cs:
            note = "kept" if c is best else ("same recording, other answers: not used" if c in differ else "same recording")
            rows.append([c["src"], c["stem"], f"{c['how']}; {note}", str(c["path"]), bool(c["marks"]), c["grid"] is not None])
        if differ:
            n["conflicts"] += 1

    ak = Path(a.state) / "answer-key.json"
    ans = json.loads(ak.read_text()) if ak.exists() else {}
    n["answers on disk"] = n["answers without audio"] = 0
    for rel, x in ans.items():
        p = (ref / rel[len("@Reference songs/"):]) if rel.startswith("@Reference songs/") else root / rel
        if p.exists():
            nb.set_answer(p, x, by="app")
            n["answers on disk"] += 1
        else:
            nb.keep_answer_without_audio(rel, x)
            n["answers without audio"] += 1
    nb.flush(force=True)

    rep = Path(a.report) if a.report else Path(a.home).parent / f"notebook-move-report-{time.strftime('%Y%m%d-%H%M%S')}.csv"
    rep.parent.mkdir(parents=True, exist_ok=True)
    with rep.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["old answers folder", "song", "what happened", "song file", "had marks", "had grid"])
        w.writerows(rows)
    n["seconds"] = round(time.time() - t0)
    print(json.dumps(n, indent=1))
    print(f"Report: {rep}")
    return n


if __name__ == "__main__":
    main()
