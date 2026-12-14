exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/eval14k.py").read().split("RET=dict")[0])
def rule3(c,p):
    g=c["riff"]; P=c["P"]
    if g is None or P is None or c["lars"] is None: return g
    t=P["t"]; n=len(t); W=4; bb=bbars(c,p)
    k=int(np.argmin(abs(t-g)))
    if abs(t[k]-g)>c["tol"]*2 or not bb.any(): return g
    if bb[k:k+W].sum()>=W-1: return g
    F=c["F"]; lv=np.mean([np.asarray(F[x],float)[:n] for x in("lv_drm","lv_ton") if x in F],0)
    for j in range(k+1,n-W+1):
        if bb[j] and bb[j:j+W].sum()>=W:
            if p["span"] and j-k>p["span"]: return g
            if lv[j:j+W].mean()-lv[k:j].mean() < p["step"]: return g   # band doesn't get fuller: keep the earlier One
            T=float(t[j])
            if j+1<n:
                L=[x for x in c["lands"] if T+c["tol"]<x<=t[j+1]+c["tol"]]
                if L: T=float(t[int(np.argmin(abs(t-L[0])))])
            return T
    return g
def tot3(p,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(rule3(C[i],p),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("current", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(a=a,r=r,step=s,span=sp) for a in(0.35,0.5,0.65) for r in(1.5,2.0,3.0) for s in(1,2,3,5,8) for sp in(0,16)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
best=max(grid,key=tot3); s=tot3(best); loo=[0,0]
for i in range(len(C)):
    bp=max(grid,key=lambda p:tot3(p,[j for j in range(len(C)) if j!=i])); a,b2=score(rule3(C[i],bp),C[i]); loo[0]+=a; loo[1]+=b2
print(f"snare start only if the band gets fuller: {best} -> {s}, held out {loo}")
print(" fixed",[nm(i) for i in range(len(C)) if score(rule3(C[i],best),C[i])[0]>base[i][0]])
print(" broke",[nm(i) for i in range(len(C)) if score(rule3(C[i],best),C[i])[0]<base[i][0]])
