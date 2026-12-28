"""Measure the songs nobody sings on, for Scan's parts there (app/nosing.py): loudness, layers and notes every quarter
second, and the chords of the Tonal stem.

    python tools/nosing_run.py --list FILE                    # one library path a line (anything after a tab is ignored)
    python tools/nosing_run.py --facts DIR --chords FILE      # songs already measured into .npz files, and their chords

Writes STATE/nosing/<key>.json only: no song, stem or notebook changes. A song that has its file is skipped, so it can
be stopped and started again. One song at a time; it stops when the Mac's free memory is under MIN_FREE %.
A song goes on the list because it has no singing; nothing here checks that.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine as E  # noqa: E402
import nosing  # noqa: E402

MIN_FREE = 25


def free_memory() -> int | None:
    """Percent of the Mac's memory that is free, None where it can't be read."""
    try:
        out = subprocess.run(["memory_pressure"], capture_output=True, text=True, timeout=20).stdout
        return int(out.rsplit(":", 1)[1].strip(" %\n"))
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return None


def measure(rel: str):
    import chords
    import parts_facts
    song = E.rel_to_path(rel)
    ton = E.stem_path(song, "ton")
    if not song.is_file() or ton is None:
        raise FileNotFoundError("no full song or no Tonal stem")
    files = {"ful": song, "drm": E.stem_path(song, "drm"), "ton": ton}
    beats = E._cached_beats(song)
    curves = parts_facts.facts({k: p for k, p in files.items() if p})
    return curves, chords.lv_segments(ton, list(beats[1]) if beats is not None else None)


def clear_gpu():
    torch = sys.modules.get("torch")
    if torch is not None and torch.backends.mps.is_available():
        torch.mps.empty_cache()


def run(rels) -> tuple[int, int]:
    done = bad = 0
    for rel in rels:
        if nosing.load(rel) is not None:
            continue
        free = free_memory()
        if free is not None and free < MIN_FREE:
            print(f"STOP: {free}% memory free", flush=True)
            break
        t = time.time()
        try:
            nosing.save(rel, *measure(rel))
            done += 1
            print(f"{done} {time.time() - t:.1f}s, {free}% free  {rel.rsplit('/', 1)[-1]}", flush=True)
        except Exception as e:  # noqa: BLE001  one unreadable song never stops the rest
            bad += 1
            print(f"skip {rel}: {type(e).__name__}: {e}", flush=True)
        clear_gpu()
    return done, bad


def from_facts(folder: Path, chords_file: Path) -> int:
    import numpy as np
    heard, n = json.loads(chords_file.read_text()), 0
    for f in sorted(folder.glob("*.npz")):
        z = np.load(f, allow_pickle=False)
        rel = json.loads(str(z["about"]))["rel"]
        if nosing.load(rel) is None and E.rel_to_path(rel).is_file():
            nosing.save(rel, {k: z[k] for k in z.files if k[:4] in ("ful_", "drm_", "ton_")}, heard.get(rel, {}).get("segments") or [])
            n += 1
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", type=Path)
    ap.add_argument("--facts", type=Path)
    ap.add_argument("--chords", type=Path)
    a = ap.parse_args(argv)
    E._nb().flush = lambda *x, **k: None  # looking songs up must not rewrite the notebook index the open app is using
    if a.facts:
        print("kept", from_facts(a.facts, a.chords), "songs measured before")
    if a.list:
        rels = [line.split("\t")[0] for line in a.list.read_text().splitlines() if line.strip()]
        print("done: %d measured, %d skipped" % run(rels))


if __name__ == "__main__":
    main()
