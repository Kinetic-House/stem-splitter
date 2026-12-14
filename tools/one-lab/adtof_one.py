# ADTOF snare in place of sorter v2 for The One rule; backbeat agreement vs LarsNet. Run with cwd = wt-rule14 + lab env.
exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/gate2.py").read().replace("for thr in(1.2,1.5,2.0,3.0):","for thr in():"))
import glob
H=pickle.load(open("/private/tmp/claude-501/s/245347214560/scratchpad/hits2_79.pkl","rb"))
AD=os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/adtof/hits")
LP=dict(a=0.35,r=1.5,step=1,span=16)
def bars_of(c,sn,p): c2=dict(c); c2["lars"]={"snare":sn}; return bbars(c2,p)
AS={}
for c in C:
    f=os.path.join(AD,os.path.splitext(os.path.basename(c["rel"]))[0]+".act.npy")
    if os.path.exists(f): AS[c["rel"]]=beatpk(np.load(f).astype(float)[:,1],c["b"])
ok=[c for c in C if c["P"] is not None and c["lars"] is not None and c["rel"] in AS]
grid=[dict(a=a,r=r,step=1,span=16) for a in(0.2,0.35,0.5,0.65) for r in(1.0,1.5,2.0,3.0)]
def agree(src,p): return np.mean([(bars_of(c,c["lars"]["snare"],LP)==bars_of(c,src(c),p)).mean() for c in ok])
bpa=max(grid,key=lambda p:agree(lambda c:AS[c["rel"]],p))
print("songs:",len(ok),"of",len(C))
print("backbeat bars agreeing with LarsNet: ADTOF %.1f%% (params %s)"%(100*agree(lambda c:AS[c["rel"]],bpa),bpa))
okv=[c for c in ok if H[c["rel"]]["snare"] is not None]
print("  sorter v2 on its readable songs: %.1f%%"%(100*np.mean([(bars_of(c,c["lars"]["snare"],LP)==bars_of(c,H[c["rel"]]["snare"],dict(a=0.2,r=1.0,step=1,span=16))).mean() for c in okv])))
def cs_ad():
    out=[]
    for c in C:
        c2=dict(c)
        if c["rel"] in AS: c2["lars"]={"snare":AS[c["rel"]]}
        out.append(c2)
    return out
def one(p,cs,idx=None):
    idx=range(len(cs)) if idx is None else idx
    r=[score(rule3(cs[i],p) if cheap(cs[i],1.2) else cs[i]["riff"],cs[i]) for i in idx]; return sum(x for x,_ in r),sum(y for _,y in r)
cs=cs_ad(); best=max(grid,key=lambda p:one(p,cs)); loo=[0,0]
for i in range(len(cs)):
    q=max(grid,key=lambda p:one(p,cs,[j for j in range(len(cs)) if j!=i])); a,b2=score(rule3(cs[i],q) if cheap(cs[i],1.2) else cs[i]["riff"],cs[i]); loo[0]+=a; loo[1]+=b2
print("One with ADTOF snare: best",one(best,cs),"at",best,"| held out",loo,"| LarsNet",one(LP,C))
