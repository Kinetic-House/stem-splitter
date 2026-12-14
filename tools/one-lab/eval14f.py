import pickle, numpy as np, sys
exec(open(sys.argv[0].replace("eval14f.py","eval14d.py")).read().split("def later")[0].replace('sys.argv[0].replace("eval14d.py","eval14b.py")','"'+sys.argv[0].replace("eval14f.py","eval14b.py")+'"').replace('sys.argv[0].replace("eval14d.py","eval14.py")','"'+sys.argv[0].replace("eval14f.py","eval14.py")+'"'))
def later(c,p):
    g=c["riff"]; P=c["P"]
    if g is None or P is None or P["D"] is None: return g
    t=P["t"]; k=int(np.argmin(abs(t-g)))
    if abs(t[k]-g)>c["tol"]*2: return g
    D=P["D"]; ld=np.asarray(c["F"]["lv_drm"],float)[:len(D)]; W=4
    big=P["full"]>=np.percentile(P["full"],60); main=D[big].mean(0); main/=np.linalg.norm(main) or 1
    cor=D@main
    win=lambda j: sum(cor[j:j+W]>=p["theta"])>=3 and ld[j:j+W].mean()>=p["lvl"]
    weak=lambda j: ld[j:j+W].mean()<=p["lvl"]-p["gap"] or np.median(cor[j:j+W])<=p["theta"]-p["cgap"]
    if win(k) or not weak(k): return g
    for L in c["lands"]:
        if L<=g+c["tol"]: continue
        j=int(np.argmin(abs(t-L)))
        if abs(t[j]-L)<=c["tol"]*2 and j+W<=len(t) and win(j): return float(t[j])
    return g
def tot(p,idx=None):
    idx=range(len(C)) if idx is None else idx
    r=[score(later(C[i],p),C[i]) for i in idx]; return sum(x for x,_ in r), sum(y for _,y in r)
base=[score(c["riff"],c) for c in C]; print("riff base", sum(x for x,_ in base), sum(y for _,y in base))
grid=[dict(theta=th,lvl=lv,gap=gp,cgap=cg) for th in(0.7,0.75,0.8) for lv in(-1,-2,-3) for gp in(1,2,3) for cg in(0.1,0.2,0.3)]
best=max(grid,key=tot); s=tot(best); loo=[0,0]
for i in range(len(C)):
    bp=max(grid,key=lambda p:tot(p,[j for j in range(len(C)) if j!=i])); a,b2=score(later(C[i],bp),C[i]); loo[0]+=a; loo[1]+=b2
nm=lambda i:C[i]["rel"].split("/")[-1][:40]
print("later (move to the first fill landing on the main groove):", best, s, "leave-one-out", loo)
print(" fixed",[nm(i) for i in range(len(C)) if score(later(C[i],best),C[i])[0]>base[i][0]])
print(" broke",[nm(i) for i in range(len(C)) if score(later(C[i],best),C[i])[0]<base[i][0]])
pickle.dump(best,open(sys.argv[1]+".later2","wb"))
