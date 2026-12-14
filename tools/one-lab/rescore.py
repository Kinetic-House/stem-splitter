import sys, json, numpy as np
sys.path.insert(0, "app")
import scoreboard as SB
E = SB.E
A = json.load(open(sys.argv[1])); out = sys.argv[2]
orig = SB.truths
def truths(limit=None, only=None):
    T = {t["rel"]: t for t in orig(limit, only)}
    with SB.dry() if False else open("/dev/null"):
        for a in A:
            rel = E.path_to_rel(__import__("pathlib").Path(a["path"]))
            if a["pick"] is None:
                T.pop(rel, None); continue
            t = a["time"]
            if a["pick"] == "custom":
                b, _, _ = E.beats_for(E.rel_to_path(rel)); b = np.asarray(b, float)
                if len(b): t = float(b[np.argmin(abs(b - t))])
            base = T.get(rel) or {"rel": rel, "next": None, "intro": None, "pickup": None, "bpm": None, "src": "picker"}
            T[rel] = {**base, "one": float(t), "no_key": False}
    return list(T.values())
SB.truths = truths
r = SB.check(markers=["one"])
json.dump(r, open(out, "w"))
for n, f in r["markers"]["one"]["finders"].items(): print(n, f["right"], f["of"], f["bar"])
