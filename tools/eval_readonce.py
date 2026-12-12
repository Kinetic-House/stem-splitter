"""Gate for the read-once tidy-up (speed review, Andy 2026-12-12 19:36): on the marked test songs, the checks now done
in the worker from one float32 decode must give the same answers as the old parent-side checks (float64 reads).
Read-only: nothing is written (no marks, warps or tray).

usage: python tools/eval_readonce.py "<folder>" ["<folder>" ...]   (repo root, warp venv)"""
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import engine as E  # noqa: E402

bad = n = 0
t_old = t_new = 0.0
for folder in map(Path, sys.argv[1:]):
    for s in sorted(p for p in folder.iterdir() if p.suffix.lower() in (".flac", ".wav") and not p.name.startswith("._")
                    and not any(p.stem.endswith(f"({t})") for t in ("drm", "ton", "vox", "fill", "tonA", "tonB", "perc"))):
        m = E.load_marks(s.parent).get(s.stem, {})
        if m.get("drop") is None or not E.stem_path(s, "drm"):
            continue
        b, d, _ = E.beats_for(s)
        b, d, t = np.asarray(b, float), np.asarray(d, float), float(m["drop"])
        aps = E._aps()
        # old: what the parent did (float64 reads, one per check)
        a0 = time.time()
        b2, d2 = b, d
        sb = E.straight_before_drop(b, t)
        if sb is not None:
            b2, d2 = sb
        y, sr = sf.read(str(s), always_2d=True)
        gb, P, lv, st = aps.bar_patterns(y, sr, b2, d2)
        import tuning
        q = tuning.current(s)["intro"]
        gi, _ = aps.find_groove(gb, P, lv, st, sim_thr=q["sim"], run=int(q["run"]), loud_frac=q["loud"], max_spread=q["spread"])
        g_old = None if gi is None else float(gb[gi])
        drm = E.stem_path(s, "drm")
        yd, srd = sf.read(str(drm), always_2d=True)
        env_old, _ = aps.onset_envelope(yd, srd)
        lv_old = {f.name: E.stem_level_db(f) for f in (E.stem_path(s, k) for k in ("drm", "vox", "ton")) if f and "_Silent" not in str(f.parent)}
        t_old += time.time() - a0
        # new: one float32 decode per file, inside the worker's memo
        a0 = time.time()
        E._AUDIO["on"] = True
        try:
            pc = E._pre_checks(s, b, d, t, True)
        finally:
            E._AUDIO.update(on=False, f=None, data=None)
        t_new += time.time() - a0
        g_new = pc.get("intro_g", {}).get("g")
        env_new = pc.get("drm_env", (None,))[0]
        same_g = (g_old is None and g_new is None) or (g_old is not None and g_new is not None and abs(g_old - g_new) < 1e-3)
        env_d = float(np.max(np.abs(env_old - env_new)) / (np.max(env_old) + 1e-9)) if env_new is not None else 1.0
        lv_d = max((abs(lv_old[k] - pc["levels"].get(k, 99)) for k in lv_old), default=0.0)
        ok = same_g and env_d < 1e-3 and lv_d < 0.01
        n += 1
        bad += not ok
        print(f"{'OK ' if ok else 'DIFF'} {s.name[:44]:44s} intro {g_old} / {g_new}  drum env {env_d:.1e}  levels {lv_d:.4f} dB")
print(f"\n{n - bad}/{n} the same · old checks {t_old:.1f} s, new {t_new:.1f} s")
