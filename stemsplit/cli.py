"""Command line: one command per step of the runbook (docs/RUNBOOK.md, ADR 0024).

Every step that changes files has a look-first command and an apply command, and every
move or rename is logged so it can be undone. Nothing is ever deleted.

  stemsplit settings                            show the settings in use (stemsplit.toml)
  stemsplit check        <folder>               1. find blank/broken files -> check-report.csv
  stemsplit dupes-plan   <folder>               2. duplicates -> duplicates-plan.csv (changes nothing)
  stemsplit dupes-apply  <folder>                  move "move" rows to <folder>/Duplicates
  stemsplit dupes-undo   <folder>
  stemsplit rename-plan  <folder>               3. names -> rename-plan.csv (changes nothing)
  stemsplit rename-apply <folder> [--plan CSV]     rename, logged to rename-log.jsonl
  stemsplit rename-undo  <folder>
  stemsplit cost         <folder>               4. estimate and this month's Modal spend
  modal run modal_app.py::main --folder <folder>         split stems on Modal (trims as it goes)
  stemsplit stems <folder> [--limit N]             local test run on the Mac (slow)
  stemsplit trim-preview <folder>               5. for stems made elsewhere: what a trim would do
  stemsplit trim-apply   <folder>                  trim, move silent stems to the review folder
"""

from __future__ import annotations

import argparse
import os
from dataclasses import asdict
from pathlib import Path

from . import config, rename


def _local_results(tracks, separator, settings: config.Settings):
    from .process import process_track

    for t in tracks:
        try:
            yield t, process_track(separator, t.read_bytes(), settings.trim.threshold_db, settings.stems.format,
                                   t.suffix.lower(), settings.stems.recipes, settings.trim.fade_ms, keep_silent=True)
        except Exception as e:  # keep going; failures are reported at the end
            yield t, e


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="stemsplit", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, help="settings file (default: stemsplit.toml in the app folder)")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("settings").add_argument("folder", type=Path, nargs="?")
    for name in ("check", "dupes-plan", "dupes-apply", "dupes-undo", "rename-plan", "rename-apply", "rename-undo",
                 "cost", "trim-preview", "trim-apply"):
        s = sub.add_parser(name)
        s.add_argument("folder", type=Path)
        s.add_argument("--plan", type=Path)
        s.add_argument("--workers", type=int, default=6)
    s = sub.add_parser("stems")
    s.add_argument("folder", type=Path)
    s.add_argument("--out", type=Path)
    s.add_argument("--limit", type=int)
    s.add_argument("--device")
    s.add_argument("--weights", type=Path, default=Path.home() / ".cache" / "stemsplit")
    a = p.parse_args(argv)

    folder = a.folder.expanduser() if a.folder else None
    settings = config.load(folder, a.config)

    if a.cmd == "settings":
        for section, values in asdict(settings).items():
            print(f"{section}: {values}")
    elif a.cmd == "check":
        from . import check

        r = check.check(folder)
        print(f"{len(r['ok'])} ok, {len(r['blank'])} blank, {len(r['unreadable'])} unreadable -> {folder / check.REPORT}")
    elif a.cmd == "dupes-plan":
        from . import duplicates

        rows = duplicates.plan(folder, settings.duplicates, a.plan)
        songs = len({r["song"] for r in rows})
        moves = sum(r["action"] == "move" for r in rows)
        print(f"{songs} songs have more than one copy; {moves} files would move to {settings.duplicates.folder} "
              f"({settings.duplicates.keep}) -> {a.plan or folder / duplicates.PLAN}")
    elif a.cmd == "dupes-apply":
        from . import duplicates

        print(f"moved {duplicates.apply(folder, settings.duplicates, a.plan)} files to {folder / settings.duplicates.folder}")
    elif a.cmd == "dupes-undo":
        from . import duplicates

        print(f"put back {duplicates.undo(folder)} files")
    elif a.cmd == "rename-plan":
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
    elif a.cmd == "cost":
        from . import batch, cost

        todo = batch.pending_tracks(folder, folder / "Stems")
        b = cost.budget(len(todo), settings.cost, cost.month_to_date())
        print(b.summary(settings.cost.monthly_cap))
    elif a.cmd in ("trim-preview", "trim-apply"):
        from . import library_trim

        apply = a.cmd == "trim-apply"
        counts = library_trim.run(folder, settings.stems.labels, settings.trim, apply, a.workers)
        log = library_trim.LOG if apply else library_trim.PREVIEW
        print(", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) or "nothing to do", f"-> {folder / log}")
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
        summary = batch.run(tracks, out, lambda ts: _local_results(ts, sep, settings), settings=settings)
        print(f"done: {summary['ok']} ok, {len(summary['failed'])} failed")


if __name__ == "__main__":
    main()
