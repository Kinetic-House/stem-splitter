import sys, os, glob, random, json, time, pickle, numpy as np
sys.path.insert(0,"app"); import scoreboard as SB, rules14 as R14, parts as PT; E=SB.E
root=os.environ["STEMAPP_ROOT"]
done={json.loads(l)["rel"] for l in open(sys.argv[1])} if os.path.exists(sys.argv[1]) else set()
scored={c["rel"] for c in pickle.load(open(sys.argv[2],"rb"))}
drm=sorted(glob.glob(os.path.join(root,"Classic Rock & Pop","**","*(drm).flac"),recursive=True))
random.Random(14).shuffle(drm)
out=open(sys.argv[1],"a"); n_ok=len(done)
def cheap(b,n,g,F,sn):
    if F is None or g is None: return "no One / no bars"
    t=np.asarray(F["t"],float); ld=np.asarray(F["lv_drm"],float); lt=np.asarray(F["lv_ton"],float); m=min(len(t),len(ld),len(lt))
    t,ld,lt=t[:m],ld[:m],lt[:m]
    if np.percentile(ld,75)<-15: return "no drum groove"
    k=int(np.argmin(abs(t-g))); bi=[int(np.argmin(abs(b-x))) for x in t[k:k+4]]
    BB=np.array([(np.mean(sn[[i+1,i+3]]),np.mean(sn[[i,i+2]])) if i+n<=len(sn) and n>=4 else (0,0) for i in bi])
    if len(BB) and BB[:,0].mean()>=0.5 and BB[:,0].mean()>=1.2*max(BB[:,1].mean(),1e-3): return "clear backbeat at the One"
    lv=(ld+lt)/2
    if any(lv[j:j+4].mean()-lv[k:j].mean()>=1 for j in range(k+1,min(m-3,k+17))): return "SPLIT"
    return "band never gets fuller"
with SB.dry():
  for f in drm:
    if n_ok>=200: break
    s=f.replace(" (drm).flac",".flac"); rel=os.path.relpath(s,root)
    if rel in done or rel in scored: continue
    t0=time.time()
    try:
        s=E.rel_to_path(rel); b,d,_=E.beats_for(s); b,d=np.asarray(b,float),np.asarray(d,float)
        if len(b)<24: continue
        n=E.bar_len(s); g=R14.one_riff(s,b,d)
        F=PT.bar_features(s,b,float(d[0]) if len(d) else float(b[0])); L=E._beat_levels(s,b)
        why=cheap(b,n,g,F,np.asarray(L["snare"],float))
    except Exception as e:
        why="error: "+type(e).__name__
    out.write(json.dumps({"rel":rel,"why":why,"secs":round(time.time()-t0,1)})+"\n"); out.flush(); n_ok+=1
    print(n_ok, why, round(time.time()-t0,1), flush=True)
