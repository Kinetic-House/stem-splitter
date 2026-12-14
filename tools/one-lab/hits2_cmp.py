exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/gate2.py").read().replace("for thr in(1.2,1.5,2.0,3.0):","for thr in():"))
H=pickle.load(open("/private/tmp/claude-501/s/245347214560/scratchpad/hits2_79.pkl","rb"))
LP=dict(a=0.35,r=1.5,step=1,span=16)
def bars_of(c,sn,p): c2=dict(c); c2["lars"]={"snare":sn}; return bbars(c2,p)
ok=[c for c in C if c["P"] is not None and H[c["rel"]]["snare"] is not None]
grid=[dict(a=a,r=r,step=1,span=16) for a in(0.2,0.3,0.4,0.5,0.6) for r in(1.0,1.5,2.0,3.0)]
def agree(p): return {c["rel"]:(bars_of(c,c["lars"]["snare"],LP)==bars_of(c,H[c["rel"]]["snare"],p)).mean() for c in ok}
bp=max(grid,key=lambda p:np.mean(list(agree(p).values()))); A=agree(bp)
print("songs the sorter can read (4/4, enough hits):",len(ok),"of",len(C),"| params",bp)
print("all readable songs: bar agreement %.1f%%"%(100*np.mean(list(A.values()))))
for s0 in(0.5,0.75,1.0,1.25,1.5,2.0):
    keep=[r for r in A if H[r]["sep"]>=s0]; fb=len(C)-len(keep)
    print(" clear if separation>=%.2f: kept %d, fall back %d, kept agreement %.1f%%, worst kept %.0f%%"%(s0,len(keep),fb,100*np.mean([A[r] for r in keep]),100*min(A[r] for r in keep)))
print("secs/song median %.2f max %.2f"%(np.median([h["secs"] for h in H.values()]),max(h["secs"] for h in H.values())))
print("corr(separation, agreement) %.2f"%np.corrcoef([H[r]["sep"] for r in A],[A[r] for r in A])[0,1])
def mix(s0):
    out=[]
    for c in C:
        c2=dict(c); h=H[c["rel"]]
        if h["snare"] is not None and h["sep"]>=s0: c2["lars"]={"snare":h["snare"]}
        out.append(c2)
    return out
def one(p,cs,idx=None):
    idx=range(len(cs)) if idx is None else idx
    r=[score(rule3(cs[i],p) if cheap(cs[i],1.2) else cs[i]["riff"],cs[i]) for i in idx]; return sum(x for x,_ in r),sum(y for _,y in r)
print("One with LarsNet:",one(LP,C))
g2=[dict(a=a,r=r,step=1,span=16) for a in(0.2,0.35,0.5,0.65) for r in(1.0,1.5,2.0,3.0)]
for s0 in(0.75,1.0,1.5):
    cs=mix(s0); fb=sum(1 for c in C if not(H[c["rel"]]["snare"] is not None and H[c["rel"]]["sep"]>=s0))
    best=max(g2,key=lambda p:one(p,cs)); loo=[0,0]
    for i in range(len(cs)):
        q=max(g2,key=lambda p:one(p,cs,[j for j in range(len(cs)) if j!=i])); a,b2=score(rule3(cs[i],q) if cheap(cs[i],1.2) else cs[i]["riff"],cs[i]); loo[0]+=a; loo[1]+=b2
    print(f"sep>={s0}: fall back {fb}; One {one(best,cs)} at {best}, at LarsNet params {one(LP,cs)}, held out {loo}")
w=sorted((A[r],H[r]["sep"],r.split("/")[-1][:42]) for r in A)[:10]
for x,s,nm in w: print(" %.0f%% sep %.2f %s"%(100*x,s,nm))
