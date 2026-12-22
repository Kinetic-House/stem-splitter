"""Whose part is it? Decided from each part alone (Dec 22 architecture review idea 2, Andy "explore 2" 20:49 UTC).

Each part says who made it: "by": "andy" for his, anything else is Scan's. The song-level marks "parts_by_andy"
("he has worked on this song's parts") is made at every save: true when any part is his, when he changed the parts
himself in this save (the page's "parts_mine": a part he only removed leaves no part to carry it), or when it was
already true. Before this, the page sent "parts_follow" (parts that only moved with the music stay Scan's) and the
server then kept the old song flag, so a part he named and then moved with Bar 1 before saving was saved as Scan's.

Old answers, saved before parts carried "by" (Dec 14-17): when the song flag is set and no part says who made it,
every part is his. stamped() writes that in, so every reader sees the same thing per part.

    stamped(m)              # the marks with each of his parts carrying by "andy" (a copy when it changes anything)
    is_his(p) / any_his(ps)
    save_fields(parts, before, mine)   # {"parts", "parts_by_andy"} for a save of these parts
"""
from __future__ import annotations


def is_his(p) -> bool:
    return isinstance(p, dict) and p.get("by") == "andy"


def any_his(parts) -> bool:
    return any(is_his(p) for p in parts or [])


def _old_his(m: dict) -> bool:
    """An old answer: the song flag says his, and no part says who made it."""
    ps = m.get("parts") or []
    return bool(m.get("parts_by_andy")) and bool(ps) and not any(isinstance(p, dict) and "by" in p for p in ps)


def stamped(m: dict) -> dict:
    if not m or not _old_his(m):
        return m
    return {**m, "parts": [dict(p, by="andy") if isinstance(p, dict) else p for p in m["parts"]]}


def save_fields(parts, before: dict, mine: bool = False) -> dict:
    """The parts as saved, and the song flag made from them. On an old answer the parts the page sends without "by"
    are the old ones he set (song_parts gave the page his parts), so they stay his."""
    if not isinstance(parts, list):
        return {"parts": parts}
    if _old_his(before):
        parts = [dict(p, by="andy") if isinstance(p, dict) and "by" not in p else p for p in parts]
    return {"parts": parts, "parts_by_andy": bool(any_his(parts) or mine or (before or {}).get("parts_by_andy"))}
