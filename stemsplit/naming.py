"""Stem output names (ADR 0010, 0018): one flat folder, '<label> <MIK filename>.<ext>'."""

from __future__ import annotations

from pathlib import Path

STEM_LABELS = ("vocals", "tonal", "drums")


def stem_filename(label: str, source: Path, ext: str = "mp3") -> str:
    """'vocals' + 'Bm - 120 - Sade - Sweetest Taboo.mp3' -> 'vocals Bm - 120 - Sade - Sweetest Taboo.mp3'.

    The Mixed In Key part of the name is used verbatim, never parsed.
    """
    if label not in STEM_LABELS:
        raise ValueError(f"unknown stem label {label!r}")
    return f"{label} {source.stem}.{ext}"


def unique_path(path: Path, reserved: set[Path] | None = None) -> Path:
    """Add ' (2)', ' (3)' if the path already exists or is reserved by this batch."""
    reserved = reserved or set()
    candidate, n = path, 2
    while candidate.exists() or candidate in reserved:
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        n += 1
    return candidate
