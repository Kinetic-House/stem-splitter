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
from collections import Counter
from dataclasses import dataclass, asdict, field
from pathlib import Path

from . import AUDIO_EXTENSIONS

PLAN_FIELDS = ["old_name", "new_name", "source", "confidence", "note"]

# One level of nesting: "(Single Version (Stereo))" is one bracket.
_BRACKETS = re.compile(r"\s*[\(\[\{](?:[^\(\)\[\]\{\}]|[\(\[\{][^\(\)\[\]\{\}]*[\)\]\}])*[\)\]\}]")
# "Part 1", "Parts 1 & 2", "Pt. 1", "Takes 1-4": the whole phrase goes with its numbers.
_PART = re.compile(r"\b(?:parts?|pts?\.?|takes?)\s*\d+(?:\s*(?:&|and|-|,|/)\s*\d+)*", re.IGNORECASE)
_PAIRS = {"(": ")", "[": "]", "{": "}"}


def _balance(text: str) -> str:
    """Drop closing brackets with no opener and close brackets a cut-off name left open."""
    out, stack = [], []
    for c in text:
        if c in _PAIRS:
            stack.append(c)
        elif c in _PAIRS.values():
            if not stack or _PAIRS[stack[-1]] != c:
                continue
            stack.pop()
        out.append(c)
    return "".join(out).rstrip() + "".join(_PAIRS[c] for c in reversed(stack))
# Brackets holding these words are version/mix/source junk and get stripped; others
# ("La La (Means I Love You)") are part of the song name and stay (ADR 0020).
_VERSION_WORDS = re.compile(
    r"\b(?:mix|remix|rmx|edit|version|ver|remaster(?:ed)?|live|mono|stereo|feat|ft|featuring|demo|instrumental|"
    r"inst|bonus|single|album|dub|extended|radio|club|original|digital|explicit|clean|acapella|a\s*cappella|"
    r"video|audio|lyrics?|hq|hd|kbps|promo|vinyl|rip|cd|disc|take|session|outtake|alternate|alt|reprise|"
    r"rework|re-?edit|bootleg|vip|intro|outro|dirty|7\"|12\"|7 inch|12 inch|\d{4})\b",
    re.IGNORECASE,
)


def _strip_version_brackets(text: str) -> str:
    return _BRACKETS.sub(lambda m: m.group(0) if not _VERSION_WORDS.search(m.group(0)) else "", text)


def version_label(text: str | None) -> str:
    """The text of the first stripped version bracket, e.g. 'Annie Mix' (used to tell clashing versions apart)."""
    for m in _BRACKETS.finditer(text or ""):
        if _VERSION_WORDS.search(m.group(0)):
            inner = _tidy(_NUM.sub(" ", m.group(0).strip()[1:-1]))
            if any(c.isalpha() for c in inner):
                return inner
    return ""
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
    version: str = field(default="", repr=False)  # stripped mix name, used only to break clashes


def _tidy(text: str) -> str:
    text = _ILLEGAL.sub(" ", text.replace("_", " "))
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"([\(\[\{])\s+", r"\1", re.sub(r"\s+([\)\]\}])", r"\1", text))
    text = re.sub(r"\s*[\(\[\{][\s&,.-]*[\)\]\}]", "", text)  # brackets left empty
    text = _balance(text).strip(" .-_,&")
    if text and (text.isupper() or text.islower()) and any(c.isalpha() for c in text):
        text = " ".join(w[:1].upper() + w[1:].lower() if w.isalpha() else w for w in text.split(" "))
    return text.strip()


def clean_part(text: str) -> str:
    """Strip version brackets (mix names), feat. credits, URLs and junk words from an artist or title."""
    text = _strip_version_brackets(text)
    text = _URL.sub("", text)
    text = _JUNK_WORDS.sub("", text)
    text = _FEAT.sub("", text)
    return _tidy(text)


# A number with any "No."/"#" before it and a 7"/12' inch mark after it.
_NUM = re.compile(r"(?:No\.?\s*|#)?\d+(?:['\"’”]|\s*inch\b)?", re.IGNORECASE)


def strip_numbers(text: str) -> str:
    """Remove every digit from an artist or title (ADR 0016). Keeps the text if nothing else is left."""
    # A bracket that held a number and is left with one word or less ("(For #1)", "(Jackson 5)") goes entirely.
    def _bracket(m: re.Match) -> str:
        inner = m.group(0).strip()[1:-1]
        if not any(c.isdigit() for c in inner):
            return m.group(0)
        rest = _NUM.sub(" ", _PART.sub(" ", inner)).split()
        return f" ({' '.join(rest)})" if len(rest) > 1 else " "

    stripped = _tidy(_NUM.sub(" ", _BRACKETS.sub(_bracket, _PART.sub(" ", text))))
    stripped = re.sub(r"\s*\(\s*\)", "", re.sub(r"\(\s+", "(", re.sub(r"\s+\)", ")", stripped))).strip()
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
    text = _strip_version_brackets(text)
    text = _URL.sub("", text)
    return _LEADING_NUM.sub("", text)


def needs_loose_split(stem: str) -> bool:
    """True when the name has no spaced ' - ' separator, so a bare hyphen had to be used."""
    return len([p for p in _DASH.split(_prepare(stem)) if p.strip()]) < 2


def parse_filename(stem: str) -> tuple[str | None, str] | None:
    """Return (artist, title) parsed from a filename without extension, or None.

    Splits on spaced dashes. If there are none, falls back to the first bare hyphen
    ("Sade-Sweetest Taboo"); callers flag those for review since "Jay-Z" style names
    can be split wrongly. Purely numeric parts are track numbers and are dropped; if
    only a title is left, artist is None.
    """
    text = _prepare(stem)
    pieces = _DASH.split(text)
    if len([p for p in pieces if p.strip()]) < 2 and "-" in text:
        pieces = text.split("-", 1)
    parts = [p for p in (clean_part(p) for p in pieces) if p and not p.isdigit()]
    if not parts:
        return None
    if len(parts) == 1:
        return None, parts[0]
    # "Artist - Album - Title": the song is the last part, not the album (ADR 0020).
    return parts[0], parts[-1]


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
    """Propose ``Key - Tempo - Artist - Song``. When the artist is uncertain it is
    left out, giving ``Key - Tempo - Song`` (ADR 0017)."""
    ext = path.suffix.lower()
    prefix, rest = split_mik_prefix(path.stem)
    lead = f"{prefix} - " if prefix else ""
    tag_artist, tag_title = read_tags(path)
    from_tags = None
    tags_messy = False
    if _sane(tag_artist) and _sane(tag_title):
        a, t = clean_part(tag_artist), clean_part(tag_title)
        if a and t:
            from_tags = (a, t)
            # Track numbers etc. inside the title tag mean the tags were filled in carelessly.
            # A title that is only numbers ("634-5789") is a real title, not mess.
            tags_messy = any(c.isdigit() for c in tag_title) and any(c.isalpha() for c in tag_title)
    from_name = parse_filename(rest)
    named = from_name if from_name and from_name[0] else None
    # ID3v1 tags cut titles at 30 characters; prefer the filename's longer title.
    if from_tags and from_name and len(from_name[1]) > len(from_tags[1]) and from_name[1].casefold().startswith(from_tags[1].casefold()):
        from_tags = (from_tags[0], from_name[1])
    notes: list[str] = []

    artist: str | None
    if from_tags and named and _same(from_tags, named):
        artist, title, source, conf = *from_tags, "tags", "high"
        notes.append("tags and filename agree")
    elif from_tags and not tags_messy:
        artist, title, source = *from_tags, "tags"
        conf = "medium" if named else "high"
        if named:
            notes.append(f"filename suggested '{named[0]} - {named[1]}'")
    elif from_tags:
        artist, title, source, conf = None, from_tags[1], "tags", "medium"
        notes.append(f"artist left out: tags look unreliable (artist tag '{tag_artist}')")
    elif named:
        artist, title, source = *named, "filename"
        conf = "medium"
        if needs_loose_split(rest):
            conf = "low"
            notes.append("split on a hyphen without spaces; check")
    else:
        found = acoustid_lookup(path, acoustid_key) if acoustid_key else None
        if found:
            artist, title = clean_part(found[0]), clean_part(found[1])
            source, conf = "acoustid", "medium"
            notes.append("identified by audio fingerprint")
        elif from_name:
            artist, title, source, conf = None, from_name[1], "filename", "medium"
            notes.append("artist unknown, left out")
        else:
            return Proposal(path.name, path.name, "none", "low", "could not work out the song name; fix by hand")

    # ADR 0020 (replaces 0019): every number after the Key - Tempo prefix goes, artist included.
    if artist and any(c.isdigit() for c in artist):
        new_artist = strip_numbers(artist)
        if new_artist != artist:
            notes.append(f"numbers removed from '{artist}'")
            conf = "medium" if conf == "high" else conf
            artist = new_artist
    if title and any(c.isdigit() for c in title):
        new_title = strip_numbers(title)
        if new_title != title:
            notes.append(f"numbers removed from '{title}'")
            conf = "medium" if conf == "high" else conf
        else:
            notes.append("kept numbers: title is only numbers")
            conf = "low"
        title = new_title
    parts = [x for x in (artist, title) if x]
    if not prefix:
        notes.append("no Mixed In Key prefix found")
        conf = "low"
    version = version_label(tag_title if source == "tags" else rest) or version_label(rest)
    return Proposal(path.name, f"{lead}{' - '.join(parts)}{ext}", source, conf, "; ".join(notes), version)


def _dedupe(proposals: list[Proposal], existing: set[str]) -> None:
    """Tell clashing versions apart by their mix name ('Smooth Criminal (Annie Mix)'), then
    give any remaining clashes a ' (2)', ' (3)' suffix (ADR 0012, 0020)."""
    counts = Counter(p.new_name.casefold() for p in proposals)
    for p in proposals:
        if p.version and counts[p.new_name.casefold()] > 1:
            base, ext = os.path.splitext(p.new_name)
            p.new_name = f"{base} ({p.version}){ext}"
            p.note = (p.note + "; " if p.note else "") + "mix name kept to tell versions apart"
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


def is_blank_file(path: Path, probe: int = 1 << 16) -> bool:
    """True if the file is all zero bytes (damaged copy). Checks the start, middle and end."""
    size = path.stat().st_size
    if size == 0:
        return True
    with open(path, "rb") as fh:
        for offset in (0, max(0, size // 2 - probe // 2), max(0, size - probe)):
            fh.seek(offset)
            if any(fh.read(probe)):
                return False
    return True


def audio_files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS and not p.name.startswith("."))


def plan(folder: Path, out_csv: Path, acoustid_key: str | None = None) -> list[Proposal]:
    files = [f for f in audio_files(folder) if not is_blank_file(f)]
    proposals = [propose(p, acoustid_key) for p in files]
    _dedupe(proposals, {p.name for p in folder.iterdir()})
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PLAN_FIELDS, extrasaction="ignore")
        w.writeheader()
        for p in proposals:
            w.writerow(asdict(p))
    return proposals


def apply(folder: Path, plan_csv: Path, log_path: Path) -> int:
    """Rename files per the plan. Writes a JSON-lines log for undo. Returns count renamed.

    Files can swap names or be waiting on each other ("A" -> "A (3)" while "B" -> "A"), and the
    Mac's disk ignores case, so renames run in dependency order; a cycle is broken by parking one
    file under a temporary name. Already-renamed rows are skipped, so a stopped run can resume.
    Never overwrites a file that is not itself being renamed.
    """
    with open(plan_csv, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    todo = {}  # current name -> final name
    for row in rows:
        old_name, new_name = row["old_name"], row["new_name"]
        if old_name == new_name or not (folder / old_name).exists():
            continue
        todo[old_name] = new_name

    def blocker(new_name: str, old_name: str) -> str | None:
        """Name of the file occupying ``new_name`` (case-insensitively), other than ``old_name`` itself."""
        target = folder / new_name
        if not target.exists():
            return None
        try:
            if os.path.samefile(target, folder / old_name):
                return None  # case-only change of the same file
        except OSError:
            pass
        for name in todo:
            if name.casefold() == new_name.casefold() and name != old_name:
                return name
        return new_name

    count = 0
    with open(log_path, "a", encoding="utf-8") as log:

        def move(src: str, dst: str) -> None:
            (folder / src).rename(folder / dst)
            log.write(json.dumps({"old": src, "new": dst}) + "\n")
            log.flush()

        parked = 0
        while todo:
            progressed = False
            for old_name, new_name in list(todo.items()):
                b = blocker(new_name, old_name)
                if b is None:
                    move(old_name, new_name)
                    del todo[old_name]
                    count += 1
                    progressed = True
                elif b not in todo:
                    raise FileExistsError(f"refusing to overwrite {folder / new_name}")
            if not progressed:  # every remaining file waits on another: park one
                old_name, new_name = next(iter(todo.items()))
                parked += 1
                tmp = f".stemsplit-tmp-{os.getpid()}-{parked}{Path(old_name).suffix}"
                move(old_name, tmp)
                del todo[old_name]
                todo[tmp] = new_name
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
