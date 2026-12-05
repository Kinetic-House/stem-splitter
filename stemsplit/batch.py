"""Batch runner: a folder of Mixed In Key-named tracks -> one flat Stems folder (ADR 0004, 0010).

Resumable: a track is skipped when its stems are already recorded in the state file.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from .naming import STEM_LABELS, stem_filename, unique_path
from .process import TrackResult
from .rename import audio_files, is_blank_file
from .tags import copy_tags

STATE_FILE = ".stemsplit-state.json"


class BatchState:
    def __init__(self, out_dir: Path):
        self.path = out_dir / STATE_FILE
        self.data: dict = json.loads(self.path.read_text()) if self.path.exists() else {"done": {}}

    def is_done(self, track: Path) -> bool:
        entry = self.data["done"].get(track.name)
        return bool(entry) and all((self.path.parent / f).exists() for f in entry["files"])

    def mark(self, track: Path, files: list[str], result: TrackResult) -> None:
        self.data["done"][track.name] = {"files": files, "silent": result.silent, "trims": result.trims}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1))
        tmp.replace(self.path)


def pending_tracks(folder: Path, out_dir: Path, limit: int | None = None) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    state = BatchState(out_dir)
    todo = [t for t in audio_files(folder) if not state.is_done(t) and not is_blank_file(t)]
    return todo[:limit] if limit else todo


def write_result(track: Path, result: TrackResult, out_dir: Path, state: BatchState) -> list[str]:
    written: list[str] = []
    reserved: set[Path] = set()
    for label in STEM_LABELS:
        if label not in result.audio:
            continue
        dest = unique_path(out_dir / stem_filename(label, track, result.ext), reserved)
        reserved.add(dest)
        dest.write_bytes(result.audio[label])
        copy_tags(track, dest, label, result.trims.get(label))
        written.append(dest.name)
    state.mark(track, written, result)
    return written


def run(
    tracks: list[Path],
    out_dir: Path,
    results: Callable[[Iterable[Path]], Iterator[tuple[Path, TrackResult | Exception]]],
    log: Callable[[str], None] = print,
) -> dict:
    """Feed ``tracks`` to ``results`` (local or Modal) and write what comes back."""
    state = BatchState(out_dir)
    summary = {"ok": 0, "failed": [], "silent": {}}
    for i, (track, result) in enumerate(results(tracks), 1):
        if isinstance(result, Exception):
            summary["failed"].append(f"{track.name}: {result}")
            log(f"[{i}/{len(tracks)}] FAILED {track.name}: {result}")
            continue
        files = write_result(track, result, out_dir, state)
        if result.silent:
            summary["silent"][track.name] = result.silent
        summary["ok"] += 1
        extra = f" (no {', '.join(result.silent)} above threshold)" if result.silent else ""
        log(f"[{i}/{len(tracks)}] {track.name} -> {len(files)} stems{extra}")
    return summary
