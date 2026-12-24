"""The main artist's sex, for the vocal kind (Andy's grill Q11, 23:39 UTC Dec 23: "use main artist's sex for a strong
opinion"; build order step 5). Looked up on MusicBrainz ONCE PER ARTIST and kept in STATE/singers.json:

    {"<artist as named>": {"sex": "male" | "female" | None, "kind": "Person" | "Group" | ..., "mbid": ..., "at": time}}

A person has a gender on MusicBrainz. A group has none; its sex is its members' when 80%+ of the members with a gender
share it (The Temptations: male; The Supremes: female; Fleetwood Mac: none). An artist MusicBrainz doesn't know, or a
lookup that fails, is kept as None (so the vocal kind falls back on pitch) and asked again after 30 days.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import engine as E

MB = "https://musicbrainz.org/ws/2"
UA = "StemApp-singers/1.0 (personal music library tool)"
AGAIN_S = 30 * 86400
MEMBERS_SHARE = 0.8
_LOCK = threading.Lock()
_LAST = [0.0]


def _file():
    return E.STATE / "singers.json"


def _read() -> dict:
    try:
        return json.loads(_file().read_text())
    except (OSError, ValueError):
        return {}


def _get(path: str, **q) -> dict:
    url = f"{MB}/{path}?{urllib.parse.urlencode({**q, 'fmt': 'json'})}"
    for wait in (0, 2, 5, 15, 30):  # 503 = busy (it rate-limits): ask again after a pause
        if wait:
            time.sleep(wait)
        with _LOCK:  # MusicBrainz asks for one request a second
            gap = 1.1 - (time.time() - _LAST[0])
            if gap > 0:
                time.sleep(gap)
            _LAST[0] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read().decode())
        except Exception:  # noqa: BLE001  busy or slow: ask again after a pause
            continue
    raise RuntimeError("MusicBrainz didn't answer")


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower().replace("&", "and").removeprefix("the "))


def _sex(g) -> str | None:
    g = (g or "").lower()
    return g if g in ("male", "female") else None


def look_up(artist: str) -> dict:
    """MusicBrainz's answer for one artist name (no cache)."""
    got = _get("artist", query=f'artist:"{artist}"', limit=5).get("artists") or []
    best = next((a for a in got if _norm(a.get("name")) == _norm(artist) and int(a.get("score", 0)) >= 90), None)
    if best is None:
        return {"sex": None, "kind": None, "mbid": None}
    out = {"sex": _sex(best.get("gender")), "kind": best.get("type"), "mbid": best.get("id"), "name": best.get("name")}
    if best.get("type") != "Person":
        rels = _get(f"artist/{best['id']}", inc="artist-rels").get("relations") or []
        ids = {r["artist"]["id"] for r in rels if r.get("type") == "member of band" and r.get("direction") == "backward"}
        sexes = []
        for mid in list(ids)[:8]:  # a big band: 8 members are enough to tell
            s = _sex(_get(f"artist/{mid}").get("gender"))
            if s:
                sexes.append(s)
        if sexes:
            top = max(set(sexes), key=sexes.count)
            out["sex"] = top if sexes.count(top) / len(sexes) >= MEMBERS_SHARE else None
            out["members"] = {"male": sexes.count("male"), "female": sexes.count("female")}
    return out


def sex_of(artist: str | None, ask: bool = True) -> str | None:
    """"male", "female" or None for a song's main artist; ask=False only reads what was looked up before."""
    if not artist:
        return None
    d = _read()
    k = artist.strip()
    x = d.get(k)
    if x and (x.get("sex") or time.time() - float(x.get("at", 0)) < AGAIN_S or not ask):
        return x.get("sex")
    if not ask or os.environ.get("STEMAPP_SINGERS", "on") == "off":  # tests and the UI sandbox stay offline
        return None
    try:
        x = {**look_up(k), "at": time.time()}
    except Exception as e:  # noqa: BLE001
        E._log(f"singers: {k}: {e}")
        x = {"sex": None, "at": time.time(), "error": str(e)[:120]}
    d = _read()
    d[k] = x
    E._write_bytes(_file(), json.dumps(d, indent=1).encode())
    return x.get("sex")


def song_artist(song) -> str | None:
    """The song's main artist (the catalog's rule: features and duets file under the first name)."""
    try:
        import catalog
        return catalog.main_artist(E.base_name(song).split(" - ")[0])
    except Exception:  # noqa: BLE001
        return E.base_name(song).split(" - ")[0] if " - " in E.base_name(song) else None
