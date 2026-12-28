"""Where does a saved warp lose count of the beats? (Andy Dec 28: Obsession and Landslide were "off later"; the old Q walked
from hit to hit and could gain or lose half a beat, or a whole one, between his markers.)

Read-only. Compares the song's saved warp with the beats Scan's listener first heard: both start together on Bar 1, and where
the warp is a half beat or more away from the listener's count for 4+ beats, that stretch is printed. The listener can slip
too, so each stretch says who jumped there: the side whose tempo leaves the song's own by 8% or more. --fix also prints the
warp Scan would set from the listener's beats (scanwarp) at his Bar 1 and tempo; nothing is saved.

  python tools/warp_slips.py [--run ID] [--fix] [--out OUT.json] [REL ...]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from warpmap import WarpMap  # noqa: E402

JUMP = 0.08


def at_his_level(beats, bpm: float) -> np.ndarray:
    """The listener's beats split or merged to the tempo he counts in (x2, /2, x3/2 ...)."""
    b = np.asarray(beats, float)
    r = bpm * float(np.median(np.diff(b))) / 60  # his beats per listener beat
    q = min((0.5, 2 / 3, 0.75, 1, 4 / 3, 1.5, 2, 3), key=lambda x: abs(np.log(r / x)))
    if q == 1:
        return b
    n = np.arange(0, (len(b) - 1) * q + 1e-6)
    return np.interp(n / q, np.arange(len(b)), b)


def slips(markers, beats, bar1: float, dur: float, bpm: float) -> list:
    """[{from, to, beats: how far the warp's count is ahead (+) or behind (-), who}] of every stretch that is off."""
    his = WarpMap(sorted((float(b), float(t)) for b, t in markers))
    b = at_his_level(beats, bpm)
    k = np.arange(0, np.floor(his.beat(min(dur, b[-1]))) + 1)
    t = his.time(k + np.round(his.beat(bar1)))
    pos = np.interp(t, b, np.arange(len(b)))
    off = k - (pos - pos[0])
    off -= float(np.median(off[:min(8, len(off))]))  # a Bar 1 a little off the listener's beat isn't a slip
    main = 60 / float(np.median(np.diff(t)))
    # smoothed tempo of each side, over 4 beats
    def pace(x):
        g = np.diff(x)
        return 60 / np.convolve(np.pad(g, (2, 1), "edge"), np.ones(4) / 4, "valid") if len(g) >= 4 else np.full(len(x), main)
    ph, pl = pace(t), pace(b)
    state = np.where(np.abs(off - np.round(off)) <= 0.3, np.round(off), np.round(off * 2) / 2)
    out, i = [], 0
    while i < len(k):
        j = i
        while j + 1 < len(k) and state[j + 1] == state[i]:
            j += 1
        if state[i] and j - i + 1 >= 4:
            lo, hi = max(0, i - 12), min(len(k) - 1, i + 2)
            a, z = np.searchsorted(b, [t[lo], t[hi]])
            hj = float(np.max(np.abs(ph[lo:hi] / main - 1), initial=0))
            lj = float(np.max(np.abs(pl[a:min(z, len(pl))] / main - 1), initial=0))
            who = "warp" if hj >= JUMP > lj else "listener" if lj >= JUMP > hj else "both" if min(hj, lj) >= JUMP else "drift"
            out.append({"from": round(float(t[i]), 1), "to": round(float(t[j]), 1), "beats": float(state[i]), "who": who})
        i = j + 1
    return out


def ms(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", type=int)
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("rels", nargs="*")
    a = ap.parse_args()
    import engine as E
    import hits as H
    import notebook as nb
    import scanwarp
    import soundfile as sf
    from scan_score import scan_grid
    rels = list(a.rels)
    if a.run:
        import testruns
        rels += next(r for r in testruns._read()["runs"] if r["id"] == a.run)["rels"]
    got = []
    for rel in rels:
        song = E.rel_to_path(rel)
        if not song.exists():
            print(f"{rel}: gone")
            continue
        m, mk, g = E.mark_of(song) or {}, (E.read_asd(song) or {}).get("markers") or [], scan_grid(nb, song)
        if len(mk) < 2 or g is None or m.get("drop") is None:
            print(f"{song.name}: no warp, Bar 1 or listener's beats")
            continue
        dur, bar1 = sf.info(str(song)).duration, float(m["drop"])
        cur = nb.grid(song)
        bpm = (E.andy_tempo(cur[2]) if cur is not None else None) or 60 / float(np.median(np.diff(g[0])))
        s = slips(mk, g[0], bar1, dur, bpm)
        d = np.diff(g[0])
        row = {"rel": rel, "bpm": bpm, "bar1": bar1, "markers": len(mk), "loose": bool(E.loose_song(song, g[0])),
               "wander": round(float(np.std(d) / np.median(d)), 3), "slips": s}
        print(f"\n{song.name}: {bpm:.2f} BPM, Bar 1 {ms(bar1)}, {len(mk)} markers, listener's beats spread {100 * row['wander']:.0f}%"
              + (" (loose)" if row["loose"] else ""))
        print("   no slip" if not s else "\n".join(f"   {ms(x['from'])}-{ms(x['to'])}  {x['beats']:+.1f} beats  ({x['who']} jumped)" for x in s))
        if a.fix:
            b = at_his_level(g[0], bpm)
            h = H.song_hits(song, g[0], g[1])
            row["fix"] = scanwarp.markers(b, h, bar1, dur, bpm, loose=row["loose"])
            row["fix_on_hits"] = round(scanwarp.on_hits(b, {"ful": h.get("clear", h["ful"])}, bar1), 2)
            row["was"] = [[float(x), float(y)] for x, y in mk]
            left = slips(row["fix"], g[0], bar1, dur, bpm)
            print(f"   from the listener's beats: {len(row['fix'])} markers, {row['fix_on_hits']:.0%} of beats on a clear hit, {len(left)} slips left")
        got.append(row)
    if a.out:
        Path(a.out).write_text(json.dumps(got, indent=1))


if __name__ == "__main__":
    main()
