"""Listen to each stem by itself (Andy "go", 23:08 UTC Dec 27: "a smaller set of songs" first).

For each song of a frozen set (tools/timing_board.py --freeze), the app's beat listener (md_beat_this) hears the Drums
stem, the Tonal stem and the full song, each with NO rules after it (no feel step, no half-speed fill, no 3s step), and
Scan's Bar 1 rule is asked where Bar 1 would go on each. The scoreboard then tells whether a stem, or the three
voting, beats today's Scan on soft-drum and no-drum songs, and whether the rules after the listener help or hurt.

Read-only: nothing about a song is saved; one JSON file is written, after every song (run it again to carry on).

  python tools/stem_listen.py SET.json SCORE.json [--out stem-listen.json]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set")
    ap.add_argument("score")
    ap.add_argument("--out", default=str(Path.home() / "Documents/Stem Extractor/scan-improve/stem-listen/stem-listen.json"))
    a = ap.parse_args()
    import engine as E
    import format_proof as fp
    rels = json.loads(Path(a.set).read_text())
    rows = {r["rel"]: r for r in json.loads(Path(a.score).read_text())["rows"]}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(out.read_text()) if out.exists() else {}
    bt = fp._beat_this()
    t_all = time.time()
    for i, rel in enumerate(rels, 1):
        if rel in done:
            continue
        song = E.rel_to_path(rel)
        row = rows.get(rel) or {}
        rec: dict = {"model": fp.BEAT_MODEL}
        try:
            fd = E.drum_stem(song)
            td = (row.get("firsts") or {}).get("drm")
            rec["spill"] = bool(fd and td is not None and E.drums_spill(song, float(td)))
        except Exception as e:  # noqa: BLE001
            rec["spill_error"] = str(e)[:200]
        for src, f in (("ful_raw", song), ("drm", E.drum_stem(song)), ("ton", E.stem_path(song, "ton"))):
            if not f or not Path(f).exists() or "Silent stems" in str(Path(f).parent):
                continue
            t0 = time.time()
            try:
                b, d = bt(str(f))
                b, d = np.asarray(b, float), np.asarray(d, float)
                one = None
                if len(b) > 4:
                    try:  # today's Bar 1 rule on this listener's 1s
                        one = E.scan_bar1(song, b, d, hits=row.get("band_hits") or None)
                    except Exception as e:  # noqa: BLE001
                        rec[f"{src}_bar1_error"] = str(e)[:200]
                rec[src] = {"beats": [round(float(x), 4) for x in b], "downs": [round(float(x), 4) for x in d],
                            "bar1": None if one is None else round(float(one), 4), "secs": round(time.time() - t0, 1)}
            except Exception as e:  # noqa: BLE001
                rec[f"{src}_error"] = str(e)[:200]
        done[rel] = rec
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(done))
        tmp.replace(out)
        print(f"{i:3d}/{len(rels)} {time.time() - t_all:5.0f}s {Path(rel).name}  "
              + " ".join(f"{k}={len(v['beats'])}" for k, v in rec.items() if isinstance(v, dict)), flush=True)
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
