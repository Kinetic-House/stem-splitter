import copy
exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/gate2.py").read().replace("for thr in(1.2,1.5,2.0,3.0):","for thr in():"))
H=pickle.load(open("/private/tmp/claude-501/s/245347214560/scratchpad/hits79.pkl","rb"))
LP=dict(a=0.35,r=1.5,step=1,span=16)
def bars_of(c,sn,p):
    c2=dict(c); c2["lars"]={"snare":sn}; return bbars(c2,p)
def agree(p):
    per=[]
    for c in C:
        h=H[c["rel"]]
        if c["P"] is None or h is None or not h["clear"]: per.append(None); continue
        A=bars_of(c,c["lars"]["snare"],LP); Bc=bars_of(c,h["beat"]["snare"],p); per.append((A==Bc).mean())
    return per
grid=[dict(a=a,r=r,step=1,span=16) for a in(0.2,0.3,0.4,0.5,0.6,0.7) for r in(1.0,1.2,1.5,2.0,3.0)]
mean=lambda per:np.mean([x for x in per if x is not None])
bp=max(grid,key=lambda p:mean(agree(p))); per=agree(bp)
print("fallback (groups not clear):",sum(1 for c in C if H[c['rel']] is None or not H[c['rel']]['clear']))
print("best params",bp,"mean bar agreement %.1f%%"%(100*mean(per)))
allA=np.concatenate([bars_of(c,c["lars"]["snare"],LP) for c,x in zip(C,per) if x is not None]); allB=np.concatenate([bars_of(c,H[c["rel"]]["beat"]["snare"],bp) for c,x in zip(C,per) if x is not None])
print("pooled bars %.1f%%; LarsNet yes/cheap no %d, LarsNet no/cheap yes %d, of %d bars"%(100*(allA==allB).mean(),(allA&~allB).sum(),(~allA&allB).sum(),len(allA)))
w=sorted([(x,C[i]["rel"].split("/")[-1][:45]) for i,x in enumerate(per) if x is not None])[:10]
for x,n in w: print(" %.0f%%  %s"%(100*x,n))
print("secs per song: median %.2f, max %.2f"%(np.median([h["secs"] for h in H.values() if h]),max(h["secs"] for h in H.values() if h)))
# One rescore: cheap snare where clear, else LarsNet; same gate
C2=[]
for c in C:
    c2=dict(c); h=H[c["rel"]]
    if h is not None and h["clear"]: c2["lars"]={"snare":h["beat"]["snare"]}
    C2.append(c2)
def one(p,cs,idx=None):
    idx=range(len(cs)) if idx is None else idx
    r=[score(rule3(cs[i],p) if cheap(cs[i],1.2) else cs[i]["riff"],cs[i]) for i in idx]; return sum(x for x,_ in r),sum(y for _,y in r)
print("One with LarsNet (gate 1.2):",one(LP,C))
g2=[dict(a=a,r=r,step=s,span=16) for a in(0.2,0.35,0.5,0.65) for r in(1.0,1.5,2.0,3.0) for s in(1,2,3)]
best=max(g2,key=lambda p:one(p,C2)); print("One with cheap snare:",best,one(best,C2),"| at LarsNet params:",one(LP,C2))
loo=[0,0]
for i in range(len(C2)):
    q=max(g2,key=lambda p:one(p,C2,[j for j in range(len(C2)) if j!=i])); a,b2=score(rule3(C2[i],q) if cheap(C2[i],1.2) else C2[i]["riff"],C2[i]); loo[0]+=a; loo[1]+=b2
print("held out",loo)
nm=lambda c:c["rel"].split("/")[-1][:40]
f=lambda cs,p,c:score(rule3(c,p) if cheap(c,1.2) else c["riff"],c)[0]
print("vs LarsNet: better",[nm(C[i]) for i in range(len(C)) if f(C2,best,C2[i])>f(C,LP,C[i])],"worse",[nm(C[i]) for i in range(len(C)) if f(C2,best,C2[i])<f(C,LP,C[i])])
