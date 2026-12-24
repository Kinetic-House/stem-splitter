"""Look up every library artist's sex on MusicBrainz once (Andy's grill Q11, vocal kind), for the overnight run.
Run with the app's python on the Mac:  python tools/singers_lookup.py [--limit N]
About 1 s per person and ~9 s per group (its members); answers kept in STATE/singers.json (app/singers.py)."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine as E  # noqa: E402
import singers  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    names = []
    for x in E.tray():
        try:
            n = singers.song_artist(E.rel_to_path(x["rel"]))
        except Exception:  # noqa: BLE001
            continue
        if n and n not in names:
            names.append(n)
    if a.limit:
        names = names[: a.limit]
    got = {"male": 0, "female": 0, None: 0}
    for i, n in enumerate(names, 1):
        s = singers.sex_of(n)
        got[s] = got.get(s, 0) + 1
        print(f"{i}/{len(names)} {n}: {s or 'unknown'}", flush=True)
    print(f"{len(names)} artists: {got['male']} male, {got['female']} female, {got[None]} unknown (pitch decides)")


if __name__ == "__main__":
    main()
