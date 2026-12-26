"""Fit the (b) add-on on all songs; save keysh_addon.npz + keysh_addon_fixture.json. Self-check: predict() reproduces the fit."""
import json, sys
import numpy as np
from sklearn.linear_model import LogisticRegression
import train as T  # loads the data (prints the CV report too)
import keysh

FEATS = ["log_song[c]", "is_minor(c)", "log_open[c]", "log_close[c]", "note[tonic]", "note[own third]", "note[fifth]",
         "note[other third]", "margin = log_song[top]-2nd best", "rel(top,c)=same", "rel=relative", "rel=parallel", "rel=fifth", "rel=other"]
F = np.array([T.cand_feats(i, False) for i in range(T.n)])
m = LogisticRegression(max_iter=2000, C=1.0).fit(F.reshape(-1, F.shape[2]), (np.arange(24)[None, :] == T.y[:, None]).ravel())
np.savez("keysh_addon.npz", coef=m.coef_[0], intercept=m.intercept_, classes=np.array(keysh.SHORT), features=np.array(FEATS))


def predict(song, opn, cls, notes):
    """song/opn/cls: Keysh's 24 probabilities (keysh.SHORT order; opn/cls None -> uniform); notes: {note: share}.
    Returns 24 probabilities, softmax over the 24 candidate keys."""
    L = lambda v: np.log(np.clip(np.asarray(v if v is not None else [1 / 24] * 24, float), 1e-6, 1))
    s, o, c = L(song), L(opn), L(cls)
    ch = np.zeros(12)
    for k, v in (notes or {}).items():
        if k in T.NOTE: ch[T.NOTE[k]] = v
    top = int(s.argmax()); margin = s[top] - np.sort(s)[-2]
    rows = []
    for k in range(24):
        t, mn = k % 12, k >= 12
        r = T.rel(top, k)
        rows.append([s[k], float(mn), o[k], c[k], ch[t], ch[(t + (3 if mn else 4)) % 12], ch[(t + 7) % 12], ch[(t + (4 if mn else 3)) % 12], margin]
                    + [float(r == q) for q in T.REL])
    z = np.array(rows) @ m.coef_[0] + m.intercept_[0]
    p = np.exp(z - z.max()); return p / p.sum()


fx = []
for i in range(5):
    x = T.rows[i][0]
    p = predict(x["song"], x["open"], x["close"], x.get("notes"))
    ref = m.decision_function(F[i]); ref = np.exp(ref - ref.max()); ref /= ref.sum()
    assert np.allclose(p, ref, atol=1e-9), "predict() differs from the fitted model"
    fx.append(dict(song=x["song"], open=x["open"], close=x["close"], notes=x.get("notes"), expected=[round(float(v), 8) for v in p],
                   pick=keysh.SHORT[int(p.argmax())], mik=T.rows[i][1]["mik"]))
json.dump(fx, open("keysh_addon_fixture.json", "w"), indent=1)
print("saved; train acc", float((m.decision_function(F.reshape(-1, F.shape[2])).reshape(T.n, 24).argmax(1) == T.y).mean()))
