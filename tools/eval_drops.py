"""Compare the Drop finder's variants with Andy's Drops on a folder (read-only).

usage: python tools/eval_drops.py "<folder>"   (run from the repo root, warp venv)
Truths (Andy 2026-12-12): confirmed Drops from the first 10-song run plus his 05:58 notes."""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

TRUTH = {"Love and Happiness": 35.16, "Crosscut Saw": 0.74, "Nothing Is Everlasting": 0.90,
         "That's the Way I Like It": 1.16, "Can't Get Enough": 39.37, "Dr. Feelgood": 1.32,
         "Every Day I Have the Blues": 1.64, "Sweet Little Angel": 1.06}
folder = Path(sys.argv[1])
songs = sorted(p for p in folder.iterdir() if p.suffix.lower() in (".flac", ".wav") and not p.name.startswith("._")
               and not any(p.stem.endswith(f"({t})") for t in ("drm", "ton", "vox", "fill", "tonA", "tonB", "perc")))
rows = []
for s in songs:
    try:
        b, d, _ = E.beats_for(s)
    except Exception as e:  # noqa: BLE001
        print(s.name, "beats:", e); continue
    drm = E.stem_path(s, "drm")
    aps = E._aps()
    first = aps.stem_first_sound(drm, s, -20.0) if drm else None
    truth = next((v for k, v in TRUTH.items() if k.lower() in s.name.lower()), "?")
    out = []
    for cp in (False, True):
        E.DROP_CHORD_PHASE = cp
        t, how, flat = E.suggest_drop(s, b, d)
        out.append(f"{'G+chords' if cp else 'G'}={t:6.2f}")
    out.append(f"chord-phase={E._chord_phase(s, b)} downs-phase={[int(abs(b - x).argmin()) % 4 for x in d[:3]]}")
    print(f"{s.name[:44]:44s} truth={truth} drm1st={first} | " + " ".join(out))
