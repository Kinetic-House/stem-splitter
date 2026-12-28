"""How right is the live / alternate check (app/cuts.py) on Andy's library? Read only: it changes no song and no app file.

    python tools/cuts_try.py OUTDIR [--limit N] [--no-online]

Writes OUTDIR/songs.json (each song's names, album, length, version fields, what the words and the length say) and
OUTDIR/edges.npz (start/end noise of every song the words call live plus 400 others), so the crowd rule can be set on
real songs. Songs the words call live are the answer key: the other two clues never see the words.
"""
from __future__ import annotations

import json
import random
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "app"), str(Path(__file__).resolve().parent.parent)]
import cuts as K  # noqa: E402
import engine as E  # noqa: E402
import samesong as S  # noqa: E402


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    limit = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else None
    rels = [r for r in E.songs_under("")]
    if limit:
        rels = random.Random(1).sample(rels, min(limit, len(rels)))
    cf = out / "deezer.json"
    cache = json.loads(cf.read_text()) if cf.exists() else {}
    rows, t0 = [], time.time()
    for i, rel in enumerate(rels):
        p = E.rel_to_path(rel)
        artist, title, album, tags = K.names(p)
        secs = S.length(p)
        w = K.words(title, album, tags)
        r = None if "--no-online" in sys.argv else K.releases(artist, title, cache)
        rows.append({"rel": rel, "artist": artist, "title": title, "album": album, "secs": secs, "words": w,
                     "length": K.by_length(secs, r, title), "releases": r,
                     "tags": {k: tags[k] for k in ("version", "subtitle", "releasetype", "musicbrainz_albumtype", "comment") if tags.get(k)}})
        if i % 200 == 199:
            cf.write_text(json.dumps(cache))
            (out / "songs.json").write_text(json.dumps(rows))
            print(f"{i + 1}/{len(rels)}  {time.time() - t0:.0f} s", flush=True)
    cf.write_text(json.dumps(cache))
    (out / "songs.json").write_text(json.dumps(rows))
    live = [r["rel"] for r in rows if (r["words"] or {}).get("kind") == "live"]
    rest = [r["rel"] for r in rows if not r["words"]]
    pick = live + random.Random(1).sample(rest, min(400, len(rest)))
    import numpy as np
    got = {}
    for i, rel in enumerate(pick):
        try:
            a, b = K.edges(E.rel_to_path(rel))
        except Exception as e:  # noqa: BLE001
            print("unreadable", rel, e)
            continue
        got[f"a|{rel}"], got[f"b|{rel}"] = a, b
    np.savez_compressed(out / "edges.npz", **got)
    n = lambda f: sum(1 for r in rows if f(r))  # noqa: E731
    print(json.dumps({"songs": len(rows), "words live": len(live), "words alt": n(lambda r: (r["words"] or {}).get("kind") == "alt"),
                      "length live": n(lambda r: (r["length"] or {}).get("kind") == "live"), "length alt": n(lambda r: (r["length"] or {}).get("kind") == "alt"),
                      "on Deezer": n(lambda r: r["releases"]), "secs": round(time.time() - t0)}))


if __name__ == "__main__":
    main()
