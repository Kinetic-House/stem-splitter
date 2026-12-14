import pickle, numpy as np, sys, os
exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/lib14.py").read())
exec("def ret_bar"+open("/private/tmp/claude-501/s/245347214560/scratchpad/eval14j.py").read().split("def ret_bar")[1].split("def rule")[0])
LD=os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet")
def beatpk(env,b):  # peak level near each beat, relative to the song's loud level
    ref=np.percentile(env,95)+1e-9; out=[]
    for x in b:
        i=int(x*100); out.append(env[max(0,i-3):i+6].max()/ref if i+6<len(env) else 0)
    return np.array(out)
for c in C:
    f=os.path.join(LD,os.path.splitext(os.path.basename(c["rel"]))[0]+".npz")
    c["lars"]=None
    if os.path.exists(f):
        z=np.load(f); c["lars"]={k:beatpk(z[k],c["b"]) for k in z.files}
def bbars(c,p):
    P=c["P"]; t=P["t"]; b=c["b"]; n=c["n"]; sn=c["lars"]["snare"]
    out=[]
    for x in t:
        i=int(np.argmin(abs(b-x)))
        if i+n>len(sn) or n<4: out.append(False); continue
        two=sn[[i+1,i+3]].mean(); one=sn[[i,i+2]].mean()
        out.append(two>=p["a"] and two>=p["r"]*max(one,1e-3))
    return np.array(out)
def rule(c,p,use_ret):
    g=c["riff"]; P=c["P"]
    if P is None or c["lars"] is None: return g
    t=P["t"]; n=len(t); W=4; bb=bbars(c,p)
    a=next((j for j in range(n-W+1) if bb[j] and bb[j:j+W].sum()>=W-p["miss"]),None)
    r=ret_bar(c,RET) if use_ret else None
    if a is None and r is None:
        return g if not bb.any() else g
    ks=[x for x in(a,r) if x is not None]; k=min(ks); T=float(t[k])
    if k+1<n:
        L=[x for x in c["lands"] if T+c["tol"]<x<=t[k+1]+c["tol"]]
        if L: T=float(t[int(np.argmin(abs(t-L[0])))])
    return T
RET=dict(x=3,th=0.9,thd=0.9,hits=3)
def tot(p,ur,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(rule(C[i],p,ur),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
print("songs with LarsNet:", sum(c["lars"] is not None for c in C))
base=[score(c["riff"],c) for c in C]; print("current", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(a=a,r=r,miss=m) for a in(0.2,0.35,0.5,0.65) for r in(1.0,1.5,2.0,3.0) for m in(0,1)]
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
for ur in(False,True):
    best=max(grid,key=lambda p:tot(p,ur)); s=tot(best,ur); loo=[0,0]
    for i in range(len(C)):
        bp=max(grid,key=lambda p:tot(p,ur,[j for j in range(len(C)) if j!=i])); a,b2=score(rule(C[i],bp,ur),C[i]); loo[0]+=a; loo[1]+=b2
    print(f"\nsnare backbeat{' or returning groove' if ur else ''}: {best} -> {s}, held out {loo}")
    print(" fixed",[nm(i) for i in range(len(C)) if score(rule(C[i],best,ur),C[i])[0]>base[i][0]])
    print(" broke",[nm(i) for i in range(len(C)) if score(rule(C[i],best,ur),C[i])[0]<base[i][0]])
