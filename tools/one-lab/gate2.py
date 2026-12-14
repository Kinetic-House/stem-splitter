exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/eval14m.py").read().split("def tot3")[0])
best=dict(a=0.35,r=1.5,step=1,span=16)
def cheap(c,thr,step=1):
    P=c["P"]; g=c["riff"]
    if P is None or g is None: return False
    t=P["t"]; n=len(t); k=int(np.argmin(abs(t-g))); F=c["F"]
    ld=np.asarray(F.get("lv_drm",[-60]),float)
    if np.percentile(ld,75)<-15: return False                  # no drum groove in the song
    BB=P["BB"][k:k+4]
    if BB[:,0].mean()>=0.5 and BB[:,0].mean()>=thr*max(BB[:,1].mean(),1e-3): return False  # clear backbeat already
    lv=np.mean([np.asarray(F[x],float)[:n] for x in("lv_drm","lv_ton") if x in F],0)
    return any(lv[j:j+4].mean()-lv[k:j].mean()>=step for j in range(k+1,min(n-3,k+17)))   # band gets fuller within 16 bars
base=[score(c["riff"],c) for c in C]
for thr in(1.2,1.5,2.0,3.0):
    G=[cheap(c,thr) for c in C]
    r=[score(rule3(c,best) if g else c["riff"],c) for c,g in zip(C,G)]
    print(f"gate {thr}: split runs on {sum(G)} of {len(C)} -> {sum(x for x,_ in r)}/{sum(y for _,y in r)}")
