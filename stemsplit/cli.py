"""Command line for development and for Claude to drive the pipeline.

  stemsplit rename-plan  <folder>               -> writes <folder>/rename-plan.csv
  stemsplit rename-apply <folder> [--plan CSV]  -> renames, logs to <folder>/rename-log.jsonl
  stemsplit rename-undo  <folder>
  stemsplit stems <folder> [--out DIR] [--limit N] [--format mp3|flac] [--device mps|cpu|cuda]   (local run)

Cloud runs use Modal:  modal run modal_app.py --folder <folder> [--limit N]
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from . import rename


def _local_results(tracks, separator, threshold, fmt):
    from .process import process_track

    for t in tracks:
        try:
            yield t, process_track(separator, t.read_bytes(), threshold, fmt)
        except Exception as e:  # keep going; failures are reported at the end
            yield t, e


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="stemsplit")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("rename-plan", "rename-apply", "rename-undo"):
        s = sub.add_parser(name)
        s.add_argument("folder", type=Path)
        s.add_argument("--plan", type=Path)
    s = sub.add_parser("stems")
    s.add_argument("folder", type=Path)
    s.add_argument("--out", type=Path)
    s.add_argument("--limit", type=int)
    s.add_argument("--device")
    s.add_argument("--threshold-db", type=float, default=-20.0)
    s.add_argument("--format", choices=("mp3", "flac"), default="mp3")
    s.add_argument("--weights", type=Path, default=Path.home() / ".cache" / "stemsplit")
    a = p.parse_args(argv)

    folder = a.folder.expanduser()
    if a.cmd == "rename-plan":
        out = a.plan or folder / "rename-plan.csv"
        props = rename.plan(folder, out, os.environ.get("ACOUSTID_API_KEY"))
        changes = sum(1 for x in props if x.old_name != x.new_name)
        flagged = sum(1 for x in props if x.confidence == "low")
        print(f"{len(props)} files, {changes} to rename, {flagged} need a look -> {out}")
    elif a.cmd == "rename-apply":
        n = rename.apply(folder, a.plan or folder / "rename-plan.csv", folder / "rename-log.jsonl")
        print(f"renamed {n} files")
    elif a.cmd == "rename-undo":
        print(f"restored {rename.undo(folder, folder / 'rename-log.jsonl')} files")
    elif a.cmd == "stems":
        from . import batch
        from .separate import Separator

        out = (a.out or folder / "Stems").expanduser()
        tracks = batch.pending_tracks(folder, out, a.limit)
        if not tracks:
            print("nothing to do")
            return
        sep = Separator(weights_dir=a.weights, device=a.device)
        print(f"{len(tracks)} tracks on {sep.device}")
        summary = batch.run(tracks, out, lambda ts: _local_results(ts, sep, a.threshold_db, a.format))
        print(f"done: {summary['ok']} ok, {len(summary['failed'])} failed")


if __name__ == "__main__":
    main()
