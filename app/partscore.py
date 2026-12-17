"""Scan's guessed parts vs Andy's parts: one rule for "did Scan get this part right?" (Dec 17 architecture review idea 1).

Every place that judges parts asks here: the Results view and the rack pads' orange/green edges (through
lanes.song_score), the Scores panel (scoreboard), the test-run "songs right" count (train) and earn.

The rule, in Andy's words:
- Only the parts he marked count (Dec 15 06:55). Blank spaces, Scan's parts he left alone, and anything before his
  first part are "not important": a guess there is neither right nor wrong.
- A part is right when Scan guessed the same name on the same beat (within a quarter beat).
- Same beat, other name = renamed; same name or not, up to 2 bars away = moved; nothing near = added. All "you fixed it".
- A part Scan guessed that he took out counts as a miss too (Andy 19:19 Dec 17).
- Old endings (Andy 16:02 Dec 17): songs whose parts he set before Outro came back that end on a Chorus or
  Instrumental: that last part may really be an Outro, so it counts neither way, and Scan's guesses there don't count.

Pure: no audio, no notebook. for_song() is the one helper that reads a song's notebook.
"""
from __future__ import annotations

# Local Mac time Outro came back (PR 210). Parts he set before it may end on a Chorus that is really an Outro.
OUTRO_BACK = "2026-12-17 12:00:00"
NEAR = 0.25   # beats: "on the same beat"
MOVED = 8.0   # beats: up to 2 bars away is "moved", further is "added"
OLD_END_NAMES = ("Chorus", "Instrumental")


def dedupe_parts(parts) -> list:
    """Parts in beat order, one per beat: where two share a beat (a blank left on a named part's start, Dec 15),
    a named one wins over a blank, then his over the app's, then the later one."""
    out = []
    for p in sorted([p for p in (parts or []) if p.get("b") is not None], key=lambda p: float(p["b"])):
        if out and abs(float(out[-1]["b"]) - float(p["b"])) < 0.01:
            q = out[-1]
            rank = lambda r: (bool(r.get("name")), r.get("by") == "andy")  # noqa: E731
            if rank(p) >= rank(q):
                out[-1] = p
            continue
        out.append(p)
    return out


def parts_marked(parts) -> tuple:
    """(his parts, spans that don't count). His = named parts he set (by "andy"; old answers saved before parts
    carried "by" count whole). Blank spaces, the app's parts he left alone, and anything before his first part
    are skipped."""
    ps = dedupe_parts(parts)
    old = not any("by" in p for p in ps)
    mine = lambda p: bool(p.get("name")) and (old or p.get("by") == "andy")  # noqa: E731
    his = [{"b": float(p["b"]), "name": p["name"]} for p in ps if mine(p)]
    skip = [(-1e9, float(his[0]["b"]) if his else 1e9)]
    for i, p in enumerate(ps):
        if not mine(p):
            skip.append((float(p["b"]), float(ps[i + 1]["b"]) if i + 1 < len(ps) else 1e9))
    return his, skip


def in_skip(b: float, skip) -> bool:
    return any(a - 0.01 <= float(b) < z - 0.01 for a, z in skip)


def set_before_outro(history) -> bool:
    """True when he last changed the song's parts before Outro came back (or the history doesn't say)."""
    at = [str(e.get("at") or "") for e in history or [] if e.get("by") == "andy"
          and ("parts" in (e.get("new_keys") or []) or "parts" in (e.get("was") or {}))]
    return not (at and max(at) >= OUTRO_BACK)


def marked(parts, old_ending: bool = False) -> tuple:
    """(his parts, skip spans, the old ending he left out or None): parts_marked plus the old-ending rule."""
    his, skip = parts_marked(parts)
    if old_ending and his and his[-1]["name"] in OLD_END_NAMES:
        return his[:-1], list(skip) + [(his[-1]["b"], 1e9)], his[-1]
    return his, skip, None


def _bar(b: float, bar: float) -> int:
    return int(b // bar) + 1


def match(his: list, skip: list, guess, bar: float = 4.0) -> list:
    """One box per part he marked and per part Scan guessed that he took out, in beat order.
    Box: {b, s: ok|fix, kind: ok|renamed|moved|added|extra, name (his), scan (Scan's name or None), d (beats), tip}."""
    g = sorted([{"b": float(q["b"]), "name": q.get("name")} for q in (guess or []) if q.get("b") is not None and not in_skip(q["b"], skip)],
               key=lambda q: q["b"])
    # pair each of his parts with the nearest guess still free, closest pairs first, same name breaking ties
    pairs = sorted(((abs(q["b"] - p["b"]), q["name"] != p["name"], i, j) for i, p in enumerate(his) for j, q in enumerate(g)
                    if abs(q["b"] - p["b"]) <= MOVED))
    got, used = {}, set()
    for _, _, i, j in pairs:
        if i not in got and j not in used:
            got[i] = j
            used.add(j)
    boxes = []
    for i, p in enumerate(his):
        q = g[got[i]] if i in got else None
        d = abs(q["b"] - p["b"]) if q else None
        where = f"bar {_bar(p['b'], bar)}"
        if q and d <= NEAR and q["name"] == p["name"]:
            kind, tip = "ok", f"{p['name']} · {where}"
        elif q and d <= NEAR:
            kind, tip = "renamed", f"Bar {_bar(p['b'], bar)}: {q['name'] or 'part'} → {p['name']}"
        elif q:
            kind, tip = "moved", f"{p['name']}: moved bar {_bar(q['b'], bar)} → {_bar(p['b'], bar)}"
        else:
            kind, tip = "added", f"{p['name']}: added at {where}"
        boxes.append({"b": p["b"], "s": "ok" if kind == "ok" else "fix", "kind": kind, "name": p["name"],
                      "scan": q["name"] if q else None, "d": d, "tip": tip})
    for j, q in enumerate(g):
        if j not in used:
            boxes.append({"b": q["b"], "s": "fix", "kind": "extra", "name": None, "scan": q["name"], "d": None,
                          "tip": f"Bar {_bar(q['b'], bar)}: Scan added {('a ' + q['name']) if q['name'] else 'a part'}, you took it out"})
    return sorted(boxes, key=lambda x: x["b"])


def compare(parts, guess, old_ending: bool = False, bar: float = 4.0) -> dict:
    """Scan's guessed parts vs his parts.
    parts: his parts as saved or being edited ([{b, name, by}]); guess: Scan's ([{b, name}]);
    old_ending: the song's parts were set before Outro came back (set_before_outro).
    Returns {boxes (match + a grey "todo" box for a left-out old ending), right, of, all_right}."""
    his, skip, end = marked(parts, old_ending)
    boxes = match(his, skip, guess, bar)
    if end:
        boxes.append({"b": end["b"], "s": "todo", "kind": "old_end", "name": end["name"], "scan": None, "d": None,
                      "tip": f"{end['name']} · bar {_bar(end['b'], bar)}: may be an Outro, not counted"})
    right = sum(b["s"] == "ok" for b in boxes)
    fixed = sum(b["s"] == "fix" for b in boxes)
    return {"boxes": boxes, "right": right, "of": right + fixed, "all_right": fixed == 0}


def for_song(song, parts=None, guess=None) -> dict:
    """compare() for one song from its notebook: his saved parts (or the ones being edited) vs Scan's guess."""
    import engine as E
    m = E.mark_of(song)
    if parts is None:
        parts = m.get("parts") or []
    if guess is None:
        guess = (m.get("app_guess") or {}).get("parts") or []
    return compare(parts, guess, set_before_outro(E._nb().history(song)), E.bar_len(song))
