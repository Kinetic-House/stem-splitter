"""Is this the same recording? One rule for the overnight catalog job, Downloads filing and the review list
(architecture review Dec 24 2026, idea 1).

    version(title, stem)  -> the version words in a name ("instrumental", "remix", "live"...)
    who(artist, title)    -> (artist, title) in plain words: the key two copies of a song share
    copies(items)         -> (kept, [(copy, the kept item it copies)])

Andy's rules:
- Same artist + title + version words, and lengths within 3 s = the same recording; the better copy is kept
  (Dec 23: has stems first, then lossless, then sample rate x bits, then file size). A version of another length is
  another take and stays (Sam Cooke's takes, Dec 23 17:06).
- A remix, live, dub, edit... is its own song (Andy Dec 24 04:58 UTC: "remixes are their own song").
- An INSTRUMENTAL isn't needed when the same song's full version is there (Andy Dec 24 04:58 UTC: "Instrumental are
  not necessary if there is already a full version"), whatever its length. With no full version it stays.
  (Before this rule an Instrumental was never a copy: Starjunk 95 "Grimestar", Dec 23, both copies went.)
- An acapella is its own song (a sampling source, not a lesser copy).
"""
from __future__ import annotations

import re
from pathlib import Path

import catalog as C

SAME_SECONDS = 3
_WORDS = (r"instrumental|inst|acapella|a\s*cappella|remix|rmx|mix|live|dub|edit|extended|radio|club|vip|"
          r"demo|bootleg|rework|refix|clean|explicit|dirty|karaoke|reprise|acoustic")
_VERSION = re.compile(rf"\b({_WORDS})\b", re.I)
_CLASH = re.compile(r"\s+V\d+$")  # the app's own "Song V2" (a second copy it kept) is still the song "Song"


def version(title: str, stem: str = "") -> tuple:
    """The version words in a song's title or file name, spelled one way."""
    words = {w.lower().replace(" ", "") for w in _VERSION.findall(f"{title} {Path(stem).stem if stem else ''}")}
    words = {"instrumental" if w == "inst" else "remix" if w == "rmx" else "acapella" if w == "acappella" else w
             for w in words}
    return tuple(sorted(words))


def who(artist: str, title: str) -> tuple:
    """Plain words without the version: "Belle (Instrumental)", "Belle - Instrumental" and "Belle V2" are all "belle"."""
    t = _CLASH.sub("", (title or "").strip())
    t = re.sub(rf"\s+-\s+[^-]*\b(?:{_WORDS})\b[^-]*$", "", t, flags=re.I)
    return C._norm(artist), C._norm(t)


def copies(items: list) -> tuple[list, list]:
    """items: [{"item", "artist", "title", "stem", "length" (s or None), "quality" (higher is better)}]. Returns
    (kept items, [(copy item, kept item)]) in the items' own terms."""
    by = {}
    for it in items:
        by.setdefault(who(it["artist"], it["title"]), []).append(it)
    kept, dups = [], []
    for group in by.values():
        group = sorted(group, key=lambda it: it.get("quality") or (), reverse=True)
        mine = []  # (item, version, length) kept in this group
        for it in group:
            v = version(it["title"], it.get("stem") or "")
            ln = it.get("length")
            same = next((k for k, kv, kl in mine if kv == v and ln is not None and kl is not None
                         and abs(ln - kl) <= SAME_SECONDS), None)
            if same is None:
                mine.append((it, v, ln))
            else:
                dups.append((it, same))
        for it, v, ln in list(mine):  # an Instrumental whose full version is here goes
            if "instrumental" not in v:
                continue
            full = tuple(w for w in v if w != "instrumental")
            to = next((k for k, kv, _l in mine if kv == full), None)
            if to is not None:
                mine.remove((it, v, ln))
                dups.append((it, to))
        kept += [it for it, _v, _l in mine]
    order = {id(it): i for i, it in enumerate(items)}
    kept.sort(key=lambda it: order[id(it)])
    return [it["item"] for it in kept], [(a["item"], b["item"]) for a, b in dups]


def length(song: Path):
    """Seconds, or None for a file nothing can read (soundfile first, mutagen for MP3/M4A downloads)."""
    import soundfile as sf
    try:
        return sf.info(str(song)).duration
    except Exception:  # noqa: BLE001
        pass
    try:
        from mutagen import File as MF
        m = MF(str(song))
        return float(m.info.length) if m and m.info else None
    except Exception:  # noqa: BLE001
        return None


def quality(song: Path) -> tuple:
    """Higher is better: (has stems, lossless, sample rate x bits, file size)."""
    import engine as E
    import soundfile as sf
    try:
        i = sf.info(str(song))
        bits = {"PCM_16": 16, "PCM_24": 24, "PCM_32": 32, "FLOAT": 32, "DOUBLE": 64}.get(i.subtype, 16)
        res = i.samplerate * bits
    except Exception:  # noqa: BLE001  a damaged file loses
        res = -1
    has = bool(E.song_status(song))
    return (has, song.suffix.lower() in (".flac", ".wav"), res, song.stat().st_size if song.exists() else 0)
