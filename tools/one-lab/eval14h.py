import pickle, numpy as np, sys
exec(open(sys.argv[0].replace("eval14h.py","eval14d.py")).read().split("def later")[0].replace('sys.argv[0].replace("eval14d.py","eval14b.py")','"'+sys.argv[0].replace("eval14h.py","eval14b.py")+'"').replace('sys.argv[0].replace("eval14d.py","eval14.py")','"'+sys.argv[0].replace("eval14h.py","eval14.py")+'"'))
def feats(c,wl):
    P=c["P"]; F=c["F"]; n=len(P["t"])
    lv=[np.asarray(F[k],float)[:n]/20 for k in("lv_drm","lv_ton") if k in F]
    X=[P["V"]]+[np.asarray(l)[:,None]*wl for l in lv]
    if c["chords"] is not None: X.append(np.asarray(c["chords"],float)[:n]*0.5)
    X=np.concatenate(X,1); return X/(np.linalg.norm(X,axis=1,keepdims=True)+1e-9)
def recur(c,p,mode):
    g=c["riff"]; P=c["P"]
    if P is None: return g
    X=feats(c,p["wl"]); t=P["t"]; W=4; n=len(t)
    if n<3*W: return g
    blk=np.array([X[j:j+W].reshape(-1) for j in range(n-W+1)])/np.sqrt(W)
    S=blk@blk.T
    def rec(j):  # how strongly this 4-bar block comes back 8+ bars later
        far=[q for q in range(len(blk)) if q>=j+8]
        return max(S[j,far]) if far else 0
    r=np.array([rec(j) for j in range(len(blk))])
    if mode=="alone":
        for j in range(len(blk)):
            if r[j]>=p["th"]: return float(t[j])
        return g
    if g is None: return g
    k=int(np.argmin(abs(t-g)))
    if abs(t[k]-g)>c["tol"]*2 or k>=len(r): return g
    if r[k]>=p["th"]: 
        j=k
        while j-1>=0 and r[j-1]>=p["th"] and mode=="both ways": j-=1
        return float(t[j]) if j<k else g
    for j in range(k+1,len(r)):
        if r[j]>=p["th"]: return float(t[j])
    return g
def tot(p,mode,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(recur(C[i],p,mode),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("riff base", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(th=th,wl=wl) for th in(0.6,0.7,0.8,0.85,0.9,0.95) for wl in(0.5,1,2)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
for mode in("alone","only moves later","both ways"):
    best=max(grid,key=lambda p:tot(p,mode)); s=tot(best,mode); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:tot(p,mode,[j for j in range(len(C)) if j!=i])); a,b2=score(recur(C[i],bp,mode),C[i]); loo[0]+=a; loo[1]+=b2
    print(f"\nfirst 4 bars that come back later ({mode}): {best} -> {s}, leave-one-out {loo}")
    print(" fixed",[nm(i) for i in range(len(C)) if score(recur(C[i],best,mode),C[i])[0]>base[i][0]])
    print(" broke",[nm(i) for i in range(len(C)) if score(recur(C[i],best,mode),C[i])[0]<base[i][0]])
