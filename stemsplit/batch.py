"""Batch runner: a folder of Mixed In Key-named tracks -> one flat Stems folder (ADR 0004, 0010).

Resumable: a track is skipped when its stems are already recorded in the state file.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from .config import Settings
from .naming import stem_filename, unique_path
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


def is_decodable(track: Path, timeout: int = 120) -> bool:
    """True if ffmpeg can decode the whole file. A file that is damaged (not blank) is caught
    here on the Mac instead of stalling a GPU on Modal (ADR 0021)."""
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(track), "-map", "0:a:0", "-f", "null", "-"]
    try:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0


def split_unreadable(tracks: list[Path], workers: int = 8, log: Callable[[str], None] = print) -> tuple[list[Path], list[Path]]:
    """Check every track locally in parallel. Returns (readable, unreadable), order kept."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(workers) as pool:
        ok = list(pool.map(is_decodable, tracks))
    bad = [t for t, good in zip(tracks, ok) if not good]
    for t in bad:
        log(f"SKIPPED (cannot be decoded, re-copy it): {t.name}")
    return [t for t, good in zip(tracks, ok) if good], bad


def write_result(track: Path, result: TrackResult, out_dir: Path, state: BatchState, settings: Settings | None = None) -> list[str]:
    """Write trimmed stems to ``out_dir``. Silent stems (if the worker kept them) go to
    ``out_dir/<silent_folder>`` for Andy to listen to; they are never deleted (ADR 0024)."""
    settings = settings or Settings()
    labels = settings.stems.labels
    written: list[str] = []
    reserved: set[Path] = set()
    for label in labels:
        if label not in result.audio:
            continue
        name = stem_filename(label, track, result.ext, settings.naming, labels)
        dest = unique_path(out_dir / name, reserved)
        reserved.add(dest)
        dest.write_bytes(result.audio[label])
        copy_tags(track, dest, label, result.trims.get(label))
        written.append(dest.name)
    silent_dir = out_dir / settings.trim.silent_folder
    for label in labels:
        if label not in result.silent_audio:
            continue
        silent_dir.mkdir(exist_ok=True)
        dest = unique_path(silent_dir / stem_filename(label, track, result.ext, settings.naming, labels), reserved)
        reserved.add(dest)
        dest.write_bytes(result.silent_audio[label])
        copy_tags(track, dest, label, None)
    state.mark(track, written, result)
    return written


def run(
    tracks: list[Path],
    out_dir: Path,
    results: Callable[[Iterable[Path]], Iterator[tuple[Path, TrackResult | Exception]]],
    log: Callable[[str], None] = print,
    settings: Settings | None = None,
) -> dict:
    """Feed ``tracks`` to ``results`` (local or Modal) and write what comes back."""
    state = BatchState(out_dir)
    summary = {"ok": 0, "failed": [], "silent": {}}
    for i, (track, result) in enumerate(results(tracks), 1):
        if isinstance(result, Exception):
            summary["failed"].append(f"{track.name}: {result}")
            log(f"[{i}/{len(tracks)}] FAILED {track.name}: {result}")
            continue
        files = write_result(track, result, out_dir, state, settings)
        if result.silent:
            summary["silent"][track.name] = result.silent
        summary["ok"] += 1
        extra = f" (no {', '.join(result.silent)} above threshold)" if result.silent else ""
        log(f"[{i}/{len(tracks)}] {track.name} -> {len(files)} stems{extra}")
    return summary
