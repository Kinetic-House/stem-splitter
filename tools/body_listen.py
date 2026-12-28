"""Count the 1 from the body of the song (thread "Improve tempo, Bar 1 and grid accuracy", Dec 28).

Andy's notes on the songs where every listener put the 1 on the same wrong beat all song: they start on a pickup or an
intro of an odd length (6 counts on My Journey, 5 on All Right Now, 7 before the 1 on Soul Divine). The listener counts
in 4s from the first beat and never re-counts, so a 6-count pickup leaves it half a bar off to the end. This asks the
same listener (Scan's own md_beat_this, 1 model) to hear the song WITHOUT its start, twice:

  from1   from where Scan's Bar 1 rule says the song proper starts (skipped when that is the first beat anyway)
  mid     from 40% into the song, where nearly every song is in its groove

Each answer is stitched after Scan's own beats up to the cut, so the scoreboard reads it like any listener. Read-only:
the cut is a temporary WAV that is deleted, nothing about a song is saved; one JSON written after every song.

  python tools/body_listen.py SET.json SCORE.json [--out body.json]
"""
import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

MID = 0.40  # where the "mid" listen starts, as a share of the song
MIN_CUT = 2.0  # a cut closer than this to the first beat hears the same song again


def stitch(beats, cut: float, b2, d2) -> tuple[list, list]:
    """Scan's beats before the cut, then the cut's own beats and 1s (already in song time)."""
    b = np.asarray(beats, float)
    b2, d2 = np.asarray(b2, float), np.asarray(d2, float)
    first = float(b2[0]) if len(b2) else cut
    head = b[b < first - 0.05]
    return np.concatenate([head, b2]).round(4).tolist(), d2.round(4).tolist()


def hear_from(fn, song: Path, start: float):
    """The listener's (beats, downs) for the song from `start` seconds on, in song time."""
    import soundfile as sf
    info = sf.info(str(song))
    y, sr = sf.read(str(song), start=int(start * info.samplerate), dtype="float32", always_2d=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=True) as f:
        sf.write(f.name, y, sr, subtype="PCM_16")
        b, d = fn(f.name)
    return np.asarray(b, float) + start, np.asarray(d, float) + start


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("set")
    ap.add_argument("score")
    ap.add_argument("--out", default=str(Path.home() / "Documents/Stem Extractor/scan-improve/stem-listen/body.json"))
    a = ap.parse_args()
    import engine as E
    import torch
    from md_beat_this.inference import File2Beats as MD
    dev = "mps" if torch.backends.mps.is_available() else "cuda" if torch.cuda.is_available() else "cpu"
    fn = MD(checkpoint_path="run1", device=dev, steps=8, snippets=True, num_models=1)
    rels = json.loads(Path(a.set).read_text())
    rows = {r["rel"]: r for r in json.loads(Path(a.score).read_text())["rows"]}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = json.loads(out.read_text()) if out.exists() else {}
    t_all = time.time()
    for i, rel in enumerate(rels, 1):
        row = rows.get(rel)
        if rel in done or not row or len(row.get("beats") or []) < 8:
            continue
        song, rec = E.rel_to_path(rel), {}
        beats = row["beats"]
        cuts = {"mid": round(MID * float(row.get("dur") or beats[-1]), 2)}
        one = row.get("scan_bar1_now")
        if one is not None and one - beats[0] >= MIN_CUT:
            cuts["from1"] = round(float(one) - 0.25, 2)  # a quarter second early, so the 1 itself is heard
        for name, cut in cuts.items():
            t0 = time.time()
            try:
                b2, d2 = hear_from(fn, song, cut)
                b, d = stitch(beats, cut, b2, d2)
                rec[name] = {"beats": b, "downs": d, "bar1": d[0] if d else None, "cut": cut,
                             "secs": round(time.time() - t0, 1)}
            except Exception as e:  # noqa: BLE001
                rec[f"{name}_error"] = str(e)[:200]
        done[rel] = rec
        tmp = out.with_suffix(".tmp")
        tmp.write_text(json.dumps(done))
        tmp.replace(out)
        print(f"{i:3d}/{len(rels)} {time.time() - t_all:5.0f}s {Path(rel).name}  "
              + " ".join(f"{k}={v['secs']}s" for k, v in rec.items() if isinstance(v, dict)), flush=True)
    print(f"done -> {out}")


if __name__ == "__main__":
    main()
