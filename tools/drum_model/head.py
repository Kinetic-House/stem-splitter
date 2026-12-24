"""The drum listening model's head: grooves (Andy's 19 rhythm names, app/grooves.py) and fill vs beat, learned from
MERT embeddings (embed.py). Trained on Google's Groove MIDI Dataset first (its styles mapped to his names below), then
on his own names from Check, which count WEIGHT_HIS times as much (Andy's grill Q10: tuned on his names, scored at ~50).

    python head.py train GMD.npz [HIS.npz] OUT.npz     fit; prints the held-out score (GMD's own test drummers)
"""
from __future__ import annotations

import sys

import numpy as np

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2] / "app"))

# GMD style (style/substyle) -> his name. Styles with no name of his (punk, gospel, pop, jazz fusion...) teach only
# fill vs beat. Half-time, Two-step, Reggaeton and Half-time shuffle have (almost) no GMD takes: they come from his names.
STYLE = {"rock": "Rock", "rock/indie": "Rock", "rock/prog": "Rock", "funk/rock": "Rock", "pop/soft": "Rock", "pop": "Rock",
         "rock/halftime": "Half-time", "soul/motown": "Motown", "soul": "Motown", "funk": "Funk", "funk/fast": "Funk",
         "jazz/funk": "Funk", "neworleans/funk": "Funk", "hiphop": "Hip-hop", "funk/purdieshuffle": "Half-time shuffle",
         "blues/shuffle": "Shuffle", "rock/shuffle": "Shuffle", "jazz": "Swing", "jazz/swing": "Swing",
         "jazz/mediumfast": "Swing", "jazz/fast": "Swing", "country": "Train beat", "neworleans/secondline": "Second line",
         "dance/disco": "Four on the floor", "dance/breakbeat": "Breakbeat", "reggae": "Reggae", "reggae/slow": "Reggae",
         "latin/reggaeton": "Reggaeton", "latin/brazilian-bossa": "Bossa nova", "latin/samba": "Samba",
         "latin/brazilian-samba": "Samba", "afrocuban": "Cuban", "afrocuban/rhumba": "Cuban", "afrocuban/bembe": "Cuban",
         "afrobeat": "Afrobeat"}
WEIGHT_HIS = 5.0


def _fit(X, y, w, classes):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    sc = StandardScaler().fit(X)
    lr = LogisticRegression(max_iter=3000, C=0.5, class_weight="balanced")
    lr.fit(sc.transform(X), y, sample_weight=w)
    return sc, lr


def train(gmd: str, his: str | None, out: str):
    d = np.load(gmd, allow_pickle=False)
    X, meta = d["X"], d["meta"]
    style, kind, split = meta[:, 0], meta[:, 1], meta[:, 2]
    name = np.array([STYLE.get(s, "") for s in style])
    tr, te = split != "test", split == "test"
    hx = hy = hf = None
    if his:
        h = np.load(his, allow_pickle=False)
        hx, hy, hf = h["X"], h["name"], h["fill"]
    # grooves: beats only (a fill says little about the groove)
    g = (name != "") & (kind == "beat")
    Xg, yg, wg = X[g & tr], name[g & tr], np.ones((g & tr).sum())
    if hx is not None:
        k = hy != ""
        Xg, yg, wg = np.r_[Xg, hx[k]], np.r_[yg, hy[k]], np.r_[wg, np.full(k.sum(), WEIGHT_HIS)]
    gsc, glr = _fit(Xg, yg, wg, None)
    Xf, yf = X[tr], (kind[tr] == "fill").astype(int)
    if hx is not None:
        Xf, yf = np.r_[Xf, hx], np.r_[yf, hf.astype(int)]
    fsc, flr = _fit(Xf, yf, np.ones(len(yf)), None)
    # held-out: GMD's test drummers' takes
    if (g & te).any():
        p = glr.predict_proba(gsc.transform(X[g & te]))
        top = glr.classes_[np.argsort(-p, axis=1)[:, :3]]
        t1 = float(np.mean(top[:, 0] == name[g & te]))
        t3 = float(np.mean([n in r for n, r in zip(name[g & te], top)]))
        print(f"grooves on GMD's test takes: {t1:.0%} first guess, {t3:.0%} in the top 3 ({(g & te).sum()} windows)")
    fp = flr.predict(fsc.transform(X[te]))
    print(f"fill vs beat on GMD's test takes: {np.mean(fp == (kind[te] == 'fill')):.0%} ({te.sum()} windows)")
    np.savez(out, g_mean=gsc.mean_, g_scale=gsc.scale_, g_coef=glr.coef_, g_icpt=glr.intercept_, g_classes=glr.classes_,
             f_mean=fsc.mean_, f_scale=fsc.scale_, f_coef=flr.coef_, f_icpt=flr.intercept_)
    print(f"head saved: {out} ({len(glr.classes_)} grooves)")


if __name__ == "__main__":
    if sys.argv[1] == "train":
        a = sys.argv[2:]
        train(a[0], a[1] if len(a) > 2 else None, a[-1])
