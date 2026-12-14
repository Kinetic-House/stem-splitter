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
def score(guess,c):
    if guess is None: return 0,0
    e=abs(guess-c["truth"]); bar=float(np.median(np.diff(c["b"])))*c["n"]*1.05
    return int(e<=c["tol"]), int(e<=bar)
def ton_part(c):
    F=c["F"]; P=np.asarray(F["pat"],float); k=int(F["N"])*4
    ch=[P[:,q:q+k] for q in range(0,P.shape[1],k)]
    T=ch[-1]-ch[-1].mean(1,keepdims=True)  # last chunk = ton (drm first when present)
    return T/(np.linalg.norm(T,axis=1,keepdims=True)+1e-9)
for c in C:
    if c["P"] is not None: c["P"]["T"]=ton_part(c)
def apply(c,p,clue):
    R=c["R"]; P=c["P"]
    if R is None or P is None: return R
    t=P["t"]; k=int(np.argmin(abs(t-R)))
    if abs(t[k]-R)>c["tol"]*2: return R
    V,BB,tem,T=P["V"],P["BB"],P["tempo"],P["T"]; W=4
    tk=np.nanmedian(tem[k:k+W])
    mV=V[k:k+W].mean(0); mV/=np.linalg.norm(mV) or 1
    mT=T[k:k+W].mean(0); mT/=np.linalg.norm(mT) or 1
    Ch=c["chords"]; mch=set(np.argmax(Ch[k:k+W],1)) if Ch is not None else set()
    def back(q): return BB[q,0]>=p["bb"] and BB[q,0]>=p["ratio"]*max(BB[q,1],1e-3)
    def ok(q):
        if abs(tem[q]/tk-1)>0.05: return False
        if clue=="backbeat": return V[q]@mV>=p["theta"] and back(q)
        riff=T[q]@mT>=p["theta"] and (Ch is None or np.argmax(Ch[q]) in mch)
        if clue=="riff": return riff and back(q)
        if clue=="riff, no drums needed": return riff
    j=k
    while j-1>=0 and ok(j-1): j-=1
    return float(t[j]) if k-j>=p["min_bars"] else R
RP=dict(theta=0.2,bb=0.3,ratio=1.0,min_bars=2)
def drm_part(c):
    F=c["F"]
    if "lv_drm" not in F: return None
    P=np.asarray(F["pat"],float); w=int(F["N"])*4; D=P[:,:w]
    D=D-D.mean(1,keepdims=True); return D/(np.linalg.norm(D,axis=1,keepdims=True)+1e-9)
for c in C:
    c["riff"]=apply(c,RP,"riff, no drums needed")
    if c["P"] is not None: c["P"]["D"]=drm_part(c)
def feats(c,wl):
    P=c["P"]; F=c["F"]; n=len(P["t"])
    lv=[np.asarray(F[k],float)[:n]/20 for k in("lv_drm","lv_ton") if k in F]
    X=[P["V"]]+[np.asarray(l)[:,None]*wl for l in lv]
    if c["chords"] is not None: X.append(np.asarray(c["chords"],float)[:n]*0.5)
    X=np.concatenate(X,1); return X/(np.linalg.norm(X,axis=1,keepdims=True)+1e-9)
