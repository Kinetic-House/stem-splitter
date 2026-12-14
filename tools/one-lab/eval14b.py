import pickle, numpy as np, sys
src=open(sys.argv[0].replace("eval14b.py","eval14.py")).read()
exec(src.split("def apply")[0])
exec("def score"+src.split("def score")[1].split("base=")[0])
def ton_part(c):
    F=c["F"]; P=np.asarray(F["pat"],float); k=int(F["N"])*4
    ch=[P[:,q:q+k] for q in range(0,P.shape[1],k)]
    T=ch[-1]-ch[-1].mean(1,keepdims=True)  # last chunk = ton (drm first when present)
    return T/(np.linalg.norm(T,axis=1,keepdims=True)+1e-9)
for c in C:
    if c["P"] is not None: c["P"]["T"]=ton_part(c)
def apply(c,p,clue):
    R=c["R"]; P=c["P"]
    if R is None or P is None: return R
    t=P["t"]; k=int(np.argmin(abs(t-R)))
    if abs(t[k]-R)>c["tol"]*2: return R
    V,BB,tem,T=P["V"],P["BB"],P["tempo"],P["T"]; W=4
    tk=np.nanmedian(tem[k:k+W])
    mV=V[k:k+W].mean(0); mV/=np.linalg.norm(mV) or 1
    mT=T[k:k+W].mean(0); mT/=np.linalg.norm(mT) or 1
    Ch=c["chords"]; mch=set(np.argmax(Ch[k:k+W],1)) if Ch is not None else set()
    def back(q): return BB[q,0]>=p["bb"] and BB[q,0]>=p["ratio"]*max(BB[q,1],1e-3)
    def ok(q):
        if abs(tem[q]/tk-1)>0.05: return False
        if clue=="backbeat": return V[q]@mV>=p["theta"] and back(q)
        riff=T[q]@mT>=p["theta"] and (Ch is None or np.argmax(Ch[q]) in mch)
        if clue=="riff": return riff and back(q)
        if clue=="riff, no drums needed": return riff
    j=k
    while j-1>=0 and ok(j-1): j-=1
    return float(t[j]) if k-j>=p["min_bars"] else R
def total(p,clue,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(apply(C[i],p,clue),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["R"],c) for c in C]
grid=[dict(theta=th,bb=bb,ratio=ra,min_bars=mb) for th in(0.3,0.5,0.7) for bb in(0.3,0.5,0.7) for ra in(1.0,1.3,1.6,2.0) for mb in(1,2,4)]
for clue in("backbeat","riff","riff, no drums needed"):
    best=max(grid,key=lambda p:total(p,clue)); s=total(best,clue); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:total(p,clue,[j for j in range(len(C)) if j!=i])); a,b2=score(apply(C[i],bp,clue),C[i]); loo[0]+=a; loo[1]+=b2
    nm=lambda i:C[i]["rel"].split("/")[-1][:40]
    print(f"\n{clue}: best {best} -> {s[0]}/{s[1]}  leave-one-out {loo[0]}/{loo[1]}")
    print(" fixed", [nm(i) for i in range(len(C)) if score(apply(C[i],best,clue),C[i])[0]>base[i][0]])
    print(" broke", [nm(i) for i in range(len(C)) if score(apply(C[i],best,clue),C[i])[0]<base[i][0]])
