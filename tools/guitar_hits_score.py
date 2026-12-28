"""Do more Tonal hits help the songs with no drums? (hits.tonal_rule; Andy Dec 28, Flawed Mangoes - Obsession.)

Read-only: uses scan_score.py's rows and the note starts already saved for each Tonal stem; a song whose notes aren't
saved is skipped, nothing is listened to. For each way of picking hits, on Andy's checked songs:
  reach   share of HIS beats with a hit within 30 ms (what he can snap a marker to)
  gap     longest stretch of the song with no hit (s)
  markers the warp Scan would set at his tempo and Bar 1, against his (warp_score.judge)
  bar1    Scan's Bar 1 within 50 ms of his

  python tools/guitar_hits_score.py SCORE.json[.gz] [--out OUT.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

import warp_score as W  # puts app/ on the path
import engine as E
import hits as H
import timing_board as TB
from warpmap import WarpMap

WAYS = {"today": None, "beats": (0.06, False), "beats 40 ms": (0.04, False), "beats + ands": (0.06, True)}


def saved_notes(song: Path) -> list | None:
    """engine.stem_hits(song, "ton") from its file only: None when it isn't saved."""
    f = E.stem_path(song, "ton")
    if not f or "Silent stems" in str(f.parent) or not Path(f).exists():
        return None
    st = Path(f).stat()
    key = f"{f}|{st.st_size}|{int(st.st_mtime)}|v2"
    cf = E._hear()._dir().parent / "hits" / (hashlib.sha1(key.encode()).hexdigest()[:20] + ".json")
    return json.loads(cf.read_text()) if cf.exists() else None


def picked(row: dict, notes: list, way, spans) -> list:
    """The band's hits (Full) with `way` filling the stretches where no drums play."""
    now = row.get("band_hits") or []
    if way is None:
        return now
    quiet = lambda t: any(a <= t < z for a, z in spans)  # noqa: E731
    more = H.tonal_rule([t for t in now if quiet(t)], [t for t in notes if quiet(t)],
                        [b for b in row["beats"] if quiet(b)], *way)
    return sorted(set(now) | set(more))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("score")
    ap.add_argument("--out")
    a = ap.parse_args()
    got, skipped = [], []
    for r in map(TB.fenced, W.load(a.score)["rows"]):
        ht = TB.his_tempo(r)
        if r.get("his_drop") is None or not ht or W.judge(r, W.straight(r, r["his_drop"], ht)) is None:
            continue
        song = E.rel_to_path(r["rel"])
        nodrums = not E.drum_stem(song)
        spans = [(0.0, r["dur"])] if nodrums else H.drumless_spans(r.get("drm_hits") or [], r["dur"])
        if not nodrums and sum(z - s for s, z in spans) < 8:
            continue  # drums all the way: nothing changes
        notes = saved_notes(song)
        if notes is None:
            skipped.append(r["rel"])
            continue
        his = WarpMap(sorted((float(b), float(t)) for b, t in r["asd_markers"]))
        k = np.arange(0, np.floor(his.beat(r["dur"] - 1)) + 1)
        t = his.time(k + np.round(his.beat(r["his_drop"])))
        inq = np.array([any(s <= x < z for s, z in spans) for x in t])
        st = TB.tempo_of(r["beats"])
        x = {"rel": r["rel"], "nodrums": nodrums, "tempo_ok": bool(st and abs(st / ht - 1) <= TB.TEMPO_TOL), "ways": {}}
        for name, way in WAYS.items():
            h = np.asarray(picked(r, notes, way, spans), float)
            near = np.array([len(h) > 0 and np.abs(h - b).min() <= 0.03 for b in t])
            edge = np.r_[0, h, r["dur"]]
            b1 = E.scan_bar1(song, r["beats"], r["downs"], firsts=dict(r.get("firsts") or {}), hits=list(h) or None)
            x["ways"][name] = {"n": len(h), "reach": float(near[inq].mean()) if inq.any() else None,
                               "gap": float(np.diff(edge).max()),
                               "markers": W.judge(r, W.warp({**r, "band_hits": list(h)}, r["his_drop"], ht)),
                               "bar1": b1, "bar1_ok": b1 is not None and abs(b1 - r["his_drop"]) <= 0.05}
        got.append(x)
    print(f"{len(got)} songs, {len(skipped)} skipped (notes not saved)")
    for label, rows in (("no drums", [x for x in got if x["nodrums"]]), ("drums part of the song", [x for x in got if not x["nodrums"]])):
        print(f"\n{label}: {len(rows)} songs, {sum(x['tempo_ok'] for x in rows)} at his tempo")
        for name in WAYS:
            q = [x["ways"][name] for x in rows]
            if not q:
                continue
            f = [x["ways"][name]["markers"] for x in rows if x["tempo_ok"] and x["ways"][name]["markers"]]
            print(f"  {name:<13} hits {np.median([y['n'] for y in q]):5.0f} | reach {100 * np.mean([y['reach'] for y in q if y['reach'] is not None]):3.0f}%"
                  f" | gap {np.median([y['gap'] for y in q]):5.1f} s | markers {sum(m['ok'] for m in f)}/{len(f)} near {100 * np.mean([m['near'] for m in f] or [0]):3.0f}%"
                  f" | bar1 {sum(y['bar1_ok'] for y in q)}/{len(q)}")
        for name in list(WAYS)[1:]:
            for what in ("bar1_ok", "markers"):
                ok = lambda y: y[what] if what == "bar1_ok" else bool(y[what] and y[what]["ok"])  # noqa: E731
                up = [x["rel"].rsplit("/", 1)[-1] for x in rows if ok(x["ways"][name]) and not ok(x["ways"]["today"])]
                dn = [x["rel"].rsplit("/", 1)[-1] for x in rows if not ok(x["ways"][name]) and ok(x["ways"]["today"])]
                if up or dn:
                    print(f"  {name}, {what}: gained {up} lost {dn}")
    if a.out:
        Path(a.out).write_text(json.dumps(got, indent=1))


if __name__ == "__main__":
    main()
