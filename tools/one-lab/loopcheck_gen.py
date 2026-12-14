import json, pickle, os, sys, numpy as np, soundfile as sf
S="/private/tmp/claude-501/s/245347214560/scratchpad"
I=json.load(open(S+"/snarecheck.json")); C={c["rel"].split("/")[-1].rsplit(".",1)[0]:c for c in pickle.load(open(S+"/c14.pkl","rb"))}
out=[]
for song in dict.fromkeys(x["song"] for x in I):
    it=[x for x in I if x["song"]==song]; c=C[song]; b=np.asarray(c["b"],float)
    idx=sorted(int(np.argmin(abs(b-x["start"]))) for x in it)
    qs=[idx[0]]
    if idx[-1]-idx[0]>32*4: qs.append(idx[-1])   # second loop only when the old bars were far apart (>32 bars)
    qs=[min(q,len(b)-33) for q in qs]
    x,sr=sf.read(it[0]["drm"],dtype="float32",always_2d=True); x=x.mean(1); R=100; hop=sr//R; n=len(x)//hop
    blk=x[:n*hop].reshape(n,hop); mx=blk.max(1); mn=blk.min(1); pk=max(np.abs(np.r_[mx,mn]).max(),1e-6)
    q8=lambda v:[int(round(127*float(z)/pk)) for z in v]
    out.append(dict(song=song,drm=it[0]["drm"],mix=it[0]["mix"],beats=[round(float(z),3) for z in b],qs=qs,rate=R,mx=q8(mx),mn=q8(mn),dur=round(len(x)/sr,2),
        old=[x["bar"] for x in it]))
    print(song, qs, len(b))
json.dump(out,open(S+"/loopcheck.json","w"),separators=(",",":")); print(os.path.getsize(S+"/loopcheck.json")//1024,"KB")
