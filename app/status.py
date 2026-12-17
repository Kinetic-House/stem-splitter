"""Song status on the server: the same rules as app/ui/status.js statusOf(), so the Tests panel's "N of M done" and
Check's next song agree (Dec 17 architecture review idea 3). Keep the two in step: tests/test_status.py runs both on
the same table of songs and fails if they differ.

x: the song's run-list (tray) row or None; rec: its Learn record (train.json) or {}; check: first song of its kind.
"""
from __future__ import annotations

import re

_DAMAGED = re.compile(r"damaged|can't decode|can't read")


def pile_of(x: dict | None) -> str | None:
    if x and x.get("st") == "done" and not x.get("reviewed") and not x.get("set"):  # set = Set button pressed (audit Dec 17b)
        return x.get("pile") or ("check" if x.get("flags") else "easy")
    return None


def damaged(x: dict | None) -> bool:
    return bool(x and x.get("st") == "failed" and any(_DAMAGED.search(f) for f in x.get("flags") or []))


def status_of(x: dict | None, rec: dict | None = None, check: bool = False) -> dict:
    rec = rec or {}
    if not x or x.get("st") in ("waiting", "queued"):
        state = "waiting"
    elif x.get("st") == "running":
        state = "running"
    elif damaged(x):
        state = "damaged"
    elif x.get("st") == "failed":
        state = "failed"
    else:
        pl = pile_of(x)
        state = "nobeat" if pl == "nobeat" else ("easy" if pl == "easy" else "answer") if pl else "ready"
    if state in ("waiting", "running"):
        stage = "listen"
    elif state in ("failed", "damaged", "nobeat"):
        stage = "problems"
    elif check:
        stage = "check"
    elif state in ("easy", "answer"):
        stage = state
    elif x.get("fills_open"):
        stage = "fills"
    else:
        stage = "ready"
    if stage in ("listen", "problems"):
        step = stage
    elif rec.get("left_open") or stage in ("check", "answer", "fills", "easy") or (rec.get("added") and not rec.get("confirmed_at")):
        step = "answer"
    else:
        step = "ready"
    exported = bool(x and x.get("exported"))
    learned = step == "ready"
    return {
        "state": state, "stage": stage, "step": step, "exported": exported, "learned": learned,
        "finished": learned or exported,
        "toExport": bool(x and x.get("st") == "done") and not exported and stage == "ready" and step == "ready",
        "problem": state if state in ("failed", "damaged", "nobeat") else None,
        "leftOpen": bool(rec.get("left_open")),
    }
