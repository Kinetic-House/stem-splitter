"""Stage 1: Rename tracks to ``Key - Tempo - Artist - Song`` (ADR 0011, 0012, 0015).

Input files have already been through Mixed In Key, which prefixed ``Key - Tempo - ``
onto whatever name the file had. The prefix is kept verbatim; only the artist/song
part after it is cleaned.

Workflow:
    plan  -> writes a CSV of proposed names (nothing on disk changes)
    apply -> renames files listed in the (possibly hand-edited) CSV, writing a log
    undo  -> reverses a log
"""

from __future__ import annotations

import csv
import json
import os
import re
import time
from dataclasses import dataclass, asdict
from pathlib import Path

from . import AUDIO_EXTENSIONS

PLAN_FIELDS = ["old_name", "new_name", "source", "confidence", "note"]

_BRACKETS = re.compile(r"\s*[\(\[\{][^\)\]\}]*[\)\]\}]")
_FEAT = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", re.IGNORECASE)
_URL = re.compile(r"\b(?:https?://)?(?:www\.)?[\w-]+\.(?:com|net|org|ru|co|io|info|biz|me|to|cc)\b", re.IGNORECASE)
_LEADING_NUM = re.compile(r"^\s*(?:(?:cd|disc)\s*\d+\s*[-._]?\s*)?(?:[A-D]?\d{1,3})(?:\s*[-._)]\s*|\s+)(?=\S)", re.IGNORECASE)
_JUNK_WORDS = re.compile(
    r"\b(?:remaster(?:ed)?(?:\s+version)?|(?:radio|club|extended|original|dub|vocal)\s+(?:edit|mix|version)|official\s+(?:music\s+)?(?:video|audio)|lyrics?\s+video|lyric\s+video|hq|hd|320\s*kbps|128\s*kbps|\d{2,3}kbps)\b",
    re.IGNORECASE,
)
_DASH = re.compile(r"\s*[‐-―−]\s*|\s+-\s*|\s*-\s+")
# Mixed In Key prefix: musical key (Bm, F#m, Ab, Dbmaj) or Camelot (8A, 12B), then optional tempo.
_MIK_PREFIX = re.compile(
    r"^\s*(?P<prefix>(?:(?:1[0-2]|[1-9])[ABab]|[A-G](?:#|b|\u266f|\u266d)?(?:maj|min|m)?)"
    r"(?:\s*-\s*\d{2,3}(?:\.\d+)?)?)\s*-\s*(?=\S)"
)
_ILLEGAL = re.compile(r'[\\/:*?"<>|]')
_BAD_TAG_VALUES = {"", "unknown", "unknown artist", "artist", "various", "various artists", "va", "untitled"}
_TRACK_TITLE = re.compile(r"^(?:track|audiotrack|piste)\s*\d+$", re.IGNORECASE)


@dataclass
class Proposal:
    old_name: str
    new_name: str
    source: str  # tags | filename | acoustid | none
    confidence: str  # high | medium | low
    note: str = ""


def _tidy(text: str) -> str:
    text = text.replace("_", " ")
    text = re.sub(r"\s+", " ", text).strip(" .-_,")
    if text and (text.isupper() or text.islower()) and any(c.isalpha() for c in text):
        text = " ".join(w[:1].upper() + w[1:].lower() if w.isalpha() else w for w in text.split(" "))
    return _ILLEGAL.sub("", text).strip()


def clean_part(text: str) -> str:
    """Strip brackets (mix names), feat. credits, URLs and junk words from an artist or title."""
    text = _BRACKETS.sub("", text)
    text = _URL.sub("", text)
    text = _JUNK_WORDS.sub("", text)
    text = _FEAT.sub("", text)
    return _tidy(text)


def strip_numbers(text: str) -> str:
    """Remove every digit from an artist or title (ADR 0016). Keeps the text if nothing else is left."""
    stripped = _tidy(re.sub(r"\d+", " ", text))
    stripped = re.sub(r"\s*-\s*$|^\s*-\s*", "", stripped).strip()
    return stripped if any(c.isalpha() for c in stripped) else text


def split_mik_prefix(stem: str) -> tuple[str, str]:
    """'Bm - 120 - 01_Sade-Sweetest Taboo' -> ('Bm - 120', '01_Sade-Sweetest Taboo'). No prefix -> ('', stem)."""
    m = _MIK_PREFIX.match(stem)
    if not m:
        return "", stem
    prefix = re.sub(r"\s*-\s*", " - ", m.group("prefix"))
    return prefix, stem[m.end():]


def _prepare(stem: str) -> str:
    text = stem.replace("_", " ")
    text = _BRACKETS.sub("", text)
    text = _URL.sub("", text)
    return _LEADING_NUM.sub("", text)


def needs_loose_split(stem: str) -> bool:
    """True when the name has no spaced ' - ' separator, so a bare hyphen had to be used."""
    return len([p for p in _DASH.split(_prepare(stem)) if p.strip()]) < 2


def parse_filename(stem: str) -> tuple[str, str] | None:
    """Return (artist, title) parsed from a filename without extension, or None.

    Splits on spaced dashes. If there are none, falls back to the first bare hyphen
    ("Sade-Sweetest Taboo"); callers flag those for review since "Jay-Z" style names
    can be split wrongly.
    """
    text = _prepare(stem)
    pieces = _DASH.split(text)
    if len([p for p in pieces if p.strip()]) < 2 and "-" in text:
        pieces = text.split("-", 1)
    parts = [p for p in (clean_part(p) for p in pieces) if p]
    # A leftover purely numeric first part ("01 - Artist - Song") is a track number.
    while len(parts) > 2 and parts[0].isdigit():
        parts.pop(0)
    if len(parts) < 2:
        return None
    return parts[0], parts[1]


def _sane(value: str | None) -> bool:
    if not value:
        return False
    v = value.strip().lower()
    return v not in _BAD_TAG_VALUES and not _TRACK_TITLE.match(v)


def read_tags(path: Path) -> tuple[str | None, str | None]:
    try:
        import mutagen

        f = mutagen.File(path, easy=True)
    except Exception:
        return None, None
    if not f or not f.tags:
        return None, None
    artist = (f.tags.get("artist") or [None])[0]
    title = (f.tags.get("title") or [None])[0]
    return artist, title


def acoustid_lookup(path: Path, api_key: str) -> tuple[str, str] | None:
    """Identify a track by audio fingerprint. Needs `fpcalc` on PATH."""
    try:
        import acoustid

        best = None
        for score, _rid, title, artist in acoustid.match(api_key, str(path)):
            if title and artist and score >= 0.8 and (best is None or score > best[0]):
                best = (score, artist, title)
        time.sleep(0.34)  # AcoustID allows ~3 requests/second
        if best:
            return best[1], best[2]
    except Exception:
        return None
    return None


def _same(a: tuple[str, str], b: tuple[str, str]) -> bool:
    return a[0].casefold() == b[0].casefold() and a[1].casefold() == b[1].casefold()


def propose(path: Path, acoustid_key: str | None = None) -> Proposal:
    ext = path.suffix.lower()
    prefix, rest = split_mik_prefix(path.stem)
    lead = f"{prefix} - " if prefix else ""
    tag_artist, tag_title = read_tags(path)
    from_tags = None
    if _sane(tag_artist) and _sane(tag_title):
        a, t = clean_part(tag_artist), clean_part(tag_title)
        if a and t:
            from_tags = (a, t)
    from_name = parse_filename(rest)

    if from_tags and from_name and _same(from_tags, from_name):
        artist, title, source, conf, note = *from_tags, "tags", "high", "tags and filename agree"
    elif from_tags:
        note = f"filename suggested '{from_name[0]} - {from_name[1]}'" if from_name else ""
        artist, title, source, conf = *from_tags, "tags", "high" if not from_name else "medium"
    elif from_name:
        loose = needs_loose_split(rest)
        artist, title, source = *from_name, "filename"
        conf, note = ("low", "split on a hyphen without spaces; check") if loose else ("medium", "")
    else:
        found = acoustid_lookup(path, acoustid_key) if acoustid_key else None
        if found:
            artist, title = clean_part(found[0]), clean_part(found[1])
            source, conf, note = "acoustid", "medium", "identified by audio fingerprint"
        else:
            return Proposal(path.name, path.name, "none", "low", "could not work out artist/title; fix by hand")
    if any(c.isdigit() for c in artist + title):
        new_artist, new_title = strip_numbers(artist), strip_numbers(title)
        if (new_artist, new_title) != (artist, title):
            note = (note + "; " if note else "") + f"numbers removed from '{artist} - {title}'"
            conf = "medium" if conf == "high" else conf
        else:
            note = (note + "; " if note else "") + "kept numbers: name is only numbers"
            conf = "low"
        artist, title = new_artist, new_title
    if not prefix:
        note = (note + "; " if note else "") + "no Mixed In Key prefix found"
        conf = "low"
    return Proposal(path.name, f"{lead}{artist} - {title}{ext}", source, conf, note)


def _dedupe(proposals: list[Proposal], existing: set[str]) -> None:
    """Give clashing names a ' (2)', ' (3)' suffix (ADR 0012)."""
    taken = {n.casefold() for n in existing} - {p.old_name.casefold() for p in proposals}
    for p in proposals:
        base, ext = os.path.splitext(p.new_name)
        candidate, n = p.new_name, 2
        while candidate.casefold() in taken:
            candidate = f"{base} ({n}){ext}"
            n += 1
        if candidate != p.new_name:
            p.note = (p.note + "; " if p.note else "") + "name clash, numbered"
            if p.confidence == "high":
                p.confidence = "medium"
            p.new_name = candidate
        taken.add(candidate.casefold())


def audio_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS and not p.name.startswith("."))


def plan(folder: Path, out_csv: Path, acoustid_key: str | None = None) -> list[Proposal]:
    files = audio_files(folder)
    proposals = [propose(p, acoustid_key) for p in files]
    _dedupe(proposals, {p.name for p in folder.iterdir()})
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PLAN_FIELDS)
        w.writeheader()
        for p in proposals:
            w.writerow(asdict(p))
    return proposals


def apply(folder: Path, plan_csv: Path, log_path: Path) -> int:
    """Rename files per the plan. Writes a JSON-lines log for undo. Returns count renamed."""
    with open(plan_csv, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    count = 0
    with open(log_path, "a", encoding="utf-8") as log:
        for row in rows:
            old, new = folder / row["old_name"], folder / row["new_name"]
            if row["old_name"] == row["new_name"] or not old.exists():
                continue
            if new.exists() and new.resolve() != old.resolve():
                raise FileExistsError(f"refusing to overwrite {new}")
            old.rename(new)
            log.write(json.dumps({"old": row["old_name"], "new": row["new_name"]}) + "\n")
            count += 1
    return count


def undo(folder: Path, log_path: Path) -> int:
    entries = [json.loads(line) for line in open(log_path, encoding="utf-8") if line.strip()]
    count = 0
    for e in reversed(entries):
        new, old = folder / e["new"], folder / e["old"]
        if new.exists() and not old.exists():
            new.rename(old)
            count += 1
    return count
