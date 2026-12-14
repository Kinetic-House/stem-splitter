import sys, pickle, numpy as np
sys.path.insert(0,"app"); import scoreboard as SB, fills as FL; E=SB.E
C=pickle.load(open(sys.argv[1],"rb"))
with SB.dry():
  for c in C:
    c["lands"]=[]
    try:
        cs=FL.find(E.rel_to_path(c["rel"]),c["b"],c["d"],c["R"] if c["R"] is not None else float(c["d"][0]),pick=lambda x:x)
        c["lands"]=sorted({round(float(x["t"][1]),3) for x in cs if x.get("t") and len(x["t"])>1})
    except Exception as e: print("x",c["rel"][-30:],e)
pickle.dump(C,open(sys.argv[1],"wb")); print(sum(bool(c["lands"]) for c in C), "songs with fill landings")
