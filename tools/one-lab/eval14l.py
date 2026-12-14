import sys
exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/eval14k.py").read().split("RET=dict")[0])
RET=dict(x=3,th=0.9,thd=0.9,hits=3)
def rule2(c,p,mode):
    g=c["riff"]; P=c["P"]
    if g is None or P is None or c["lars"] is None: return g
    t=P["t"]; n=len(t); W=4; bb=bbars(c,p)
    k=int(np.argmin(abs(t-g)))
    if abs(t[k]-g)>c["tol"]*2: return g
    if not bb.any(): return g                     # no backbeat anywhere: keep riff / singer result
    if bb[k:k+W].sum()>=W-1-p["miss"]: return g   # already on a backbeat
    if mode=="later only if nothing timed before" and k>0: pass
    for j in range(k+1,n-W+1):
        if bb[j] and bb[j:j+W].sum()>=W-p["miss"]:
            if mode=="within 16 bars" and j-k>16: return g
            T=float(t[j])
            if j+1<n:
                L=[x for x in c["lands"] if T+c["tol"]<x<=t[j+1]+c["tol"]]
                if L: T=float(t[int(np.argmin(abs(t-L[0])))])
            return T
    return g
def tot2(p,mode,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(rule2(C[i],p,mode),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("current", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(a=a,r=r,miss=m) for a in(0.2,0.35,0.5,0.65,0.8) for r in(1.5,2.0,3.0,5.0) for m in(0,1)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
for mode in("any","within 16 bars"):
    best=max(grid,key=lambda p:tot2(p,mode)); s=tot2(best,mode); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:tot2(p,mode,[j for j in range(len(C)) if j!=i])); a,b2=score(rule2(C[i],bp,mode),C[i]); loo[0]+=a; loo[1]+=b2
    print(f"\ncurrent rule, moved later to the snare backbeat when its One has none ({mode}): {best} -> {s}, held out {loo}")
    print(" fixed",[nm(i) for i in range(len(C)) if score(rule2(C[i],best,mode),C[i])[0]>base[i][0]])
    print(" broke",[nm(i) for i in range(len(C)) if score(rule2(C[i],best,mode),C[i])[0]<base[i][0]])
