"""Settings from stemsplit.toml (ADR 0024).

Lookup order, later wins: built-in defaults, the repo's stemsplit.toml (or $STEMSPLIT_CONFIG),
then a stemsplit.toml inside the music folder being processed.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

REPO_CONFIG = Path(__file__).resolve().parent.parent / "stemsplit.toml"
DEFAULT_RECIPES = {"vocals": ("vocals",), "drums": ("drums",), "tonal": ("bass", "other", "guitar", "piano")}
MODEL_PARTS = ("bass", "drums", "other", "vocals", "guitar", "piano")


@dataclass(frozen=True)
class Duplicates:
    folder: str = "Duplicates"
    keep: str = "one-per-song"  # or "exact-copies-only"
    prefer_original: bool = True
    min_kbps: int = 192
    same_length_seconds: float = 10.0


@dataclass(frozen=True)
class Naming:
    # Andy's standard (ADR 0029): '120_A Sade - Smooth Operator (drm)', 'A_120 Sade - Smooth Operator (vox)'.
    # Fields: {lead} {tag} {label} {key} {bpm} {artist} {title}; {lead} is '{bpm}_{key}' for tempo_first tags, else '{key}_{bpm}'.
    pattern: str = "{lead} {artist} - {title} ({tag})"
    pattern_no_artist: str = "{lead} {title} ({tag})"
    # Sources with no Mixed In Key key/BPM: 'x_x <name> (drm)'.
    pattern_no_key: str = "x_x {name} ({tag})"
    tempo_first: tuple[str, ...] = ("drm", "vox", "ton", "ful")
    # Short tag written for each stem label; a label not listed here is written as is.
    tags: dict = field(default_factory=lambda: {"vocals": "vox", "drums": "drm", "tonal": "ton", "full": "ful"})
    bpm_min: int = 70
    bpm_max: int = 180
    whole_acts: tuple[str, ...] = ()
    # "short" keeps Mixed In Key's own spelling (Am, C#, A#m), flats as sharps. "long" writes Amin / C#maj.
    key_style: str = "short"


@dataclass(frozen=True)
class Stems:
    recipes: dict = field(default_factory=lambda: dict(DEFAULT_RECIPES))
    format: str = "source"

    @property
    def labels(self) -> tuple[str, ...]:
        return tuple(self.recipes)


@dataclass(frozen=True)
class Trim:
    threshold_db: float = -20.0
    fade_ms: float = 5.0
    silent_folder: str = "_Silent stems to check"


@dataclass(frozen=True)
class Cost:
    gpu: str = "L4"
    max_gpus: int = 4
    dollars_per_song: float = 0.016
    monthly_cap: float = 30.0


@dataclass(frozen=True)
class Settings:
    library_root: str = ""
    duplicates: Duplicates = field(default_factory=Duplicates)
    naming: Naming = field(default_factory=Naming)
    stems: Stems = field(default_factory=Stems)
    trim: Trim = field(default_factory=Trim)
    cost: Cost = field(default_factory=Cost)


def _merge_section(current, raw: dict, name: str):
    known = {f.name for f in fields(current)}
    unknown = set(raw) - known
    if unknown:
        raise ValueError(f"[{name}] has unknown setting(s): {', '.join(sorted(unknown))}")
    values = {k: tuple(v) if isinstance(v, list) else v for k, v in raw.items()}
    return replace(current, **values)


def _merge(s: Settings, raw: dict) -> Settings:
    if "library" in raw:
        s = replace(s, library_root=str(raw["library"].get("root", s.library_root)))
    if "duplicates" in raw:
        d = _merge_section(s.duplicates, raw["duplicates"], "duplicates")
        if d.keep not in ("one-per-song", "exact-copies-only"):
            raise ValueError('[duplicates] keep must be "one-per-song" or "exact-copies-only"')
        s = replace(s, duplicates=d)
    if "naming" in raw:
        s = replace(s, naming=_merge_section(s.naming, raw["naming"], "naming"))
    if "stems" in raw:
        st = dict(raw["stems"])
        fmt = st.pop("format", s.stems.format)
        if fmt not in ("source", "mp3", "flac", "wav", "aiff"):
            raise ValueError('[stems] format must be "source", "mp3", "flac", "wav" or "aiff"')
        recipes = s.stems.recipes
        if st:  # any recipe line replaces the whole set, so deleting a line drops that stem
            recipes = {}
            for label, parts in st.items():
                parts = tuple(parts) if isinstance(parts, list) else (parts,)
                bad = [p for p in parts if p not in MODEL_PARTS]
                if label != label.lower() or not label.strip():
                    raise ValueError(f"[stems] label {label!r} must be lower case")
                if bad or not parts:
                    raise ValueError(f"[stems] {label} uses unknown part(s) {bad}; choose from {', '.join(MODEL_PARTS)}")
                recipes[label] = parts
        s = replace(s, stems=Stems(recipes=recipes, format=fmt))
    if "trim" in raw:
        s = replace(s, trim=_merge_section(s.trim, raw["trim"], "trim"))
    if "cost" in raw:
        s = replace(s, cost=_merge_section(s.cost, raw["cost"], "cost"))
    return s


def load(folder: Path | None = None, path: Path | None = None) -> Settings:
    s = Settings()
    main = path or Path(os.environ.get("STEMSPLIT_CONFIG", REPO_CONFIG))
    for p in (main, folder / "stemsplit.toml" if folder else None):
        if p and Path(p).is_file():
            with open(p, "rb") as fh:
                s = _merge(s, tomllib.load(fh))
    # Environment overrides kept for compatibility with earlier runs.
    if os.environ.get("STEMSPLIT_GPU"):
        s = replace(s, cost=replace(s.cost, gpu=os.environ["STEMSPLIT_GPU"]))
    if os.environ.get("STEMSPLIT_MAX_GPUS"):
        s = replace(s, cost=replace(s.cost, max_gpus=int(os.environ["STEMSPLIT_MAX_GPUS"])))
    return s
