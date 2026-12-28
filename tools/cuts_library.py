"""One pass of the live / alternate check (app/cuts.py) over the songs already in the library: new downloads and scans get
it by themselves, these came before it. It only saves marks (STATE/cuts.json); no song is touched.

    python tools/cuts_library.py OUTDIR [--write]

OUTDIR holds deezer.json from tools/cuts_try.py, so Deezer is asked only about songs it hasn't got. Without --write it only
lists what it would mark, in OUTDIR/marks.json. Songs that already have an answer are left alone.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "app"), str(Path(__file__).resolve().parent.parent)]
import cuts as K  # noqa: E402
import engine as E  # noqa: E402


def resort(rel: list | None) -> list | None:
    """Saved releases, sorted again by today's words."""
    out = []
    for secs, kind, name in rel or []:
        title, _, album = name.partition(" · ")
        if not K._OWN.search(title):
            w = K.words(title, album)
            out.append([secs, w["kind"] if w else kind, name])
    return out if rel is not None else None


def main():
    E._log = print  # keep this run out of the app's own log
    out, write = Path(sys.argv[1]), "--write" in sys.argv
    out.mkdir(parents=True, exist_ok=True)
    cf = out / "deezer.json"
    raw = json.loads(cf.read_text()) if cf.exists() else {}
    cache = {k: resort(v) for k, v in raw.items()}
    got, marks, t0 = [], [], time.time()
    songs = list(E.songs_under(""))
    for i, rel in enumerate(songs):
        p = E.rel_to_path(rel)
        try:
            if K.of(p):
                continue
            c = K.check(p, cache=cache)
        except OSError as e:
            print("unreadable", rel, e)
            continue
        got.append((p, c))
        if c["kind"]:
            marks.append({"rel": rel, **c})
        if i % 500 == 499:
            print(f"{i + 1}/{len(songs)}  {len(marks)} marks  {time.time() - t0:.0f} s", flush=True)
    (out / "marks.json").write_text(json.dumps(marks, indent=1, ensure_ascii=False))
    if write:
        K.keep_many(got)
    n = lambda k, s: sum(m["kind"] == k and m["sure"] == s for m in marks)  # noqa: E731
    print(json.dumps({"checked": len(got), "live": n("live", True), "live?": n("live", False), "alt": n("alt", True),
                      "alt?": n("alt", False), "written": write, "secs": round(time.time() - t0)}))


if __name__ == "__main__":
    main()
