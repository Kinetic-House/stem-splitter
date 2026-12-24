"""The library catalog (Andy's grill, thread "Organize and catalog the music library", Dec 23 2026).

Music Stems is laid out as Era / Genre / Artist / Album (year) / Song /, one folder per song holding its full song and
its stems, and every file is named plainly "Artist - Song (tag)". Tempo and key no longer sit in the file name: they
live in the file info (the FLAC's own BPM and INITIALKEY fields, the ones Mixed In Key writes), and the app shows them.

Andy's picks:
- Era = the decade the song FIRST came out (the file's original-date tag, else MusicBrainz), not a reissue's year.
- Album = the song's ORIGINAL album; a song that first came out as a single goes in "Singles".
- Six genres: Soul, R&B, Pop, Rock, Electronic, Hip Hop. The finer styles (Soft Rock, Jungle, Garage...) are tags.
- A song nothing can place gets a best guess from the folder it is in today.

This module only reads and plans; tools/catalog_move.py does the moving.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.error
import urllib.request
from pathlib import Path

GENRES = ("R&B", "Pop", "Rock", "Electronic", "Hip Hop", "World", "Garage")  # World: reggae + Latin (Andy Dec 23 19:13); Garage folder (Andy 20:03)  # Andy Dec 23 08:36: Soul is R&B (kept as a style tag)

# today's folder (library path, first match wins) -> (genre, style tag or None, decade the folder stands for or None)
FOLDER_GENRE = [
    ("Motown", "R&B", "Soul", None),
    ("R&B/Old R&B/90's-00's", "R&B", None, 1990),
    ("R&B/Old R&B", "R&B", None, None),
    ("R&B/New R&B", "R&B", None, None),
    ("R&B", "R&B", None, None),
    ("Classic Rock & Pop/{d}/Pop", "Pop", None, "d"),
    ("Classic Rock & Pop/{d}/Soft Rock", "Rock", "Soft Rock", "d"),
    ("Classic Rock & Pop/{d}/Hard Rock", "Rock", "Hard Rock", "d"),
    ("Classic Rock & Pop/{d}", "Pop", None, "d"),
    ("Electronic/Indie Electronic", "Electronic", "Indie Electronic", None),
    ("Electronic/Jungle", "Electronic", "Jungle", None),
    ("Electronic/Garage/2-Step", "Electronic", "Garage", None),
    ("Electronic/Garage/4 Floor", "Electronic", "Garage", None),
    ("Electronic/Garage", "Electronic", "Garage", None),
    ("Electronic", "Electronic", None, None),
    ("Hip Hop/{d}", "Hip Hop", None, "d"),
    ("Hip Hop", "Hip Hop", None, None),
]
EXTRA_STYLE = {"Electronic/Garage/2-Step": "2-Step", "Electronic/Garage/4 Floor": "4 Floor"}

COMPILATION = re.compile(r"\b(greatest|best of|the best|hits|collection|anthology|essential|gold|classics|definitive|"
                         r"ultimate|very best|story|years|retrospective|introducing|playlist|platinum|complete|singles|"
                         r"masters|legend|legends|treasury|ballads|love songs|selected|archives|box)\b", re.I)


def era_of(year: int | None) -> str | None:
    """1972 -> "70's"; 2004 -> "2000's" (the same words as today's folders)."""
    if not year or year < 1900:
        return None
    d = year // 10 * 10
    return f"{d % 100:02d}'s" if d < 2000 else f"{d}'s"


REMIX_RE = re.compile(r"\s*[\(\[]\s*(?P<who>[^()\[\]]+?)\s+(?:re-?mix|rmx|bootleg|flip|refix|rework)\s*[\)\]]\s*$", re.I)
NOT_A_REMIXER = re.compile(r"^(?:original|extended|club|radio|album|single|dub|instrumental|vocal|official|the|a|\d+)$", re.I)


def remix_of(title: str) -> tuple[str, str] | None:
    """Andy's grill Dec 23 23:19 UTC + 23:59: "Song (Kaytranada Remix)" -> ("Kaytranada", "Song"): a remix is named
    "Remixer - Song", with no remix marker. None when the title names no remixer ("(Remix)", "(Extended Mix)")."""
    m = REMIX_RE.search(title or "")
    if not m:
        return None
    who = m.group("who").strip(" -")
    who = re.sub(r"^(?:feat\.?|ft\.?)\s+", "", who, flags=re.I)
    base = title[:m.start()].strip(" -")
    if not who or not base or NOT_A_REMIXER.match(who):
        return None
    return who, base


def year_of_tag(t: dict) -> int | None:
    """The year in a file's own date tag (a remix's release year), else None."""
    for k in ("date", "year", "originaldate", "tdrc"):
        m = re.search(r"(19|20)\d\d", str(t.get(k) or ""))
        if m:
            return int(m.group(0))
    return None


def era_of_folder(name: str) -> bool:
    """True for a top-level era folder of the new layout ("70's", "2000's", "Unknown era")."""
    return name == "Unknown era" or bool(re.fullmatch(r"\d0's|\d{3}0's", name))


def _decade(word: str) -> int | None:
    m = re.match(r"^(\d{2,4})'?s", word or "")
    if not m:
        return None
    n = int(m[1])
    return n if n >= 1000 else (1900 + n if n >= 30 else 2000 + n)


def genre_of(folder_rel: str) -> dict:
    """Genre, style tag and the decade a library folder stands for, from its path today."""
    parts = folder_rel.split("/") if folder_rel else []
    for pat, genre, style, dec in FOLDER_GENRE:
        p = pat.split("/")
        if len(parts) < len(p):
            continue
        got, ok = None, True
        for a, b in zip(p, parts):
            if a == "{d}":
                got = _decade(b)
                ok = got is not None
            elif a != b:
                ok = False
            if not ok:
                break
        if ok:
            prefix = "/".join(parts[: len(p)])
            styles = [s for s in (style, EXTRA_STYLE.get(prefix)) if s]
            return {"genre": genre, "styles": styles, "decade": got if dec == "d" else dec}
    # any other folder (the new Era/Genre layout, or Andy's own sorting): the first folder name that is one of the
    # six genres or reads as one ("Funk", "Drum & Bass"), and the first decade folder, in the top two levels
    genre, styles, dec = None, [], None
    for i, a in enumerate(parts):
        if dec is None and i < 2 and _decade(a):
            dec = _decade(a)
        if genre is None and i < 2:  # only the top two folders: an artist named "Popcaan" isn't Pop
            g = {"genre": a, "styles": []} if a in GENRES else genre_from_tag(a, whole_words=True)
            if g["genre"]:
                genre, styles = g["genre"], g["styles"]
    return {"genre": genre, "styles": styles, "decade": dec}


# ---------- the file's own info ----------
_TAGS: dict = {}


LOSSY = {".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wma", ".aif", ".aiff", ".alac", ".ape", ".wv"}


def tags(p: Path) -> dict:
    """A FLAC's Vorbis comments as {lower-case name: first value} ({} for WAV or an unreadable file); kept per file
    until its size or date changes."""
    p = Path(p)
    try:
        st = p.stat()
    except OSError:
        return {}
    sig = (st.st_size, st.st_mtime_ns)
    hit = _TAGS.get(str(p))
    if hit and hit[0] == sig:
        return hit[1]
    out = {}
    if p.suffix.lower() == ".flac":
        try:
            from mutagen.flac import FLAC
            f = FLAC(str(p))
            for k, v in (f.tags or {}):
                out.setdefault(k.lower(), v)
        except Exception:  # noqa: BLE001  a damaged header: no info, the name still counts
            out = {}
    elif p.suffix.lower() in LOSSY:  # a download (MP3, M4A, ...): mutagen's plain names (artist, title, date...)
        try:
            import mutagen
            f = mutagen.File(str(p), easy=True)
            for k, v in (f.tags or {}).items() if f is not None and f.tags is not None else ():
                if v:
                    out.setdefault(k.lower(), v[0] if isinstance(v, list) else str(v))
        except Exception:  # noqa: BLE001
            out = {}
    if len(_TAGS) > 20000:
        _TAGS.clear()
    _TAGS[str(p)] = (sig, out)
    return out


def _year(v) -> int | None:
    m = re.search(r"(1[89]\d\d|20\d\d)", str(v or ""))
    return int(m[1]) if m else None


def first_year_tag(t: dict) -> int | None:
    for k in ("originaldate", "originalyear", "original year", "originalreleasedate", "original release date",
              "original date"):
        y = _year(t.get(k))
        if y:
            return y
    return None


def compilation_album(name: str | None) -> bool:
    """An album name from a lookup or a web answer that is a compilation (its date is a reissue's, not the song's)."""
    return bool(name) and name != "Singles" and bool(COMPILATION.search(name))


def range_start(name: str | None) -> int | None:
    """Andy Dec 23 17:22: a compilation named with a year range ("Vol. 2- 1968-1971") belongs to its FIRST year's era."""
    m = re.search(r"\b(19\d\d|20\d\d)\s*[-–]\s*(19\d\d|20\d\d|\d\d)\b", name or "")
    return int(m.group(1)) if m else None


_FEAT = re.compile(r"\s+(?:feat\.?|ft\.?|featuring|with|x)\s+|\s*\((?:feat\.?|ft\.?|featuring|with)\s", re.I)
_DUO = re.compile(r"\s*(?:&|\band\b|,|/)\s*", re.I)


def main_artist(artist: str, known=frozenset()) -> str:
    """Andy Dec 23 17:36: "For any duets or features file under the main artist". A feature (feat./ft./with/x) always
    files under the first name. A duet ("Johnnie Taylor & Carla Thomas") files under its first name only when that
    name is an artist on its own in the library (known = lower-cased names), so groups stay whole: Sam & Dave,
    Earth, Wind & Fire, Diana Ross & The Supremes."""
    a = (artist or "").replace("\u2024", ".").strip()  # "Feat․" with a one-dot leader (Janet & Carly Simon)
    a = _FEAT.split(a, maxsplit=1)[0].strip() or a
    parts = _DUO.split(a, maxsplit=1)
    if len(parts) == 2 and parts[0].strip() and parts[0].strip().lower() in known \
            and not re.match(r"(?i)the\b", parts[1].strip()):
        return parts[0].strip()
    return a


def looks_compilation(t: dict) -> bool:
    if str(t.get("compilation", "")).strip() in ("1", "true", "yes"):
        return True
    if "compilation" in str(t.get("releasetype", "")).lower() + str(t.get("musicbrainz_albumtype", "")).lower():
        return True
    return bool(COMPILATION.search(t.get("album", "") or ""))


def key_tag(p: Path) -> str:
    """The key written in the file info: Mixed In Key's INITIALKEY (or KEY), e.g. "A#m"."""
    t = tags(p)
    k = (t.get("initialkey") or t.get("key") or "").strip()
    return k if re.fullmatch(r"[A-G][#b]?m?", k) else ""


def bpm_tag(p: Path) -> float | None:
    try:
        b = float(tags(p).get("bpm") or 0)
    except ValueError:
        return None
    return b if 40 <= b <= 250 else None


class NoRoom(Exception):
    pass


def _keep_size(info):
    if info.padding < 0:
        raise NoRoom()
    return info.padding


def write_info(p: Path, fields: dict) -> bool:
    """Write tempo/key/year/album/genre/style into a FLAC's file info WITHOUT changing its size or date, so Live's
    warp (.asd) and every heard cache (keyed by size + date) stay valid. A file whose padding can't hold the new
    fields is left untouched (False); the app still knows its tempo and key."""
    p = Path(p)
    if p.suffix.lower() != ".flac":
        return False
    try:
        from mutagen.flac import FLAC
        st = p.stat()
        f = FLAC(str(p))
        for k, v in fields.items():
            if v in (None, "", []):
                continue
            f[k] = [str(x) for x in v] if isinstance(v, list) else str(v)
        f.save(padding=_keep_size)  # grow into the padding, never rewrite the file
        if p.stat().st_size != st.st_size:
            raise RuntimeError("size changed")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        _TAGS.pop(str(p), None)
        return True
    except Exception:  # noqa: BLE001
        return False


# ---------- MusicBrainz: when a song first came out, and on which album ----------
MB = "https://musicbrainz.org/ws/2"
UA = "StemApp-catalog/1.0 (personal music library tool)"
_MB_LOCK = threading.Lock()
_MB_LAST = [0.0]


SOUND_OFF = True  # no new AcoustID sound matching (saved matches still used)
MB_OFF = True  # Andy Dec 23 15:48: "musicbrainz is slow can we just use discogs?" Saved answers are still used.
MB_WAITS, MB_TIMEOUT = (0, 5, 15, 40), 20  # the catalog plan sets (0,), 8: MusicBrainz is only a last try there


def _get(url: str) -> dict:
    """One MusicBrainz answer; a busy server (503) is asked again after a pause."""
    if MB_OFF:
        raise RuntimeError("MusicBrainz is switched off")
    for wait in MB_WAITS:
        if wait:
            time.sleep(wait)
        with _MB_LOCK:  # MusicBrainz asks for one request a second
            gap = 1.1 - (time.time() - _MB_LAST[0])
            if gap > 0:
                time.sleep(gap)
            _MB_LAST[0] = time.time()
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=MB_TIMEOUT) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            if e.code not in (503, 429, 502, 504):
                raise
        except (urllib.error.URLError, TimeoutError, OSError):  # a slow or dropped answer: ask again after a pause
            pass
    raise RuntimeError("MusicBrainz is busy")


def _norm(s: str) -> str:
    s = re.sub(r"\(.*?\)|\[.*?\]", "", (s or "").lower())
    return re.sub(r"[^a-z0-9]+", "", s.replace("&", "and"))


def _pick(recs: list, artist: str, title: str) -> dict | None:
    """From MusicBrainz recordings: the first year the song came out and its first studio album (or Singles)."""
    best_year, rels = None, []
    for r in recs:
        if _norm(r.get("title")) != _norm(title):
            continue
        names = " ".join(c.get("name", "") + " " + c.get("artist", {}).get("name", "") for c in r.get("artist-credit") or [] if isinstance(c, dict))
        if _norm(artist) and _norm(artist) not in _norm(names) and _norm(names) not in _norm(artist):
            continue
        y = _year(r.get("first-release-date"))
        if y and (best_year is None or y < best_year):
            best_year = y
        for rel in r.get("releases") or []:
            rg = rel.get("release-group") or {}
            rels.append((_year(rel.get("date")) or 9999, rg.get("primary-type") or "", rg.get("secondary-types") or [], rg.get("title") or rel.get("title") or ""))
    if best_year is None and not rels:
        return None
    plain = sorted(x for x in rels if not x[2] or x[2] == ["Soundtrack"])
    year = best_year or (plain[0][0] if plain and plain[0][0] < 9999 else None)
    album = None
    for y, typ, _sec, name in plain:
        if typ == "Album" and (year is None or y <= year + 1):
            album = name
            year = min(year or y, y)
            break
    if album is None and any(t in ("Single", "EP") for _y, t, _s, _n in plain):
        album = "Singles"
    return {"year": year, "album": album}


def cached_lookup(artist: str, title: str, mbid: str = "", cache: dict | None = None) -> dict | None:
    """A MusicBrainz answer already in the cache (no network), or None."""
    return (cache or {}).get(f"v2|{mbid}|{_norm(artist)}|{_norm(title)}")


def lookup(artist: str, title: str, mbid: str = "", cache: dict | None = None) -> dict | None:
    """{"year", "album"} for a song from MusicBrainz (None when nothing matches). cache: {key: answer} kept by the caller."""
    k = f"v2|{mbid}|{_norm(artist)}|{_norm(title)}"
    if cache is not None and k in cache:
        return cache[k]
    out = None
    if MB_OFF:
        return None
    for attempt in (0, 1):
        try:
            out = _lookup(artist, title, mbid)
            break
        except Exception:  # noqa: BLE001  offline or a bad answer: try once more, then the folder guess stands
            if attempt:
                return None
            time.sleep(3)
    if cache is not None:
        cache[k] = out
    return out


def _lookup(artist: str, title: str, mbid: str) -> dict | None:
    """The file's own recording (when it carries its id) and every recording of that name by that artist: the
    earliest wins. A hit song has hundreds of recordings (each compilation's copy), so up to 300 are read."""
    recs = []
    if mbid:
        r = _get(f"{MB}/recording/{urllib.parse.quote(mbid)}?inc=releases+release-groups+artist-credits&fmt=json")
        r["title"] = title  # the id is this song whatever MusicBrainz calls it
        recs.append(r)
    q = f'recording:"{title}"' + (f' AND artist:"{artist}"' if artist else "")
    for off in (0, 100, 200):
        r = _get(f"{MB}/recording?query={urllib.parse.quote(q)}&limit=100&offset={off}&fmt=json")
        recs += r.get("recordings") or []
        if int(r.get("count") or 0) <= off + 100:
            break
    return _pick(recs, artist, title)


def album_year(artist: str, album: str, cache: dict | None = None) -> int | None:
    """The year an album first came out (a 2003 CD of a 1961 LP -> 1961)."""
    k = f"album|{_norm(artist)}|{_norm(album)}"
    if cache is not None and k in cache:
        return cache[k]
    q = f'releasegroup:"{album}"' + (f' AND artist:"{artist}"' if artist else "")
    try:
        r = _get(f"{MB}/release-group?query={urllib.parse.quote(q)}&limit=25&fmt=json")
    except Exception:  # noqa: BLE001
        return None
    ys = [_year(g.get("first-release-date")) for g in r.get("release-groups") or []
          if _norm(clean_album(g.get("title", ""))) == _norm(album) and "Compilation" not in (g.get("secondary-types") or [])]
    y = min((y for y in ys if y), default=None)
    if cache is not None:
        cache[k] = y
    return y


_ALBUM_JUNK = re.compile(r"\s*[\(\[][^\)\]]*\b(?:\d{4}|cd|remaster\w*|deluxe|expanded|edition|bonus|reissue|anniversary|"
                         r"version|mono|stereo|digital|vinyl|lp|disc|disk)\b[^\)\]]*[\)\]]|\s+-\s+(?:\d{4}\s+)?remaster\w*.*$", re.I)


def clean_album(name: str) -> str:
    """"Fulfillingness' First Finale (1991 CD)" -> "Fulfillingness' First Finale" (no reissue words or years)."""
    out = _ALBUM_JUNK.sub("", name or "").strip()
    return out or (name or "").strip()


def clean_title(title: str) -> str:
    """A tag's title without reissue words: "Sho' You Right (2009 Remaster)" -> "Sho' You Right"."""
    t = re.sub(r"\s*[\(\[][^)\]]*\b(?:remaster(?:ed)?|deluxe|bonus track|digitally)\b[^)\]]*[\)\]]", "", title, flags=re.I)
    t = re.sub(r"\s+-\s+(?:\d{4}\s+)?(?:digital(?:ly)?\s+)?remaster(?:ed)?(?:\s+\d{4})?(?:\s+version)?$", "", t, flags=re.I)
    return t.strip() or title.strip()


def lookup_title(title: str) -> str:
    """The song as it was released: "Let The Music Play Alt 2" / "Pilgrim Of Sorrow 2" / "... V2" -> the plain title."""
    t = re.sub(r"\s+(?:alt(?:ernate)?(?: take)?|take|version|v)\s*\d*$", "", title.strip(), flags=re.I)
    t = re.sub(r"\s+\d{1,2}$", "", t)
    return t.strip() or title


def clean(s: str) -> str:
    """A name that is safe as a Finder folder or file name."""
    s = re.sub(r"[/:\\]", "-", s or "").strip()
    s = re.sub(r"\s+", " ", s).strip(" .")
    return s[:120] or "Unknown"


# ---------- downloads (Andy 02:48 Dec 23: downloads are renamed and filed by themselves when the app opens) ----------
def downloads_dirs(settings: dict | None = None) -> dict:
    """Soulseek's folders on the Mac: finished downloads ("complete") and the ones still coming ("incomplete").
    Andy (Dec 23 2026): Soulseek keeps songs still coming in ~/Documents/Soulseek/downloading and finished ones in
    ~/Documents/Soulseek/complete. Preferences "downloads" / "downloadsIncomplete" can point elsewhere."""
    s = settings or {}
    done = Path(os.path.expanduser(s.get("downloads") or "~/Documents/Soulseek/complete"))
    part = Path(os.path.expanduser(s.get("downloadsIncomplete") or str(done.parent / "downloading")))
    return {"complete": done, "incomplete": part}


GENRE_WORDS = [  # a download's genre tag -> one of the six (first match wins)
    ("Hip Hop", r"hip.?hop|rap|trap|boom.?bap|g.?funk"),
    ("Electronic", r"electr|house|techno|jungle|drum\s*(?:n|&|and|\x27n\x27)?\s*bass|dnb|garage|2.?step|dubstep|ambient|idm|trance|"
                   r"breakbeat|downtempo|edm|dance|synth|chillwave|lo.?fi"),
    ("R&B", r"soul|funk|motown|disco|gospel|blues|northern|stax"),  # Soul is R&B (Andy Dec 23)
    ("R&B", r"r\s*&\s*b|rnb|r'n'b|rhythm and blues|neo.?soul|new jack"),
    ("R&B", r"jazz|bebop|swing|big band"),  # Andy Dec 23 19:13: "Put jazz in R&B"
    ("World", r"reggae|ska\b|rocksteady|dancehall|\bdub\b|roots|latin|salsa|cumbia|bossa|samba|mambo|bolero|son cubano|tropical"),
    ("Rock", r"rock|metal|punk|grunge|psychedel|prog|indie|alternative|shoegaze|surf|garage rock"),
    ("Pop", r"pop|singer.?songwriter|easy listening|vocal|folk|country|adult contemporary"),
]
STYLE_WORDS = {"Jazz": r"jazz|bebop|swing", "Reggae": r"reggae|ska\b|rocksteady|dancehall|\bdub\b", "Latin": r"latin|salsa|cumbia|bossa|samba|mambo",
               "Soul": r"soul|motown|northern|stax", "Funk": r"funk", "Disco": r"disco", "Jungle": r"jungle|drum\s*(?:n|&|and|\x27n\x27)?\s*bass|dnb", "Garage": r"garage|2.?step", "Soft Rock": r"soft rock|yacht",
               "Hard Rock": r"hard rock|metal", "Indie Electronic": r"indie electr|chillwave|lo.?fi"}


def genre_from_tag(text: str, whole_words: bool = False) -> dict:
    """{"genre", "styles"} from a file's genre tag ("Neo-Soul" -> R&B, "Drum & Bass" -> Electronic + Jungle)."""
    t = (text or "").lower()
    if whole_words:  # a folder name: "Funk" or "Drum & Bass" yes, "Popcaan" no
        hit = lambda rx: re.search(rf"\b(?:{rx})\b", t)  # noqa: E731
    else:
        hit = lambda rx: re.search(rx, t)  # noqa: E731
    styles = [s for s, rx in STYLE_WORDS.items() if hit(rx)]
    if hit(r"neo.?soul|r\s*&\s*b|rnb|new jack|contemporary r"):
        return {"genre": "R&B", "styles": styles}
    for g, rx in GENRE_WORDS:
        if hit(rx):
            return {"genre": g, "styles": styles}
    return {"genre": None, "styles": styles}


def artist_genre(artist: str, cache: dict | None = None) -> str | None:
    """MusicBrainz's genre for an artist (its most-voted genres/tags that map to one of the six), cached."""
    from urllib.parse import quote
    cache = cache if cache is not None else {}
    key = "artist|" + _norm(artist)
    if key in cache:
        return cache[key]
    g = None
    try:
        d = _get(f"{MB}/artist/?query=artist:{quote(chr(34) + artist + chr(34))}&limit=5&fmt=json")
        for a in d.get("artists", []):
            if _norm(a.get("name", "")) != _norm(artist):
                continue
            votes = {}
            for t in a.get("tags", []) + a.get("genres", []):
                gg = genre_from_tag(t.get("name", ""))["genre"]
                if gg:
                    votes[gg] = votes.get(gg, 0) + int(t.get("count", 1) or 1)
            if votes:
                g = max(votes, key=votes.get)
                break
    except Exception:  # noqa: BLE001  offline / rate-limited: no guess, not cached
        return None
    cache[key] = g
    return g


def fingerprint(p: Path, cache: dict | None = None) -> dict | None:
    """Who a recording really is, by its sound (AcoustID; Andy Dec 23: "is there a way to search that?"), and when it
    first came out: {"artist", "title", "mbid", "score", "year", "album", "album_year", "single"} or None.
    AcoustID's own answer carries the release groups and release dates, so no MusicBrainz call is needed
    (Andy Dec 23 15:42: "can we use something other than musicbrainz?"). Needs fpcalc, pyacoustid and the
    ACOUSTID_API_KEY env var; quietly None without them. Cached by file size + date."""
    key = os.environ.get("ACOUSTID_API_KEY")
    if not key:
        return None
    cache = cache if cache is not None else {}
    try:
        st = Path(p).stat()
    except OSError:
        return None
    ck = f"fp2|{p}|{st.st_size}|{int(st.st_mtime)}"
    if ck in cache:
        return cache[ck]
    if SOUND_OFF:  # Andy Dec 23 16:08: "lets not use soundmatching just use the artist and song title"
        return None
    try:
        import acoustid
        dur, fp = acoustid.fingerprint_file(str(p))
        with _AC_LOCK:  # AcoustID allows 3 a second
            wait = 0.34 - (time.time() - _AC_LAST[0])
            if wait > 0:
                time.sleep(wait)
            _AC_LAST[0] = time.time()
            r = acoustid.lookup(key, fp, dur, meta="recordings releasegroups releases")
    except Exception:  # noqa: BLE001  no fpcalc / offline / not recognised: not cached, tried again next time
        return None
    best = acoustid_best(r)
    cache[ck] = best
    return best


_AC_LOCK = threading.Lock()
_AC_LAST = [0.0]


def _rel_year(rel: dict):
    d = rel.get("date")
    return _year(d.get("year") if isinstance(d, dict) else d)


def acoustid_best(r: dict) -> dict | None:
    """The best AcoustID result (score >= 0.8) with its earliest release year and original album."""
    best = None
    for res in (r or {}).get("results") or []:
        score = float(res.get("score") or 0)
        if score < 0.8:
            continue
        for rec in res.get("recordings") or []:
            artists = rec.get("artists") or []
            if not rec.get("title") or not artists:
                continue
            groups = rec.get("releasegroups") or []
            years, albums = [], []
            for g in groups:
                secondary = g.get("secondarytypes") or []
                ys = [y for y in (_rel_year(x) for x in g.get("releases") or []) if y]
                if not ys:
                    continue
                if "Compilation" in secondary or "Live" in secondary:
                    continue
                years.append(min(ys))
                albums.append((min(ys), g.get("type") or "", clean_album(g.get("title") or "")))
            cand = {"artist": "".join(a.get("name", "") + (a.get("joinphrase") or "") for a in artists).strip(),
                    "title": rec["title"], "mbid": rec.get("id", ""), "score": round(score, 3),
                    "year": min(years) if years else None, "album": None, "album_year": None, "single": False}
            lps = sorted(x for x in albums if x[1] in ("Album", "EP"))
            if lps:
                cand["album_year"], _t, cand["album"] = lps[0]
            elif albums:
                cand["single"] = True
            if best is None or (score, bool(cand["year"])) > (best["score"], bool(best["year"])):
                best = cand
    return best


# ---------- Deezer: a second opinion for songs MusicBrainz doesn't know (Andy Dec 23: "can we search other places?") ----------
DEEZER = "https://api.deezer.com"
_DZ_LOCK = threading.Lock()
_DZ_LAST = [0.0]


def _dz(url: str) -> dict:
    with _DZ_LOCK:  # Deezer allows 50 requests / 5 s; stay well under
        wait = 0.2 - (time.time() - _DZ_LAST[0])
        if wait > 0:
            time.sleep(wait)
        _DZ_LAST[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def deezer_lookup(artist: str, title: str, secs: float | None = None, cache: dict | None = None) -> dict | None:
    """{"year", "album", "single"} from Deezer's catalogue, only when the artist and title both match (and the length
    is within 5 s when known). The earliest release wins. A fallback only: never used over a MusicBrainz answer."""
    if "deezer" in LOOKUP_OFF:
        return None
    k = f"dz2|{_norm(artist)}|{_norm(title)}"  # dz2: compilations skipped (Andy Dec 23 17:20, Stax box sets)
    if cache is not None and k in cache:
        return cache[k]
    try:
        hits = _dz(f"{DEEZER}/search?q={urllib.parse.quote(f'{artist} {title}')}&limit=25").get("data") or []
        want_a, want_t = _norm(artist), _norm(title)
        good = [h for h in hits if _norm(h.get("artist", {}).get("name", "")) == want_a
                and _norm(h.get("title_short") or h.get("title", "")) == want_t
                and (not secs or not h.get("duration") or abs(h["duration"] - secs) <= 5)
                and not re.search(r"remix|\bmix\b|\bdub\b|\bvip\b|\bedit\b|live|instrumental|acapella",
                                  (h.get("title_version") or "").lower())]
        best = None
        for h in good[:5]:
            al = _dz(f"{DEEZER}/album/{h['album']['id']}")
            # A compilation's date is not the song's (The Complete Stax-Volt Soul Singles 2018 put 1968 songs in 2010's)
            if al.get("record_type") == "compile" or COMPILATION.search(al.get("title") or "") or (
                    al.get("artist") and _norm(al["artist"].get("name", "")) not in (want_a, "")):
                continue
            y = _year(al.get("release_date"))
            if y and (best is None or y < best["year"]):
                best = {"year": y, "album": clean_title(al.get("title", "")), "single": al.get("record_type") == "single"}
    except Exception:  # noqa: BLE001  offline or a bad answer: nothing learned, not cached
        return None
    if cache is not None:
        cache[k] = best
    return best


# ---------- Discogs: original years for vinyl-era and white-label records (Andy Dec 23 15:46) ----------
DISCOGS = "https://api.discogs.com"
LOOKUP_OFF: set = set()  # "discogs" / "deezer": switched off in Settings > Downloads (Andy's grill Dec 23)
_DG_LOCK = threading.Lock()
_DG_LAST = [0.0]


def load_keys(home: Path):
    """Andy's AcoustID key and Discogs token live only on his drive (Stem App/Catalog), never in the repo."""
    for env, name in (("ACOUSTID_API_KEY", "acoustid-key.txt"), ("DISCOGS_TOKEN", "discogs-token.txt")):
        f = Path(home) / "Catalog" / name
        if not os.environ.get(env) and f.exists():
            os.environ[env] = f.read_text().strip()


def discogs_lookup(artist: str, title: str, cache: dict | None = None) -> dict | None:
    """{"year", "album", "single"}: the earliest non-compilation release that lists this track, by this artist.
    Needs DISCOGS_TOKEN; quietly None without it. Discogs allows 60 requests a minute."""
    if "discogs" in LOOKUP_OFF:
        return None
    token = os.environ.get("DISCOGS_TOKEN")
    if not token:
        return None
    k = f"dg1|{_norm(artist)}|{_norm(title)}"
    if cache is not None and k in cache:
        return cache[k]
    q = urllib.parse.urlencode({"artist": artist, "track": title, "type": "release", "per_page": 50})
    try:
        with _DG_LOCK:
            wait = 1.05 - (time.time() - _DG_LAST[0])
            if wait > 0:
                time.sleep(wait)
            _DG_LAST[0] = time.time()
        req = urllib.request.Request(f"{DISCOGS}/database/search?{q}",
                                     headers={"User-Agent": UA, "Authorization": f"Discogs token={token}"})
        with urllib.request.urlopen(req, timeout=15) as r:
            res = json.loads(r.read().decode()).get("results") or []
    except Exception:  # noqa: BLE001  offline / rate limited: nothing learned, not cached
        return None
    best = discogs_best(res, artist)
    if cache is not None:
        cache[k] = best
    return best


def discogs_best(results: list, artist: str) -> dict | None:
    want = _norm(artist)
    picks = []
    for x in results:
        fmts = " ".join(x.get("format") or []).lower()
        y = _year(x.get("year"))
        name = x.get("title") or ""  # "Artist - Release"
        a, _, rel = name.partition(" - ")
        if not y or "compilation" in fmts or (want and _norm(a.replace("*", "")) != want):
            continue
        single = not any(w in fmts for w in ("album", "lp")) or any(w in fmts for w in ('7"', "single"))
        picks.append((y, single, clean_album(rel)))
    if not picks:
        return None
    y = min(p[0] for p in picks)
    lps = sorted(p for p in picks if not p[1])
    return {"year": y, "album": lps[0][2] if lps and lps[0][0] <= y + 1 else None, "single": not lps or lps[0][0] > y + 1}
