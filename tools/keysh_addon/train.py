"""Tune-in test: a small add-on that re-picks the key from Keysh's own scores, trained to agree with Mixed In Key.
Read-only: reads sample.json + scores.jsonl, writes report.txt. 5-fold CV grouped by artist."""
import json, sys, collections
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
sys.path.insert(0, "/Users/andyricardo/Documents/Stem Extractor/one-app/app")
import keysh, keys as K

S = {r["id"]: r for r in json.load(open("sample.json"))}
X = [json.loads(l) for l in open("scores.jsonl")]
X = [x for x in X if "song" in x and x["id"] in S]
PC = {}
for i, s in enumerate(keysh.SHORT):
    PC[K.parse(s)] = i
def idx(k):
    p = K.parse(k) if k else None
    return PC.get(p)
NOTE = {n: i for i, n in enumerate(keysh.NOTES)}

rows = [(x, S[x["id"]], idx(S[x["id"]]["mik"])) for x in X]
rows = [r for r in rows if r[2] is not None]
n = len(rows)
y = np.array([r[2] for r in rows])
groups = np.array([r[1]["artist"] for r in rows])
app = np.array([idx(r[1]["app_key"]) if idx(r[1]["app_key"]) is not None else -1 for r in rows])
conf = np.array([r[1]["conf"] for r in rows])
unsure = np.array([r[1]["unsure"] for r in rows])
L = lambda v: np.log(np.clip(np.asarray(v if v is not None else [1 / 24] * 24, float), 1e-6, 1))
song = np.array([L(r[0]["song"]) for r in rows]); opn = np.array([L(r[0]["open"]) for r in rows]); cls = np.array([L(r[0]["close"]) for r in rows])
chroma = np.zeros((n, 12))
for i, r in enumerate(rows):
    nt = r[0].get("notes") or {}
    for k, v in (nt.items() if isinstance(nt, dict) else []):
        if k in NOTE: chroma[i, NOTE[k]] = v
raw = song.argmax(1)

def tonic(c): return c % 12
def is_min(c): return c >= 12
REL = ["same", "relative", "parallel", "fifth", "other"]
def rel(a, b): return K.relation(keysh.SHORT[a], keysh.SHORT[b])

def cand_feats(i, simple):
    """24 candidate rows for song i."""
    top = raw[i]; out = []
    for c in range(24):
        f = [song[i, c], float(is_min(c))]
        if not simple:
            t = tonic(c); third = (t + (3 if is_min(c) else 4)) % 12; fifth = (t + 7) % 12
            r = rel(top, c)
            f += [opn[i, c], cls[i, c], chroma[i, t], chroma[i, third], chroma[i, fifth],
                  chroma[i, (t + (4 if is_min(c) else 3)) % 12], song[i, top] - np.sort(song[i])[-2]] + [float(r == q) for q in REL]
        out.append(f)
    return np.array(out)

def cv(simple):
    F = np.array([cand_feats(i, simple) for i in range(n)])  # n x 24 x d
    pred = np.zeros(n, int); prob = np.zeros(n)
    for tr, te in GroupKFold(5).split(F, y, groups):
        Xt = F[tr].reshape(-1, F.shape[2]); yt = (np.arange(24)[None, :] == y[tr, None]).ravel()
        m = LogisticRegression(max_iter=2000, C=1.0).fit(Xt, yt)
        s = m.decision_function(F[te].reshape(-1, F.shape[2])).reshape(len(te), 24)
        p = np.exp(s - s.max(1, keepdims=True)); p /= p.sum(1, keepdims=True)  # softmax over the 24 candidates
        pred[te] = p.argmax(1); prob[te] = p.max(1)
    return pred, prob

def summary(pred, mask):
    k = mask.sum()
    if not k: return "n=0"
    c = collections.Counter(rel(y[i], pred[i]) if pred[i] >= 0 else "none" for i in np.flatnonzero(mask))
    return f"n={k} same {c['same']/k:.0%} rel {c['relative']/k:.0%} par {c['parallel']/k:.0%} fifth {c['fifth']/k:.0%} other {c['other']/k:.0%}"

bands = [("<0.4", conf < .4), ("0.4-0.6", (conf >= .4) & (conf < .6)), ("0.6+", conf >= .6), ("all", conf >= 0)]
pa, qa = cv(True); pb, qb = cv(False)
lines = [f"songs {n}, artists {len(set(groups))}"]
for name, pred in (("app key (today)", app), ("Keysh whole-song argmax", raw), ("(a) recalibrated", pa), ("(b) add-on", pb)):
    lines.append(name)
    for b, m in bands: lines.append(f"  {b:8} {summary(pred, m)}")
for name, pred, q in (("(a)", pa, qa), ("(b)", pb, qb)):
    for th in (.8, .9):
        sure = unsure & (q >= th)
        lines.append(f"{name} Unsure songs (n={unsure.sum()}) with add-on >= {th:.0%}: {sure.sum()}, held-out same {(pred[sure] == y[sure]).mean() if sure.any() else 0:.0%}; app key on those {(app[sure] == y[sure]).mean() if sure.any() else 0:.0%}")
# Andy's own picks
for i, r in enumerate(rows):
    if r[1].get("andy"): lines.append(f"Andy {r[1]['andy']}: app {keysh.SHORT[app[i]] if app[i]>=0 else '-'}, add-on {keysh.SHORT[pb[i]]}, MIK {r[1]['mik']}")
open("report.txt", "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
