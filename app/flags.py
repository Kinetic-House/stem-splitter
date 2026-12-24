"""Andy's "Flag as…" (pipeline grill Q13, Andy 23:46 UTC Dec 23): highlight a stretch of the waveform, right-click,
Flag as… Long intro, Tempo change, Fill, Pickup, Loose timing or Check later.

- The flag is kept on the song (mark "andy_flags": [{t0, t1, kind, at}], seconds in the song) and drawn in orange on
  the warp % line under the waveform, beside Scan's own notes.
- Every flag is also a LESSON for the next retrain of the model that guesses that thing (beats, Bar 1, parts, fills):
  one line per flag in STATE/lessons/flag-as.jsonl, kept even if the flag is taken off later ("removed" line).
- "Check later" also goes on the Check later list (STATE/check-later.json), his reminder of songs to come back to.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import engine as E

KINDS = ("Long intro", "Tempo change", "Fill", "Pickup", "Loose timing", "Check later")
LATER = "Check later"


def _lessons() -> Path:
    return E.STATE / "lessons" / "flag-as.jsonl"


def _later_file() -> Path:
    return E.STATE / "check-later.json"


def _lesson(row: dict):
    f = _lessons()
    f.parent.mkdir(parents=True, exist_ok=True)
    with E.LOCK, f.open("a") as fh:
        fh.write(json.dumps(row) + "\n")


def on_song(rel: str) -> list:
    return list(E.mark_of(E.rel_to_path(rel)).get("andy_flags") or [])


def add(rel: str, t0: float, t1: float, kind: str) -> list:
    """Flag the stretch t0..t1 s of a song. Returns the song's flags."""
    if kind not in KINDS:
        raise ValueError(f"not a flag: {kind}")
    t0, t1 = sorted((round(float(t0), 3), round(float(t1), 3)))
    song = E.rel_to_path(rel)
    row = {"t0": t0, "t1": t1, "kind": kind, "at": round(time.time())}
    flags = on_song(rel) + [row]
    E.save_mark(song, andy_flags=flags)
    _lesson(dict(row, rel=rel, beats_by=E._nb().grid_model(song)))
    if kind == LATER:
        _later_update(rel, flags)
    return flags


def remove(rel: str, i: int) -> list:
    flags = on_song(rel)
    if not 0 <= i < len(flags):
        return flags
    gone = flags.pop(i)
    E.save_mark(E.rel_to_path(rel), andy_flags=flags)
    _lesson(dict(gone, rel=rel, removed=round(time.time())))
    if gone["kind"] == LATER:
        _later_update(rel, flags)
    return flags


def _later_update(rel: str, flags: list):
    with E.LOCK:
        d = E._read(_later_file(), {})
        spots = [f for f in flags if f["kind"] == LATER]
        if spots:
            d[rel] = {"at": max(f["at"] for f in spots), "spots": [[f["t0"], f["t1"]] for f in spots]}
        else:
            d.pop(rel, None)
        E._write(_later_file(), d)


def check_later() -> list:
    """The Check later list, newest first: [{rel, name, at, spots}] (songs no longer in the library drop off)."""
    d = E._read(_later_file(), {})
    out = []
    for rel, v in d.items():
        try:
            p = E.rel_to_path(rel)
        except Exception:  # noqa: BLE001
            continue
        if p.exists():
            out.append({"rel": rel, "name": p.stem.replace(" (ful)", ""), "at": v.get("at", 0), "spots": v.get("spots", [])})
    return sorted(out, key=lambda x: -x["at"])
