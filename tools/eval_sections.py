"""Section finder vs Andy's Sections (read-only). usage: python tools/eval_sections.py "<folder>"
Uses each song's saved Drop (marks) and Andy's truths in tools/data/app-test-20-truths.json (seconds)."""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

T = json.loads((Path(__file__).parent / "data" / "app-test-20-truths.json").read_text())
folder = Path(sys.argv[1])
marks = E.load_marks(folder)
for s in sorted(p for p in folder.iterdir() if p.name.endswith("(ful).flac") and not p.name.startswith("._")):
    m = marks.get(s.stem) or {}
    tr = T.get(s.name, {})
    drop = tr.get("drop", m.get("drop"))
    if drop is None:
        continue
    b, d, _ = E.beats_for(s)
    t0 = time.time()
    res = {}
    for v in ("off", "stems", "stems+chords"):
        E.SECTION_BAND = v
        res[v] = E.find_section(s, b, d, float(drop))
    sec = res["stems"]
    spb = 60 / 100
    try:
        import numpy as np
        spb = float(np.median(np.diff(b)))
    except Exception:  # noqa: BLE001
        pass
    want = tr.get("section")
    diff = f"{(sec - want) / spb / 4:+.1f} bars" if sec is not None and want is not None else ""
    bar = lambda x: "-" if x is None else f"{(x - float(drop)) / spb / 4 + 1:.1f}"  # noqa: E731
    print(f"{s.name[:40]:40s} drop={float(drop):7.2f} andy=bar {bar(want)} | vocal-only {bar(res['off'])} | stems {bar(res['stems'])} | stems+chords {bar(res['stems+chords'])} ({time.time() - t0:.1f}s)")
