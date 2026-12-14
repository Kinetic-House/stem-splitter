import pickle, numpy as np, itertools, sys
C=pickle.load(open(sys.argv[1],"rb"))
def prep(c):
    F=c["F"]; b=c["b"]
    if F is None: return None
    P=np.asarray(F["pat"],float); k=int(F["N"])*4
    V=np.concatenate([P[:,q:q+k]-P[:,q:q+k].mean(1,keepdims=True) for q in range(0,P.shape[1],k)],1)
    V/=np.linalg.norm(V,axis=1,keepdims=True)+1e-9
    t=np.asarray(F["t"],float)[:len(V)]
    full=np.mean([np.asarray(F[x])[:len(V)] for x in("lv_drm","lv_ton") if x in F],0)
    bi=np.array([int(np.argmin(abs(b-x))) for x in t]); n=c["n"]; sn=c["L"]["snare"]
    def bb(i):
        if i+n>len(sn) or n<4: return 0.0,0.0
        return float(np.mean(sn[[i+1,i+3]])), float(np.mean(sn[[i,i+2]]))
    BB=np.array([bb(i) for i in bi])
    ibi=np.diff(b); tempo=np.array([np.median(ibi[i:i+n]) if i+n<=len(ibi) else np.nan for i in bi])
    return dict(V=V,t=t,full=full,BB=BB,tempo=tempo)
for c in C: c["P"]=prep(c)
def apply(c,p,early=True,late=True):
    R=c["R"]; P=c["P"]
    if R is None or P is None: return R
    t=P["t"]; k=int(np.argmin(abs(t-R)))
    if abs(t[k]-R)>c["tol"]*2: return R  # rule's One not on this bar grid: leave it
    V,full,BB,tem=P["V"],P["full"],P["BB"],P["tempo"]; W=4
    if late:
        big=full>=np.percentile(full,60); fm=np.median(full[big]); main_bb=np.median(BB[big,0])
        thin=lambda j: full[j:j+W].mean() < fm-p["late_db"] or (main_bb>=p["bb"] and BB[j:j+W,0].mean() < p["bb"]*0.5)
        if thin(k):
            for j in range(k+1,len(t)-W+1):
                if not thin(j): k=j; break
    if early:
        m=V[k:k+W].mean(0); m/=np.linalg.norm(m) or 1; tk=np.nanmedian(tem[k:k+W])
        j=k
        while j-1>=0:
            q=j-1
            ok=(V[q]@m>=p["theta"]) and abs(tem[q]/tk-1)<=0.05 and BB[q,0]>=p["bb"] and BB[q,0]>=BB[q,1]
            if not ok: break
            j=q
        if k-j>=p["min_bars"]: k=j
    return float(t[k])
def score(guess,c):
    if guess is None: return 0,0
    e=abs(guess-c["truth"]); bar=float(np.median(np.diff(c["b"])))*c["n"]*1.05
    return int(e<=c["tol"]), int(e<=bar)
def total(p,early,late,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(apply(C[i],p,early,late),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["R"],c) for c in C]; today=[score(c["today"],c) for c in C]
print("rule14", sum(x for x,_ in base), sum(y for _,y in base), "| today", sum(x for x,_ in today), sum(y for _,y in today))
grid=[dict(theta=th,bb=bb,late_db=ld,min_bars=mb) for th in(0.3,0.5,0.7) for bb in(0.3,0.5,0.7) for ld in(6,10,15) for mb in(1,2)]
for name,e,l in(("earlier only",1,0),("later only",0,1),("both",1,1)):
    best=max(grid,key=lambda p:total(p,e,l)); s=total(best,e,l)
    # leave-one-out: tune on 78, test on the held-out song
    loo=[0,0]
    for i in range(len(C)):
        rest=[j for j in range(len(C)) if j!=i]
        bp=max(grid,key=lambda p:total(p,e,l,rest)); a,bq=score(apply(C[i],bp,e,l),C[i]); loo[0]+=a; loo[1]+=bq
    fixed=[C[i]["rel"].split("/")[-1][:45] for i in range(len(C)) if score(apply(C[i],best,e,l),C[i])[0]>base[i][0]]
    broke=[C[i]["rel"].split("/")[-1][:45] for i in range(len(C)) if score(apply(C[i],best,e,l),C[i])[0]<base[i][0]]
    print(f"\n{name}: best {best} -> {s[0]}/{s[1]}  leave-one-out {loo[0]}/{loo[1]}\n fixed {fixed}\n broke {broke}")
