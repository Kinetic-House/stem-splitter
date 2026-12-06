"""Stem output names (ADR 0010, 0018, 0023).

Andy's standard (2026-12-06): '<label> [<Key> - <BPM>] <Artist> - <Title>.<ext>', e.g.
'tonal [Am - 113] Sade - Mr. Wrong.mp3'. The only number is the BPM (70-180), the artist is
the first credited one, and the label is one of vocals / tonal / drums.
"""

from __future__ import annotations

import re
from pathlib import Path

STEM_LABELS = ("vocals", "tonal", "drums")
_ALIASES = {"minus_drums": "tonal", "minus drums": "tonal", "no drums": "tonal", "instrumental": "tonal", "acapella": "vocals", "vocal": "vocals"}
BPM_MIN, BPM_MAX = 70, 180

_PREFIX = re.compile(r"^\s*(?P<key>(?:1[0-2]|[1-9])[ABab]|[A-G](?:#|b)?(?:maj|min|m)?)\s*-\s*(?P<bpm>\d{2,3}(?:\.\d+)?)\s*-\s*(?P<rest>.*)$")
_DUP_SUFFIX = re.compile(r"\s*\(\d+\)\s*$")
# Acts whose name contains a separator but are one act, not several artists.
_WHOLE_ACTS = {
    "earth, wind & fire", "sam & dave", "ashford & simpson", "peaches & herb", "rene & angela",
    "hall & oates", "daryl hall & john oates", "simon & garfunkel", "womack & womack", "kool & the gang",
    "chaka khan & rufus", "rufus & chaka khan", "mel & tim", "sly & the family stone", "booker t. & the m.g.'s",
}
_ARTIST_SPLIT = re.compile(r"\s*(?:,|/|;|\s&\s|\band\b|\bfeat\.?|\bft\.?|\bfeaturing\b|\bx\b|\bvs\.?|\bwith\b)\s*", re.IGNORECASE)
_AND_THE = re.compile(r"\s(?:&|and)\s+the\s", re.IGNORECASE)


def normalise_label(label: str) -> str:
    label = label.strip().lower()
    label = _ALIASES.get(label, label)
    if label not in STEM_LABELS:
        raise ValueError(f"unknown stem label {label!r}")
    return label


def fold_bpm(bpm: float) -> int:
    """Halve or double until the tempo sits in 70-180 (MIK often reports half or double time)."""
    if bpm <= 0:
        raise ValueError("bpm must be positive")
    while bpm > BPM_MAX:
        bpm /= 2
    while bpm < BPM_MIN:
        bpm *= 2
    return int(round(bpm))


def first_artist(artist: str) -> str:
    """'Michael Jackson & Jackson' -> 'Michael Jackson'; one-act names ('Kool & The Gang') stay whole."""
    a = artist.strip()
    if a.casefold() in _WHOLE_ACTS:
        return a
    m = _AND_THE.search(a)
    head = a[: m.start()] if m else a  # 'Smokey Robinson & The Miracles' is one act: protect its tail
    parts = [p for p in _ARTIST_SPLIT.split(head) if p.strip()]
    if not parts:
        return a
    return a if m and len(parts) == 1 else parts[0].strip()


def _no_numbers(text: str) -> str:
    if not any(c.isdigit() for c in text) or not any(c.isalpha() for c in text):
        return text.strip()  # nothing to strip, or an all-number title such as '634-5789'
    from .rename import strip_numbers

    return strip_numbers(text)


def parse_source(source: Path) -> tuple[str, int, str | None, str] | None:
    """'Am - 113 - Sade - Mr. Wrong (2).mp3' -> ('Am', 113, 'Sade', 'Mr. Wrong'). None without a MIK prefix."""
    m = _PREFIX.match(source.stem)
    if not m:
        return None
    rest = _DUP_SUFFIX.sub("", m.group("rest")).strip()
    parts = [p.strip() for p in re.split(r"\s+-\s+", rest) if p.strip()]
    # Track numbers ('04 - Artist - Song') are dropped; a title that is only numbers stays.
    alpha = [any(c.isalpha() for c in p) for p in parts]
    named = [p for i, p in enumerate(parts) if alpha[i] or (i == len(parts) - 1 and any(alpha[:i]))]
    parts = named or parts[-1:]
    if not parts:
        return None
    artist = first_artist(_no_numbers(parts[0])) if len(parts) > 1 else None
    title = _no_numbers(" - ".join(parts[1:]) if len(parts) > 1 else parts[0])
    return m.group("key"), fold_bpm(float(m.group("bpm"))), artist or None, title


def stem_filename(label: str, source: Path, ext: str = "mp3") -> str:
    """'tonal' + 'Am - 113 - Sade - Mr. Wrong.mp3' -> 'tonal [Am - 113] Sade - Mr. Wrong.mp3'.

    Files without a Mixed In Key prefix keep their name: '<label> <name>.<ext>'.
    """
    label = normalise_label(label)
    parsed = parse_source(source)
    if not parsed:
        return f"{label} {_DUP_SUFFIX.sub('', source.stem)}.{ext}"
    key, bpm, artist, title = parsed
    name = f"{artist} - {title}" if artist else title
    return f"{label} [{key} - {bpm}] {name}.{ext}"


def unique_path(path: Path, reserved: set[Path] | None = None) -> Path:
    """Clashes get ' (Alt)', ' (Alt B)', ' (Alt C)'... so the BPM stays the only number."""
    reserved = reserved or set()
    candidate, n = path, 0
    while candidate.exists() or candidate in reserved:
        tag = "Alt" if n == 0 else f"Alt {chr(ord('A') + n)}"
        candidate = path.with_name(f"{path.stem} ({tag}){path.suffix}")
        n += 1
    return candidate
