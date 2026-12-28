"""Can Scan tell which songs keep one steady tempo (app/steady.py)? On Andy's checked songs with hardly any drums.

Read-only: scan_score.py's rows plus the Tonal note starts the app already saved (a song without them is skipped).
Per song: how straight HIS warp is (ms off the best straight line), the fit at his Bar 1 from Scan's tempo, and whether
the straight warp lands like his (warp_score.judge).

  python tools/steady_score.py SCORE.json[.gz]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

import warp_score as W  # puts app/ on the path
import engine as E
import hits as H
import steady
import timing_board as TB
from guitar_hits_score import drums_of
from warpmap import WarpMap


def saved_notes(song: Path) -> list | None:
    """engine.stem_hits(song, "ton") from its file only: None when it isn't saved."""
    f = E.stem_path(song, "ton")
    if not f or not Path(f).exists():
        return None
    st = Path(f).stat()
    cf = E._hear()._dir().parent / "hits" / (hashlib.sha1(f"{f}|{st.st_size}|{int(st.st_mtime)}|v2".encode()).hexdigest()[:20] + ".json")
    return json.loads(cf.read_text()) if cf.exists() else None


def main():
    skipped = 0
    print("song | his off a line, median/max ms | notes on the grid (chance) | drift ms | tempo fit/his | straight like his | markers like his | called steady")
    for r in map(TB.fenced, W.load(sys.argv[1])["rows"]):
        ht, st = TB.his_tempo(r), TB.tempo_of(r["beats"])
        if r.get("his_drop") is None or not ht or not st or not H.few_drums(drums_of(r), r["beats"]) \
                or W.judge(r, W.straight(r, r["his_drop"], ht)) is None:
            continue
        notes = saved_notes(E.rel_to_path(r["rel"]))
        f = steady.fit(notes, r["his_drop"], st) if notes else None
        if not f:
            skipped += 1
            continue
        his = WarpMap(sorted((float(b), float(t)) for b, t in r["asd_markers"]))
        k = np.arange(0, np.floor(his.beat(r["dur"] - 1)) + 1)
        t = his.time(k + np.round(his.beat(r["his_drop"])))
        off = np.abs(t - np.polyval(np.polyfit(k, t, 1), k)) * 1000
        a = W.judge(r, [[0.0, f["start"]], [(r["dur"] - f["start"]) * f["bpm"] / 60, r["dur"]]])
        m = W.judge(r, W.warp(r, r["his_drop"], ht))
        print(f"{r['rel'].rsplit('/', 1)[-1][:46]:<46} | {np.median(off):4.0f}/{off.max():<5.0f} | {f['near']:.2f} ({f['chance']:.2f}) | {f['drift'] * 1000:3.0f}"
              f" | {f['bpm']:.2f}/{ht:.2f} | {'yes' if a['ok'] else 'no ':<3} {a['near']:.2f} | {'yes' if m and m['ok'] else 'no ':<3} | {'STEADY' if steady.sure(f) else ''}")
    print(f"{skipped} skipped (no saved notes, or too few)")


if __name__ == "__main__":
    main()
