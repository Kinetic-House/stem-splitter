import sys, json, pickle, numpy as np
sys.argv=[sys.argv[0], sys.argv[1], "/dev/null"]
exec(open(sys.argv[0].replace("cache14.py","rescore.py")).read().split("SB.truths = truths")[0])
import parts as PT
rows=truths(); out=[]
with SB.dry():
  for t in rows:
    if t.get("no_key"): continue
    s=E.rel_to_path(t["rel"])
    try: b,d,_=E.beats_for(s)
    except Exception: continue
    b,d=np.asarray(b,float),np.asarray(d,float)
    if len(b)<24: continue
    n=E.bar_len(s); R=E.one_by_rule(s,b,d)
    F=PT.bar_features(s,b,float(d[0]) if len(d) else float(b[0]))
    L=E._beat_levels(s,b)
    out.append(dict(rel=t["rel"],truth=t["one"],b=b,d=d,n=n,R=R,today=SB.FINDERS["one"](s,b,d,t)["today"],tol=SB._tol(b),
        F=None if F is None else {k:(np.asarray(v) if hasattr(v,"__len__") else v) for k,v in F.items() if k in("t","pat","lv_drm","lv_ton","N")},
        L={k:np.asarray(v) for k,v in L.items()}))
pickle.dump(out,open(sys.argv[0].replace("cache14.py","c14.pkl"),"wb")); print(len(out))
