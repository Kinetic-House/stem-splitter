"""The songs that teach the parts AI: Andy's ticked ones, with his parts and grid (reads only; run on the Mac with the app's python).

    songs.py [--round "Set songs: sections"] [--old "Your parts, with singing"] [--also rels.txt] --out songs.json

--also: more songs to teach with that are not in the round, one library path a line (songs he set and said to use).

One row a song: key, path, title (copies of a song share it, so they stay on one side of the test), parts [{b, name}], markers
[[beat, s]], beats (Scan's saved beat list), dur. Parts past the end of the file are left out; a song with no parts or no saved
warp too, and it says so.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--round", default="Set songs: sections")
    ap.add_argument("--old", default="Your parts, with singing")
    ap.add_argument("--also", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import engine as E
    import nosing
    import soundfile as sf
    import testruns
    from score_ticked import title
    from warpmap import WarpMap
    runs = testruns._read()["runs"]
    run = next(r for r in reversed(runs) if r["name"] == a.round)
    old = {r for x in runs if x["name"] == a.old for r in x["rels"]}
    seen, out = set(run.get("seen") or []), []
    more = [x for x in Path(a.also).read_text().splitlines() if x.strip()] if a.also else []
    for rel in list(dict.fromkeys([r for r in run["rels"] if r in seen] + more)):
        p = E.rel_to_path(rel)
        m = E.mark_of(p) or {}
        mk = (E.read_asd(p) or {}).get("markers") or []
        i = sf.info(str(p))
        dur = i.frames / i.samplerate
        if len(mk) < 2 or not any(x.get("name") for x in m.get("parts") or []):
            print("LEFT OUT", rel, "| no saved warp" if len(mk) < 2 else "| no parts")
            continue
        end = float(WarpMap(mk).beat(dur))
        g = E._cached_beats(p)
        out.append({"key": hashlib.sha1(rel.encode()).hexdigest()[:12], "rel": rel, "path": str(p), "title": title(rel), "round26": rel in old, "also": rel in more,
                    "unsung": nosing.load(rel) is not None, "dur": dur, "markers": [[float(x), float(y)] for x, y in mk],
                    "beats": [round(float(t), 3) for t in g[0]] if g else [],
                    "parts": [{"b": float(x["b"]), "name": x.get("name")} for x in sorted(m["parts"], key=lambda x: x["b"]) if x["b"] < end - 0.01]})
    Path(a.out).write_text(json.dumps(out))
    print(len(out), "songs,", sum(len(s["parts"]) for s in out), "parts,", round(sum(s["dur"] for s in out) / 60), "min of music")


if __name__ == "__main__":
    main()
