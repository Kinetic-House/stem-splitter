"""Stem output names (ADR 0010, 0018, 0023, 0027, 0028, 0029).

Andy's standard (ADR 0029): drums '<BPM>_<Key> <Artist> - <Title> (drm).<ext>', the rest
'<Key>_<BPM> <Artist> - <Title> (vox|ton|ful).<ext>', e.g. 'Am_113 Sade - Mr. Wrong (ton).flac'.
Mixed In Key's key and BPM are always kept when the source has them; sources without them give 'x_x <name> (drm)'. The only number is the BPM (70-180) and the artist is the first credited one.
Sources may be in any of the library's forms: 'Am - 113 - Sade - Mr. Wrong', 'full Am - 113 Sade - Mr. Wrong'
'ful_Am_113 Sade - Mr. Wrong' or 'Am_113 Sade - Mr. Wrong (ful)'.
"""

from __future__ import annotations

import re
from pathlib import Path

from .config import Naming

DEFAULT_NAMING = Naming()
STEM_LABELS = ("vocals", "tonal", "drums")
_ALIASES = {"minus_drums": "tonal", "minus drums": "tonal", "no drums": "tonal", "instrumental": "tonal", "acapella": "vocals", "vocal": "vocals"}
BPM_MIN, BPM_MAX = 70, 180

_PREFIX = re.compile(r"^\s*(?P<key>(?:1[0-2]|[1-9])[ABab]|[A-G](?:#|b)?(?:maj|min|m)?)\s*-\s*(?P<bpm>\d{2,3}(?:\.\d+)?)\s*-\s*(?P<rest>.*)$")
# ADR 0025 source names: 'full G#min - 110 Aaliyah - Got to Give It Up' (no dash after the BPM).
_FULL = re.compile(r"^\s*full\s+(?P<key>[A-G](?:#|b)?(?:maj|min|m)?)\s+-\s+(?P<bpm>\d{2,3}(?:\.\d+)?)\s+(?:-\s+)?(?P<rest>.*)$")
# ADR 0028/0029 source names: 'ful_G#m_110 Aaliyah - Got to Give It Up', 'G#m_110 Aaliyah - Got to Give It Up (ful)'.
_SHORT = re.compile(r"^\s*(?:ful_)?(?P<key>[A-G](?:#|b)?(?:maj|min|m)?)_(?P<bpm>\d{2,3}(?:\.\d+)?)\s+(?P<rest>.*)$")
_SHORT_NO_KEY = re.compile(r"^\s*(?:(?:ful|drm|vox|ton)_)?x_x\s+")
_TAG_END = re.compile(r"\s*\((?:ful|drm|vox|ton)\)\s*$")
STEM_TAGS = ("vox", "drm", "ton")


def is_stem_name(stem: str) -> bool:
    """'drm_A_120 X' (ADR 0028) or '120_A X (drm)' / 'A_120 X (vox)' (ADR 0029)."""
    s = stem.strip().lower()
    return s.split("_", 1)[0] in STEM_TAGS or any(s.endswith(f"({t})") for t in STEM_TAGS)
_FLATS = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#", "Cb": "B", "Fb": "E"}
_ILLEGAL = re.compile(r'[\\/:*?"<>|]')
_DUP_SUFFIX = re.compile(r"\s*\(\d+\)\s*$")
# Acts whose name contains a separator but are one act, not several artists.
_WHOLE_ACTS = {
    "earth, wind & fire", "sam & dave", "ashford & simpson", "peaches & herb", "rene & angela",
    "hall & oates", "daryl hall & john oates", "simon & garfunkel", "womack & womack", "kool & the gang",
    "chaka khan & rufus", "rufus & chaka khan", "mel & tim", "sly & the family stone", "booker t. & the m.g.'s",
}
_ARTIST_SPLIT = re.compile(r"\s*(?:,|/|;|\s&\s|\band\b|\bfeat\.?|\bft\.?|\bfeaturing\b|\bx\b|\bvs\.?|\bwith\b)\s*", re.IGNORECASE)
_AND_THE = re.compile(r"\s(?:&|and)\s+the\s", re.IGNORECASE)


_BRACKETS = re.compile(r"\s*[\(\[\{][^\(\)\[\]\{\}]*[\)\]\}]")


def plain_part(text: str, artist: bool = False) -> str:
    """Andy's plain names (ADR 0029): no brackets or their contents, letters/digits/spaces and & . , only.
    Artists also lose apostrophes and accents ('D'Angelo' -> 'DAngelo'); titles keep accents and straight '.
    A title that is only brackets keeps their words ('(1999)' -> '1999')."""
    out = text
    while _BRACKETS.search(out):
        out = _BRACKETS.sub(" ", out)
    if not artist and not _plain_chars(out, artist).strip():
        out = text
    return _plain_chars(re.sub(r"[\(\)\[\]\{\}]", " ", out), artist)


def _plain_chars(text: str, artist: bool) -> str:
    import unicodedata

    text = re.sub(r"['’‘`´]", "" if artist else "'", text)
    text = re.sub(r"[-‐‑–—]", " ", text)
    if artist:
        text = unicodedata.normalize("NFC", "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn"))
    text = "".join(c if c.isalnum() or c in " &.,'" else " " for c in text)
    return re.sub(r"\s+", " ", text).strip()


def normalise_label(label: str, labels: tuple[str, ...] | None = None) -> str:
    label = label.strip().lower()
    label = _ALIASES.get(label, label)
    if label not in (labels or STEM_LABELS):
        raise ValueError(f"unknown stem label {label!r}")
    return label


def fold_bpm(bpm: float, lo: int = BPM_MIN, hi: int = BPM_MAX) -> int:
    """Halve or double until the tempo sits in 70-180 (MIK often reports half or double time)."""
    if bpm <= 0:
        raise ValueError("bpm must be positive")
    if hi < 2 * lo - 1:
        raise ValueError("bpm range must span at least an octave")
    while bpm > hi:
        bpm /= 2
    while bpm < lo:
        bpm *= 2
    return int(round(bpm))


def first_artist(artist: str, extra_acts: tuple[str, ...] = ()) -> str:
    """'Michael Jackson & Jackson' -> 'Michael Jackson'; one-act names ('Kool & The Gang') stay whole."""
    a = artist.strip()
    if a.casefold() in _WHOLE_ACTS or a.casefold() in {x.casefold() for x in extra_acts}:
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


def normalise_key(key: str, style: str = "short") -> str:
    """Sharps only. Andy keeps Mixed In Key's own key in stem names (ADR 0027): 'Am' -> 'Am', 'Db' -> 'C#',
    'Amin' -> 'Am'. style='long' gives the ADR 0025 spelling: 'Am' -> 'Amin', 'Db' -> 'C#maj'. Camelot keys stay."""
    m = re.fullmatch(r"([A-G])([#b]?)(maj|min|m)?", key.strip())
    if not m:
        return key.strip()
    note = m.group(1) + m.group(2)
    note = _FLATS.get(note, note)
    minor = m.group(3) in ("m", "min")
    if style == "long":
        return note + ("min" if minor else "maj")
    return note + ("m" if minor else "")


def parse_source(source: Path, rules: Naming = DEFAULT_NAMING) -> tuple[str, int, str | None, str] | None:
    """'Am - 113 - Sade - Mr. Wrong (2).mp3' -> ('Am', 113, 'Sade', 'Mr. Wrong'). None without a MIK prefix."""
    m = _SHORT.match(source.stem) or _FULL.match(source.stem)
    if m:  # already in the ADR 0025 form, so numbers are part of names ('112'), never track numbers
        rest = _TAG_END.sub("", _DUP_SUFFIX.sub("", m.group("rest"))).strip()
        artist, sep, title = rest.partition(" - ")
        if not sep:
            artist, title = "", rest
        return normalise_key(m.group("key"), rules.key_style), fold_bpm(float(m.group("bpm")), rules.bpm_min, rules.bpm_max), first_artist(artist, rules.whole_acts) if artist else None, title.strip()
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
    artist = first_artist(_no_numbers(parts[0]), rules.whole_acts) if len(parts) > 1 else None
    title = _no_numbers(" - ".join(parts[1:]) if len(parts) > 1 else parts[0])
    return normalise_key(m.group("key"), rules.key_style), fold_bpm(float(m.group("bpm")), rules.bpm_min, rules.bpm_max), artist or None, title


def stem_filename(
    label: str, source: Path, ext: str = "mp3", rules: Naming = DEFAULT_NAMING, labels: tuple[str, ...] | None = None
) -> str:
    """'tonal' + 'Am - 113 - Sade - Mr. Wrong.mp3' -> 'tonal [Am - 113] Sade - Mr. Wrong.mp3'.

    The layout comes from ``rules.pattern`` (stemsplit.toml [naming]).
    Files without a Mixed In Key prefix keep their name: '<label> <name>.<ext>'.
    """
    label = normalise_label(label, labels)
    tag = (rules.tags or {}).get(label, label)
    parsed = parse_source(source, rules)
    if not parsed:
        rest = _TAG_END.sub("", _DUP_SUFFIX.sub("", _SHORT_NO_KEY.sub("", source.stem))).strip()
        rest = re.sub(r"^full\s+", "", rest, flags=re.IGNORECASE)
        a, sep, t = rest.partition(" - ")
        rest = f"{plain_part(a, True)} - {plain_part(t)}" if sep and plain_part(a, True) and plain_part(t) else plain_part(rest) or rest
        name = rules.pattern_no_key.format(tag=tag, label=label, name=rest)
        return f"{re.sub(r'\s+', ' ', _ILLEGAL.sub(' ', name)).strip()}.{ext}"
    key, bpm, artist, title = parsed
    artist, title = (plain_part(artist, True) if artist else None), plain_part(title) or title
    pattern = rules.pattern if artist else rules.pattern_no_artist
    lead = f"{bpm}_{key}" if tag in rules.tempo_first else f"{key}_{bpm}"
    name = pattern.format(lead=lead, tag=tag, label=label, key=key, bpm=bpm, artist=artist or "", title=title)
    name = re.sub(r"\s+", " ", _ILLEGAL.sub(" ", name)).strip()
    return f"{name}.{ext}"


def working_stem_name(label: str, source: Path, ext: str, rules: Naming = DEFAULT_NAMING) -> str:
    """Warp-first order (ADR 0041): stems keep their full track's Mixed In Key name until the final rename,
    with the stem tag in place of '(ful)': 'A - 101.18 - John Gary Williams - Come What May (ful).flac'
    -> 'A - 101.18 - John Gary Williams - Come What May (vox).flac'."""
    label = normalise_label(label)
    tag = (rules.tags or {}).get(label, label)
    return f"{_TAG_END.sub('', source.stem).strip()} ({tag}).{ext}"


def unique_path(path: Path, reserved: set[Path] | None = None) -> Path:
    """Clashes get ' Alt 2', ' Alt 3'... before the '(drm)' tag (Andy, 2026-12-09: no brackets around Alt)."""
    reserved = reserved or set()
    m = _TAG_END.search(path.stem)
    head, tail = (path.stem[: m.start()], path.stem[m.start():]) if m else (path.stem, "")
    candidate, n = path, 2
    while candidate.exists() or candidate in reserved:
        candidate = path.with_name(f"{head} Alt {n}{tail}{path.suffix}")
        n += 1
    return candidate
