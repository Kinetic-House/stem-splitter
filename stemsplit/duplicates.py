"""Step 2: duplicates (ADR 0024).

plan  -> duplicates-plan.csv: songs with more than one copy, one row per file, action keep|move.
         Andy reviews it (and may swap keep/move) before anything happens.
apply -> moves every "move" row into <folder>/Duplicates, logged to duplicates-log.jsonl.
undo  -> puts them back.
Nothing is ever deleted.

Grouping uses the same cleaned "Artist - Song" the rename step would produce, ignoring case and
mix names, so "Sade - No Ordinary Love (Extended Mix)" groups with "Sade - No Ordinary Love".
"""

from __future__ import annotations

import csv
import json
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from .config import Duplicates
from .rename import audio_files, is_blank_file, propose, split_mik_prefix, version_label

PLAN = "duplicates-plan.csv"
LOG = "duplicates-log.jsonl"
FIELDS = ["song", "action", "file", "version", "kbps", "seconds", "why"]
# Version names that still count as "the original album version".
_ORIGINAL = {"", "album version", "album", "original", "original mix", "original version", "remaster", "remastered", "stereo", "lp version"}


@dataclass
class Copy:
    path: Path
    song: str
    version: str
    kbps: int
    seconds: float

    @property
    def is_original(self) -> bool:
        return self.version.casefold() in _ORIGINAL


def probe(path: Path) -> tuple[int, float]:
    """(bitrate kbps, duration seconds) via ffprobe; zeros if unknown."""
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=bit_rate,duration", "-of", "json", str(path)]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False).stdout
        fmt = json.loads(out or "{}").get("format", {})
        return int(float(fmt.get("bit_rate") or 0) / 1000), float(fmt.get("duration") or 0.0)
    except (subprocess.TimeoutExpired, ValueError):
        return 0, 0.0


def song_key(path: Path) -> str:
    """'Bm - 83 - 05 Sade - No Ordinary Love (Remix).mp3' -> 'sade - no ordinary love'."""
    _, rest = split_mik_prefix(Path(propose(path).new_name).stem)
    return " ".join(rest.casefold().split())


def pick_keeper(copies: list[Copy], rules: Duplicates) -> Copy:
    """Original album version first (unless clearly low quality), then bitrate, then length."""

    def rank(c: Copy):
        good_enough = c.kbps >= rules.min_kbps or c.kbps == 0
        original = rules.prefer_original and c.is_original and good_enough
        return (original, good_enough, c.kbps, c.seconds, -len(c.path.name))

    return max(copies, key=rank)


def same_version(a: Copy, b: Copy, rules: Duplicates) -> bool:
    return a.version.casefold() == b.version.casefold() and abs(a.seconds - b.seconds) <= rules.same_length_seconds


def plan(folder: Path, rules: Duplicates, out_csv: Path | None = None) -> list[dict]:
    groups: dict[str, list[Copy]] = defaultdict(list)
    for f in audio_files(folder):
        if is_blank_file(f):
            continue
        _, rest = split_mik_prefix(f.stem)
        kbps, seconds = probe(f)
        key = song_key(f)
        groups[key].append(Copy(f, key, version_label(rest), kbps, seconds))
    rows: list[dict] = []
    for song, copies in sorted(groups.items()):
        if len(copies) < 2:
            continue
        keeper = pick_keeper(copies, rules)
        for c in sorted(copies, key=lambda c: c is not keeper):
            if c is keeper:
                action, why = "keep", "best copy" + (" (original version)" if c.is_original and rules.prefer_original else "")
            elif same_version(c, keeper, rules):
                action, why = "move", "same recording"
            elif rules.keep == "one-per-song":
                action, why = "move", "other version; one per song"
            else:
                action, why = "keep", "different version (length or mix differs)"
            rows.append({"song": song, "action": action, "file": c.path.name, "version": c.version,
                         "kbps": c.kbps, "seconds": round(c.seconds, 1), "why": why})
    with open(out_csv or folder / PLAN, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return rows


def apply(folder: Path, rules: Duplicates, plan_csv: Path | None = None) -> int:
    with open(plan_csv or folder / PLAN, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if r["action"].strip().lower() == "move"]
    dest_dir = folder / rules.folder
    dest_dir.mkdir(exist_ok=True)
    moved = 0
    with open(folder / LOG, "a", encoding="utf-8") as log:
        for r in rows:
            src, dst = folder / r["file"], dest_dir / r["file"]
            if not src.exists():
                continue
            if dst.exists():
                raise FileExistsError(f"refusing to overwrite {dst}")
            src.rename(dst)
            log.write(json.dumps({"from": str(src.relative_to(folder)), "to": str(dst.relative_to(folder))}) + "\n")
            log.flush()
            moved += 1
    return moved


def undo(folder: Path) -> int:
    entries = [json.loads(line) for line in open(folder / LOG, encoding="utf-8") if line.strip()]
    restored = 0
    for e in reversed(entries):
        src, dst = folder / e["to"], folder / e["from"]
        if src.exists() and not dst.exists():
            src.rename(dst)
            restored += 1
    return restored
