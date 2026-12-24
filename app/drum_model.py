"""The drum listening model in the app (build order step 6, Andy's grill Q10): its head (tools/drum_model/head.py
trains it) names a Drums block's groove from the MERT embeddings heard on Modal (cloud "drum_ears"). Off until
it's scored on ~50 of his named songs (setting "drumModel"); the pattern rules (grooves.rank) name blocks till then."""
from __future__ import annotations

import numpy as np

import engine as E

# his retrained head (tools/drum_model/head.py with his names), else the first one, trained on Google's Groove MIDI
# Dataset alone (Gillick et al. 2019, CC BY 4.0) on Dec 24: 62% first guess, 81% top 3 on its held-out drummers
HEAD = E.STATE / "drum-model" / "head.npz"
FIRST = E.ROOT_REPO / "tools" / "drum_model" / "head-gmd.npz" if hasattr(E, "ROOT_REPO") else \
    __import__("pathlib").Path(__file__).resolve().parents[1] / "tools" / "drum_model" / "head-gmd.npz"
_H: dict = {}


def _path():
    return HEAD if HEAD.exists() else FIRST


def on() -> bool:
    return bool(E.settings().get("drumModel")) and _path().exists()


def head():
    p = _path()
    st = (str(p), p.stat().st_mtime)
    if _H.get("t") != st:
        _H.update(t=st, h=Head(p))
    return _H["h"]


def block_guesses(drm, s0: float, s1: float) -> list | None:
    """His 19 names best first for the stretch s0..s1 of the song, or None (model off, or not heard)."""
    if not on():
        return None
    import cloud
    d = cloud.get(drm, "drum_ears")
    if not d or not d.get("emb"):
        return None
    st = np.asarray(d["starts"], float)
    span = 2 * float(d["bar_s"])
    k = (st >= s0 - 0.1) & (st + span <= s1 + 0.1 * span)
    if not k.any():
        k = (st + span > s0) & (st < s1)
    if not k.any():
        return None
    return [n for n, _ in head().grooves(np.asarray(d["emb"], np.float32)[k])]


class Head:
    """Loaded head, numpy only (no sklearn needed in the app)."""

    def __init__(self, path):
        d = np.load(path, allow_pickle=False)
        self.d = {k: d[k] for k in d.files}

    def grooves(self, E: np.ndarray) -> list:
        """[(name, probability)] best first, for windows E averaged."""
        z = ((E - self.d["g_mean"]) / self.d["g_scale"]) @ self.d["g_coef"].T + self.d["g_icpt"]
        p = np.exp(z - z.max(axis=1, keepdims=True))
        p = (p / p.sum(axis=1, keepdims=True)).mean(axis=0)
        return sorted(zip(self.d["g_classes"].tolist(), p.tolist()), key=lambda x: -x[1])

    def fill(self, E: np.ndarray) -> np.ndarray:
        z = ((E - self.d["f_mean"]) / self.d["f_scale"]) @ self.d["f_coef"].T + self.d["f_icpt"]
        return 1 / (1 + np.exp(-z[:, 0]))


