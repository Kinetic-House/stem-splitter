"""Everything Andy placed stays on its audio when the grid changes, in one place (Dec 22 architecture review idea 1).

Andy, Dec 22: "keep the parts with their audio, Bar 1 independent" (04:48 UTC), and his card at 20:32 UTC: the same
for everything he placed, on EVERY grid change (dragging Bar 1, Regrid, a set tempo, x2).

The song's marks count many things in beats from Bar 1 (1.1.1). A grid change re-counts the beats, so each of those
numbers has to be counted again at the same moment in the audio. Before this module the parts, loops and loop1/loop2
were re-counted (engine.parts_follow_audio), but these never were, so they slid off their music or dropped off:
  - his typed part chords (marks "part_chords", keyed by the part's beat; a chord whose key no longer matched a part
    was lost),
  - the Drums/Tonal/Vocals bar starts (marks "lane_cuts"[stem], and in Check "lane_draft"[stem]["cuts"]),
  - his picks and finished sections on those bars (marks drum_fix/chord_fix/vocal_fix and lane_ok, keyed by the
    block's start beat, and their drafts in lane_draft).

    fields = follow(old_map, new_map, mark, edit)   # marks to save; old/new are warpmap.WarpMap (before/after)

Pure: no files read or written, so it is tested on plain dicts (tests/test_onaudio.py). The Intro, Pickup and the
Section keep their own seconds and are counted again by engine.recount_beats / pin_marks.
"""
from __future__ import annotations

FIX_KEYS = ("drum_fix", "chord_fix", "vocal_fix")


def snap(b: float, half: bool = False) -> float:
    """Each moved start lands on the nearest beat (Andy 02:33 Dec 15); the Intro (and a start that sat on an &)
    may land on an &."""
    return float(round(b * 2) / 2) if half else float(round(b))


def _k(b) -> str:
    return f"{float(b):g}"


class Follow:
    """old beat -> the same moment in the audio -> new beat."""

    def __init__(self, old, new):
        self.old, self.new = old, new

    def raw(self, b: float) -> float:
        return float(self.new.beat(self.old.time(float(b))))

    def __call__(self, b: float) -> float:
        b = float(b)
        return snap(self.raw(b), half=abs(b - round(b)) > 1e-6)


def _starts(fields: dict, mark: dict, f: Follow) -> list[float]:
    """The parts' new starts: the ones just re-counted from the edit, else the saved ones re-counted."""
    ps = fields.get("parts")
    if ps is None:
        ps = [dict(p, b=f(p["b"])) for p in (mark.get("parts") or []) if isinstance(p, dict) and p.get("b") is not None]
    return [float(p["b"]) for p in ps]


def _onto(b_new: float, starts: list[float]) -> float:
    """A key that belonged to a part start goes to that part's new start (within half a beat)."""
    near = min(starts, key=lambda s: abs(s - b_new), default=None)
    return near if near is not None and abs(near - b_new) <= 0.5 else b_new


def _rekey(d: dict, f: Follow, starts: list[float]) -> dict:
    out = {}
    for k, v in (d or {}).items():
        try:
            out[_k(_onto(f(float(k)), starts))] = v
        except (TypeError, ValueError):
            out[k] = v
    return out


def _relist(xs, f: Follow, starts: list[float]) -> list:
    out = []
    for x in xs or []:
        try:
            nb = _onto(f(float(x)), starts)
            out.append(_k(nb) if isinstance(x, str) else nb)
        except (TypeError, ValueError):
            out.append(x)
    return out


def _recut(cuts, f: Follow):
    if not isinstance(cuts, list):
        return cuts
    return sorted(({**c, "b": f(c["b"])} if isinstance(c, dict) and c.get("b") is not None else c for c in cuts),
                  key=lambda c: float(c["b"]) if isinstance(c, dict) and c.get("b") is not None else 0.0)


def follow(old, new, mark: dict, edit: dict | None = None) -> dict:
    """Marks to save so everything stays on its audio after the grid went from `old` to `new` (WarpMaps).

    edit: the page's save. Its parts/loops carry each start's time "t" (the page has already re-counted their beats
    on screen) and loop1/loop2 come as secA_t/secB_t; those are put back by their time. Everything else that is
    counted in beats is taken from `mark` (the marks as they were counted on the old grid)."""
    edit = edit or {}
    out: dict = {}
    if new is None:
        return out
    for k in ("parts", "loops"):
        items = edit.get(k)
        if not isinstance(items, list) or not any(isinstance(q, dict) and q.get("t") is not None for q in items):
            continue
        moved = []
        for q in items:
            q = dict(q)
            t = q.pop("t", None)
            if t is not None:
                q["b"] = snap(float(new.beat(float(t))), half=q.get("name") == "Intro")  # the Intro may sit on an &
            moved.append(q)
        out[k] = sorted(moved, key=lambda q: q["b"]) if k == "parts" else moved
    for k in ("secA", "secB"):
        tt = edit.get(k + "_t")
        if isinstance(tt, list) and len(tt) == 2:
            out[k] = [snap(float(new.beat(float(tt[0])))), snap(float(new.beat(float(tt[1]))))]
    if old is None:
        return out
    f = Follow(old, new)
    for k in ("parts", "loops"):  # not in this save (a Set song, a marker moved on a song the page doesn't follow):
        if k not in edit and mark.get(k):  # the saved ones are counted on the old grid
            moved = [dict(q, b=f(q["b"]) if not (k == "parts" and q.get("name") == "Intro")
                          else snap(f.raw(q["b"]), half=True))
                     if isinstance(q, dict) and q.get("b") is not None else q for q in mark[k]]
            out[k] = sorted(moved, key=lambda q: q["b"]) if k == "parts" else moved
    for k in ("secA", "secB"):
        v = mark.get(k)
        if k not in edit and k + "_t" not in edit and isinstance(v, list) and len(v) == 2:
            out[k] = [f(v[0]), f(v[1])]
    starts = _starts(out, mark, f)
    if mark.get("part_chords"):
        out["part_chords"] = _rekey(mark["part_chords"], f, starts) or None
    for k in FIX_KEYS:
        if mark.get(k):
            out[k] = _rekey(mark[k], f, starts) or None
    if mark.get("lane_ok"):
        out["lane_ok"] = {s: _relist(v, f, starts) for s, v in mark["lane_ok"].items()}
    if mark.get("lane_cuts"):
        out["lane_cuts"] = {s: _recut(v, f) for s, v in mark["lane_cuts"].items()}
    if mark.get("lane_draft"):
        dr = {}
        for s, x in mark["lane_draft"].items():
            x = dict(x or {})
            if "cuts" in x:
                x["cuts"] = _recut(x["cuts"], f)
            if x.get("fix"):
                x["fix"] = _rekey(x["fix"], f, starts)
            if x.get("ok"):
                x["ok"] = _relist(x["ok"], f, starts)
            dr[s] = x
        out["lane_draft"] = dr
    return out
