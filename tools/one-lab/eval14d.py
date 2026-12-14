import pickle, numpy as np, sys
src=open(sys.argv[0].replace("eval14d.py","eval14b.py")).read()
exec(src.split("def total")[0].replace('sys.argv[0].replace("eval14b.py","eval14.py")','"'+sys.argv[0].replace("eval14d.py","eval14.py")+'"'))
RP=dict(theta=0.2,bb=0.3,ratio=1.0,min_bars=2)
def drm_part(c):
    F=c["F"]
    if "lv_drm" not in F: return None
    P=np.asarray(F["pat"],float); w=int(F["N"])*4; D=P[:,:w]
    D=D-D.mean(1,keepdims=True); return D/(np.linalg.norm(D,axis=1,keepdims=True)+1e-9)
for c in C:
    c["riff"]=apply(c,RP,"riff, no drums needed")
    if c["P"] is not None: c["P"]["D"]=drm_part(c)
def later(c,p):
    g=c["riff"]; P=c["P"]
    if g is None or P is None or P["D"] is None: return g
    t=P["t"]; k=int(np.argmin(abs(t-g)))
    if abs(t[k]-g)>c["tol"]*2: return g
    D,full=P["D"],P["full"]; W=4
    ld=np.asarray(c["F"]["lv_drm"],float)[:len(D)]
    if np.percentile(ld,75) < p["groove_db"]: return g   # no drum groove: leave it (singer / first timed part)
    big=full>=np.percentile(full,p["pct"]); main=D[big].mean(0); main/=np.linalg.norm(main) or 1; fm=np.median(full[big])
    good=lambda j: (D[j:j+W].mean(0)@main/(np.linalg.norm(D[j:j+W].mean(0)) or 1))>=p["theta"] and full[j:j+W].mean()>=fm-p["db"]
    if good(k): return g
    for j in range(k+1,len(t)-W+1):
        if good(j): return float(t[j])
    return g
def tot(p,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(later(C[i],p),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("riff base", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(theta=th,db=db,pct=pc,groove_db=gd) for th in(0.3,0.5,0.7,0.85) for db in(2,4,6,10) for pc in(50,70) for gd in(-30,-20)]
best=max(grid,key=tot); s=tot(best); loo=[0,0]
for i in range(len(C)):
    bp=max(grid,key=lambda p:tot(p,[j for j in range(len(C)) if j!=i])); a,b2=score(later(C[i],bp),C[i]); loo[0]+=a; loo[1]+=b2
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
print("later (main drum pattern):", best, s, "leave-one-out", loo)
print(" fixed",[nm(i) for i in range(len(C)) if score(later(C[i],best),C[i])[0]>base[i][0]])
print(" broke",[nm(i) for i in range(len(C)) if score(later(C[i],best),C[i])[0]<base[i][0]])
for i in range(len(C)):
    if any(x in nm(i) for x in ("Set Me Free","Keeper","Across the","All Because","Laughing","Ballroom","Ache","Change")):
        print("  ",nm(i),"truth",C[i]["truth"],"riff",C[i]["riff"],"later",later(C[i],best))
