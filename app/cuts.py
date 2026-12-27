"""Is this the released studio version? Andy, Dec 27 2026: "make it check the file is not a live version or an alternate
studio cut", as its own step BEFORE the file check (lossless.py, damaged files).

    words(title, album, tags)            -> Cut or None: what the song's own words say
    by_length(secs, releases)            -> Cut or None: its length against every release of the song (Deezer)
    crowd(path)                          -> Cut or None: applause at the start or end
    check(path, artist, title, album..)  -> {"kind": "live" | "alt" | None, "sure": bool, "why": "..."}

- It only MARKS a song. Nothing is moved, skipped or deleted: Andy keeps takes and demos on purpose (Soul Stirrers takes,
  the Curtis Mayfield demos, Dec 23).
- No sound matching (Andy Dec 23 16:08): names, lengths and the noise of a crowd only.
- "Remaster", "Mono", "Stereo", "Single Version", "Extended", "Remix", "Instrumental" are not alternate cuts: the first
  ones are the same performance, the last ones their own songs (samesong.py).
- Words are sure. A length or a crowd alone is "maybe" (sure False).
- His own answer (right-click) always wins and is kept with the song's file through renames and moves.
"""
from __future__ import annotations

import os
import re
import threading
import time
import urllib.parse
from pathlib import Path

import catalog as C
import engine as E

FILE = E.STATE / "cuts.json"
LABEL = {"live": "Live", "alt": "Alt cut"}
_LK = threading.RLock()

# ---------- 1. the words ----------
# Only what's in brackets or after a dash counts in a title: "Live and Let Die", "Long Live Love" and "Take Five" are names.
_ASIDE = re.compile(r"[\(\[]([^()\[\]]*)[\)\]]|\s[-–—]\s+([^()\[\]]+)")
_LIVE = re.compile(r"^live[!.]?$|^live\s*(?:/|,|@|\d|at\b|in\b|from\b|on\b|with\b|version|take|recording|session|performance|medley|edit|mix|remaster)"
                   r"|\b(?:recorded|performed|acoustic|bbc|radio|unplugged|mono|stereo|remaster(?:ed)?|version|session)\W+live$"
                   r"|/\s*live\b|\blive (?:at|from|version|recording|in concert)\b|^(?:recorded )?in concert\b|\bunplugged\b|\bbbc session", re.I)
_ALT = re.compile(r"\balt(?:ernate|ernative|\.)?\s*(?:studio\s+)?(?:take|version|mix|cut|recording|vocal|\d+\b|$)|\bouttake|^take\s*\d+|\btake\s+\d+\b"
                  r"|\bdemo(?:s|nstration)?\b|\brehearsal\b|\brough (?:mix|cut)\b|\b(?:early|unreleased|unissued|first|original unreleased) (?:version|take|recording)\b"
                  r"|\bre-?record(?:ed|ing)\b|\bre-?recorded version\b|\bfalse start|\bstudio (?:jam|chatter)|\bwork(?:ing|-in-progress) (?:version|mix)\b"
                  r"|\bacoustic(?: version| take)?$|\bpreviously unreleased\b", re.I)
_ALT_END = re.compile(r"\s(?:alt\.?|alternate)(?:\s+(?:take|version|mix))?\s*\d*$|\salternate take\b", re.I)  # "Let The Music Play Alt 2"
_ALBUM_LIVE = re.compile(r"^live[!.]?$|\blive(?:!|\s*[/,])?\s+(?:at|in|from|on)\b|[\(\[:,-]\s*live\b(?!\s+(?:your|my|and|the|to|a|for|it|like|forever|through)\b)"
                         r"|\blive!|\s(?:recorded )?live$|\bin concert\b|\bunplugged\b|\bcomes alive\b|\bbbc sessions?\b", re.I)
_LIVES = re.compile(r"\b(?:to|we|i|you|they|long|how|where|let(?:'s)?|gotta|wanna|can|who|and|two|but|only)\s+live$", re.I)  # "Learning to Live"
_ALBUM_ALT = re.compile(r"\bdemos?\b|\bouttakes?\b|\balternate takes?\b|\brehearsals?\b|\bre-?recorded\b|\bre-?recordings\b", re.I)


def words(title: str, album: str = "", tags: dict | None = None) -> dict | None:
    """What the title, the file's own version fields and the album name say. The title wins over the album."""
    t = tags or {}
    title = title or ""
    asides = [(a or b).strip() for a, b in _ASIDE.findall(title)]
    asides = [a for a in asides if not re.match(r"(?:feat|ft|featuring|with)\b", a, re.I)]
    asides += [str(t[k]).strip() for k in ("version", "subtitle") if t.get(k)]
    for a in asides:
        if _LIVE.search(a) and not _LIVES.search(a):
            return _cut("live", True, f"The title says “{a}”")
        if _ALT.search(a):
            return _cut("alt", True, f"The title says “{a}”")
    m = _ALT_END.search(title)
    if m:
        return _cut("alt", True, f"The title says “{m.group(0).strip()}”")
    kinds = " ".join(str(t.get(k) or "") for k in ("releasetype", "musicbrainz_albumtype")).lower()
    if re.search(r"\blive\b", kinds):
        return _cut("live", True, "The file info says it’s from a live release")
    if re.search(r"\bdemo\b", kinds):
        return _cut("alt", True, "The file info says it’s from a demo release")
    if album and _ALBUM_LIVE.search(album) and not _LIVES.search(album):
        return _cut("live", True, f"The album is “{album}”")
    if album and _ALBUM_ALT.search(album):
        return _cut("alt", True, f"The album is “{album}”")
    return None


def _cut(kind, sure: bool, why: str) -> dict:
    return {"kind": kind, "sure": sure, "why": why}


# ---------- 2. the length ----------
SAME_S = 5       # the same recording on two releases: fades and gaps differ by a few seconds
LIVE_S = 2       # as close as this to a live or alternate release = probably that one
APART_S = 20     # this far from every studio release (and APART of its length) = another cut
APART = 0.10
_OWN = re.compile(r"remix|\bmix\b|\bdub\b|\bvip\b|instrumental|acapella|a cappella|karaoke|sped up|slowed|cover|originally|style of|tribute|medley", re.I)


def releases(artist: str, title: str, cache: dict | None = None) -> list | None:
    """[[seconds, "studio" | "live" | "alt", what the release calls it]] for every release of this song by this artist on
    Deezer; None when Deezer can't be asked (switched off in Settings, offline), which is never kept."""
    if "deezer" in C.LOOKUP_OFF or not artist or not title:
        return None
    k = f"cut1|{C._norm(artist)}|{C._norm(title)}"
    if cache is not None and k in cache:
        return cache[k]
    try:
        hits = []  # both ways of asking: each one misses releases the other finds
        for q in (f'artist:"{_plain(artist)}" track:"{_plain(title)}"', f"{_plain(artist)} {_plain(title)}"):
            d = C._dz(f"{C.DEEZER}/search?q={urllib.parse.quote(q)}&limit=100")
            if d.get("error") or "data" not in d:
                return None  # busy: ask again another day
            hits += d["data"]
        out = _sort(hits, artist, title)
    except Exception:  # noqa: BLE001  offline or a bad answer
        return None
    if cache is not None:
        cache[k] = out
    return out


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)|\[.*?\]|\"", " ", s)).strip()


def _sort(hits: list, artist: str, title: str) -> list:
    """Deezer's answers -> the song's own releases, each studio, live or alternate by the same words as above."""
    wa, wt, out = C._norm(artist), C._norm(re.sub(r"\s[-–]\s.*$", "", title)), {}
    for h in hits:
        name, al = h.get("title") or "", (h.get("album") or {}).get("title") or ""
        secs = int(h.get("duration") or 0)
        if not secs or C._norm((h.get("artist") or {}).get("name", "")) != wa or C._norm(re.sub(r"\s[-–]\s.*$", "", re.sub(r"(?<=\S)\s*[\(\[].*$", "", name))) != wt or _OWN.search(name):
            continue
        w = words(name, al)
        kind = w["kind"] if w else "studio"
        out.setdefault((secs, kind), name if w and w["why"].startswith("The title") else f"{name} · {al}")
    return sorted([s, k, n] for (s, k), n in out.items())


def by_length(secs: float | None, rel: list | None) -> dict | None:
    """Studio when its length is a studio release's. Else live / alternate when it is one of those releases' lengths, or
    when it is far from every studio release. Always "maybe": a length alone proves nothing."""
    if not secs or not rel:
        return None
    studio = [r for r in rel if r[1] == "studio"]
    if any(abs(r[0] - secs) <= SAME_S for r in studio):
        return None
    other = min((r for r in rel if r[1] != "studio"), key=lambda r: abs(r[0] - secs), default=None)
    if other and abs(other[0] - secs) <= LIVE_S:
        return _cut(other[1], False, f"Same length as “{other[2]}”")
    if len(studio) < 2:  # one listing isn't enough to say what the song's length should be
        return None
    near = min(studio, key=lambda r: abs(r[0] - secs))
    d = abs(near[0] - secs)
    if d >= APART_S and d >= APART * near[0]:
        return _cut("alt", False, f"{mmss(secs)} long; the closest release is {mmss(near[0])}")
    return None


def mmss(s: float) -> str:
    return f"{int(round(s)) // 60}:{int(round(s)) % 60:02d}"


# ---------- 3. the crowd ----------
EDGE_S = 20      # how much of the start and of the end is listened to
FRAME_S = 0.25


def edges(path: str | Path):
    """(frames of the start, frames of the end), a row per FRAME_S: [level dB against the song, how un-tonal (0 = pure
    noise, bigger = notes), low end dB against the clap band, how much the clap band jumps inside the frame]."""
    import numpy as np
    import soundfile as sf
    with sf.SoundFile(str(path)) as f:
        sr, n = f.samplerate, f.frames
        k = int(EDGE_S * sr)
        f.seek(max(0, n // 2 - k // 2))
        mid = f.read(k, dtype="float32", always_2d=True).mean(axis=1)
        ref = 10 * np.log10(float(np.mean(mid ** 2)) + 1e-12)
        out = []
        for at in (0, max(0, n - k)):
            f.seek(at)
            out.append(_frames(f.read(k, dtype="float32", always_2d=True).mean(axis=1), sr, ref))
    return out[0], out[1]


def _frames(x, sr: int, ref: float):
    import numpy as np
    w, hop = 1024, 512
    per = int(FRAME_S * sr)
    fr = np.fft.rfftfreq(w, 1 / sr)
    clap, low = (fr >= 700) & (fr <= 6000), (fr >= 40) & (fr <= 200)
    win = np.hanning(w).astype("float32")
    rows = []
    for a in range(0, len(x) - per + 1, per):
        y = x[a:a + per]
        P = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, w)[::hop] * win, axis=1)) ** 2 + 1e-14
        db = 10 * np.log10(P.mean(axis=0))
        b = db[clap]
        pad = np.pad(b, 6, mode="edge")
        smooth = np.median(np.lib.stride_tricks.sliding_window_view(pad, 13), axis=1)
        e = 10 * np.log10(P[:, clap].sum(axis=1))
        rows.append([10 * np.log10(float(np.mean(y ** 2)) + 1e-12) - ref, float(np.std(b - smooth)),
                     float(db[low].mean() - b.mean()), float(np.std(e))])
    return np.asarray(rows, "float32").reshape(-1, 4)


# ---------- the song's own names ----------
def names(path: str | Path, tags: dict | None = None) -> tuple:
    """(artist, title, album, version fields). The file's own title (before reissue words are cleaned off) wins over
    the file name, which the app has renamed; the album folder stands in for a missing album."""
    import songname
    p = Path(path)
    t = dict(tags if tags is not None else C.tags(p))
    if p.suffix.lower() == ".flac":  # an album can be "album" AND "live": C.tags keeps only the first
        try:
            from mutagen.flac import FLAC
            f = FLAC(str(p)).tags or {}
            for k in ("releasetype", "musicbrainz_albumtype"):
                if f.get(k):
                    t[k] = " ".join(f.get(k))
        except Exception:  # noqa: BLE001  damaged: the file check says so next
            pass
    n = songname.parse(p.stem)
    artist = (t.get("artist") or n.get("artist") or "").strip()
    title = (t.get("title") or n.get("title") or p.stem).strip()
    album = (t.get("album") or "").strip()
    return artist, title, album, t
