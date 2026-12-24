"""A song's file name: the one place that reads and writes it (architecture review Dec 24 2026, idea 1).

    parse(stem)            -> {"artist", "title", "key", "bpm_name"?}   every name style the library has used
    tagged(base, key, bpm) -> "Artist - Song [Key BPM]"                 today's style (Andy Dec 23 23:04 UTC)
    plain(base)            -> the base name without its " [Key BPM]"
    key_in(stem)           -> the key a name carries, or ""

Name styles read (newest first):
    "Artist - Song [G#m 98] (ful)"      today's (keyname.py writes it after Scan)
    "G#m - 98 - Artist - Song"          Mixed In Key's
    "98_G#m Artist - Song (ful)"        the old exports ("x" = no key)
    "Artist - Song - G#m"               Motown's
    "Artist - Song"                     plain
    "03 - Steely Dan - Peg", "INCOMPLETE Artist - Song"   raw downloads: the track number / Soulseek's word go
A track number only goes when the name still has an artist and a title after it, or when it is zero-padded
("03 - Peg", "03 Peg"), so bands named by a number ("112 - Cupid", "50 Cent - In Da Club", "3 Doors Down - ...")
keep their name.
"""
from __future__ import annotations

import re

KEY = r"[A-G][#b]?m?"
STEM_TAG = re.compile(r"\s*\((?:ful|drm|vox|ton|loop1|loop2|tonA|tonB|fill\d*)\)$")
TAG = re.compile(rf"\s+\[{KEY} \d{{2,3}}\]$")  # " [G#m 98]" at the end of a base name
OLD_NAME = re.compile(rf"^(?:{KEY} - \d+(?:\.\d+)? - |\d+(?:\.\d+)?_{KEY} )")  # Mixed In Key-prefixed old names


def _strip_track(s: str) -> str:
    padded = re.match(r"^0\d(?:\s*[-.]\s*|\s+)(.+)$", s)  # "03 - Peg", "03 Steely Dan - Peg"
    if padded:
        return padded[1].strip()
    m = re.match(r"^\d{1,3}\s*[-.]\s*(.+)$", s)  # "10 - Steely Dan - Peg" (not "112 - Cupid", "50 Cent - ...")
    return m[1].strip() if m and " - " in m[1] else s


def parse(stem: str) -> dict:
    """Artist, title and key (and the tempo when the name has one) from a file's name without its extension."""
    s = re.sub(r"^INCOMPLETE\d*\s*", "", stem, flags=re.I)
    s = STEM_TAG.sub("", s).strip()
    m = re.match(rf"^(.+?) - (.+) \[({KEY}) (\d{{2,3}})\]$", s)
    if m:
        return {"artist": m[1].strip(), "title": m[2].strip(), "key": m[3], "bpm_name": float(m[4])}
    m = re.match(rf"^({KEY}) - (\d+(?:\.\d+)?) - (.+?) - (.+)$", s)
    if m:
        return {"artist": m[3].strip(), "title": m[4].strip(), "key": m[1], "bpm_name": float(m[2])}
    m = re.match(rf"^(\d+(?:\.\d+)?)_({KEY}|x) (.+?) - (.+)$", s)
    if m:
        return {"artist": m[3].strip(), "title": m[4].strip(), "key": "" if m[2] == "x" else m[2], "bpm_name": float(m[1])}
    m = re.match(r"^x_x (.+?) - (.+)$", s)
    if m:
        return {"artist": m[1].strip(), "title": m[2].strip(), "key": ""}
    s = _strip_track(s)
    m = re.match(rf"^(.+?) - (.+) - ({KEY})$", s)
    if m:
        return {"artist": m[1].strip(), "title": m[2].strip(), "key": m[3]}
    a, _, t = s.partition(" - ")
    return {"artist": a.strip() if t else "", "title": (t or s).strip(), "key": key_in(stem)}


def key_in(stem: str) -> str:
    m = re.match(rf"^({KEY}) - ", stem) or re.search(rf" - ({KEY})$", stem) or \
        re.search(rf" \[({KEY}) \d{{2,3}}\](?: \(ful\))?$", stem) or re.match(rf"^\d+(?:\.\d+)?_({KEY}) ", stem)
    return m[1] if m else ""


def plain(base: str) -> str:
    return TAG.sub("", base)


def tagged(base: str, key: str | None, bpm) -> str:
    """ "Artist - Song [Key BPM]" when both are known, else "Artist - Song"."""
    base = plain(base)
    return f"{base} [{key} {bpm}]" if key and bpm else base
