import pickle, numpy as np, sys
exec(open(sys.argv[0].replace("eval14i.py","eval14h.py")).read().split("def recur")[0].replace('sys.argv[0].replace("eval14h.py","eval14d.py")','"'+sys.argv[0].replace("eval14i.py","eval14d.py")+'"').replace('sys.argv[0].replace("eval14h.py","eval14b.py")','"'+sys.argv[0].replace("eval14i.py","eval14b.py")+'"').replace('sys.argv[0].replace("eval14h.py","eval14.py")','"'+sys.argv[0].replace("eval14i.py","eval14.py")+'"'))
for c in C:  # Set Me Free updated after the riff cache: recompute nothing else
    pass
def rule(c,p,parts=("bb","ret"),fill=True):
    g=c["riff"]; P=c["P"]
    if P is None: return g
    t=P["t"]; n=len(t); W=4; BB=P["BB"]
    ld=np.asarray(c["F"].get("lv_drm",np.full(n,-60.)),float)[:n]
    bbar=(BB[:,0]>=p["bb"])&(BB[:,0]>=p["ratio"]*np.maximum(BB[:,1],1e-3))&(ld>=-p["x"])
    a=next((j for j in range(n-W+1) if bbar[j:j+W].sum()>=W-p["miss"] and bbar[j]),None)
    b=None
    if "ret" in parts and n>=3*W:
        X=feats(c,1.0); blk=np.array([X[j:j+W].reshape(-1) for j in range(n-W+1)])/np.sqrt(W); S=blk@blk.T
        for j in range(len(blk)):
            hits=0; q=j+8
            while q<len(blk):
                if S[j,q]>=p["th"]: hits+=1; q+=W
                else: q+=1
            if hits>=p["hits"]: b=j; break
    if "bb" not in parts: a=None
    if a is None and not bbar.any():  # no backbeat anywhere: riff check / singer fallback
        return g
    ks=[x for x in (a,b) if x is not None]
    if not ks: return g
    k=min(ks); T=float(t[k])
    if fill and k+1<n:
        L=[x for x in c["lands"] if T+c["tol"]<x<=t[k+1]+c["tol"]]
        if L: T=float(t[int(np.argmin(abs(t-L[0])))])
    return T
def tot(p,parts,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(rule(C[i],p,parts),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("current rule (14 Dec + riff), Set Me Free = 1.10:", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(bb=bb,ratio=ra,x=x,miss=m,th=th,hits=h) for bb in(0.5,0.7) for ra in(1.2,1.5) for x in(3,6) for m in(0,1) for th in(0.8,0.9) for h in(2,3)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
for parts in(("bb",),("bb","ret")):
    best=max(grid,key=lambda p:tot(p,parts)); s=tot(best,parts); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:tot(p,parts,[j for j in range(len(C)) if j!=i])); a,b2=score(rule(C[i],bp,parts),C[i]); loo[0]+=a; loo[1]+=b2
    print(f"\n{' + '.join(parts)}: {best} -> {s}, leave-one-out {loo}")
    print(" fixed",[nm(i) for i in range(len(C)) if score(rule(C[i],best,parts),C[i])[0]>base[i][0]])
    print(" broke",[nm(i) for i in range(len(C)) if score(rule(C[i],best,parts),C[i])[0]<base[i][0]])
