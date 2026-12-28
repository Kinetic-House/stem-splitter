"""Move part lines to other beats on a song Andy said yes to (Andy Dec 28, "Line up the parts": after a warp that ran ahead was
corrected, its parts sat 1-3 beats off the bar lines). Names, warp, Bar 1, tempo and Check state stay; whose part it is stays.

  python tools/move_parts.py [--write] [--url http://localhost:8770] REL OLD:NEW [OLD:NEW ...]

Dry unless --write. Refuses when a part isn't at OLD. Backs up the notebook answer, reads back, undoes itself on any surprise.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "app"), str(Path(__file__).resolve().parent)]
from put_warp import post, same  # noqa: E402

KEEP = ("drop", "locked", "confirmed", "train", "my_markers", "parts_by_andy", "part_chords", "fills", "loops", "section")


def moved(parts: list, moves: dict) -> list:
    starts = [float(p["b"]) for p in parts]
    miss = [b for b in moves if b not in starts]
    if miss:
        raise SystemExit(f"no part starts at {miss}; they start at {starts}")
    out = [dict(p, b=moves.get(float(p["b"]), p["b"])) for p in parts]
    bs = [float(p["b"]) for p in out]
    if bs != sorted(set(bs)):
        raise SystemExit(f"the parts would cross: {bs}")
    return out


def move(E, rel: str, moves: dict, save, back: Path | None) -> list:
    song = E.rel_to_path(rel)
    m0, w0 = E.mark_of(song) or {}, (E.read_asd(song) or {}).get("markers") or []
    new = moved(m0.get("parts") or [], moves)
    if m0.get("part_chords"):
        return ["the song has his own part chords; nothing done"]
    for p, q in zip(m0["parts"], new):
        print(f"  {p.get('name'):<13} {p['b']:g} -> {q['b']:g}")
    if back is None:
        return []
    back.mkdir(parents=True)
    at = E._nb().position(song)
    (back / "before.json").write_text(json.dumps({"rel": rel, "at": at, "mark": m0}, default=str))
    try:
        save(rel, {"parts": new, "draft": True, "grid_only": True})
        m1 = E.mark_of(song) or {}
        bad = [f"{k} changed: {m0.get(k)} -> {m1.get(k)}" for k in KEEP if (m0.get(k) or None) != (m1.get(k) or None)]
        if m1.get("parts") != new:
            bad.append("the parts aren't the moved ones")
        if not same((E.read_asd(song) or {}).get("markers") or [], w0):
            bad.append("the warp changed")
    except Exception as e:  # noqa: BLE001
        bad = [f"the save failed ({e})"]
    if bad and E._nb().position(song) > at:
        E._nb().undo(song, to=at, by="app")
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--url", default="http://localhost:8770")
    ap.add_argument("rel")
    ap.add_argument("moves", nargs="+")
    a = ap.parse_args()
    import engine as E
    moves = {float(x): float(y) for x, y in (m.split(":") for m in a.moves)}
    back = E.STATE / "undo" / f"move-parts-{time.strftime('%Y%m%d-%H%M%S')}" if a.write else None
    print(a.rel)
    bad = move(E, a.rel, moves, lambda r, e: post(a.url, r, e), back)
    if bad:
        raise SystemExit("STOPPED, put back as it was: " + "; ".join(bad))
    print(f"  saved and checked. Backup: {back}" if back else "  dry run, nothing saved")


if __name__ == "__main__":
    main()
