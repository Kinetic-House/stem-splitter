"""Why the groove finder skips the true Drop: per-beat levels and the first failing test (read-only).

usage: python tools/drop_diag.py "<folder>" "<name part>" <truth seconds>   (repo root, warp venv)"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

folder, part, truth = Path(sys.argv[1]), sys.argv[2].lower(), float(sys.argv[3])
s = next(p for p in sorted(folder.iterdir()) if part in p.name.lower() and p.stem.endswith("(ful)") and not p.name.startswith("._"))
b, d, _ = E.beats_for(s)
b = np.asarray(b, float)
L = E._beat_levels(s, b)
K, S, D, B, O = L["kick"], L["snare"], L["drm"], L["bass"], L["other"]
kt = int(np.argmin(abs(b - truth)))
di = sorted({int(np.argmin(abs(b - x))) for x in d})
print(s.name, "| truth beat", kt, f"({b[kt]:.2f}s)", "| downs phase", sorted({i % 4 for i in di[:6]}),
      "| guess", E.suggest_drop(s, b, d)[:2])
print(" beat     t    kick snare  drm  bass other")
for i in range(max(0, kt - 8), min(len(b) - 1, kt + 36)):
    print(f"{i:5d} {b[i]:7.2f} {K[i]:5.2f} {S[i]:5.2f} {D[i]:5.2f} {B[i]:5.2f} {O[i]:5.2f}" + ("  <- truth" if i == kt else "")
          + ("  down" if i in di else ""))
k = kt
kit = (K + S + D) / 3
ch = [slice(k + 4 * j, k + 4 * j + 4) for j in range(8)]
print("tests at truth beat:")
print("  kick/drm on 1:", round(K[k], 2), round(D[k], 2), "(need >=0.4, >=0.3)")
print("  bass on 1/2:", round(max(B[k], B[k + 1]), 2), "(need >=0.25)")
for j, c in enumerate(ch):
    print(f"  bar {j + 1}: kick max {K[c].max():.2f}>=.5  bass mean {B[c].mean():.2f}>=.25  other max {O[c].max():.2f}>=.2"
          f"  drm mean {D[c].mean():.2f}>=.2  snare mean {S[c].mean():.2f}  drm max {D[c].max():.2f}")
first, later = float(kit[ch[0]].mean()), float(np.median([kit[c].mean() for c in ch[1:]]))
print(f"  kit first {first:.2f} later {later:.2f} (step-up if later >= 1.3x)")
