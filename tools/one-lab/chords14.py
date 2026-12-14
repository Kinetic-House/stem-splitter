import sys, pickle, numpy as np
sys.path.insert(0,"app"); import scoreboard as SB; E=SB.E
C=pickle.load(open(sys.argv[1],"rb"))
with SB.dry():
  for c in C:
    c["chords"]=None
    if c["F"] is None: continue
    try:
        f=E._chords_fn(E.rel_to_path(c["rel"]))
        if f is not None: c["chords"]=np.asarray(f(np.asarray(c["F"]["t"],float)),float)
    except Exception as e: print("x",e)
pickle.dump(C,open(sys.argv[1],"wb")); print(sum(c["chords"] is not None for c in C))
