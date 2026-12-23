"""Batch runner: a folder of Mixed In Key-named tracks -> one flat Stems folder (ADR 0004, 0010).

Resumable: a track is skipped when its stems are already recorded in the state file.
"""

from __future__ import annotations

import re
import json
import subprocess
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from .config import Settings
from . import AUDIO_EXTENSIONS
from .naming import STEM_LABELS, is_stem_name, parse_source, stem_filename, unique_path, working_stem_name
from .process import TrackResult
from .rename import audio_files, is_blank_file
from .tags import copy_tags

STATE_FILE = ".stemsplit-state.json"


class BatchState:
    def __init__(self, out_dir: Path):
        self.path = out_dir / STATE_FILE
        self.data: dict = json.loads(self.path.read_text()) if self.path.exists() else {"done": {}}

    def key(self, track: Path) -> str:
        """Track name, or its path under the root in same-folder mode (album folders can share names)."""
        root = self.path.parent
        return track.relative_to(root).as_posix() if track.is_relative_to(root) else track.name

    def is_done(self, track: Path) -> bool:
        entry = self.data["done"].get(self.key(track))
        return bool(entry) and all((self.path.parent / f).exists() for f in entry["files"])

    def mark(self, track: Path, files: list[str], result: TrackResult) -> None:
        self.data["done"][self.key(track)] = {"files": files, "silent": result.silent, "trims": result.trims}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1))
        tmp.replace(self.path)


def same_folder(folder: Path, out_dir: Path) -> bool:
    return folder.resolve() == out_dir.resolve()


# "Key - Artist - Song" (MIK) or "Artist - Song - Key" (Andy's Motown names, 2026-12-10).
_MIK_KEY_ONLY = re.compile(r"^[A-G][#b♯♭]?m? - |\s-\s[A-G][#b♯♭]?m?$")


def full_songs(folder: Path, require_bpm: bool = True, any_name: bool = False) -> list[Path]:
    """Same-folder mode (ADR 0026): full songs in the folder and its album folders. Stems
    sitting beside them, '_' folders and songs without a key and BPM (unscanned) are left out."""
    found = []
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).parts
        if not p.is_file() or p.suffix.lower() not in AUDIO_EXTENSIONS or any(x.startswith((".", "_")) for x in rel):
            continue
        first = p.name.split(" ", 1)[0].lower()
        if first in STEM_LABELS or is_stem_name(p.stem):
            continue
        # Warp-first (one-app test, 2026-12-10): MIK now names files "Key - Artist - Song" with no BPM; the tempo
        # comes from Beat This, so a key alone is enough there.
        # any_name (Andy Dec 23): the app only links songs it chose, and library names carry no key any more.
        if not any_name and parse_source(p) is None and (require_bpm or not _MIK_KEY_ONLY.search(p.stem)):
            continue
        found.append(p)
    return found


def pending_tracks(folder: Path, out_dir: Path, limit: int | None = None, require_bpm: bool = True, any_name: bool = False) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    state = BatchState(out_dir)
    files = full_songs(folder, require_bpm, any_name) if same_folder(folder, out_dir) else audio_files(folder)
    todo = [t for t in files if not state.is_done(t) and not is_blank_file(t)]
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


def write_result(
    track: Path, result: TrackResult, out_dir: Path, state: BatchState, settings: Settings | None = None, warp_first: bool = False
) -> list[str]:
    """Write trimmed stems to ``out_dir`` (or beside the song when it sits under ``out_dir``,
    same-folder mode). Silent stems (if the worker kept them) go to
    ``out_dir/<silent_folder>`` for Andy to listen to; they are never deleted (ADR 0024)."""
    settings = settings or Settings()
    labels = settings.stems.labels
    written: list[str] = []
    reserved: set[Path] = set()
    dest_dir = track.parent if track.is_relative_to(out_dir) else out_dir

    def name_for(label: str) -> str:
        if warp_first:  # untrimmed, under the full track's MIK name until the final rename (ADR 0041)
            return working_stem_name(label, track, result.ext, settings.naming)
        return stem_filename(label, track, result.ext, settings.naming, labels)

    for label in labels:
        if label not in result.audio:
            continue
        name = name_for(label)
        dest = unique_path(dest_dir / name, reserved)
        reserved.add(dest)
        dest.write_bytes(result.audio[label])
        copy_tags(track, dest, label, result.trims.get(label))
        written.append(dest.relative_to(out_dir).as_posix())
    silent_dir = out_dir / settings.trim.silent_folder
    for label in labels:
        if label not in result.silent_audio:
            continue
        silent_dir.mkdir(exist_ok=True)
        dest = unique_path(silent_dir / name_for(label), reserved)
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
    warp_first: bool = False,
) -> dict:
    """Feed ``tracks`` to ``results`` (local or Modal) and write what comes back."""
    state = BatchState(out_dir)
    summary = {"ok": 0, "failed": [], "silent": {}}
    for i, (track, result) in enumerate(results(tracks), 1):
        if isinstance(result, Exception):
            summary["failed"].append(f"{track.name}: {result}")
            log(f"[{i}/{len(tracks)}] FAILED {track.name}: {result}")
            continue
        files = write_result(track, result, out_dir, state, settings, warp_first)
        if result.silent:
            summary["silent"][track.name] = result.silent
        summary["ok"] += 1
        extra = f" (no {', '.join(result.silent)} above threshold)" if result.silent else ""
        log(f"[{i}/{len(tracks)}] {track.name} -> {len(files)} stems{extra}")
    return summary
