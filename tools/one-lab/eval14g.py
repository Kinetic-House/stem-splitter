import pickle, numpy as np, sys
exec(open(sys.argv[0].replace("eval14g.py","eval14d.py")).read().split("def later")[0].replace('sys.argv[0].replace("eval14d.py","eval14b.py")','"'+sys.argv[0].replace("eval14g.py","eval14b.py")+'"').replace('sys.argv[0].replace("eval14d.py","eval14.py")','"'+sys.argv[0].replace("eval14g.py","eval14.py")+'"'))
def both(c,p,mode):
    g=c["riff"]; P=c["P"]
    if P is None: return g
    F=c["F"]; t=P["t"]; W=p["W"]
    ld=np.asarray(F.get("lv_drm",np.full(len(t),-60.)),float)[:len(t)]; lt=np.asarray(F.get("lv_ton",np.full(len(t),-60.)),float)[:len(t)]
    drums=np.percentile(ld,75)>=p["has"]
    ok=lambda j: (not drums or ld[j:j+W].min()>=-p["x"]) and lt[j:j+W].min()>=-p["x"]
    if mode=="alone":
        for j in range(len(t)-W+1):
            if ok(j): return float(t[j])
        return g
    if g is None: return g
    k=int(np.argmin(abs(t-g)))
    if abs(t[k]-g)>c["tol"]*2: return g
    if ok(k): return g
    for j in range(k+1,len(t)-W+1):
        if ok(j): return float(t[j])
    return g
def tot(p,mode,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(both(C[i],p,mode),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("riff base", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(x=x,has=h,W=w) for x in(3,6,9,12) for h in(-25,-15,-8) for w in(1,2,4)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
for mode in("alone","only moves later"):
    best=max(grid,key=lambda p:tot(p,mode)); s=tot(best,mode); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:tot(p,mode,[j for j in range(len(C)) if j!=i])); a,b2=score(both(C[i],bp,mode),C[i]); loo[0]+=a; loo[1]+=b2
    print(f"\ndrums AND band both at full ({mode}): {best} -> {s}, leave-one-out {loo}")
    print(" fixed",[nm(i) for i in range(len(C)) if score(both(C[i],best,mode),C[i])[0]>base[i][0]])
    print(" broke",[nm(i) for i in range(len(C)) if score(both(C[i],best,mode),C[i])[0]<base[i][0]])
