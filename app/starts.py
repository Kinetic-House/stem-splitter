"""One list of starts, shared by every parts bar (architecture idea 3, Dec 17 evening).

Full's song parts and the Drums / Tonal / Vocals bars are all the same thing: a list of starts in beats, each with a
name ("" = a blank space, nothing set there). A block runs from its start to the next start; the last one runs to the
end of the sound (or to a blank that marks where it ends). Song parts keep the name in "name", the stem bars in "n".

These rules used to be written once per bar (engine/partscore for parts, lanes.py for the stem bars, and again in the
page): now they are written once here, and the page's copy (ui/bars.js) follows the same rules.
"""
from __future__ import annotations

SAME_BEAT = 0.01  # two starts closer than this are on the same beat


def tidy(starts, key: str = "name") -> list:
    """Starts in beat order, one per beat. Where two share a beat (a blank left on a named start, Dec 15) the named
    one wins, then his over the app's, then the later one. Two blanks at the end: the first one is the end."""
    out = []
    rank = lambda r: (bool(r.get(key)), r.get("by") == "andy")  # noqa: E731
    for p in sorted([p for p in (starts or []) if p.get("b") is not None], key=lambda p: float(p["b"])):
        if out and abs(float(out[-1]["b"]) - float(p["b"])) < SAME_BEAT:
            if rank(p) >= rank(out[-1]):
                out[-1] = p
            continue
        out.append(p)
    while len(out) > 1 and not out[-1].get(key) and not out[-2].get(key):
        out.pop()
    return out


def spans(starts, end: float, key: str = "name", min_len: float = 0.0) -> list:
    """(start, b0, b1) for every named start: it runs to the next start, the last one to `end` (at least min_len)."""
    out = []
    for i, c in enumerate(starts):
        if not c.get(key):
            continue
        b0 = float(c["b"])
        b1 = float(starts[i + 1]["b"]) if i + 1 < len(starts) else max(float(end), b0 + min_len)
        if b1 > b0:
            out.append((c, b0, b1))
    return out
