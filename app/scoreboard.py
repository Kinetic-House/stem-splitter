"""The scoreboard's last saved scores (ADR 0087), read only.

The old scoreboard ran every marker finder again on Andy's answers ("Check now"). Those finders are gone (Dec 23,
old code cleared out), so nothing new is scored here; earn.py and the Lab still read the last saved board.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402

DIR = E.STATE / "scoreboard"


GHOSTS: dict = {}  # str(old song path) -> {"grid": (beats, downs, note), "marks": {...}, "stems": {type: old stem path}}


# ---------- reading the board ----------
def summary(board: dict) -> dict:
    """Per marker: today's finder's numbers and the best finder on the board."""
    out = {}
    for mk, M in board["markers"].items():
        F = M["finders"]
        if not F:
            out[mk] = {"name": M["name"], "of": 0}
            continue
        key = lambda name: (F[name]["right"] - F[name]["extra"], F[name]["bar"])  # noqa: E731
        best = max(F, key=key)
        td = F.get("today") or {}
        out[mk] = {"name": M["name"], "of": td.get("of", 0), "right": td.get("right", 0), "bar": td.get("bar", 0),
                   "extra": td.get("extra", 0), "best": best, "best_right": F[best]["right"], "best_extra": F[best]["extra"],
                   "wrong": sorted(r for r, x in td.get("songs", {}).items() if x["r"] < x["of"] or x["x"]),
                   "second": second_guess(F)}
    return out


def second_guess(F: dict) -> dict:
    """Andy 05:37: another finder stays only as a faint second guess if it is right where today's finder is wrong.
    {finder: songs it would rescue}, best first; finders that rescue none are not listed."""
    td = (F.get("today") or {}).get("songs", {})
    out = {}
    for name, f in F.items():
        if name == "today":
            continue
        n = sum(1 for r, x in f["songs"].items() if x["r"] > td.get(r, {}).get("r", 0))
        if n:
            out[name] = n
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


_LATEST: dict = {"key": None, "b": None}


def latest() -> dict | None:
    """The last saved board. Kept in memory until the file changes: the questions list asks once per song and topic
    (~9,000 times), and parsing the 260 KB file each time made the page take ~30 s to load (Dec 15). Read-only."""
    f = DIR / "latest.json"
    try:
        st = f.stat()
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    if _LATEST["key"] != key:
        try:
            _LATEST.update(b=json.loads(f.read_text()), key=key)
        except Exception:  # noqa: BLE001
            return None
    return _LATEST["b"]


def overview() -> dict:
    """For the Tuning drop-down: today's numbers per marker, when it was last checked, songs it gets wrong."""
    b = latest()
    return {"at": b["at"] if b else None, "songs": b["songs"] if b else 0, "running": None,
            "markers": summary(b) if b else {}, "trend": trend()}


_TREND: dict = {"key": None, "t": {}}


def trend(n: int = 8) -> dict:
    """Andy 2026-12-15 09:39 (Learn ring -> "What the app has learned"): each marker's score over the last n checks,
    oldest first, {marker: [[at, right, of], ...]}. Read from the saved board-*.json files, kept until a new one lands."""
    try:
        fs = sorted(DIR.glob("board-*.json"))[-n:]
    except OSError:
        return {}
    key = tuple(f.name for f in fs)
    if _TREND["key"] != key:
        out: dict = {}
        for f in fs:
            try:
                b = json.loads(f.read_text())
                for mk, x in summary(b).items():
                    out.setdefault(mk, []).append([str(b.get("at") or "")[:16], x.get("right", 0), x.get("of", 0)])
            except Exception:  # noqa: BLE001
                continue
        _TREND.update(key=key, t=out)
    return _TREND["t"]


