"""Build STATE/chordonomicon.json from the Spotify/Chordonomicon match list (Andy 00:13 UTC Dec 17).

The match list (spotify-chordonomicon-matches-*.csv, made in thread "Match my songs to Chordonomicon via Spotify")
has one row per library file: the Spotify ID whose preview lined up best with the file, a verdict, and that song's
Chordonomicon chords. Only "same recording" verdicts are kept; Scan then reads those songs' chords favouring the chart
(app/chords.py read_with_chart). Chordonomicon is CC BY-NC 4.0 (Kantarelis et al. 2024).

    python3 tools/chordonomicon/import_matches.py matches.csv [state_dir]
"""
import csv
import json
import os
import sys
from pathlib import Path

KEEP = {"same recording", "same recording, other master"}


def main(src: str, state: str | None = None) -> int:
    state_dir = Path(state or os.environ.get("STEMAPP_STATE", Path.home() / "Documents" / "Stem Extractor" / "state" / "app"))
    out = {}
    for r in csv.DictReader(open(src, newline="", encoding="utf-8")):
        if r.get("verdict") in KEEP and r.get("chords"):
            out[r["file"]] = {"chords": r["chords"], "spotify_id": r["spotify_id"], "verdict": r["verdict"],
                              "score": float(r["score"]), "chordonomicon_id": r.get("chordonomicon_id")}
    state_dir.mkdir(parents=True, exist_ok=True)
    tmp = state_dir / "chordonomicon.json.tmp"
    tmp.write_text(json.dumps(out, indent=0))
    tmp.replace(state_dir / "chordonomicon.json")
    print(f"{len(out)} songs with a chart -> {state_dir / 'chordonomicon.json'}")
    return len(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
