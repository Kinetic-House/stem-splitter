"""Andy's card 19:15 UTC Dec 21 ("Halve when the snare says so"): before switching it on, test the rule on every song
whose tempo he set by hand. Read-only: tracks each song again with md_beat_this (nothing saved) and compares.

Rule: with no tempo of his, Scan keeps md_beat_this's tempo, except it HALVES it when the snare sits on 2 and 4 of the
half-speed bars clearly more than of md's own bars (feel.backbeat at both levels). Never doubles.

  python tools/halftime_check.py            # -> ~/Documents/Stem Extractor/md-beat-test/halftime-check.md + .json
"""
import json
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
OUT = Path.home() / "Documents/Stem Extractor/md-beat-test"
RATIOS = (1.0, 1.2, 1.5, 2.0)


def close(a, b, tol=0.03):
    return abs(a / b - 1) <= tol


def main():
    import engine as E
    import feel as F
    import format_proof as fp
    import soundfile as sf
    rows, seen = [], set()
    for x in E.tray():
        r = x.get("rel") or ""
        if r in seen or "/Stems/" in r or r.startswith("@"):
            continue
        seen.add(r)
        p = E.rel_to_path(r)
        g = E._nb().grid(p) if p.exists() else None
        his = E.andy_tempo(g[2]) if g else None
        if not his:
            continue
        t0 = time.time()
        try:
            b, d = fp._beat_this()(str(p))
            b = np.asarray(b, float)
            found = fp.fit_tempo(b)
            drm = E.stem_path(p, "drm")
            src = drm if drm and Path(drm).exists() and "Silent stems" not in str(drm) else p
            y, sr = sf.read(str(src), always_2d=True)
            kick, dt = F.band_env(y, sr, 20, 120)
            snare, _ = F.band_env(y, sr, 1500, 6000)
            k = F._at(kick, dt, b)
            o = 0 if k[0::2].mean() >= k[1::2].mean() else 1
            full, half = F.backbeat(kick, snare, dt, b), F.backbeat(kick, snare, dt, b[o::2])
        except Exception as e:  # noqa: BLE001
            print("skip", r, e, flush=True)
            continue
        row = {"rel": r, "his": his, "md": round(found, 2), "bb_full": round(full, 3), "bb_half": round(half, 3), "secs": round(time.time() - t0, 1)}
        for q in RATIOS:
            row[f"x{q}"] = round(found / 2, 2) if half > full * q else round(found, 2)
        rows.append(row)
        print(json.dumps(row), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "halftime-check.json").write_text(json.dumps(rows, indent=1))
    n = len(rows)
    lines = [f"# Halve-when-the-snare-says-so check ({time.strftime('%Y-%m-%d %H:%M')}), {n} songs with his tempo", "",
             f"md as heard: {sum(close(x['md'], x['his']) for x in rows)}/{n} right (3%)"]
    for q in RATIOS:
        k = f"x{q}"
        fixed = [x["rel"] for x in rows if close(x[k], x["his"]) and not close(x["md"], x["his"])]
        broke = [x["rel"] for x in rows if close(x["md"], x["his"]) and not close(x[k], x["his"])]
        lines.append(f"halve when half-bar backbeat > {q} x md's: {sum(close(x[k], x['his']) for x in rows)}/{n} right; fixed {fixed}; broke {broke}")
    lines += ["", "| song | his | md | backbeat md / half |", "|---|---|---|---|"]
    lines += [f"| {Path(x['rel']).name} | {x['his']:g} | {x['md']:g} | {x['bb_full']} / {x['bb_half']} |" for x in rows if not close(x["md"], x["his"])]
    (OUT / "halftime-check.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:3 + len(RATIOS)]))


if __name__ == "__main__":
    main()
