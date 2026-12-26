"""Keysh add-on (Andy 2026-12-26, "add-on + top 2"): a small logistic layer on top of Keysh's own scores that re-picks
the key. Fit on 2,049 of Andy's songs against their Mixed In Key keys (tools/keysh_addon/: run.py, train.py,
export.py, report.txt). Tested on artists it hadn't seen: 59% -> 65% agreement, mostly major/minor (relative and
parallel) fixes; at 90%+ sure it agreed 89% of the time on songs Keysh itself was unsure of.

Inputs all come from the Keysh.analyze() call keys.analyze already makes: whole-song, opening and closing
probabilities (24, keysh.KEYS order = keysh.SHORT order) and the whole song's note shares.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
_W: dict = {}
REL = ("same", "relative", "parallel", "fifth", "other")


def _weights() -> dict:
    if not _W:
        z = np.load(HERE / "keysh_addon.npz", allow_pickle=False)
        _W.update(coef=np.asarray(z["coef"], float), b=float(np.asarray(z["intercept"]).ravel()[0]),
                  classes=[str(c) for c in z["classes"]])
    return _W


def _log(v) -> np.ndarray:
    return np.log(np.clip(np.asarray(v if v is not None else [1 / 24] * 24, float), 1e-6, 1))


def predict(song, opn=None, cls=None, notes=None) -> np.ndarray:
    """24 probabilities (keysh.SHORT order) from Keysh's whole-song / opening / closing probabilities and note shares
    ({note: share}, keysh.NOTES names). Same maths as tools/keysh_addon/export.py's predict (its fixture checks it)."""
    import keysh
    from keys import relation
    w = _weights()
    s, o, c = _log(song), _log(opn), _log(cls)
    ch = np.zeros(12)
    names = {n: i for i, n in enumerate(keysh.NOTES)}
    for k, v in (notes or {}).items():
        if k in names:
            ch[names[k]] = float(v)
    top = int(s.argmax())
    margin = s[top] - np.sort(s)[-2]
    rows = []
    for k in range(24):
        t, mn = k % 12, k >= 12
        r = relation(keysh.SHORT[top], keysh.SHORT[k])
        rows.append([s[k], float(mn), o[k], c[k], ch[t], ch[(t + (3 if mn else 4)) % 12], ch[(t + 7) % 12],
                     ch[(t + (4 if mn else 3)) % 12], margin] + [float(r == q) for q in REL])
    z = np.asarray(rows) @ w["coef"] + w["b"]
    p = np.exp(z - z.max())
    return p / p.sum()


def of_result(r) -> dict | None:
    """The add-on's pick from a keysh Result: {"key", "p", "runner_up", "runner_up_p"}, or None if it can't run."""
    import keysh
    try:
        song = r.song.probabilities
        opn = r.opening.probabilities if r.opening is not None else None
        cls = r.closing.probabilities if r.closing is not None else None
        p = predict(song, opn, cls, r.notes)
    except Exception:  # noqa: BLE001
        return None
    i, j = (int(x) for x in np.argsort(-p)[:2])
    return {"key": keysh.SHORT[i], "p": round(float(p[i]), 3), "runner_up": keysh.SHORT[j], "runner_up_p": round(float(p[j]), 3)}
