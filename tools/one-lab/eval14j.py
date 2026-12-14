import pickle, numpy as np, sys
exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/lib14.py").read())
def ret_bar(c,p):
    P=c["P"]; t=P["t"]; n=len(t); W=4
    if P.get("D") is None or n<3*W: return None
    ld=np.asarray(c["F"]["lv_drm"],float)[:n]
    X=feats(c,1.0); D=P["D"]
    blk=np.array([X[j:j+W].reshape(-1) for j in range(n-W+1)])/np.sqrt(W); S=blk@blk.T
    dbk=np.array([D[j:j+W].reshape(-1) for j in range(n-W+1)])/np.sqrt(W); SD=dbk@dbk.T
    for j in range(len(blk)):
        if ld[j:j+W].mean()<-p["x"]: continue   # drums must be playing in this groove
        hits=0; q=j+8
        while q<len(blk):
            if S[j,q]>=p["th"] and SD[j,q]>=p["thd"] and ld[q:q+W].mean()>=-p["x"]: hits+=1; q+=W
            else: q+=1
        if hits>=p["hits"]: return j
    return None
def rule(c,p,mode):
    g=c["riff"]; P=c["P"]
    if P is None: return g
    j=ret_bar(c,p)
    if j is None: return g
    T=float(P["t"][j])
    if j+1<len(P["t"]):
        L=[x for x in c["lands"] if T+c["tol"]<x<=P["t"][j+1]+c["tol"]]
        if L: T=float(P["t"][int(np.argmin(abs(P["t"]-L[0])))])
    if g is None or mode=="replace": return T
    if mode=="earlier of the two": return min(T,g)
    if mode=="later of the two": return max(T,g)
def tot(p,mode,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(rule(C[i],p,mode),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("current", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(x=x,th=th,thd=td,hits=h) for x in(3,6,10) for th in(0.7,0.8,0.9) for td in(0.6,0.75,0.9) for h in(2,3)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
for mode in("replace","earlier of the two","later of the two"):
    best=max(grid,key=lambda p:tot(p,mode)); s=tot(best,mode); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:tot(p,mode,[j for j in range(len(C)) if j!=i])); a,b2=score(rule(C[i],bp,mode),C[i]); loo[0]+=a; loo[1]+=b2
    print(f"\nreturning groove with drums ({mode}): {best} -> {s}, held out {loo}")
    print(" fixed",[nm(i) for i in range(len(C)) if score(rule(C[i],best,mode),C[i])[0]>base[i][0]])
    print(" broke",[nm(i) for i in range(len(C)) if score(rule(C[i],best,mode),C[i])[0]<base[i][0]])
