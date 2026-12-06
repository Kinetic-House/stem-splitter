"""Step 1: health check (ADR 0021, 0024). Read-only.

Finds files that are blank (all zero bytes) or that ffmpeg cannot decode, so they are
reported and skipped instead of stalling a GPU. Nothing on disk changes.
"""

from __future__ import annotations

import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .batch import is_decodable
from .rename import audio_files, is_blank_file

REPORT = "check-report.csv"


def check(folder: Path, out_csv: Path | None = None, workers: int = 8) -> dict[str, list[str]]:
    files = audio_files(folder)
    blank = [f for f in files if is_blank_file(f)]
    rest = [f for f in files if f not in blank]
    with ThreadPoolExecutor(workers) as pool:
        ok = list(pool.map(is_decodable, rest))
    broken = [f for f, good in zip(rest, ok) if not good]
    result = {
        "ok": [f.name for f, good in zip(rest, ok) if good],
        "blank": [f.name for f in blank],
        "unreadable": [f.name for f in broken],
    }
    out_csv = out_csv or folder / REPORT
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "status", "what to do"])
        for name in result["blank"]:
            w.writerow([name, "blank", "no audio in the file; re-copy it from the original source"])
        for name in result["unreadable"]:
            w.writerow([name, "unreadable", "damaged; re-copy it from the original source"])
        for name in result["ok"]:
            w.writerow([name, "ok", ""])
    return result
