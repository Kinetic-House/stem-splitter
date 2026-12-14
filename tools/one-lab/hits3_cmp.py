exec(open("/private/tmp/claude-501/s/245347214560/scratchpad/gate2.py").read().replace("for thr in(1.2,1.5,2.0,3.0):","for thr in():"))
from scipy.signal import find_peaks
H=pickle.load(open("/private/tmp/claude-501/s/245347214560/scratchpad/hits3_79.pkl","rb"))
LD=os.path.expanduser("~/Documents/Stem Extractor/scoreboard-test/larsnet")
def lars_hits(env):
    on=np.r_[0,np.maximum(np.diff(env),0)]; pk,_=find_peaks(on,height=np.percentile(on,90)*.5,distance=5)
    lv=np.array([env[q:q+4].max() for q in pk]); ref=np.percentile(lv,95) if len(lv) else 1; k=lv>=.15*ref
    return pk[k]/100.0, lv[k]/ref
def f1(a,b,tol=.04):
    if len(a)==0 or len(b)==0: return 0.0
    ia=np.searchsorted(b,a); m=0
    for x,i in zip(a,ia):
        if any(0<=j<len(b) and abs(b[j]-x)<=tol for j in(i-1,i)): m+=1
    p=m/len(a); r=m/len(b); return 2*p*r/(p+r+1e-9)  # a = sorter hits, b = LarsNet hits
def slots(t,v,c,th=.3):
    P=c["P"]; b=c["b"]; n=c["n"]; out=[]
    tt=t[v>=th]
    for x in P["t"]:
        i=int(np.argmin(abs(b-x)))
        if i+n>=len(b): break
        g=np.ravel([[b[i+k],(b[i+k]+b[i+k+1])/2] for k in range(n)])
        out.append([bool(np.any(abs(tt-y)<=.04)) for y in g])
    return np.array(out)
name={"kick":"kick","snare":"snare","hat":"hihat"}
R={p:{"f1":[],"slot":[],"bar":[]} for p in name}; per={}
for c in C:
    if c["P"] is None: continue
    z=np.load(os.path.join(LD,os.path.splitext(os.path.basename(c["rel"]))[0]+".npz")); h=H[c["rel"]]["hits"]; per[c["rel"]]={}
    for p,q in name.items():
        lt,lv=lars_hits(z[q]); st,sv=h[p]
        A=slots(lt,lv,c); B=slots(st,sv,c); m=min(len(A),len(B)); A,B=A[:m],B[:m]
        R[p]["f1"].append(f1(st,lt)); R[p]["slot"].append((A==B).mean()); R[p]["bar"].append((A==B).all(1).mean()); per[c["rel"]][p]=(A==B).mean()
for p in name: print(f"{p:5}: hit match (F1) {100*np.mean(R[p]['f1']):.0f}% · 8th-note slots matching {100*np.mean(R[p]['slot']):.0f}% · bars with the exact same pattern {100*np.mean(R[p]['bar']):.0f}%")
LP=dict(a=0.35,r=1.5,step=1,span=16)
def bars_of(c,sn,p): c2=dict(c); c2["lars"]={"snare":sn}; return bbars(c2,p)
ok=[c for c in C if c["P"] is not None]
grid=[dict(a=a,r=r,step=1,span=16) for a in(0.2,0.3,0.4,0.5,0.6) for r in(1.0,1.5,2.0,3.0)]
ag=lambda p:{c["rel"]:(bars_of(c,c["lars"]["snare"],LP)==bars_of(c,H[c["rel"]]["beat"]["snare"],p)).mean() for c in ok}
bp=max(grid,key=lambda p:np.mean(list(ag(p).values()))); A=ag(bp)
print("snare on 2 and 4, bar agreement with LarsNet: %.1f%% (v1 78%%, v2 70%%) at %s"%(100*np.mean(list(A.values())),bp))
print("worst songs (snare-on-2-and-4 agreement, kick / snare / hat slots):")
for r in sorted(A,key=lambda r:A[r])[:10]: print("  %3.0f%%  k %3.0f s %3.0f h %3.0f  %s"%(100*A[r],*(100*per[r][p] for p in name),r.split("/")[-1][:45]))
print("secs/song median %.2f max %.2f"%(np.median([h["secs"] for h in H.values()]),max(h["secs"] for h in H.values())))
C3=[]
for c in C: c2=dict(c); c2["lars"]={"snare":H[c["rel"]]["beat"]["snare"]}; C3.append(c2)
def one(p,cs,idx=None):
    idx=range(len(cs)) if idx is None else idx
    r=[score(rule3(cs[i],p) if cheap(cs[i],1.2) else cs[i]["riff"],cs[i]) for i in idx]; return sum(x for x,_ in r),sum(y for _,y in r)
g2=[dict(a=a,r=r,step=1,span=16) for a in(0.2,0.35,0.5,0.65) for r in(1.0,1.5,2.0,3.0)]
best=max(g2,key=lambda p:one(p,C3)); loo=[0,0]
for i in range(len(C3)):
    q=max(g2,key=lambda p:one(p,C3,[j for j in range(len(C3)) if j!=i])); a,b2=score(rule3(C3[i],q) if cheap(C3[i],1.2) else C3[i]["riff"],C3[i]); loo[0]+=a; loo[1]+=b2
print("One with v3:",one(best,C3),best,"held out",loo,"| LarsNet 41/56, v2 42/59")
